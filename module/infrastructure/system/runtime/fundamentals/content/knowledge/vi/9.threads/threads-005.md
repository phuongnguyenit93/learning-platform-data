# Tạo luồng, bắt đầu chạy, chờ hoàn thành và kết thúc

Một tiến trình có thể xử lý nhiều việc cùng lúc: nhận yêu cầu mới, đọc dữ liệu, tính toán và ghi kết quả. Để tổ chức các dòng thực thi đó, hệ điều hành hoặc runtime có thể cung cấp **luồng thực thi** (*thread*). Một luồng có ngữ cảnh CPU và luồng điều khiển riêng, nhưng thường chia sẻ không gian địa chỉ và nhiều tài nguyên của tiến trình với các luồng khác. Vì thế, tạo luồng chỉ là bước đầu; hệ thống còn phải bắt đầu cho luồng chạy, phối hợp với nó, nhận biết lúc nó hoàn tất và thu hồi những tài nguyên liên quan.

Bài này thuộc chương **Luồng thực thi** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, *runtime* là các cơ chế hỗ trợ chương trình và phần mềm nói chung khi thực thi, không gắn với một ngôn ngữ lập trình cụ thể. Các API tạo luồng có thể khác nhau giữa hệ điều hành và runtime; bài sử dụng các khái niệm chung để giải thích vòng đời, không giả định một cú pháp hay thư viện riêng.

Sau bài học, bạn có thể:

- Phân biệt luồng với tiến trình và tác vụ do runtime quản lý.
- Giải thích các giai đoạn tạo, bắt đầu, lập lịch, chờ, hoàn thành và kết thúc luồng.
- Phân biệt thao tác **chờ luồng hoàn thành** với thao tác yêu cầu luồng dừng.
- Thiết kế cách thu thập kết quả, lỗi và dọn dẹp tài nguyên của luồng.
- Nhận diện race condition, deadlock và lỗi khi tiến trình kết thúc trước luồng nền.
- Chọn giữa tạo luồng trực tiếp, dùng thread pool và mô hình tác vụ phù hợp.

## 1. Luồng thực thi là gì?

**Luồng thực thi** là một dòng điều khiển có thể được lập lịch để thực hiện các chỉ lệnh. Với mô hình luồng hệ điều hành thông dụng, mỗi luồng có ngữ cảnh thực thi riêng, bao gồm vị trí lệnh, các thanh ghi được bảo toàn và stack riêng. Các luồng thuộc cùng một tiến trình thường chia sẻ:

- Không gian địa chỉ của tiến trình, gồm mã, thư viện và heap.
- Nhiều biến toàn cục, cấu trúc dữ liệu và đối tượng dùng chung.
- Những tài nguyên tiến trình như một số tệp, socket và handle theo quy tắc hệ điều hành.
- Danh tính và ngữ cảnh bảo mật của tiến trình, trong phạm vi mô hình nền tảng.

Điều này giúp nhiều luồng phối hợp trên cùng dữ liệu mà không cần truyền mọi thứ qua IPC. Nhưng nếu không đồng bộ đúng, một luồng có thể đọc dữ liệu khi luồng khác đang cập nhật, dẫn đến **race condition** hoặc trạng thái không nhất quán.

### 1.1. Phân biệt tiến trình, luồng và tác vụ

| Khái niệm | Vai trò | Bộ nhớ và tài nguyên |
|---|---|---|
| **Tiến trình (process)** | Miền thực thi và quản lý tài nguyên do hệ điều hành quản lý | Thường có không gian địa chỉ và ngữ cảnh bảo mật riêng |
| **Luồng hệ điều hành (OS thread)** | Dòng thực thi được kernel lập lịch | Thường chia sẻ không gian địa chỉ với các luồng cùng tiến trình, nhưng có stack/ngữ cảnh riêng |
| **Tác vụ (task/job)** | Đơn vị công việc logic do ứng dụng hoặc runtime quản lý | Có thể được thực hiện trên một luồng, nhiều luồng hoặc chuyển giữa các luồng |
| **Fiber/coroutine** | Đơn vị thực thi nhẹ hơn, thường được runtime hoặc thư viện điều phối | Có trạng thái tiếp tục riêng; không nhất thiết tương ứng một OS thread cố định |

Ví dụ, một tiến trình dịch vụ có thể có bốn OS thread để xử lý CPU. Runtime đồng thời có thể tạo hàng trăm tác vụ nhỏ và xếp chúng lên bốn luồng đó. Vì vậy, **số tác vụ không nhất thiết bằng số luồng**, và việc tạo một tác vụ không nhất thiết tạo thêm một luồng hệ điều hành.

### 1.2. Luồng không tự động có một CPU riêng

Tạo luồng không đồng nghĩa cấp riêng một lõi CPU cho nó. Luồng thường được đưa vào hàng đợi runnable; bộ lập lịch chọn thời điểm và CPU logic phù hợp để thực thi. Nếu có nhiều luồng runnable hơn số CPU logic, chúng phải chia sẻ thời gian chạy.

Một luồng có thể tồn tại nhưng không chạy CPU vì đang chờ I/O, chờ khóa, chờ sự kiện hoặc chưa được lập lịch. Trạng thái của luồng vì thế thay đổi trong suốt vòng đời.

## 2. Vòng đời tổng quát của một luồng

