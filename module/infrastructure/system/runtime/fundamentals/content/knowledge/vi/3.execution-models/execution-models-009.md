# Đánh đổi giữa thời gian khởi động, tính di động và hiệu năng ổn định

Một công cụ dòng lệnh chỉ thực hiện công việc trong vài chục mili giây có yêu cầu rất khác một dịch vụ xử lý hàng triệu yêu cầu và chạy liên tục nhiều ngày. Với công cụ dòng lệnh, thời gian **khởi động** có thể chiếm phần lớn thời gian hoàn thành. Với dịch vụ chạy lâu, thời gian **xử lý ổn định sau khi đã khởi động** có thể quyết định chi phí vận hành. Còn khi triển khai trên nhiều loại thiết bị, **khả năng di chuyển chương trình giữa các nền tảng** trở thành mối quan tâm lớn.

Ba mục tiêu này thường tạo ra những lựa chọn và đánh đổi khi quyết định mô hình thực thi chương trình. Nhưng chúng **không phải ba thuộc tính đối lập tuyệt đối**: cách triển khai, công cụ build, hệ điều hành, phần cứng, bộ nhớ, đặc điểm công việc và mức tối ưu có thể làm thay đổi kết quả.

Bài học thuộc chương **Mô hình thực thi** của module **RUNTIME_FUNDAMENTALS**. Phạm vi runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không phải hệ thống thực thi của riêng một ngôn ngữ lập trình. Các mô hình như mã máy native, thông dịch, mã trung gian, máy ảo, JIT, AOT hoặc phối hợp nhiều kỹ thuật được xem như những lựa chọn kiến trúc tổng quát.

## 1. Ba tiêu chí phải được định nghĩa trước khi so sánh

### 1.1. Thời gian khởi động (*startup time*)

**Thời gian khởi động** là khoảng từ một mốc bắt đầu được xác định rõ đến lúc chương trình đạt một trạng thái sẵn sàng được xác định rõ. Có nhiều phép đo khác nhau:

| Chỉ số | Điểm bắt đầu và điểm kết thúc | Hữu ích khi |
| --- | --- | --- |
| **Process startup time** | Từ lúc yêu cầu tạo tiến trình đến khi mã ứng dụng đạt mốc khởi tạo nhất định. | Phân tích loader, runtime và các bước khởi tạo. |
| **Time to ready** | Từ lúc yêu cầu khởi chạy đến khi ứng dụng có thể tiếp nhận công việc. | Đánh giá dịch vụ, container hoặc tác vụ được tạo theo nhu cầu. |
| **Time to first result** | Từ lúc kích hoạt đến khi công việc đầu tiên có kết quả sử dụng được. | Đánh giá CLI, ứng dụng tương tác hoặc tác vụ ngắn. |
| **Cold start của một môi trường** | Khởi chạy khi tiến trình/host và một số trạng thái cần thiết chưa được chuẩn bị. | Đánh giá tác vụ theo yêu cầu, môi trường máy chủ hoặc dịch vụ thường xuyên được tạo mới. |
| **Warm start** | Khởi chạy hoặc tiếp nhận công việc khi một phần tài nguyên/mã/dữ liệu đã sẵn sàng. | Đánh giá hoạt động lặp lại, tiến trình tái sử dụng hoặc cache còn hiệu lực. |

Không có một định nghĩa "cold" duy nhất cho mọi hệ thống. Một lần chạy khi **tiến trình mới nhưng cache tệp của hệ điều hành đã ấm** khác lần chạy khi **máy chủ hoặc môi trường thực thi hoàn toàn chưa được chuẩn bị**. Phép đo phải ghi rõ trạng thái cache, tiến trình, môi trường chủ và các tài nguyên liên quan.

Ngoài ra, chương trình báo "ready" chưa chắc đã hoàn tất mọi khởi tạo hoặc tối ưu. Một số môi trường **trì hoãn công việc sang lần yêu cầu đầu tiên**, nên time to ready giảm nhưng time to first result có thể tăng. Vì vậy không nên tối ưu một mốc thời gian bằng cách âm thầm chuyển chi phí sang mốc khác.

### 1.2. Tính di động (*portability*)

**Tính di động** là khả năng mang chương trình hoặc logic của nó sang môi trường khác với mức thay đổi và công sức chấp nhận được. Cần hỏi **thứ gì được di chuyển**:

- **Tính di động của mã nguồn:** có thể tạo bản chạy cho một nền tảng khác nếu có toolchain, thư viện, API và những điều kiện tương ứng.
- **Tính di động của mã trung gian:** cùng một bytecode/mô-đun có thể được môi trường chủ tương thích thực thi trên nhiều nền tảng.
- **Tính di động của tệp nhị phân:** cùng một artifact có chạy trên nhiều môi trường cụ thể mà không cần build lại hay không.
- **Tính di động của hành vi:** cùng đầu vào và điều kiện tương đương có cho kết quả, lỗi và các bảo đảm được mong đợi hay không.
- **Tính di động khi vận hành:** có thể triển khai, cấu hình, cấp quyền, giám sát và phục hồi chương trình trên các môi trường đó hay không.

Ví dụ, mã nguồn của một tiện ích có thể dễ dàng biên dịch lại cho hai ISA, nhưng **một tệp thực thi native** thường chỉ tương thích với một nhóm ISA, hệ điều hành và ABI cụ thể. Mặt khác, một mô-đun được chuẩn hóa có thể dùng cùng artifact trên hai máy, nhưng chỉ nếu **môi trường chủ và các API cần thiết** có mặt trên cả hai.

