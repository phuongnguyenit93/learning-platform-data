# Điểm an toàn và việc phối hợp tạm dừng trong runtime có hỗ trợ

Một runtime có thể cần tạm dừng các luồng đang thực thi để kiểm tra hoặc thay đổi trạng thái nội bộ: thu gom bộ nhớ, duyệt các đối tượng còn được tham chiếu, lấy ảnh chụp stack, thay thế mã đã biên dịch hoặc thực hiện một thao tác quản lý đòi hỏi trạng thái nhất quán. Nếu dừng một luồng ở một thời điểm bất kỳ, runtime có thể nhìn thấy dữ liệu đang cập nhật dở, không biết thanh ghi nào đang chứa tham chiếu, hoặc không thể xác định chính xác luồng sẽ tiếp tục từ đâu. Vì vậy, một số runtime tổ chức việc dừng tại những vị trí đã được chuẩn bị trước, gọi là **điểm an toàn** (*safepoint*).

Bài thuộc chương **Điều khiển thực thi** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Ở đây, *runtime* là cơ chế hỗ trợ thực thi chương trình và phần mềm nói chung, không gắn với một ngôn ngữ lập trình cụ thể. **Không phải runtime nào cũng có safepoint**; thuật ngữ, vị trí kiểm tra và cơ chế phối hợp phụ thuộc thiết kế của từng môi trường. Bài tập trung vào nguyên lý chung của runtime có hỗ trợ safepoint và cách phối hợp tạm dừng nhiều luồng.

Sau bài học, bạn có thể:

- Giải thích safepoint là gì và vì sao runtime cần những vị trí dừng được kiểm soát.
- Phân biệt safepoint với điểm tạm dừng nghiệp vụ, đình chỉ luồng ở hệ điều hành và checkpoint bền vững.
- Mô tả một giao thức phối hợp nhiều luồng: yêu cầu dừng, kiểm tra, xác nhận, thực hiện công việc nội bộ và tiếp tục.
- Hiểu vai trò của metadata stack/register, polling và trạng thái luồng khi runtime cần quan sát bộ nhớ.
- Nhận diện vấn đề với luồng đang chờ I/O, chạy mã native, tạo luồng mới hoặc không tới safepoint.
- Đánh giá ảnh hưởng của safepoint đến độ trễ, thông lượng và khả năng phản hồi.

## 1. Điểm an toàn là gì?

**Safepoint** là một vị trí hoặc trạng thái thực thi mà tại đó runtime có thể tạm dừng một luồng theo các quy tắc đã biết và thực hiện một số thao tác quản lý an toàn. Runtime có thể biết luồng đang ở đâu, dữ liệu nào cần được bảo toàn, cách diễn giải stack/register và điều kiện để cho luồng tiếp tục.

Một safepoint không nhất thiết là:

- Một dòng mã nguồn cụ thể.
- Một ranh giới giữa hai hàm.
- Một điểm mà chương trình không có dữ liệu đang sống.
- Một thời điểm mà mọi tài nguyên bên ngoài đều đã được đóng.
- Một checkpoint đủ để khôi phục tiến trình sau khi mất điện.

Nó là **điểm an toàn theo hợp đồng của runtime**. Một luồng có thể dừng tại đó mà runtime vẫn có đủ thông tin để thực hiện công việc nội bộ, rồi khôi phục thực thi theo cơ chế của môi trường.

### 1.1. Vì sao không dừng tùy ý?

Hãy hình dung một luồng đang cập nhật một cấu trúc dữ liệu:

```text
Đọc giá trị cũ
    ↓
Tính giá trị mới
    ↓
Ghi một phần cấu trúc
    ↓
Hoàn tất cập nhật
```

Nếu runtime hoặc thành phần bên ngoài quan sát cấu trúc ngay giữa bước ghi, nó có thể thấy một trạng thái tạm thời không thỏa bất biến. Ví dụ, một liên kết trong cấu trúc đối tượng đã được thay đổi nhưng liên kết còn lại chưa được cập nhật.

Runtime cần một cơ chế để biết **khi nào luồng đã tới vị trí có thể dừng an toàn**, hoặc biết cách xử lý trạng thái của luồng nếu nó đang ở một vùng mà runtime có thể mô tả chính xác.

### 1.2. “An toàn” đối với ai và đối với việc gì?

Một điểm dừng có thể an toàn cho một thao tác runtime nhưng không đồng nghĩa an toàn cho mọi mục tiêu khác.

| Mục tiêu | Safepoint có thể hỗ trợ | Safepoint không tự bảo đảm |
|---|---|---|
| Duyệt các tham chiếu đối tượng | Runtime biết cách tìm các tham chiếu sống ở stack/register theo metadata | Dữ liệu nghiệp vụ đã được lưu bền vững |
| Thu gom hoặc di chuyển đối tượng | Runtime có thể cập nhật tham chiếu theo quy tắc quản lý bộ nhớ | Tệp, socket hoặc giao dịch bên ngoài đã hoàn tất |
| Lấy thông tin stack | Runtime có thể đọc stack theo định dạng và metadata đã biết | Mọi thông tin ứng dụng đều có ý nghĩa nghiệp vụ |
| Thay thế/tối ưu mã | Runtime có thể chuyển trạng thái tại vị trí đã hỗ trợ | Mọi thư viện native bên ngoài đều an toàn khi bị dừng |
| Điều phối tạm dừng kỹ thuật | Các luồng tham gia có thể được đưa tới trạng thái dừng thống nhất | Người dùng đã yêu cầu tạm dừng công việc và không còn side effect nào |