Một mô hình khái niệm thường gặp gồm các trạng thái:

- **Created/New:** đối tượng hoặc cấu trúc luồng đã được tạo, nhưng chưa bắt đầu thực thi.
- **Ready/Runnable:** đủ điều kiện chạy và chờ được cấp CPU.
- **Running:** đang được CPU thực thi tại thời điểm quan sát.
- **Waiting/Blocked:** đang chờ sự kiện, I/O, khóa hoặc điều kiện khác.
- **Terminated/Completed:** hàm thực thi đã kết thúc hoặc luồng đã bị kết thúc; không tiếp tục chạy như luồng cũ.

Một số hệ thống có thêm trạng thái như suspended, parked hoặc timed-waiting. Tên gọi và ranh giới trạng thái phụ thuộc API/hệ điều hành; sơ đồ dưới đây là mô hình học tập, không phải chuẩn chung bắt buộc.

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Ready: Start / publish
    Ready --> Running: Scheduler cấp CPU
    Running --> Ready: Bị lấy CPU / nhường lượt
    Running --> Waiting: Chờ I/O, khóa hoặc sự kiện
    Waiting --> Ready: Điều kiện được đáp ứng
    Running --> Terminated: Hàm thực thi kết thúc
    Waiting --> Terminated: Bị kết thúc theo cơ chế hỗ trợ
    Ready --> Terminated: Bị hủy trước khi chạy
    Terminated --> [*]
```

Đường chuyển trạng thái cụ thể phụ thuộc hệ thống. Chẳng hạn, một API có thể không cho hủy luồng ở trạng thái Created; một hệ thống khác có thể biểu diễn yêu cầu hủy như một cờ để luồng tự kiểm tra khi bắt đầu.

## 3. Tạo luồng: chuẩn bị một dòng thực thi mới

**Tạo luồng** là yêu cầu hệ thống hoặc runtime chuẩn bị một đơn vị thực thi mới. Tùy nền tảng, thao tác tạo có thể đồng thời bắt đầu luồng, hoặc tạo ra một đối tượng luồng ở trạng thái chưa chạy để ứng dụng bắt đầu sau.

Khi chuẩn bị một OS thread, hệ thống thường cần:

1. Cấp cấu trúc quản lý và định danh luồng.
2. Chuẩn bị stack và ngữ cảnh thực thi ban đầu.
3. Gắn luồng với tiến trình hoặc miền thực thi tương ứng.
4. Thiết lập hàm/địa chỉ bắt đầu cùng tham số cần truyền.
5. Thiết lập thuộc tính như mức ưu tiên, kích thước stack hoặc chính sách lập lịch nếu API hỗ trợ.
6. Đưa luồng vào trạng thái sẵn sàng khi thao tác bắt đầu hoàn tất.

Đây là mô tả khái niệm. Một số hệ thống dùng cấu trúc nội bộ khác, và nhiều chi tiết được runtime hoặc kernel quyết định tự động.

### 3.1. Hàm thực thi và tham số đầu vào

Một luồng thường cần biết **phần công việc đầu tiên** mà nó sẽ thực hiện. Ở mức khái niệm, ta có thể hình dung:

```text
Tạo luồng mới(
    hàm bắt đầu = xử_lý_một_tài_liệu,
    tham số = định_danh_tài_liệu
)
```

Khi luồng được bắt đầu, hệ thống chuyển quyền điều khiển đến hàm hoặc điểm vào đã đăng ký. Hàm này có thể gọi thêm nhiều hàm khác, chờ tài nguyên, tạo tác vụ con và cuối cùng trả về hoặc kết thúc theo cơ chế của nền tảng.

**Tham số truyền vào cần có vòng đời hợp lệ.** Nếu luồng nhận một tham chiếu tới dữ liệu tạm mà luồng tạo đã giải phóng hoặc thay đổi trước khi luồng mới sử dụng, chương trình có thể đọc dữ liệu không hợp lệ. Cần quy định rõ ai sở hữu dữ liệu, ai được sửa và khi nào có thể giải phóng.

### 3.2. Tạo luồng có chi phí

Tạo OS thread thường cần bộ nhớ cho stack, cấu trúc quản lý, đăng ký với hệ điều hành và chi phí lập lịch. Tạo quá nhiều luồng có thể dẫn đến:

- Tốn bộ nhớ cho stack và metadata.
- Tốn CPU cho việc lập lịch và chuyển ngữ cảnh.
- Tranh chấp khóa, cache CPU và tài nguyên dùng chung.
- Vượt giới hạn số luồng hoặc tài nguyên hệ thống.
- Tăng độ trễ do quá nhiều công việc cùng cạnh tranh.

Vì vậy, không nên mặc định mỗi yêu cầu nhỏ đều cần một OS thread mới. Với công việc ngắn hoặc tải lớn, thread pool hay runtime task scheduler có thể phù hợp hơn.

## 4. Bắt đầu luồng: từ Created sang có thể thực thi

**Bắt đầu (start)** là thao tác cho phép luồng đi vào quá trình thực thi theo hợp đồng của API. Trong mô hình tách bước, sau khi tạo luồng, ứng dụng gọi start; hệ thống đưa luồng vào trạng thái sẵn sàng, và bộ lập lịch quyết định khi nào nó thực sự chạy.

```mermaid
sequenceDiagram
    participant M as Luồng tạo / điều phối
    participant R as Runtime / hệ điều hành
    participant W as Luồng mới
    M->>R: Tạo luồng với hàm và tham số
    R-->>M: Trả đối tượng / định danh luồng
    M->>R: Start
    R->>R: Chuẩn bị và đưa vào hàng đợi runnable
    R->>W: Cấp CPU khi được lập lịch
    W->>W: Thực thi hàm bắt đầu
    W-->>R: Hoàn tất hoặc phát sinh lỗi