### 1.3. Hiệu năng ổn định (*steady-state performance*)

**Hiệu năng ổn định** thường chỉ hiệu năng khi chương trình đã đi qua các bước khởi tạo, nạp và làm nóng (*warm-up*) liên quan; đối với một số runtime, mã thường dùng đã được biên dịch hoặc tối ưu. Các chỉ số có thể là:

- **Throughput:** số yêu cầu, giao dịch hoặc đơn vị công việc xử lý trong một đơn vị thời gian.
- **Latency:** thời gian xử lý một công việc, phân biệt trung bình với các phân vị như p50, p95, p99.
- **CPU time / cycles per operation:** chi phí tính toán cho mỗi công việc.
- **Bộ nhớ, năng lượng và tài nguyên:** RAM đang dùng, áp lực cache, tốc độ cấp phát, tiêu thụ năng lượng.
- **Độ biến thiên:** mức dao động hiệu năng theo thời gian hoặc giữa các yêu cầu.

Cần phân biệt hai nghĩa dễ nhầm:

1. **Steady state:** chương trình đã đạt giai đoạn hoạt động tương đối ổn định về trạng thái khởi tạo/tối ưu.
2. **Predictability / latency consistency:** độ trễ ít biến thiên và khả năng đáp ứng thời hạn.

Một môi trường có throughput cao sau warm-up **vẫn có thể có các đợt trễ lớn** do garbage collection, JIT, khóa, I/O, sự kiện hệ điều hành hoặc tải bên ngoài. Vì vậy "hiệu năng ổn định" không nên được đánh giá bằng duy nhất một con số trung bình.

## 2. Những chi phí hình thành trước và trong lúc chạy

Một chương trình có thể mất thời gian ở nhiều giai đoạn:

```mermaid
flowchart TD
    A["Yêu cầu chạy chương trình"] --> B["Thiết lập tiến trình / host hoặc ngữ cảnh"]
    B --> C["Loader: nạp hoặc ánh xạ mã và dữ liệu"]
    C --> D["Khởi tạo thư viện, cấu hình, tài nguyên"]
    D --> E["Môi trường thực thi chuẩn bị mã nếu cần"]
    E --> F["Có thể tiếp nhận công việc"]
    F --> G["Thực hiện các công việc đầu tiên"]
    G --> H["Warm-up / tối ưu thêm nếu mô hình có"]
    H --> I["Giai đoạn xử lý ổn định"]
```

Đây là **sơ đồ khái niệm**: không phải runtime nào cũng có trình thông dịch, JIT hoặc một bước warm-up rõ ràng. Một phần công việc có thể diễn ra song song, xảy ra sau thời điểm "ready" hoặc lặp lại trong suốt vòng đời.

Có thể phân tích tổng thời gian cho kết quả đầu tiên bằng cách chia thành các khoản chi phí:

\[
T_{\text{first result}}
\approx T_{\text{environment}}+T_{\text{load}}
+T_{\text{initialize}}+T_{\text{prepare code}}+T_{\text{first task}}
\]

Trong đó:

| Khoản chi phí | Ví dụ |
| --- | --- |
| Chuẩn bị môi trường | Khởi tạo tiến trình, host, sandbox hoặc cấp tài nguyên. |
| Nạp | Đọc/ánh xạ tệp thực thi, thư viện, dữ liệu cần thiết. |
| Khởi tạo | Thiết lập cấu hình, cấu trúc dữ liệu, kết nối, cache, plugin. |
| Chuẩn bị mã | Kiểm tra mã trung gian, thông dịch cấu trúc ban đầu, biên dịch JIT hoặc chuẩn bị mã đã biên dịch. |
| Tác vụ đầu tiên | Đọc dữ liệu, tính toán, I/O hoặc chờ hệ thống khác. |

Công thức chỉ giúp **phân loại chi phí**, không phải mô hình thời gian chính xác: các bước có thể chồng lấn, nhiều chi phí bị hoãn đến lần dùng đầu tiên, và tài nguyên có thể được chia sẻ với tiến trình khác.

Trong hệ thống xử lý qua mạng, thời gian chờ DNS, thiết lập kết nối, tải dữ liệu hoặc phản hồi từ dịch vụ ngoài có thể vượt xa chi phí khác biệt giữa các kỹ thuật thực thi. Vì vậy phải tách **chi phí chương trình/runtime** khỏi **chi phí I/O và hạ tầng** trước khi chọn mô hình tối ưu.

## 3. Các mô hình thực thi và khuynh hướng đánh đổi