Do đó, phải luôn hỏi **safepoint được thiết kế để bảo đảm điều kiện gì**.

## 2. Vì sao runtime cần phối hợp tạm dừng?

Một tiến trình có thể có nhiều luồng. Nếu runtime cần duyệt hoặc thay đổi trạng thái chung, chỉ dừng một luồng là chưa đủ: luồng khác có thể tiếp tục thay đổi dữ liệu trong lúc thao tác đang diễn ra.

Ví dụ, một bộ quản lý bộ nhớ cần xác định những đối tượng nào còn được tham chiếu. Nếu luồng A đã dừng nhưng luồng B vẫn tạo đối tượng, thay đổi tham chiếu hoặc ghi vào cấu trúc heap, kết quả duyệt có thể không nhất quán.

Runtime có thể cần một **điểm hội tụ** (*rendezvous*): yêu cầu các luồng tham gia đi tới trạng thái mà runtime có thể kiểm soát, chờ đủ xác nhận, thực hiện thao tác nội bộ rồi cho phép tiếp tục.

### 2.1. Các công việc thường cần trạng thái nhất quán

- **Thu gom bộ nhớ:** tìm các đối tượng còn được tham chiếu và xác định vùng nhớ có thể thu hồi.
- **Di chuyển hoặc nén heap:** thay đổi vị trí đối tượng và cập nhật những tham chiếu liên quan trong phạm vi runtime quản lý.
- **Kiểm tra stack và root:** lấy danh sách tham chiếu từ stack, thanh ghi hoặc cấu trúc runtime.
- **Deoptimization hoặc chuyển chế độ thực thi:** đưa luồng từ mã đã tối ưu về dạng có thể tiếp tục với trạng thái được diễn giải.
- **Gỡ lỗi và profiling:** thu thập trạng thái luồng/stack tại một thời điểm có thể diễn giải.
- **Thay đổi cấu trúc runtime:** thực hiện một số thao tác nội bộ đòi hỏi các luồng không đồng thời thay đổi trạng thái liên quan.

Không phải mọi runtime đều dừng toàn bộ luồng cho tất cả công việc trên. Có hệ thống thực hiện một phần công việc đồng thời, dùng barrier, snapshot hoặc những cơ chế khác để giảm thời gian dừng.

### 2.2. Một luồng dừng chưa đủ

```text
Tiến trình có 3 luồng:

Luồng A: đã tới safepoint  ── đang chờ
Luồng B: vẫn thực thi       ── heap còn thay đổi
Luồng C: đang chờ I/O       ── trạng thái cần được ghi nhận

Runtime chưa thể kết luận mọi luồng đã ở trạng thái an toàn.
```

Runtime cần biết:

1. Những luồng nào thuộc phạm vi phải phối hợp?
2. Luồng nào đang chạy và phải kiểm tra safepoint?
3. Luồng nào đang chờ hoặc ở trong mã native?
4. Luồng mới được tạo trong lúc yêu cầu dừng sẽ được xử lý thế nào?
5. Điều kiện nào cho phép runtime tuyên bố đã tới safepoint toàn cục?

## 3. Cơ chế polling và handshake

Một cách triển khai phổ biến là đặt các **điểm kiểm tra** (*polling points*) trong đường thực thi. Khi không có yêu cầu đặc biệt, luồng đi qua điểm kiểm tra với chi phí nhỏ. Khi runtime yêu cầu safepoint, luồng kiểm tra trạng thái và phối hợp dừng tại điểm phù hợp.

### 3.1. Polling point

Polling point là vị trí mà mã thực thi kiểm tra xem runtime có yêu cầu hành động đặc biệt hay không. Nó có thể được đặt ở:

- Đầu hoặc cuối một số đoạn thực thi.
- Vị trí quay lại của vòng lặp.
- Trước/sau những lời gọi có thể thay đổi trạng thái runtime.
- Điểm cấp phát hoặc vị trí mà runtime đã biết cách mô tả trạng thái.
- Các vị trí được bộ biên dịch hoặc runtime chèn vào mã thực thi.

Vị trí thực tế phụ thuộc kiến trúc và cách runtime tạo mã. Không nên giả định mọi vòng lặp hay mọi lệnh đều có một polling point.

Mã giả:

```text
execute_work():
    while has_more_work():
        perform_one_unit()

        if runtime_safepoint_requested():
            report_safe_state()
            wait_until_runtime_allows_resume()
```

Đây là mô hình khái niệm. Runtime thực tế có thể dùng cờ, vùng nhớ đặc biệt, trap, page protection, handshake hoặc một cơ chế khác. Mã ứng dụng thường không trực tiếp gọi polling point này.

### 3.2. Handshake giữa runtime và luồng

**Handshake** là cơ chế phối hợp để runtime và một luồng trao đổi trạng thái/yêu cầu. Runtime có thể yêu cầu luồng đi tới một điểm kiểm tra, thực hiện hành động được chỉ định, xác nhận đã hoàn tất rồi tiếp tục.

Handshake có thể mang tính:

- **Toàn cục:** runtime cần một tập luồng cùng đạt điều kiện trước khi thực hiện thao tác.
- **Cục bộ:** chỉ một luồng cần thực hiện hành động hoặc cung cấp thông tin.
- **Theo nhóm:** một nhóm luồng liên quan được phối hợp, các nhóm khác có thể tiếp tục.