```

Một số API gộp tạo và bắt đầu thành một thao tác; số khác cho phép thiết lập thuộc tính trước khi start. Điều quan trọng là đọc đúng hợp đồng: **đối tượng luồng đã tồn tại chưa chắc hàm của nó đã chạy**.

### 4.1. Start không bảo đảm chạy ngay

Sau khi start, luồng có thể:

- Được lập lịch gần như ngay lập tức.
- Nằm trong hàng đợi runnable vì CPU đang bận.
- Chờ một khóa hoặc điều kiện trước khi làm việc hữu ích.
- Bị trì hoãn do ưu tiên, giới hạn tài nguyên hoặc chính sách hệ thống.

Do đó, không nên suy luận rằng luồng tạo đã thực hiện xong một dòng lệnh nào đó chỉ vì thao tác start trả về. Nếu cần đồng bộ, hãy dùng cơ chế sự kiện, latch, semaphore, condition variable hoặc một giao thức tương ứng.

### 4.2. Thứ tự chạy không được bảo đảm nếu không đồng bộ

Ví dụ:

```text
Luồng chính:     tạo W → start W → ghi "A"
Luồng W:                         ghi "B"
```

Thứ tự xuất hiện A và B có thể thay đổi tùy lịch chạy. W có thể được chạy trước, sau hoặc xen giữa các thao tác của luồng chính. Nếu thứ tự có ý nghĩa, cần thiết kế quan hệ đồng bộ rõ ràng thay vì dựa vào tốc độ máy.

### 4.3. Start thường là thao tác một lần

Nhiều API quy định một đối tượng luồng chỉ được start một lần. Sau khi đã hoàn tất, không thể dùng chính đối tượng đó để chạy lại hàm từ đầu. Muốn thực hiện công việc mới, ứng dụng thường tạo luồng khác hoặc đưa công việc vào pool. Tuy nhiên, cần kiểm tra quy tắc của API cụ thể thay vì suy ra từ tên phương thức.

## 5. Luồng được lập lịch và thực thi như thế nào?

Khi luồng ở trạng thái runnable, bộ lập lịch chọn luồng để chạy trên một CPU logic. Trong lúc chạy, luồng có thể hoàn thành một phần việc, nhường lượt, bị lấy CPU hoặc chuyển sang chờ.

### 5.1. Chuyển ngữ cảnh

Khi CPU chuyển từ luồng A sang B, hệ thống bảo toàn đủ ngữ cảnh cần thiết của A và khôi phục ngữ cảnh của B. Việc này giúp A có thể tiếp tục sau đó tại vị trí phù hợp.

Chuyển ngữ cảnh không có nghĩa toàn bộ heap của tiến trình bị sao chép mỗi lần. Các luồng cùng tiến trình thường chia sẻ không gian địa chỉ; kernel chủ yếu cần quản lý trạng thái CPU và thông tin lập lịch tương ứng.

### 5.2. Chờ và được đánh thức

Luồng có thể chờ:

- Hoàn tất thao tác đọc/ghi.
- Dữ liệu xuất hiện trong hàng đợi.
- Khóa được nhả.
- Một sự kiện được phát.
- Bộ định thời hết hạn.
- Một luồng khác hoàn thành.

Khi điều kiện được đáp ứng, luồng có thể được đưa trở lại trạng thái runnable. **Được đánh thức không có nghĩa điều kiện nghiệp vụ chắc chắn thành công**; luồng cần kiểm tra kết quả, xử lý lỗi hoặc thử lại theo hợp đồng.

### 5.3. Ưu tiên và công bằng

Một số nền tảng cho phép đặt ưu tiên luồng hoặc dùng chính sách lập lịch đặc thù. Ưu tiên cao không phải cam kết luồng sẽ chạy ngay; nó chỉ là một yếu tố trong chính sách. Đặt ưu tiên không phù hợp có thể làm luồng khác đói CPU (*starvation*) hoặc làm hệ thống khó dự đoán.

Với ứng dụng thông thường, nên để mặc định phù hợp của nền tảng trừ khi có yêu cầu được đo đạc và hiểu rõ. Không nên dùng ưu tiên như cách thay thế cho đồng bộ hoặc tối ưu thuật toán.

## 6. Chờ luồng hoàn thành: join/wait là gì?

Khi một luồng khác thực hiện công việc mà kết quả cần thiết cho bước tiếp theo, luồng điều phối có thể **chờ cho luồng đó hoàn thành**. Cơ chế phổ biến được gọi là *join* hoặc wait-for-completion.

```text
Luồng điều phối:
    tạo W
    start W
    làm một số công việc độc lập
    join(W)        ← chờ W kết thúc
    đọc kết quả W
    tiếp tục bước phụ thuộc