| Mô hình thực thi | Thời gian khởi động thường chịu ảnh hưởng bởi | Tính di động | Hiệu năng sau warm-up và tính nhất quán |
| --- | --- | --- | --- |
| **Native AOT** (*ahead-of-time compiled*) | Loader, thư viện và khởi tạo ứng dụng; mã máy đã được tạo trước khi chạy. | Thường cần bản build phù hợp ISA, OS và ABI. | Thường tránh chi phí thông dịch/JIT lúc chạy; chất lượng tối ưu phụ thuộc compiler và thông tin lúc build. |
| **Thông dịch** | Khởi động interpreter/host, nạp và phân tích mã, khởi tạo thư viện. | Mã nguồn có thể di động nếu có interpreter/API tương thích. | Có thể tốn chi phí diễn giải thường xuyên; mức độ phụ thuộc mạnh vào host và các phần được thực thi native. |
| **Bytecode + máy ảo không JIT** | Nạp/kiểm tra bytecode và khởi tạo máy ảo. | Bytecode có thể di động trong phạm vi phiên bản/spec/API của VM. | Chi phí máy ảo phụ thuộc cách thực thi; có thể có độ trễ tương đối dễ dự đoán nếu ít cơ chế tối ưu động. |
| **Bytecode + JIT** | Khởi động VM; một số biên dịch xảy ra trong lúc chạy, có thể khởi đầu bằng interpreter. | Bytecode có thể dùng lại khi host tương thích tồn tại trên máy đích. | Có thể tối ưu mã nóng nhờ thông tin runtime; warm-up và hoạt động biên dịch/deoptimization có thể gây dao động. |
| **AOT kết hợp runtime/VM** | Mã được biên dịch trước nhưng vẫn cần một số dịch vụ runtime. | Bản AOT native thường gắn nền tảng đích; có thể cần build nhiều bản. | Có thể giảm chi phí startup/JIT mà vẫn dùng dịch vụ quản lý của runtime; kết quả tùy triển khai. |
| **Host thực thi mô-đun trung gian** | Thời gian khởi động host nếu chưa có, nạp và kiểm tra/biên dịch mô-đun, khởi tạo API. | Mô-đun có thể mang giữa nhiều môi trường hỗ trợ cùng spec và API. | Phụ thuộc engine, sandbox, quyền và cách nối với host; không thể suy luận chỉ từ định dạng mã trung gian. |
| **Mô phỏng / dịch nhị phân** | Khởi động bộ mô phỏng hoặc bộ dịch, nạp bản mã máy nguồn và thiết lập môi trường tương thích. | Có thể thực thi mã không native trên ISA đích nếu hệ thống dịch đủ các yêu cầu. | Có thể thêm chi phí dịch và thực thi; hiệu năng thay đổi theo bộ dịch, chương trình và phần cứng. |

Các mô tả là **khuynh hướng, không phải bảng xếp hạng**. Một binary native cồng kềnh với nhiều thư viện và bước khởi tạo có thể khởi động chậm hơn một môi trường thông dịch nhỏ. Một runtime JIT được tối ưu tốt có thể đạt throughput cao hơn một bản native cụ thể đối với một tác vụ, và tình huống ngược lại cũng hoàn toàn có thể xảy ra.

**Container và máy ảo hệ thống** chủ yếu là các lớp đóng gói, cách ly hoặc ảo hóa môi trường. Chúng có thể ảnh hưởng thời gian sẵn sàng, tài nguyên và tính di động vận hành, nhưng **không phải bản thân một lựa chọn giữa thông dịch, JIT và native AOT**. Một container chứa binary native vẫn có yêu cầu tương thích ISA của binary đó.

## 4. Tại sao giảm startup có thể ảnh hưởng phần việc về sau?

### 4.1. Biên dịch trước và biên dịch trong lúc chạy

Với **AOT**, công đoạn chuyển mã nguồn hoặc mã trung gian thành mã máy được thực hiện trước khi ứng dụng khởi chạy. Điều này thường giảm công việc chuẩn bị mã lúc chạy, nhưng có thể làm tăng:

- Thời gian build và công sức sản xuất các artifact theo nền tảng.
- Kích thước bản phân phối trong một số cách build.
- Nhu cầu kiểm tra tính tương thích với ISA/ABI cụ thể.
- Khó khăn trong việc tối ưu theo dữ liệu và hành vi chỉ xuất hiện tại thời gian chạy.

Với **JIT**, hệ thống có thể bắt đầu bằng cách thực thi mã chưa tối ưu, quan sát đoạn mã chạy nhiều lần và dần chuyển sang mã máy tối ưu. Đổi lại có thể xuất hiện:

- Chi phí CPU và RAM của compiler trong tiến trình đang chạy.
- Thời gian warm-up trước khi throughput đạt mức tốt nhất.
- Những điểm trễ do biên dịch, chuyển tầng hoặc hủy tối ưu (*deoptimization*).
- Cơ hội tối ưu dựa vào kiểu dữ liệu thực tế, tần suất gọi hoặc hành vi đang quan sát.

**Không phải mọi JIT đều chờ sau khi chương trình bắt đầu xử lý**: một số môi trường có thể JIT sớm, biên dịch song song hoặc lưu cache mã đã biên dịch. Tương tự, AOT có thể dùng profile từ các lần chạy trước (*profile-guided optimization*) và vẫn tối ưu rất tốt.

### 4.2. Lazy initialization: tiết kiệm trước mắt hay chuyển chi phí?

Giả sử ứng dụng có 20 mô-đun, nhưng tác vụ đầu tiên chỉ cần 3 mô-đun. Nạp trước tất cả có thể tăng thời gian chuẩn bị; nạp khi cần (*lazy loading*) có thể giảm time to ready và chi phí những phiên chạy không dùng các mô-đun còn lại.

Tuy nhiên, yêu cầu đầu tiên chạm đến một mô-đun chưa nạp sẽ phải trả chi phí. Trong dịch vụ cần p99 thấp, **chuyển một phần startup sang giữa luồng yêu cầu** có thể làm tình trạng độ trễ trở nên khó đoán hơn.

Các biện pháp như khởi tạo trước chức năng quan trọng, preload có giới hạn, hoặc dùng một pool tiến trình đã sẵn sàng có thể cải thiện trải nghiệm nhưng đổi lấy CPU, RAM và chi phí duy trì tài nguyên.