Không phải mọi yêu cầu runtime đều cần dừng toàn bộ tiến trình.

### 3.3. Polling và handshake khác nhau thế nào?

Polling mô tả **cách luồng phát hiện yêu cầu tại một điểm kiểm tra**. Handshake mô tả **giao thức phối hợp giữa runtime và luồng**. Một runtime có thể dùng polling để khởi đầu handshake, nhưng hai khái niệm không đồng nghĩa.

## 4. Một chu kỳ safepoint toàn cục

Khi runtime cần tạm dừng các luồng thuộc phạm vi quản lý, một chu kỳ khái niệm có thể gồm:

1. **Yêu cầu:** runtime công bố yêu cầu safepoint và ghi nhận thế hệ/yêu cầu hiện tại.
2. **Phát hiện:** các luồng đang chạy đi qua polling point hoặc nhận handshake.
3. **Hội tụ:** mỗi luồng tới vị trí được hỗ trợ, lưu/đánh dấu trạng thái và xác nhận.
4. **Chờ đủ:** runtime xác định mọi luồng cần tham gia đã an toàn hoặc được xử lý theo một trạng thái đặc biệt được phép.
5. **Thực hiện:** runtime tiến hành công việc nội bộ.
6. **Giải phóng:** runtime gỡ yêu cầu, đánh thức hoặc cho phép các luồng tiếp tục.

```mermaid
sequenceDiagram
    participant R as Runtime
    participant A as Luồng A
    participant B as Luồng B
    participant C as Luồng C
    R->>R: Công bố yêu cầu safepoint
    R-->>A: Yêu cầu kiểm tra
    R-->>B: Yêu cầu kiểm tra
    R-->>C: Yêu cầu kiểm tra
    A->>R: Đã tới trạng thái an toàn
    B->>R: Đã tới trạng thái an toàn
    C->>R: Đã tới trạng thái an toàn / trạng thái chờ được quản lý
    R->>R: Xác nhận đủ luồng trong phạm vi
    R->>R: Thực hiện thao tác nội bộ
    R-->>A: Cho tiếp tục
    R-->>B: Cho tiếp tục
    R-->>C: Cho tiếp tục
```

Sơ đồ giả định mọi luồng có thể phối hợp trong khoảng thời gian hữu hạn. Trong thực tế, một luồng có thể bị kẹt trong mã không có polling point, đang chạy native code hoặc chờ một thao tác không thể được runtime quan sát trực tiếp.

### 4.1. Vì sao cần ghi nhận thế hệ yêu cầu?

Nếu có nhiều yêu cầu safepoint gần nhau, runtime cần tránh nhầm xác nhận cũ với yêu cầu mới. Một cách khái niệm là gắn **mã thế hệ** (*generation/epoch*) cho mỗi chu kỳ:

- Runtime tăng thế hệ khi bắt đầu yêu cầu mới.
- Luồng ghi nhận thế hệ mà nó đã xác nhận.
- Runtime chỉ tính xác nhận phù hợp với thế hệ đang chờ.
- Khi kết thúc, runtime giải phóng các luồng theo cùng giao thức.

Đây là một kỹ thuật thiết kế thường gặp trong các giao thức đồng bộ; chi tiết thực tế phụ thuộc runtime.

### 4.2. Luồng được tạo trong lúc safepoint đang diễn ra

Runtime phải tính đến luồng mới được tạo sau khi đã bắt đầu thu thập xác nhận. Nếu luồng mới chạy mã ứng dụng ngay mà không tham gia giao thức, nó có thể thay đổi trạng thái trong khi runtime đang cho rằng toàn bộ luồng đã dừng.

Các cách xử lý có thể gồm:

- Đăng ký luồng mới vào tập tham gia và yêu cầu nó tới safepoint.
- Giữ luồng mới ở trạng thái chưa được phép thực thi mã ứng dụng cho đến khi chu kỳ kết thúc.
- Dùng khóa hoặc giao thức đồng bộ để việc đăng ký và bắt đầu safepoint không tạo ra khoảng trống.

Runtime phải bảo đảm **tập luồng tham gia không bị thay đổi ngoài kiểm soát** trong lúc kiểm tra điều kiện hoàn tất.

## 5. Metadata giúp runtime biết trạng thái luồng

Safepoint chỉ hữu ích khi runtime có đủ thông tin để diễn giải trạng thái luồng. Với môi trường quản lý đối tượng, runtime có thể cần xác định tham chiếu nào trong stack hoặc thanh ghi đang trỏ tới đối tượng được quản lý.

### 5.1. Stack map và thông tin vị trí tham chiếu

**Stack map** là metadata mô tả những vị trí trên stack hoặc trong thanh ghi có ý nghĩa đặc biệt tại một điểm thực thi đã biết. Trong runtime quản lý bộ nhớ, thông tin này có thể giúp xác định những tham chiếu cần được xem là root.

Ví dụ khái niệm:

```text
Tại safepoint S:
    stack slot 0: số nguyên
    stack slot 1: tham chiếu đối tượng
    stack slot 2: giá trị tạm không còn sống
    register R: tham chiếu đối tượng

Runtime biết vị trí nào cần quét/cập nhật
theo metadata của điểm S.
```

Ví dụ chỉ minh họa ý nghĩa, không phải định dạng stack map cụ thể. Metadata có thể được sinh bởi compiler, runtime hoặc công cụ build; cấu trúc và mức độ chi tiết khác nhau giữa hệ thống.