```

Khi join hoàn tất, luồng gọi biết rằng luồng đích đã kết thúc theo hợp đồng của API. Nếu kết quả, mã lỗi hoặc ngoại lệ được lưu lại, ứng dụng có thể thu thập chúng sau đó.

### 6.1. Join không phải là Stop

Đây là khác biệt rất quan trọng:

- **Join:** chờ luồng khác hoàn thành.
- **Stop/Cancel request:** yêu cầu luồng dừng công việc theo cơ chế được hỗ trợ.
- **Terminate:** cưỡng chế kết thúc luồng hoặc tiến trình nếu nền tảng cho phép.

Gọi join không tự động làm luồng đích dừng. Nếu luồng đích đang chạy vô hạn hoặc chờ mãi một sự kiện, join không có timeout có thể chờ vô hạn.

### 6.2. Join có thể chặn luồng gọi

Với API join đồng bộ, luồng gọi sẽ không tiếp tục cho đến khi luồng đích kết thúc hoặc điều kiện chờ được đáp ứng. Nếu luồng gọi đang giữ một khóa mà luồng đích cần để hoàn tất, có thể xảy ra deadlock.

Ví dụ:

```text
Luồng A:
    lấy khóa L
    start B
    join(B)           // A vẫn giữ L
    nhả khóa L

Luồng B:
    cần khóa L để kết thúc
```

A đợi B; B đợi khóa do A giữ. Không bên nào tiến triển. Cách sửa là thiết kế lại phạm vi giữ khóa, tránh join trong khi giữ tài nguyên mà luồng đích cần.

### 6.3. Join có timeout

Một số API cho phép chờ trong một khoảng thời gian tối đa. Nếu hết thời gian mà luồng chưa kết thúc, thao tác chờ có thể trả về trạng thái timeout; **luồng đích vẫn có thể đang chạy**.

Sau timeout, ứng dụng cần quyết định: tiếp tục chờ, yêu cầu hủy hợp tác, ghi nhận trạng thái chưa hoàn tất hoặc chuyển sang phương án phục hồi. Không được coi timeout của join là bằng chứng luồng đã bị dừng.

### 6.4. Không tự join chính mình

Một luồng gọi join lên chính nó không thể chờ cho đến khi nó kết thúc trong khi vẫn đang thực hiện lệnh chờ. Nhiều API sẽ báo lỗi hoặc tạo ra tình huống chờ không thể hoàn thành. Cần tránh vòng phụ thuộc này.

## 7. Thu thập kết quả và lỗi của luồng

Một luồng có thể hoàn thành bình thường hoặc kết thúc do lỗi. Cách lỗi được truyền ra phụ thuộc API:

- Hàm bắt đầu có thể trả một giá trị hoặc mã trạng thái.
- Runtime có thể lưu kết quả để luồng khác thu thập sau join.
- Ngoại lệ/lỗi không được xử lý có thể được chuyển đến callback, bộ xử lý lỗi toàn cục hoặc làm tiến trình kết thúc tùy nền tảng.
- Một số API tách kết quả công việc thành đối tượng future/promise hoặc task, không trực tiếp trả kết quả qua đối tượng thread.

Không nên giả định lỗi trong luồng phụ luôn tự động được ném về luồng chính. Cần xác định **ai sở hữu lỗi và nơi nào có trách nhiệm quan sát nó**.

### 7.1. Mô hình kết quả

Một mẫu thiết kế khái niệm:

```text
worker():
    try:
        result = perform_work()
        publish_success(result)
    catch error:
        publish_failure(error)
    finally:
        release_worker_resources()

main():
    start(worker)
    join(worker)
    outcome = collect_outcome()
    if outcome is success:
        use(outcome.result)
    else:
        handle(outcome.error)