### 4.3. Lấy startup nhanh bằng cách duy trì host

Một hệ thống có thể giữ bộ thông dịch/VM/host chạy liên tục và chỉ tải thêm tác vụ khi cần. Khi đó việc gọi tác vụ mới có thể rất nhanh vì bỏ qua chi phí khởi tạo host. Đổi lại, host chiếm tài nguyên trong thời gian chờ và cần được quản lý vòng đời, cô lập trạng thái và xử lý lỗi.

Khi so sánh startup, phải ghi rõ **đo khởi động cả host** hay **chỉ đo nạp tác vụ vào host đã chạy**; hai phép đo trả lời hai câu hỏi khác nhau.

## 5. Tính di động thường đổi lấy trách nhiệm ở một lớp khác

Mã được xem là "portable" không có nghĩa nó không còn phụ thuộc nền tảng. Trách nhiệm tương thích có thể được chuyển từ **mỗi ứng dụng** sang **toolchain**, **môi trường chủ** hoặc **lớp tương thích**.

```mermaid
flowchart LR
    S["Cùng logic chương trình"] --> A["Build native cho nền tảng A"]
    S --> B["Build native cho nền tảng B"]
    S --> M["Mã trung gian dùng chung"]
    M --> HA["Host tương thích trên A"]
    M --> HB["Host tương thích trên B"]
    A --> PA["Chạy trên A"]
    B --> PB["Chạy trên B"]
    HA --> PA
    HB --> PB
```

Ở hướng native, người phát triển chịu trách nhiệm tạo, kiểm thử và phân phối bản build cho các nền tảng đã chọn. Ở hướng mã trung gian, một phần công việc chuyển nền tảng do nhà cung cấp môi trường chủ đảm nhiệm. Nhưng môi trường chủ cũng phải được cài đặt, tương thích phiên bản và hỗ trợ những API mà chương trình cần.

Tính di động có nhiều lớp độc lập:

| Lớp | Cần kiểm tra |
| --- | --- |
| **ISA / phần cứng** | CPU có thực thi mã máy tương ứng hoặc có bộ dịch hợp lệ không? |
| **OS / ABI / loader** | Định dạng tệp và quy ước gọi, thư viện và quyền có được hỗ trợ không? |
| **Runtime/host** | Phiên bản, tính năng, mô-đun và API mong đợi có sẵn không? |
| **Dữ liệu và giao thức** | Thứ tự byte, mã hóa, độ chính xác số, thời gian, chuẩn giao tiếp có thống nhất không? |
| **Môi trường vận hành** | Cấu hình, tài nguyên, đường dẫn, thiết bị, chính sách bảo mật có tương thích không? |

Một chương trình có thể **portable về mã**, nhưng **không portable về hành vi** nếu dựa vào đường dẫn, quyền, dữ liệu nhị phân hoặc thứ tự thực thi không được bảo đảm.

### 5.1. Tính di động không phải miễn phí

Giả sử cùng một module cần chạy trên hai loại CPU. Chọn native AOT có thể tạo ra hai binary khác nhau. Chọn một dạng bytecode dùng chung có thể giúp giảm số loại artifact ứng dụng, nhưng đòi hỏi host tương thích trên cả hai CPU. Dùng mô phỏng để chạy một binary duy nhất có thể giải quyết một số giới hạn triển khai, song có thể phát sinh chi phí runtime và vấn đề tương thích hệ thống.

Do đó, đánh giá tính di động nên tính **tổng công sức phát triển, build, kiểm thử, phân phối, vận hành và hỗ trợ**, không chỉ hỏi "có chạy được file này không?".

## 6. Hiệu năng ổn định gồm nhiều khía cạnh hơn tốc độ trung bình

### 6.1. Throughput sau warm-up

Sau khi ứng dụng được khởi tạo và xử lý đủ công việc đại diện, ta có thể đo throughput. Với môi trường có JIT, cần xác định đã đi qua giai đoạn tối ưu chưa; với môi trường không dùng JIT, cache CPU, bộ nhớ, hệ thống tệp và các kết nối vẫn có thể tạo hiệu ứng warm-up.

Hiệu năng có thể bị giới hạn bởi **CPU**, **bộ nhớ**, **I/O**, **đồng bộ giữa luồng** hoặc **dịch vụ bên ngoài**. Khi công việc dành phần lớn thời gian đợi mạng, sự khác biệt về số chỉ thị CPU giữa các mô hình thực thi có thể chỉ tác động nhỏ đến tổng thời gian.

### 6.2. Độ trễ p99 và tính dự đoán được

Nếu một dịch vụ có p50 là 5 ms và p99 là 200 ms, đa số yêu cầu có thể nhanh nhưng một nhóm nhỏ vẫn phải chờ lâu. Để hiểu trải nghiệm người dùng hoặc SLA, cần đo nhiều phân vị và phân tích các nguyên nhân tạo đuôi độ trễ.

Những cơ chế có thể làm tăng độ biến thiên gồm:

- Garbage collection, dọn tài nguyên hoặc quản lý bộ nhớ.
- Biên dịch JIT, deoptimization, lazy loading và khởi tạo chậm.
- Tranh chấp khóa, lập lịch luồng, chuyển ngữ cảnh và các tác vụ nền.
- I/O đột biến, cache miss, lỗi trang bộ nhớ (*page fault*) và biến động dịch vụ ngoài.

**Native AOT không tự bảo đảm latency ổn định**, vì vẫn chịu ảnh hưởng của allocator, kernel, I/O và tranh chấp tài nguyên. **Runtime có GC không mặc định đồng nghĩa latency xấu**, vì kết quả còn tùy chiến lược thu gom, cấu hình và tải công việc.