### 5.2. Vì sao biết stack chưa đủ?

Một đối tượng có thể được tham chiếu từ:

- Biến cục bộ còn sống trên stack.
- Thanh ghi CPU.
- Biến toàn cục hoặc vùng dữ liệu tĩnh.
- Handle hoặc bảng root do runtime quản lý.
- Cấu trúc nội bộ của runtime.

Runtime cần biết tất cả các nguồn tham chiếu thuộc phạm vi quản lý. Nếu bỏ sót một tham chiếu còn sống, đối tượng có thể bị thu hồi sai. Nếu nhận nhầm dữ liệu thường là tham chiếu, runtime có thể giữ lại đối tượng không cần thiết hoặc cập nhật sai dữ liệu.

### 5.3. Deoptimization và khôi phục trạng thái logic

Một số runtime có thể tối ưu mã trong lúc chạy. Khi cần quay về một dạng thực thi khác, runtime phải khôi phục trạng thái logic của chương trình: biến nào còn sống, giá trị của chúng là gì, vị trí tiếp tục nằm ở đâu.

Safepoint hoặc metadata tương ứng có thể hỗ trợ quá trình đó. Đây là một lý do nữa khiến runtime cần những điểm mà trạng thái có thể được diễn giải chính xác.

Không phải mọi runtime đều có deoptimization hoặc JIT; đây là ví dụ về một nhóm thao tác mà metadata safepoint có thể hỗ trợ.

## 6. Luồng đang chờ hoặc chạy mã native

Không phải mọi luồng đều thường xuyên chạy qua polling point của runtime. Một luồng có thể đang chờ I/O, chờ khóa hoặc thực thi mã native nằm ngoài vùng runtime quản lý.

### 6.1. Luồng đang chờ

Nếu luồng đang chờ một sự kiện, runtime có thể biết trạng thái chờ thông qua API hoặc metadata và quyết định xem luồng đó có được tính là đã an toàn cho thao tác hiện tại hay không. Tuy nhiên, việc đánh thức luồng và thay đổi trạng thái chờ phải được phối hợp đúng.

Ví dụ, luồng chờ đọc mạng có thể được xem là không thay đổi heap tại thời điểm đó nếu hợp đồng runtime bảo đảm điều này. Nhưng nếu thao tác chờ giữ một khóa hoặc có callback đang được đăng ký, runtime vẫn cần tính đến trạng thái liên quan.

### 6.2. Mã native bên ngoài runtime

Một luồng có thể rời vùng mã do runtime quản lý để gọi thư viện native hoặc thực hiện thao tác hệ thống. Trong thời gian đó, runtime có thể không kiểm soát trực tiếp vị trí lệnh hoặc các thanh ghi theo cùng cách.

Runtime có thể yêu cầu luồng:

- Đăng ký trạng thái đang ở vùng native.
- Khai báo các tham chiếu hoặc tài nguyên được giữ qua lời gọi.
- Trở lại vùng runtime qua một cổng được kiểm soát.
- Không truy cập đối tượng được quản lý trong thời gian runtime không thể bảo đảm tính an toàn.

Các quy tắc cụ thể phụ thuộc hợp đồng giao tiếp native/runtime. Không nên cho rằng **mã native luôn an toàn để dừng** hoặc runtime luôn có thể quét stack của nó như stack mã đã được quản lý.

### 6.3. Luồng không tới safepoint

Nếu một luồng chạy vòng lặp dài mà không có polling point hoặc không thực hiện handshake, yêu cầu safepoint có thể bị trì hoãn. Đây có thể là nguyên nhân khiến một thao tác runtime cần dừng toàn cục kéo dài.

Một số chiến lược có thể là:

- Chèn polling point thường xuyên hơn ở những vùng mã thích hợp.
- Thiết kế API native để hợp tác với runtime.
- Dùng cơ chế ngắt/handshake khác được nền tảng hỗ trợ.
- Chuyển công việc dài thành các đoạn nhỏ có điểm kiểm tra.
- Theo dõi và chẩn đoán luồng nào chưa xác nhận.

Không nên giải quyết bằng cách tùy tiện cưỡng chế dừng luồng ở bất kỳ lệnh nào, vì điều đó có thể phá vỡ bất biến hoặc trạng thái tài nguyên.

## 7. Safepoint khác các hình thức tạm dừng khác

| Cơ chế | Ai điều khiển? | Mục đích | Trạng thái được bảo đảm |
|---|---|---|---|
| **Safepoint của runtime** | Runtime và các luồng tham gia | Cho phép thao tác nội bộ tại trạng thái có thể diễn giải | Theo hợp đồng safepoint của runtime |
| **Pause nghiệp vụ** | Ứng dụng hoặc người dùng | Dừng tiến độ công việc ở ranh giới logic | Theo hợp đồng nghiệp vụ, ví dụ không nhận việc mới và hoàn tất đơn vị hiện tại |
| **Đình chỉ luồng/tiến trình của OS** | Hệ điều hành hoặc công cụ quản trị | Ngăn luồng/tiến trình được lập lịch | Không tự bảo đảm runtime đã ở safepoint hay dữ liệu nghiệp vụ nhất quán |
| **Checkpoint** | Runtime/ứng dụng/hạ tầng lưu trạng thái | Lưu dữ liệu để khôi phục sau khi lần chạy cũ không còn | Theo định dạng, tính đầy đủ và tính nhất quán của checkpoint |
| **Snapshot VM** | Hypervisor hoặc nền tảng ảo hóa | Lưu trạng thái máy ảo theo tính năng hỗ trợ | Theo phạm vi snapshot; không tự đồng bộ mọi hệ thống bên ngoài |