```

Đây là mã giả. Cơ chế lưu kết quả, bắt lỗi và dọn dẹp phải được thực hiện bằng API thực tế của hệ thống. Phần quan trọng là **không bỏ quên lỗi của luồng phụ** và không dùng dữ liệu kết quả trước khi đã có quan hệ đồng bộ bảo đảm kết quả được công bố đầy đủ.

### 7.2. Join và tính nhìn thấy dữ liệu

Khi luồng W ghi kết quả rồi hoàn tất, luồng chính thường cần một cơ chế đồng bộ như join để biết dữ liệu đã sẵn sàng theo hợp đồng bộ nhớ của nền tảng. Nếu chỉ kiểm tra một biến thường xuyên mà không có đồng bộ phù hợp, luồng chính có thể đọc giá trị cũ hoặc hành vi không được bảo đảm trong mô hình bộ nhớ của hệ thống.

Khóa, biến nguyên tử, sự kiện hoặc join có thể tạo quan hệ đồng bộ cần thiết. Chi tiết *happens-before* và memory ordering phụ thuộc ngôn ngữ/API, nhưng nguyên tắc chung là: **dữ liệu được chia sẻ giữa các luồng phải có quy tắc công bố và quan sát rõ ràng**.

## 8. Kết thúc luồng: hoàn tất, thoát và thu hồi

Một luồng thường kết thúc khi hàm bắt đầu trả về, thực hiện thao tác thoát theo API, hoặc bị kết thúc bởi cơ chế được nền tảng hỗ trợ. Khi kết thúc:

- Luồng không còn được lập lịch để thực hiện mã tiếp theo.
- Ngữ cảnh thực thi và tài nguyên riêng của luồng có thể được thu hồi theo quy tắc hệ thống.
- Kết quả, mã thoát hoặc trạng thái lỗi có thể được giữ để luồng khác thu thập.
- Tài nguyên chung của tiến trình vẫn tồn tại nếu tiến trình còn sống và các luồng khác vẫn sử dụng.

### 8.1. Kết thúc luồng không đồng nghĩa kết thúc tiến trình

Nếu một luồng phụ hoàn tất, các luồng khác trong cùng tiến trình có thể tiếp tục. Ngược lại, nếu tiến trình kết thúc, các luồng thuộc tiến trình đó không còn thực thi.

Hành vi khi **luồng chính** kết thúc khác nhau giữa các nền tảng và runtime. Có hệ thống cho tiến trình tiếp tục khi còn luồng khác; có mô hình ứng dụng hoặc runtime kết thúc toàn bộ tiến trình khi điểm vào chính hoàn tất. Cần hiểu hợp đồng thực tế, không dựa vào giả định rằng luồng nền luôn được chạy đến hết.

### 8.2. Joinable và detached

Một số hệ thống phân biệt luồng có thể được join với luồng đã detach:

| Kiểu | Ý nghĩa | Trách nhiệm của ứng dụng |
|---|---|---|
| **Joinable** | Kết quả/trạng thái kết thúc có thể được thu thập qua thao tác join | Cần join hoặc xử lý tài nguyên theo quy tắc API |
| **Detached** | Không chờ thu thập kết quả theo cơ chế join thông thường; hệ thống tự thu hồi phần trạng thái luồng khi kết thúc theo hợp đồng | Cần có kênh khác để theo dõi lỗi/kết quả nếu cần; bảo đảm công việc không phụ thuộc vào vòng đời tiến trình sắp kết thúc |

Không phải mọi API đều có khái niệm detach rõ ràng. Có hệ thống quản lý tài nguyên luồng tự động; có hệ thống yêu cầu giải phóng đối tượng hoặc thu thập trạng thái. Đừng bỏ qua tài liệu của API.

### 8.3. Tài nguyên luồng và tài nguyên tiến trình

Một số tài nguyên gắn riêng với luồng, như stack hoặc dữ liệu cục bộ theo luồng; một số khác thuộc tiến trình, như heap chung, tệp và socket. Khi luồng kết thúc, tài nguyên riêng có thể được thu hồi, nhưng **không được đóng tùy tiện tài nguyên chung** nếu luồng khác còn sử dụng.

Ví dụ, worker A kết thúc không có nghĩa socket dùng chung của tiến trình nên bị đóng nếu worker B vẫn cần nó. Cần xác định rõ quyền sở hữu và vòng đời tài nguyên.

## 9. Yêu cầu hủy và dừng luồng

Ứng dụng thường cần dừng một công việc khi người dùng hủy yêu cầu, hết thời hạn, tiến trình đang shutdown hoặc công việc không còn cần thiết. Nhưng việc dừng luồng phải được thiết kế cẩn thận.

### 9.1. Hủy hợp tác

**Hủy hợp tác** (*cooperative cancellation*) là cách gửi yêu cầu để luồng tự kiểm tra và dừng tại điểm phù hợp. Có thể dùng cờ nguyên tử, cancellation token, sự kiện hoặc cơ chế tương đương.

```text
worker(cancel_signal):
    while more_work():
        if cancel_signal.is_requested():
            finish_or_rollback_current_unit()
            return cancelled

        process_next_unit()

main():
    start(worker)
    if shutdown_requested:
        cancel_signal.request()
    join(worker_with_timeout)
```

Mã giả thể hiện ý tưởng, không đại diện cho API của một ngôn ngữ cụ thể. Trong cài đặt thực tế, tín hiệu hủy cần an toàn khi được nhiều luồng quan sát; thao tác đang chờ I/O cần cơ chế hủy/đánh thức riêng nếu không thể tự kiểm tra token.

### 9.2. Hủy cưỡng chế

Một số nền tảng có cơ chế cưỡng chế kết thúc luồng hoặc tiến trình. Nếu dừng một luồng ngay giữa thao tác, nó có thể đang:

- Giữ khóa mà không có cơ hội nhả.
- Cập nhật một cấu trúc dữ liệu dùng chung dở dang.
- Ghi tệp hoặc thực hiện giao dịch chưa hoàn tất.
- Giữ tài nguyên cần được giải phóng bằng logic ứng dụng.

Do đó, cưỡng chế kết thúc luồng có thể để lại trạng thái không nhất quán và làm luồng khác bị kẹt. Với ứng dụng thông thường, ưu tiên yêu cầu hủy hợp tác, giới hạn thời gian chờ và thiết kế điểm dừng an toàn. Nếu phải chấm dứt cưỡng chế, cần hiểu rõ phạm vi ảnh hưởng và cơ chế phục hồi.

### 9.3. Shutdown có trật tự

Khi tiến trình cần kết thúc, một quy trình shutdown có thể:

1. Ngừng nhận công việc mới.
2. Thông báo cho worker rằng hệ thống đang dừng.
3. Cho worker hoàn tất phần việc đang ở điểm an toàn hoặc hủy theo chính sách.
4. Đợi worker kết thúc trong thời gian cho phép.
5. Thu thập kết quả/lỗi và giải phóng tài nguyên dùng chung.
6. Kết thúc tiến trình.

Không nên kết thúc tiến trình ngay khi vừa gửi tín hiệu hủy nếu yêu cầu nghiệp vụ cần dữ liệu được ghi hoàn chỉnh. Ngược lại, cũng không nên đợi vô hạn một worker đã treo; cần timeout và phương án xử lý.

## 10. Đồng bộ giữa luồng: điều kiện để chạy đúng

Nhiều luồng cùng truy cập dữ liệu dùng chung. Nếu ít nhất một luồng ghi dữ liệu và các thao tác không được phối hợp đúng, chương trình có thể xuất hiện race condition.

### 10.1. Race condition

Giả sử hai luồng cùng tăng biến đếm:

```text
counter = 10