### 6.3. Hiệu năng và dấu chân tài nguyên

Một ứng dụng có thể đạt throughput cao nhờ giữ nhiều dữ liệu trong cache hoặc biên dịch nhiều phiên bản mã tối ưu, nhưng dùng nhiều RAM hơn. Điều này có thể hợp lý với một máy chủ nhiều bộ nhớ, song bất lợi trên thiết bị hạn chế RAM hoặc khi có hàng trăm phiên bản chạy đồng thời.

Khi chọn mô hình thực thi, nên xem xét **CPU trên mỗi đơn vị công việc, mức RAM lúc nhàn rỗi, RAM đỉnh, kích thước artifact, mức tiêu thụ điện và thời gian warm-up**; những chỉ số này ảnh hưởng tổng chi phí vận hành và khả năng triển khai.

## 7. Điểm hòa vốn: khi nào startup nhanh còn quan trọng?

Một mô hình đơn giản giúp hình dung đánh đổi. Gọi:

- \(S\): chi phí khởi động ban đầu.
- \(C\): thời gian trung bình xử lý **một** công việc khi đã ổn định.
- \(N\): số công việc thực hiện liên tiếp trong cùng một vòng đời tiến trình.

Giả sử không có chồng lấn công việc và \(C\) không đổi:

\[
T(N) \approx S + N \times C
\]

Xét hai phương án **giả định để minh họa**, không phải kết quả benchmark hay quy luật về AOT/JIT:

| Chỉ số | Phương án A: khởi động nhanh, xử lý chậm hơn | Phương án B: khởi động chậm, xử lý nhanh hơn |
| --- | ---: | ---: |
| Chi phí khởi động \(S\) | 80 ms | 600 ms |
| Thời gian mỗi công việc \(C\) | 7 ms | 3 ms |
| 100 công việc | \(80+100\times7=780\) ms | \(600+100\times3=900\) ms |
| 300 công việc | \(80+300\times7=2180\) ms | \(600+300\times3=1500\) ms |

Điểm hòa vốn xảy ra khi:

\[
80+7N = 600+3N
\Rightarrow 4N = 520
\Rightarrow N = 130
\]

Với các giả định này, dưới 130 công việc thì A có tổng thời gian thấp hơn; trên 130 công việc thì B có tổng thời gian thấp hơn; tại 130 công việc hai mô hình bằng nhau.

Đây **không phải công thức chọn runtime trong mọi trường hợp**. Trong hệ thống thực tế, chi phí mỗi công việc không cố định: warm-up có thể diễn ra từng giai đoạn; yêu cầu có thể xử lý song song; cache, JIT, GC, hàng đợi và I/O thay đổi theo tải; độ trễ của từng yêu cầu có thể quan trọng hơn tổng thời gian hoàn thành. Công thức chỉ giúp nhìn rõ **chi phí cố định ban đầu** và **chi phí lặp lại**.

Với chương trình tồn tại ngắn, \(S\) thường đáng kể. Với chương trình phục vụ một lượng công việc rất lớn trong cùng vòng đời, ảnh hưởng tương đối của \(S\) có thể nhỏ dần, trong khi chi phí mỗi tác vụ trở nên quan trọng.

## 8. Cùng một runtime nhưng thời gian tồn tại của ứng dụng làm thay đổi lựa chọn

| Loại công việc | Mục tiêu thường ưu tiên | Cần chú ý |
| --- | --- | --- |
| **CLI thực hiện một lệnh rồi thoát** | Time to first result, kích thước gói, mức độ dễ phân phối. | Chi phí host và khởi tạo có thể lớn hơn thời gian xử lý thật. |
| **Hàm chạy theo sự kiện, thường bị tạo mới** | Cold start, thời gian đạt ready, bộ nhớ và hiệu quả tái sử dụng tiến trình. | Tần suất cold start, khởi tạo tài nguyên ngoài, biến thiên latency. |
| **Dịch vụ chạy liên tục** | Throughput, p95/p99, CPU/RAM trên mỗi yêu cầu và độ ổn định lâu dài. | Warm-up, JIT/GC, leak, contention, thay đổi tải trong ngày. |
| **Ứng dụng giao diện tương tác** | Time to interactive và độ mượt của thao tác đầu tiên, sau đó là độ trễ khung hình. | Khởi tạo nền, nạp tài nguyên, khoảng dừng GC/JIT hoặc I/O. |
| **Phần mềm nhúng / giới hạn tài nguyên** | RAM, kích thước mã, thời hạn phản hồi, năng lượng và khả năng chạy trên ISA thiết bị. | Không phải thiết bị nào có OS/VM/JIT; nhiều trường hợp cần dự đoán thời gian. |
| **Plugin/module cần chạy trên nhiều host** | Giao diện tương thích, sandbox, tính di động của module và quản lý phiên bản. | API host và quyền truy cập quyết định tính di động thực sự. |
| **Xử lý lô lớn** | Tổng thời gian chạy, throughput và chi phí trên mỗi đơn vị dữ liệu. | Startup có thể được khấu hao, nhưng nếu chạy nhiều tác vụ rất nhỏ thì startup lặp lại vẫn đáng kể. |

Đây là **định hướng chọn chỉ số cần đo**, không phải chỉ dẫn cứng rằng mỗi loại ứng dụng bắt buộc dùng một mô hình.