Một safepoint có thể được dùng trong quá trình lấy checkpoint, nhưng **safepoint không tự trở thành checkpoint**. Để khôi phục sau khi tiến trình biến mất, còn cần lưu trạng thái bền vững, phiên bản, dữ liệu phụ thuộc và cách khôi phục tài nguyên.

## 8. Safepoint toàn cục và thời gian dừng

Một thao tác yêu cầu nhiều luồng dừng đồng thời thường được gọi là **stop-the-world** (*STW*) trong những môi trường có cơ chế tương ứng. Thuật ngữ này mô tả khoảng thời gian các luồng ứng dụng thuộc phạm vi bị dừng để runtime thực hiện một công việc.

Không phải toàn bộ hệ thống máy tính đều dừng: kernel, dịch vụ ngoài tiến trình, tiến trình khác và thiết bị vẫn có thể hoạt động. Phạm vi “world” ở đây là **nhóm luồng mà runtime quản lý cho thao tác đó**.

### 8.1. Các thành phần của độ trễ safepoint

Tổng thời gian một chu kỳ dừng có thể chịu ảnh hưởng bởi:

1. **Thời gian đạt safepoint:** từ khi phát yêu cầu đến khi luồng cuối cùng xác nhận.
2. **Thời gian đồng bộ:** chi phí tập hợp xác nhận và chuyển trạng thái.
3. **Thời gian công việc nội bộ:** quét root, cập nhật tham chiếu hoặc thao tác cần thiết khác.
4. **Thời gian giải phóng:** đánh thức và đưa các luồng trở lại trạng thái có thể chạy.

Một cách nhìn đơn giản:

```text
Tổng khoảng dừng quan sát được
    = thời gian chờ các luồng hội tụ
    + thời gian thao tác tại safepoint
    + thời gian cho các luồng tiếp tục
```

Đây là mô hình để phân tích, không phải công thức đo bắt buộc. Một số thành phần có thể chồng lấp hoặc được tính theo mốc khác nhau.

### 8.2. Thời gian đạt safepoint và thời gian ở safepoint khác nhau

Nếu một luồng mất 2 giây mới tới polling point, còn thao tác nội bộ chỉ mất 20 ms, tổng thời gian chờ người dùng quan sát có thể bị chi phối bởi **thời gian hội tụ** chứ không phải công việc nội bộ.

Ngược lại, nếu các luồng hội tụ nhanh nhưng runtime quét một lượng dữ liệu rất lớn, thời gian dừng có thể bị chi phối bởi công việc nội bộ.

Khi chẩn đoán, cần tách hai câu hỏi:

- Luồng nào làm chậm việc đi tới safepoint?
- Runtime đã làm gì và mất bao lâu sau khi mọi luồng an toàn?

### 8.3. Đánh đổi giữa polling và độ trễ

Polling quá thường xuyên có thể tăng chi phí kiểm tra trong đường chạy bình thường. Polling quá thưa có thể làm yêu cầu safepoint phải chờ lâu. Runtime cần cân bằng:

- Chi phí mỗi lần kiểm tra.
- Khoảng cách giữa các điểm kiểm tra.
- Thời gian tối đa của đoạn mã không có điểm dừng.
- Tác động lên thông lượng và độ trễ.

Không có tần suất polling chung cho mọi workload. Bộ biên dịch/runtime có thể chọn vị trí theo đặc tính mã và yêu cầu nền tảng.

## 9. Phối hợp nhiều luồng an toàn

Một giao thức safepoint phải giải quyết không chỉ việc các luồng đang chạy, mà cả luồng mới, luồng đang chờ, luồng kết thúc và luồng ở ngoài vùng runtime quản lý.

### 9.1. Các bất biến cần bảo đảm

Trước khi runtime thực hiện thao tác toàn cục, thường cần bảo đảm:

- Mọi luồng thuộc phạm vi đều đã xác nhận ở thế hệ safepoint hiện tại hoặc ở trạng thái đặc biệt được runtime công nhận.
- Không có luồng mới nào chạy mã ứng dụng mà bỏ qua giao thức.
- Trạng thái tham chiếu và dữ liệu cần quan sát được công bố theo đúng quy tắc bộ nhớ.
- Không có thao tác nội bộ đang dở xung đột với thao tác safepoint.
- Mỗi luồng chỉ được giải phóng khi runtime đã kết thúc phần việc yêu cầu dừng.

### 9.2. Đồng bộ và tính nhìn thấy dữ liệu

Việc một luồng ghi cờ “đã tới safepoint” và runtime đọc cờ đó cần có **quy tắc đồng bộ bộ nhớ** phù hợp. Nếu không, runtime có thể nhìn thấy cờ xác nhận nhưng chưa nhìn thấy các cập nhật trạng thái mà luồng phải công bố trước đó.

Một triển khai thực tế cần dùng primitive đồng bộ và memory ordering theo hợp đồng của nền tảng: khóa, biến nguyên tử, barrier hoặc cơ chế chuyên dụng. Mã giả chỉ thể hiện trình tự logic, không thay thế quy tắc bộ nhớ của API.

### 9.3. Luồng kết thúc trong lúc đang phối hợp

Nếu một luồng kết thúc trong lúc runtime đang chờ xác nhận, runtime cần cập nhật tập tham gia và trạng thái hoàn tất đúng cách. Không được chờ mãi một luồng không còn tồn tại, hoặc bỏ qua một luồng vẫn có thể tiếp tục chạy.