Luồng A: đọc 10 → cộng 1 → ghi 11
Luồng B: đọc 10 → cộng 1 → ghi 11

Kết quả có thể là 11 thay vì 12
```

Nguyên nhân là phép tăng gồm nhiều thao tác đọc-sửa-ghi và hai luồng có thể xen kẽ. Dùng khóa, phép toán nguyên tử hoặc phân chia quyền sở hữu dữ liệu có thể giải quyết tùy yêu cầu.

### 10.2. Các cơ chế đồng bộ phổ biến

| Cơ chế | Vai trò | Tình huống thường dùng |
|---|---|---|
| **Mutex/lock** | Bảo vệ vùng dữ liệu chỉ cho một bên truy cập theo quy tắc | Cập nhật cấu trúc dùng chung |
| **Semaphore** | Điều tiết số lượng bên được phép đi qua | Giới hạn số worker truy cập tài nguyên |
| **Condition variable** | Cho phép chờ đến khi điều kiện thay đổi | Worker chờ hàng đợi có dữ liệu |
| **Event/latch** | Thông báo một sự kiện hoặc chờ một số bước hoàn tất | Báo cấu hình sẵn sàng, chờ nhóm worker kết thúc |
| **Atomic operation** | Cập nhật/đọc giá trị theo hợp đồng nguyên tử | Bộ đếm hoặc cờ trạng thái |
| **Barrier** | Đồng bộ một nhóm luồng tại một điểm | Chờ mọi worker hoàn thành một pha |

Không cơ chế nào tự động làm cho toàn bộ thuật toán đúng. Cần xác định rõ điều kiện chờ, quyền sở hữu khóa, thứ tự lấy khóa và hành vi khi lỗi.

### 10.3. Deadlock và starvation

**Deadlock** có thể xảy ra khi các luồng chờ tài nguyên do nhau giữ. Ví dụ A giữ L1 chờ L2, trong khi B giữ L2 chờ L1.

**Starvation** xảy ra khi một luồng liên tục không được cấp tài nguyên hoặc CPU cần thiết để tiến triển, dù hệ thống vẫn hoạt động.

Một số biện pháp giảm rủi ro:

- Quy định thứ tự lấy khóa nhất quán.
- Giữ khóa trong thời gian ngắn.
- Tránh gọi mã bên ngoài hoặc join khi đang giữ khóa không cần thiết.
- Dùng timeout và quan sát trạng thái chờ.
- Thiết kế hàng đợi/công bằng phù hợp với yêu cầu.

## 11. Thread pool và tác vụ: không phải lúc nào cũng tạo luồng mới

Nếu mỗi yêu cầu tạo một OS thread, hệ thống có thể tạo quá nhiều luồng khi tải tăng. **Thread pool** duy trì một nhóm luồng worker và phân phối công việc vào hàng đợi.

```mermaid
flowchart LR
    A["Yêu cầu / tác vụ"] --> Q["Hàng đợi công việc"]
    Q --> P["Thread pool"]
    P --> W1["Worker 1"]
    P --> W2["Worker 2"]
    P --> W3["Worker 3"]
    W1 --> R["Kết quả / lỗi"]
    W2 --> R
    W3 --> R