### 8.1. Ví dụ A: công cụ dòng lệnh

Một công cụ kiểm tra tệp cấu hình được gọi hàng nghìn lần, mỗi lần chạy một thao tác rất nhỏ. Nếu mỗi lần phải dựng một host nặng, tổng thời gian có thể chủ yếu nằm ở khởi tạo. Có thể cân nhắc bản thực thi gọn, giảm số thư viện phải nạp, hoặc giữ một tiến trình phục vụ nhiều yêu cầu nếu kiến trúc cho phép.

Tuy nhiên, giữ tiến trình thường trực làm thay đổi vòng đời và cách xử lý lỗi: dữ liệu giữa các lần chạy cần được cách ly, tiến trình phải được giám sát và thu hồi tài nguyên khi thích hợp. Lựa chọn phụ thuộc chi phí vận hành tổng thể, không chỉ latency một lần gọi.

### 8.2. Ví dụ B: dịch vụ web sống lâu

Dịch vụ có thời gian hoạt động hàng ngày và xử lý hàng triệu yêu cầu có thể chấp nhận vài giây warm-up nếu throughput sau đó cao và chi phí tài nguyên phù hợp. Nhưng nếu dịch vụ tự mở rộng bằng cách khởi chạy nhiều bản mới lúc lưu lượng tăng đột ngột, startup vẫn ảnh hưởng trực tiếp đến khả năng đáp ứng.

Vì vậy một hệ thống cần đồng thời đo **thời gian scale-out/ready**, **hiệu năng dưới tải ổn định** và **latency đuôi khi có bản mới tham gia phục vụ**.

### 8.3. Ví dụ C: ứng dụng đa nền tảng

Một nhóm phải phân phối cùng logic cho nhiều hệ điều hành và ISA. Họ có thể:

1. Duy trì một mã nguồn và build nhiều binary native.
2. Dùng một dạng mã trung gian và yêu cầu môi trường chủ thích hợp trên từng nền tảng.
3. Chạy mã bằng một lớp tương thích/dịch nhị phân trong những môi trường cho phép.

Cách (1) chuyển gánh nặng sang build và kiểm thử nhiều bản; cách (2) chuyển một phần trách nhiệm sang host; cách (3) phụ thuộc vào độ hoàn chỉnh và chi phí của lớp tương thích. Không phương án nào tự động giải quyết khác biệt về API hệ điều hành, tệp, bảo mật hoặc thiết bị.

## 9. Những kỹ thuật cải thiện đánh đổi mà không đổi toàn bộ mô hình

Không nhất thiết phải chuyển sang mô hình thực thi khác ngay khi startup hoặc throughput chưa đạt. Các biện pháp có thể áp dụng ở nhiều mô hình:

| Biện pháp | Có thể cải thiện | Chi phí hoặc điều kiện đánh đổi |
| --- | --- | --- |
| **Giảm phụ thuộc và khởi tạo không cần thiết** | Startup, bộ nhớ, tính dễ phân phối. | Cần xác định thành phần thật sự không dùng đến. |
| **Lazy loading / lazy initialization** | Time to ready và công việc không chạm thành phần ít dùng. | Tăng trễ khi truy cập lần đầu; có thể đẩy trễ vào đường xử lý chính. |
| **Preload hoặc warm-up có kiểm soát** | Latency của những công việc đầu tiên sau khi báo sẵn sàng. | Tăng CPU/RAM và thời gian chuẩn bị trước khi ready. |
| **Lưu cache dữ liệu hoặc mã đã chuẩn bị** | Giảm chi phí lặp lại nếu cache được tái sử dụng đúng. | Cần cơ chế hết hạn, tính nhất quán và kiểm tra phiên bản. |
| **AOT, PGO hoặc tối ưu dựa trên profile** | Có thể giảm chi phí chuẩn bị mã hoặc tăng throughput. | Tăng độ phức tạp build; hiệu quả phụ thuộc dữ liệu profile và công việc. |
| **Chọn đường mã phù hợp tính năng CPU** | Hiệu năng trên phần cứng hỗ trợ mà vẫn có đường dự phòng. | Tốn công triển khai, kiểm thử và bảo trì nhiều đường mã. |
| **Tái sử dụng tiến trình/host hoặc pool kết nối** | Giảm startup lặp lại và kết nối lại. | Tốn tài nguyên duy trì; có rủi ro trạng thái tồn đọng. |
| **Giảm cấp phát và tranh chấp đồng bộ** | Throughput, p99, RAM, độ biến thiên. | Có thể làm mã phức tạp hơn; cần đo để xác nhận. |

**Tối ưu một chỉ số có thể làm xấu chỉ số khác.** Ví dụ preload dữ liệu có thể giảm độ trễ xử lý yêu cầu nhưng tăng startup và RAM. Điều quan trọng là chọn chỉ số dựa theo nhu cầu ứng dụng, kiểm tra trên dữ liệu đại diện và giữ lại những cải tiến có lợi thực tế.

## 10. Đo lường công bằng giữa các mô hình thực thi

Nếu không chuẩn hóa cách đo, kết quả dễ bị hiểu sai. Quy trình thực hành có thể gồm:

**Bước 1 — Xác định bài toán và tiêu chí thành công.** Ví dụ "trả kết quả đầu tiên trong dưới một ngưỡng", "xử lý được một mức tải với p99 thích hợp" hoặc "phân phối trên ba hệ điều hành". Tránh dùng chỉ một chữ "nhanh" khi chưa định nghĩa nhanh ở đâu.