Điều này đòi hỏi quản lý vòng đời luồng và safepoint handshake phải dùng chung một giao thức đồng bộ. Việc đăng ký, kết thúc và xác nhận cần có thứ tự rõ ràng.

## 10. Mã giả: một giao thức rendezvous đơn giản

Đoạn mã sau minh họa ý tưởng phối hợp. Đây là **mã giả độc lập với ngôn ngữ**, không phải triển khai safepoint hoàn chỉnh:

```text
runtime:
    safepoint_generation = 0
    request_active = false
    participating_threads = set_of_registered_threads

request_global_safepoint():
    lock(thread_registry):
        safepoint_generation += 1
        generation = safepoint_generation
        request_active = true
        snapshot_participants = participating_threads
        notify_or_publish_request(snapshot_participants, generation)

    wait_until_every_live_participant_acknowledged(generation)

    perform_runtime_operation_while_threads_are_safe()

    lock(thread_registry):
        request_active = false
        notify_all_threads_to_resume(generation)

thread_poll(thread):
    if request_active:
        generation = current_generation()
        publish_thread_state_for_safepoint(thread, generation)
        acknowledge(thread, generation)
        park_until_request_released(generation)
        restore_or_validate_thread_state(thread)
```

Một triển khai thực tế còn phải xử lý:

- Luồng đăng ký hoặc kết thúc đồng thời với lúc chụp danh sách tham gia.
- Luồng đang block hoặc ở trong native code.
- Timeout hoặc lỗi khi một luồng không xác nhận.
- Nhiều yêu cầu safepoint liên tiếp.
- Đồng bộ bộ nhớ và an toàn của thao tác đánh thức.
- Luồng runtime nội bộ và những luồng được loại khỏi phạm vi.

Không nên sao chép mã giả này thành cơ chế đồng bộ thực tế nếu chưa có primitive và giao thức cụ thể của nền tảng.

## 11. Những nguyên nhân làm safepoint chậm hoặc thất bại

| Nguyên nhân | Vì sao gây vấn đề | Hướng điều tra |
|---|---|---|
| Đoạn mã chạy lâu không có polling point | Luồng chưa thể xác nhận | Xác định luồng và vị trí thực thi; xem cách compiler/runtime chèn điểm kiểm tra |
| Mã native không phối hợp | Runtime không biết hoặc không kiểm soát đầy đủ trạng thái | Kiểm tra giao diện native/runtime và quy tắc đăng ký trạng thái |
| Luồng giữ khóa lâu | Công việc nội bộ hoặc luồng khác có thể bị chặn | Xem lock ownership và thời gian giữ khóa |
| Luồng mới không được đăng ký đúng | Runtime tưởng đã đủ luồng nhưng vẫn có luồng thay đổi trạng thái | Kiểm tra thread registry và giao thức tạo luồng |
| Luồng kết thúc không được ghi nhận | Runtime chờ xác nhận không thể đến | Kiểm tra lifecycle và handshake |
| Polling quá dày | Tăng chi phí trong đường chạy bình thường | Đo overhead, số lần polling và throughput |
| Thao tác tại safepoint quá nặng | Thời gian dừng dài dù hội tụ nhanh | Đo riêng thời gian quét/cập nhật nội bộ |
| Lỗi đánh thức hoặc đồng bộ | Luồng có thể ngủ dù yêu cầu đã được gỡ | Kiểm tra generation, condition và lost wake-up |

### 11.1. Safepoint timeout không đồng nghĩa luồng đã bị dừng

Nếu runtime chờ các luồng tới safepoint quá lâu, nó có thể ghi nhận timeout, phát cảnh báo hoặc chọn chính sách khác. **Timeout không tự làm cho luồng an toàn**. Runtime không nên thực hiện thao tác đòi hỏi mọi luồng đã dừng chỉ vì hết thời gian chờ.

Tùy thiết kế, runtime có thể:

- Hủy yêu cầu safepoint và cho các luồng tiếp tục.
- Thử lại sau khi thu thập thêm thông tin.
- Ghi nhận luồng không phản hồi để chẩn đoán.
- Dùng cơ chế thay thế đã được thiết kế và kiểm chứng.
- Báo lỗi nghiêm trọng nếu không thể duy trì bất biến.

Không được bỏ qua luồng chưa xác nhận nếu thao tác nội bộ phụ thuộc vào trạng thái của nó.

## 12. Tác động đến hiệu năng và trải nghiệm

Safepoint có thể gây ra **khoảng dừng** mà các luồng ứng dụng không xử lý công việc trong một khoảng thời gian. Với ứng dụng tương tác hoặc dịch vụ độ trễ thấp, khoảng dừng dài có thể làm tăng latency, timeout và độ dao động của phản hồi.

### 12.1. Các chỉ số nên quan sát

- Số lần yêu cầu safepoint trong một khoảng thời gian.
- Thời gian từ khi yêu cầu đến khi luồng cuối cùng xác nhận.
- Thời gian thực hiện thao tác nội bộ.
- Tổng thời gian dừng và phân vị p50/p95/p99.
- Luồng thường xuyên tới safepoint muộn.
- Tác động tới latency, throughput, CPU và bộ nhớ.

Một tổng thời gian dừng nhỏ trong cả phút có thể vẫn chứa một lần dừng rất dài. Vì vậy, chỉ xem tổng hoặc trung bình có thể che khuất ảnh hưởng đến yêu cầu p99.