```

Lợi ích:

- Giảm chi phí tạo/hủy luồng lặp lại.
- Giới hạn số luồng đồng thời.
- Tách việc nhận công việc khỏi thực thi.
- Tập trung quản lý hàng đợi, timeout và shutdown.

Nhưng thread pool cũng cần giới hạn hàng đợi, chính sách từ chối hoặc backpressure. Nếu hàng đợi tăng vô hạn, hệ thống vẫn có thể hết bộ nhớ và độ trễ tăng dù số worker cố định.

### 11.1. Chọn mức đồng thời

Với công việc CPU-bound, số worker thường cần cân nhắc số CPU logic và chi phí đồng bộ. Với công việc I/O-bound, có thể cần nhiều tác vụ chờ hơn số CPU, nhưng không nhất thiết mỗi tác vụ tương ứng một OS thread. Một runtime bất đồng bộ có thể quản lý nhiều tác vụ chờ trên ít luồng hơn.

Không có con số worker tối ưu chung. Cần đo CPU, thời gian chờ, throughput, độ trễ và giới hạn tài nguyên trong workload thực.

### 11.2. Kết quả của tác vụ và vòng đời luồng

Một thread pool có thể dùng lại luồng cho nhiều tác vụ. Khi một tác vụ hoàn tất, **luồng worker không nhất thiết kết thúc**; nó quay lại hàng đợi để nhận công việc tiếp theo. Vì vậy, cần phân biệt:

- Kết thúc một tác vụ.
- Worker tạm thời không có việc.
- Worker bị loại khỏi pool.
- Toàn bộ pool được shutdown.

Join một worker pool thread thường không phải cách chờ một tác vụ riêng. Nên dùng future/promise, task handle, event hoặc cơ chế kết quả do runtime cung cấp.

## 12. Các lỗi thường gặp khi tạo và quản lý luồng

| Lỗi | Nguyên nhân | Hậu quả có thể thấy |
|---|---|---|
| **Không start luồng** | Tạo đối tượng nhưng quên bắt đầu theo API yêu cầu | Công việc không chạy, join có thể báo lỗi hoặc chờ theo quy tắc API |
| **Start lặp** | Gọi start nhiều lần trên cùng đối tượng khi API không cho phép | Ngoại lệ/lỗi trạng thái hoặc hành vi không hợp lệ |
| **Quên join/thu thập kết quả** | Không quản lý vòng đời luồng joinable | Tài nguyên/trạng thái kết thúc có thể không được thu hồi đúng cách theo API; lỗi bị bỏ sót |
| **Join vô hạn** | Worker treo hoặc chờ điều kiện không bao giờ đến | Luồng điều phối bị kẹt |
| **Chia sẻ dữ liệu không đồng bộ** | Nhiều luồng đọc/ghi đồng thời | Race condition, kết quả sai hoặc lỗi khó tái hiện |
| **Giữ khóa khi join** | Luồng đích cần khóa do luồng gọi giữ | Deadlock |
| **Tham số hết vòng đời** | Luồng dùng tham chiếu tới dữ liệu đã bị giải phóng | Truy cập bộ nhớ không hợp lệ |
| **Tạo quá nhiều luồng** | Không giới hạn mức đồng thời | Tốn RAM, scheduler overhead, vượt giới hạn |
| **Bỏ qua lỗi worker** | Không có nơi nhận kết quả/lỗi | Tiến trình tiếp tục nhưng công việc âm thầm thất bại |
| **Shutdown quá sớm** | Tiến trình kết thúc trước worker cần hoàn tất | Mất công việc hoặc dữ liệu chưa ghi xong |

## 13. Ví dụ tổng hợp: tạo worker, chờ và shutdown

Giả sử ứng dụng xử lý một tập tài liệu bằng ba worker. Luồng điều phối tạo worker, phát công việc, thu thập kết quả rồi chờ tất cả hoàn tất.

```text
main():
    workers = []
    shared_queue = create_bounded_queue()
    shutdown_signal = create_cancellation_signal()

    for i in 1..3:
        w = create_thread(
            function = worker,
            arguments = (shared_queue, shutdown_signal)
        )
        workers.append(w)

    for w in workers:
        start(w)

    for document in input_documents:
        shared_queue.put(document)

    shared_queue.close_for_new_items()

    for w in workers:
        join(w, timeout = configured_limit)
        if not w.is_finished():
            shutdown_signal.request()
            wake_blocked_worker_if_supported(w)
            join(w, timeout = grace_period)

    collect_worker_outcomes()
    close_shared_resources()