**Bước 2 — Giữ nguyên khối lượng công việc.** Cùng đầu vào, cùng cách xử lý, cùng điều kiện dừng, cùng mức concurrency và cùng tiêu chí kiểm tra kết quả. Không so một chương trình đọc cache với chương trình khác phải đọc mạng.

**Bước 3 — Ghi lại môi trường.** CPU/ISA, RAM, OS, phiên bản runtime/host, chế độ build, các thư viện, cấu hình, chính sách năng lượng, giới hạn tài nguyên và những dịch vụ phụ thuộc.

**Bước 4 — Tách các giai đoạn đo.** Thu riêng thời gian tạo môi trường/tiến trình, thời gian ready, thời gian có kết quả đầu tiên, giai đoạn warm-up và giai đoạn ổn định. Đặc biệt xác định rõ cold process, cold host hoặc warm host.

**Bước 5 — Lặp lại nhiều lần và quan sát phân bố.** Ghi median và phân vị latency, throughput, RAM/CPU, cũng như số liệu của các lần chạy đầu và các lần chạy tiếp theo. Một con số đơn lẻ khó thể hiện nhiễu do cache, scheduler hoặc JIT.

**Bước 6 — Kiểm tra độ đúng và khả năng di động.** Cùng test logic phải cho kết quả mong đợi trên các môi trường đích; ghi rõ những nền tảng nào cần build lại, host nào phải cài đặt và các API nào không có.

**Bước 7 — Đánh giá toàn bộ vòng đời.** Nếu ứng dụng được khởi chạy 10.000 lần mỗi ngày, startup lặp lại có thể đáng giá. Nếu một tiến trình phục vụ liên tục, throughput và tài nguyên theo tải thường quan trọng hơn một lần startup đơn lẻ. Nếu ứng dụng cần cập nhật trên nhiều nền tảng, công sức build/triển khai cũng thuộc quyết định kỹ thuật.

Một bảng tổng hợp benchmark nên có cấu trúc như sau:

| Chỉ số cần ghi | Phương án A | Phương án B | Điều kiện đo |
| --- | --- | --- | --- |
| Thời gian từ yêu cầu khởi chạy đến ready | *Đo thực tế* | *Đo thực tế* | Cold process hay cold host? |
| Thời gian có kết quả đầu tiên | *Đo thực tế* | *Đo thực tế* | Có I/O, cache, kết nối trước đó không? |
| Thời gian warm-up | *Đo thực tế* | *Đo thực tế* | Xác định đạt trạng thái ổn định bằng cách nào? |
| Throughput dưới tải đại diện | *Đo thực tế* | *Đo thực tế* | Mức concurrency và dữ liệu giống nhau? |
| p50/p95/p99 | *Đo thực tế* | *Đo thực tế* | Cùng đơn vị và khoảng thời gian đo? |
| RAM đang dùng/đỉnh | *Đo thực tế* | *Đo thực tế* | Gồm host/JIT/worker cần thiết chưa? |
| Nền tảng được hỗ trợ | *Kiểm chứng* | *Kiểm chứng* | Khả năng chạy native hay qua host? |

Không điền số đo suy đoán vào bảng như thể đó là dữ liệu thực nghiệm. Số liệu cần lấy từ **đúng phiên bản phần mềm, đúng máy và đúng tải công việc dự định triển khai**.

## 11. Những ngộ nhận thường làm sai quyết định

**"Biên dịch native luôn khởi động nhanh nhất."** Không nhất thiết. Loader, thư viện động, khởi tạo dữ liệu, kết nối mạng và kích thước ứng dụng có thể chi phối thời gian. Một ứng dụng native lớn có thể chậm hơn một host nhẹ đã sẵn sàng.

**"Thông dịch luôn chậm."** Cần nói chậm ở thao tác nào và so với gì. Nhiều ứng dụng thực hiện phần nặng bằng thư viện native hoặc bị giới hạn bởi I/O. Chi phí diễn giải mã chỉ chiếm một phần tổng thời gian.

**"JIT luôn nhanh hơn AOT ở steady state."** Không có bảo đảm đó. JIT có thể tận dụng thông tin runtime; AOT cũng có thể tối ưu tốt bằng toolchain/profile. Kết quả phụ thuộc công việc, chất lượng compiler, bộ nhớ và cách đo.

**"Mã trung gian portable nên chạy được ở mọi nơi."** Không. Phải có host tương thích với định dạng, phiên bản, tính năng, API, quyền và các phụ thuộc ứng dụng.

**"Container giúp cùng một binary chạy trên mọi CPU."** Không. Container không tự dịch ISA; image đa kiến trúc thường chứa nhiều bản ứng dụng tương ứng.

**"Ready nhanh nghĩa là người dùng nhận kết quả nhanh."** Chưa chắc. Khởi tạo trì hoãn, nạp module và JIT có thể dồn chi phí sang thao tác đầu tiên.

**"Thông lượng cao nghĩa là latency thấp."** Không nhất thiết. Một hệ thống có throughput tốt vẫn có p99 cao do hàng đợi, GC, tải ngoài hoặc contention.

**"Hiệu năng ổn định nghĩa là không còn biến động."** Không. Steady state là giai đoạn hoạt động đã qua những bước chuẩn bị quan trọng, chứ không bảo đảm không có cache miss, xử lý nền, tắc nghẽn hay pause.

## 12. Khung chọn lựa thực tế

Thay vì hỏi "mô hình nào tốt nhất?", hãy đi theo trình tự quyết định sau:

1. **Chương trình sống bao lâu?** Chạy một lần rồi thoát, theo sự kiện, hay phục vụ liên tục? Khoảng thời gian đó quyết định mức độ khấu hao startup.
2. **Người dùng cần mốc phản hồi nào?** Thời gian ready, thời gian kết quả đầu tiên, latency p99 hay tổng thời gian chạy?
3. **Khối lượng công việc có đặc điểm gì?** CPU-bound, memory-bound, I/O-bound, xử lý lô, tương tác, đồng thời nhiều tác vụ?
4. **Phải chạy trên những nền tảng nào?** Chấp nhận build nhiều binary, yêu cầu một artifact dùng chung, hay có thể cài host tương thích?
5. **Ràng buộc về tài nguyên và môi trường là gì?** RAM, năng lượng, khả năng JIT, sandbox, quyền, OS, tính sẵn có của compiler/runtime và API?
6. **Ứng dụng có thể trả giá khởi tạo trước được không?** Có thể prewarm hoặc giữ tiến trình, hay mọi lần gọi đều phải khởi động từ đầu?
7. **Chỉ số nào quyết định lựa chọn?** Dùng kết quả đo cold start, warm-up, steady-state throughput, tail latency, RAM và chi phí phân phối trong điều kiện thực tế.

### Ví dụ quyết định có cân nhắc

Một hệ thống phải chạy một tác vụ ngắn trên nhiều hệ điều hành. Hai phương án được cân nhắc: phân phối nhiều binary native và phân phối một module trung gian dùng chung. Nếu tác vụ chỉ kéo dài rất ít thời gian, hãy đo **time to first result bao gồm khởi động host** cho phương án module; đồng thời kiểm tra công sức build nhiều nền tảng và giới hạn API. Nếu host đã chạy sẵn, kết quả có thể khác hẳn trường hợp host phải khởi động cho từng tác vụ.

Một dịch vụ lâu dài lại có thể chấp nhận thêm giai đoạn warm-up để đạt throughput cao hơn, nhưng phải kiểm tra các đợt trễ p99 và khả năng mở rộng khi thêm replica. Lựa chọn tốt phụ thuộc vào **bản chất vòng đời ứng dụng**, không dựa trên tên gọi của runtime.

## 13. Câu hỏi tự kiểm tra

**Tình huống 1.** Phương án X khởi động trong 50 ms, xử lý mỗi tác vụ mất 10 ms. Phương án Y khởi động trong 450 ms, xử lý mỗi tác vụ mất 5 ms. Giả sử mọi tác vụ chạy tuần tự và chi phí ổn định, khi nào Y có tổng thời gian thấp hơn X?

Theo mô hình \(T=S+NC\):

\[
50+10N > 450+5N \Rightarrow N>80
\]

Y có tổng thời gian thấp hơn sau **hơn 80 tác vụ**. Nếu ứng dụng chạy một tác vụ rồi thoát, X tốt hơn về tổng thời gian trong giả định này; nếu chạy rất lâu, chi phí lặp lại của Y có thể thắng.

**Tình huống 2.** Một module mã trung gian chạy trên CPU A nhưng không chạy trên CPU B. Điều này có chứng minh định dạng mã trung gian "không portable" không?

Chưa đủ. Cần kiểm tra **host có sẵn và tương thích trên B không**, cùng phiên bản, các API yêu cầu, quyền, thư viện native và đặc tính môi trường. Tính di động của module có điều kiện.

**Tình huống 3.** Sau khi tối ưu lazy loading, time to ready giảm 300 ms nhưng p99 của yêu cầu đầu tiên tăng 400 ms. Có nên coi đây là cải tiến không?

Chưa thể quyết định chỉ từ time to ready. Nếu yêu cầu đầu tiên nằm trong đường phục vụ quan trọng, p99 tăng có thể không chấp nhận được. Nếu chức năng đó hiếm khi được gọi, đánh đổi có thể hợp lý. Cần đối chiếu với mục tiêu dịch vụ.

**Tình huống 4.** Hai mô hình có throughput như nhau, nhưng một mô hình dùng gấp đôi RAM và đôi lúc có pause dài. Chúng có tương đương về hiệu năng không?

Không. Hiệu năng còn gồm **độ trễ đuôi, độ biến thiên và tài nguyên tiêu thụ**. Những chỉ số đó có thể là yếu tố quyết định ở môi trường hạn chế bộ nhớ hoặc cần thời hạn phản hồi chặt chẽ.

## Tổng kết

Đánh đổi giữa **thời gian khởi động**, **tính di động** và **hiệu năng ổn định** bắt nguồn từ việc đặt công việc ở **giai đoạn build**, **giai đoạn khởi chạy**, **giai đoạn warm-up** hay **từng tác vụ khi chương trình đang hoạt động**. Native AOT, thông dịch, máy ảo, JIT, mã trung gian và các cách phối hợp phân bổ chi phí khác nhau; không có một mô hình luôn tối ưu cho mọi ứng dụng.

Để chọn đúng, cần xác định **mốc đo startup**, **lớp tính di động mong muốn** và **các chỉ số hiệu năng sau khi chạy đủ lâu**, đồng thời cân nhắc latency đuôi, bộ nhớ, công sức triển khai và đặc điểm tải. Cách đánh giá dựa trên **vòng đời thực của chương trình cùng phép đo có kiểm soát** sẽ đáng tin cậy hơn một kết luận khái quát như "native luôn nhanh" hoặc "JIT luôn tối ưu".