### 12.2. Giảm tác động

Runtime và ứng dụng có thể giảm tác động bằng cách:

- Giữ các đoạn mã không có polling point trong thời gian hợp lý.
- Tránh giữ khóa không cần thiết qua vùng thực thi dài.
- Dùng cơ chế quản lý bộ nhớ đồng thời hoặc từng pha nếu runtime hỗ trợ.
- Giảm lượng dữ liệu cần xử lý trong một chu kỳ dừng.
- Chọn thời điểm thực hiện công việc nền phù hợp với tải.
- Theo dõi các luồng native hoặc luồng không phản hồi.

Các chiến lược concurrent/incremental có thể giảm thời gian dừng toàn cục, nhưng thường tăng độ phức tạp đồng bộ và cần cơ chế bảo đảm tính đúng đắn khác. Không nên suy luận rằng mọi runtime có safepoint đều dừng toàn bộ ứng dụng lâu như nhau.

## 13. Safepoint trong một số kiểu runtime

Khái niệm safepoint có thể xuất hiện trong nhiều loại môi trường, nhưng cách áp dụng khác nhau.

| Kiểu môi trường | Công việc có thể cần điểm an toàn | Lưu ý |
|---|---|---|
| Runtime quản lý đối tượng | Quét root, thu gom hoặc di chuyển đối tượng | Cần biết tham chiếu sống và cập nhật tham chiếu đúng cách |
| Runtime có JIT/tối ưu động | Deoptimization, thay thế mã hoặc lấy trạng thái thực thi | Cần metadata về vị trí và giá trị biến |
| Runtime hỗ trợ debugger/profiler | Lấy stack hoặc trạng thái luồng nhất quán | Có thể chỉ cần dừng một nhóm luồng hoặc một luồng |
| Runtime quản lý tác vụ | Điều phối một số tác vụ tại điểm có thể tiếp tục | Có thể dùng continuation/task state thay cho dừng OS thread |
| Runtime native mỏng | Có thể không có khái niệm safepoint riêng | Dựa vào cơ chế OS, thư viện hoặc giao thức ứng dụng |

Đây là các ví dụ về mục đích, không phải yêu cầu mọi runtime phải có một cơ chế chung.

### 13.1. Runtime có thể không dùng stop-the-world

Một bộ thu gom rác có thể thực hiện một số pha đồng thời với ứng dụng, chỉ dùng safepoint ngắn để chụp root hoặc đồng bộ một pha. Một runtime khác có thể dùng kỹ thuật không di chuyển đối tượng hoặc không có bộ thu gom rác.

Do đó, câu “runtime có safepoint” không đủ để kết luận “mọi thao tác quản lý đều dừng tất cả luồng”. Cần biết **thao tác nào yêu cầu safepoint, phạm vi luồng nào tham gia và trong bao lâu**.

## 14. Phân biệt safepoint với safe point nghiệp vụ

Hai cụm từ gần nhau nhưng có thể mang nghĩa khác nhau:

- **Safepoint của runtime:** vị trí kỹ thuật mà runtime có thể dừng và diễn giải trạng thái thực thi theo metadata/hợp đồng nội bộ.
- **Điểm dừng an toàn của ứng dụng:** ranh giới nghiệp vụ mà công việc có thể tạm dừng mà không làm hỏng dữ liệu hoặc giao dịch.

Ví dụ, runtime có thể dừng một luồng tại safepoint trong lúc ứng dụng đang xử lý một đơn hàng. Điều đó không tự có nghĩa đơn hàng đã ở ranh giới an toàn để tạm dừng nghiệp vụ; giao dịch có thể vẫn đang mở hoặc một thông điệp đã gửi đi nhưng chưa được xác nhận.

Ngược lại, ứng dụng có thể hoàn tất một đơn vị công việc và chuyển sang PAUSED, dù runtime không cung cấp safepoint toàn cục đặc biệt. Hai cơ chế giải quyết **hai loại yêu cầu khác nhau**.

### 14.1. Ví dụ phân biệt

| Tình huống | Safepoint runtime | Điểm an toàn nghiệp vụ |
|---|---|---|
| Worker đã hoàn tất một bản ghi và chuẩn bị nhận bản ghi tiếp | Có thể có, nếu runtime đặt polling point ở đó | Có thể là điểm dừng nghiệp vụ phù hợp |
| Luồng đang ở giữa thao tác cập nhật heap | Có thể có safepoint khác mà runtime biết cách mô tả | Chưa chắc an toàn để tạm dừng giao dịch |
| Runtime dừng luồng để quét root | Có thể là safepoint | Không nhất thiết là điểm dừng công việc |
| Ứng dụng đã ghi checkpoint bền vững và đóng tài nguyên | Không bắt buộc cần safepoint toàn cục | Có thể là điểm phục hồi nghiệp vụ |

## 15. Ví dụ tổng hợp: runtime cần duyệt các đối tượng

Giả sử một runtime quản lý heap và cần duyệt những đối tượng còn sống. Tiến trình có ba luồng ứng dụng:

- Luồng A đang xử lý một yêu cầu và chạy mã do runtime quản lý.
- Luồng B đang chờ I/O.
- Luồng C đang ở trong lời gọi native.

Một cách phối hợp khái niệm:

1. Runtime công bố yêu cầu safepoint.
2. Luồng A đi tới polling point, công bố trạng thái stack/register và xác nhận.
3. Runtime kiểm tra trạng thái luồng B. Nếu hợp đồng cho phép xem luồng đang chờ là an toàn, runtime ghi nhận trạng thái phù hợp; nếu không, cần cơ chế handshake bổ sung.
4. Runtime xử lý luồng C theo hợp đồng native: xác định trạng thái tham chiếu/khả năng dừng hoặc chờ luồng trở lại vùng được quản lý.
5. Khi mọi luồng thuộc phạm vi đã được xác nhận, runtime duyệt các root và thực hiện pha công việc cần thiết.
6. Runtime gỡ yêu cầu, cho các luồng tiếp tục và xử lý những thay đổi tiếp theo theo thuật toán quản lý bộ nhớ.

```mermaid
flowchart TD
    A["Yêu cầu duyệt heap"] --> B["Công bố safepoint generation"]
    B --> C["Luồng A: polling và xác nhận"]
    B --> D["Luồng B: kiểm tra trạng thái chờ"]
    B --> E["Luồng C: xử lý hợp đồng native"]
    C --> F{"Mọi luồng trong phạm vi đã an toàn?"}
    D --> F
    E --> F
    F -- "Chưa" --> G["Chờ / chẩn đoán luồng chưa xác nhận"]
    G --> F
    F -- "Đã" --> H["Duyệt root và thực hiện thao tác runtime"]
    H --> I["Giải phóng safepoint"]
    I --> J["Các luồng tiếp tục"]
```

Ví dụ này cho thấy runtime không chỉ gửi một lệnh “dừng tất cả”. Nó cần một giao thức để xác định **luồng nào đã dừng đúng cách**, **luồng nào đang ở trạng thái được công nhận** và **khi nào có thể thực hiện thao tác toàn cục**.

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Safepoint là một dòng mã nguồn cố định.” | Nó là vị trí/trạng thái thực thi do runtime và công cụ liên quan xác định; có thể không ánh xạ một-một với dòng mã nguồn. |
| “Mọi runtime đều có safepoint.” | Đây là cơ chế của một số runtime; hệ thống khác có thể dùng mô hình quản lý khác. |
| “Safepoint là checkpoint để khôi phục sau mất điện.” | Safepoint chỉ cung cấp trạng thái dừng kỹ thuật; checkpoint cần lưu dữ liệu bền vững và hợp đồng khôi phục. |
| “Chỉ cần dừng một luồng là runtime có thể quét heap.” | Nếu luồng khác còn thay đổi trạng thái liên quan, runtime cần phối hợp thêm hoặc dùng thuật toán đồng thời phù hợp. |
| “Đã yêu cầu safepoint là mọi luồng đã dừng.” | Cần chờ xác nhận và xử lý các luồng chờ/native/đang tạo hoặc kết thúc. |
| “Luồng đang chờ I/O luôn được xem là an toàn.” | Điều đó phụ thuộc hợp đồng runtime, tài nguyên và trạng thái mà luồng giữ. |
| “Timeout safepoint có nghĩa runtime có thể tiếp tục thao tác.” | Timeout không chứng minh mọi luồng đã an toàn; runtime phải theo chính sách đã thiết kế. |
| “Safepoint luôn dừng toàn bộ máy.” | Phạm vi thường là các luồng thuộc runtime/tiến trình được chọn, không phải toàn hệ thống. |
| “Safepoint runtime chính là điểm pause nghiệp vụ.” | Một điểm phục vụ quản lý kỹ thuật không tự bảo đảm giao dịch hoặc công việc nghiệp vụ đã an toàn để dừng. |
| “Polling càng dày càng tốt.” | Polling dày giảm thời gian hội tụ tiềm năng nhưng có thể tăng overhead; cần cân bằng và đo thực tế. |

## 17. Ghi nhớ và áp dụng

Khi một runtime cần tạm dừng luồng, hãy trả lời bốn câu hỏi:

1. **Dừng để làm gì?** Quét bộ nhớ, lấy trạng thái, thay đổi mã hay điều phối một thao tác nội bộ?
2. **Điểm nào được xem là an toàn?** Runtime có metadata và quy tắc nào để diễn giải stack/register/tài nguyên?
3. **Ai phải tham gia?** Tất cả luồng ứng dụng, một nhóm luồng, luồng native hay luồng runtime nội bộ?
4. **Điều kiện nào cho phép tiếp tục?** Đã đủ xác nhận, thao tác nội bộ hoàn tất và trạng thái đồng bộ được công bố đúng chưa?

**Safepoint** là một cơ chế kỹ thuật giúp runtime có thể phối hợp các luồng tới những vị trí hoặc trạng thái mà nó biết cách quản lý an toàn. Polling/handshake giúp phát hiện và hội tụ; metadata giúp diễn giải trạng thái; giao thức đồng bộ bảo đảm không bỏ sót luồng; sau thao tác, runtime giải phóng yêu cầu để luồng tiếp tục.

Trong **RUNTIME_FUNDAMENTALS**, cần nhớ rằng safepoint chỉ có ý nghĩa trong những môi trường thực thi hỗ trợ cơ chế đó. Nó không thay thế pause nghiệp vụ, đình chỉ của hệ điều hành hay checkpoint bền vững. Hiểu đúng phạm vi và hợp đồng của safepoint giúp giải thích các khoảng dừng runtime, chẩn đoán luồng không phản hồi và thiết kế hoạt động đồng thời đáng tin cậy, độc lập với ngôn ngữ lập trình.