```

Đây là mã giả minh họa, không phải API có thể biên dịch. Một triển khai đúng cần làm rõ:

- Queue có giới hạn và cách xử lý khi đầy.
- Worker thoát khi queue đã đóng và không còn dữ liệu.
- Lệnh hủy có đánh thức worker đang chờ queue hay không.
- Timeout join trả về trạng thái gì; worker còn chạy thì xử lý ra sao.
- Lỗi của từng worker được ghi nhận ở đâu.
- Tài nguyên chung chỉ đóng sau khi không còn worker sử dụng.

### 13.1. Trình tự shutdown an toàn

Một trình tự dễ kiểm soát:

1. Ngừng nhận yêu cầu mới.
2. Đóng nguồn công việc hoặc phát tín hiệu kết thúc.
3. Cho worker xử lý phần việc đã nhận theo chính sách.
4. Đánh thức worker đang chờ nếu cơ chế đóng queue không tự đánh thức.
5. Join các worker trong thời hạn cho phép.
6. Ghi nhận worker không hoàn tất và thực hiện phương án phục hồi.
7. Đóng tài nguyên dùng chung sau khi không còn worker truy cập.

Không nên đóng queue, socket hoặc vùng nhớ dùng chung trong khi worker vẫn có thể truy cập chúng, trừ khi API quy định thao tác đó là tín hiệu hủy an toàn.

## 14. Quan sát và chẩn đoán luồng

Khi một tiến trình không phản hồi, xem trạng thái tiến trình là chưa đủ; cần xem từng luồng và quan hệ chờ giữa chúng.

| Triệu chứng | Khả năng | Điều cần kiểm tra |
|---|---|---|
| Một luồng CPU cao | Vòng lặp, tính toán nặng, xử lý dữ liệu lớn | CPU theo luồng, stack, profiler |
| Nhiều luồng ở trạng thái chờ | I/O, khóa, sự kiện hoặc hàng đợi rỗng | Wait reason, I/O, lock owner, queue depth |
| Luồng điều phối chờ join lâu | Worker chưa kết thúc hoặc bị deadlock | Stack của worker, trạng thái và phụ thuộc khóa |
| Số luồng tăng liên tục | Tạo luồng không giới hạn hoặc rò rỉ worker | Số thread theo thời gian, nguồn tạo |
| CPU thấp nhưng latency cao | Tác vụ chờ tài nguyên hoặc bị khóa | Trạng thái chờ, pool, network, storage |
| Lỗi chỉ xuất hiện khi tải cao | Race condition, tranh chấp, cạn pool | Log có correlation ID, race detector/profiler nếu có |
| Shutdown không hoàn tất | Worker không nhận tín hiệu, chờ I/O vô hạn, giữ khóa | Cancellation path, timeout, thread dump |

### 14.1. Thread dump và stack

Một **thread dump** hoặc ảnh chụp trạng thái tương đương có thể cho biết:

- Luồng nào đang chạy hoặc chờ.
- Luồng đang ở hàm nào theo thông tin stack có sẵn.
- Luồng đang đợi khóa hoặc sự kiện nào nếu công cụ hỗ trợ.
- Có nhiều luồng cùng chờ một tài nguyên hay không.

Một ảnh chụp tại một thời điểm chưa đủ kết luận deadlock. Nên so sánh nhiều lần, xem chủ sở hữu khóa, thứ tự chờ và mức tiến triển của công việc.

### 14.2. Định danh và log

Log của nhiều luồng có thể xen kẽ. Để tái dựng luồng công việc, nên ghi:

- ID tiến trình và ID luồng nếu nền tảng cung cấp.
- ID yêu cầu/tác vụ để liên kết log giữa các luồng.
- Sự kiện start, bắt đầu xử lý, chờ, hoàn tất, lỗi và shutdown.
- Thời lượng chờ/join và timeout.
- Trạng thái kết quả cùng nguyên nhân thất bại.

Không nên ghi dữ liệu nhạy cảm chỉ để chẩn đoán. Cần chọn mức log phù hợp và bảo đảm log không tự trở thành điểm nghẽn khi có nhiều luồng.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Tạo luồng là luồng chạy ngay.” | Tạo và start có thể là hai bước; sau start, scheduler mới quyết định thời điểm thực thi. |
| “Mỗi luồng có một CPU riêng.” | Luồng chia sẻ CPU thông qua bộ lập lịch, trừ khi hệ thống có cấu hình gắn CPU chuyên biệt. |
| “Join làm luồng kia dừng.” | Join chỉ chờ hoàn thành theo hợp đồng API. |
| “Join timeout nghĩa là worker đã bị hủy.” | Timeout chỉ nói việc chờ đã hết hạn; worker có thể tiếp tục chạy. |
| “Luồng trong cùng tiến trình có bộ nhớ riêng hoàn toàn.” | Stack/ngữ cảnh riêng, nhưng nhiều vùng dữ liệu và tài nguyên được chia sẻ. |
| “Lỗi trong luồng phụ luôn kết thúc tiến trình.” | Cách truyền lỗi phụ thuộc runtime và API; ứng dụng cần quan sát lỗi rõ ràng. |
| “Detach là hủy luồng.” | Detach thay đổi cách thu thập trạng thái kết thúc; không tự dừng công việc. |
| “Có thể dừng luồng an toàn ở bất kỳ lệnh nào.” | Dừng cưỡng chế có thể để lại khóa/tài nguyên và dữ liệu ở trạng thái không nhất quán. |
| “Thread pool nghĩa là một tác vụ kết thúc thì luồng cũng kết thúc.” | Worker thường được tái sử dụng cho tác vụ tiếp theo. |
| “Nhiều luồng luôn nhanh hơn một luồng.” | Tranh chấp, đồng bộ và chi phí lập lịch có thể làm hiệu năng kém hơn. |

## 16. Ghi nhớ và áp dụng

Khi thiết kế vòng đời một luồng, hãy trả lời năm câu hỏi:

1. **Ai tạo luồng và ai sở hữu nó?** Ai quản lý tham số, kết quả và thời điểm giải phóng?
2. **Điều gì bắt đầu thực thi?** API tạo đã tự start hay cần thao tác riêng?
3. **Luồng chờ điều kiện nào?** Nó có thể bị block, timeout hoặc không bao giờ được đánh thức không?
4. **Ai chờ và thu thập kết quả?** Join, future, event hay cơ chế nào nhận trạng thái hoàn tất/lỗi?
5. **Khi shutdown hoặc cancel, làm sao kết thúc an toàn?** Có điểm dừng, timeout, dọn dẹp và phương án phục hồi không?

Một luồng được quản lý tốt có **vòng đời rõ ràng**: tạo với dữ liệu hợp lệ, bắt đầu đúng một lần theo hợp đồng API, thực thi dưới sự điều phối của scheduler, đồng bộ khi chia sẻ trạng thái, được chờ/thu thập kết quả khi cần và kết thúc với tài nguyên được xử lý đúng cách.

Trong **RUNTIME_FUNDAMENTALS**, luồng là một thành phần của môi trường thực thi giúp tổ chức công việc đồng thời. Hiểu rõ sự khác nhau giữa tạo, start, wait/join và terminate sẽ giúp tránh những lỗi phổ biến như luồng không chạy, chờ vô hạn, bỏ sót lỗi, tranh chấp dữ liệu hoặc tiến trình kết thúc trước khi công việc hoàn tất — bất kể phần mềm được viết bằng ngôn ngữ nào.
