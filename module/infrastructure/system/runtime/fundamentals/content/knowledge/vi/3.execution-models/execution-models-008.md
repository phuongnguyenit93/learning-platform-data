# Mô hình thực thi đồng bộ, hướng sự kiện và theo tác vụ

## 1. Mô hình thực thi mô tả điều gì?

Khi một phần mềm hoạt động, các thao tác không chỉ cần được thực hiện đúng mà còn phải được **kích hoạt, sắp xếp, chờ đợi và hoàn tất** theo một cách cụ thể. Có chương trình làm lần lượt từng bước rồi mới trả kết quả; có hệ thống phản ứng khi nhận thông báo sự kiện; có hệ thống tách công việc thành các tác vụ để điều phối và theo dõi độc lập. Đó là những cách nhìn phổ biến về **mô hình thực thi**.

Bài thuộc chương **Mô hình thực thi** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong phạm vi này, *runtime* là những cơ chế giúp **chương trình và phần mềm nói chung** thực thi: khởi tạo, gọi xử lý, điều phối, chờ I/O, quản lý trạng thái, truyền lỗi hoặc sử dụng tài nguyên khi cần. Khái niệm không gắn riêng với runtime, cú pháp hay mô hình luồng của bất kỳ ngôn ngữ lập trình nào.

Ba cách tổ chức mà bài phân tích là:

- **Đồng bộ (synchronous):** bên gọi tiếp tục theo một trình tự phụ thuộc vào việc lời gọi hiện tại đã hoàn tất và trả kết quả.
- **Hướng sự kiện (event-driven):** sự kiện báo rằng có điều gì xảy ra, từ đó kích hoạt thành phần xử lý tương ứng.
- **Theo tác vụ (task-oriented):** công việc được biểu diễn thành những đơn vị có thể được lên lịch, phân công, theo dõi và hoàn tất.

Đây **không phải ba loại hệ thống loại trừ nhau**. Một trình xử lý sự kiện có thể gọi hàm đồng bộ; một sự kiện có thể tạo ra tác vụ; tác vụ có thể chờ các lời gọi đồng bộ hoặc phát sự kiện khi kết thúc. Cũng cần phân biệt **mô hình tổ chức công việc** với việc CPU thực sự chạy song song hay không.

Sau bài này, người học có thể mô tả luồng thực thi, so sánh sự chờ đợi và thứ tự xử lý, phân biệt sự kiện với tác vụ, lý giải ảnh hưởng của lỗi và tải cao, và lựa chọn cách kết hợp các mô hình phù hợp với yêu cầu.

## 2. Thuật ngữ nền tảng và điểm khác biệt chính

Một số câu hỏi giúp nhận diện mô hình:

| Câu hỏi | Đồng bộ | Hướng sự kiện | Theo tác vụ |
| --- | --- | --- | --- |
| **Điều gì bắt đầu công việc?** | Bên gọi chủ động gọi thao tác kế tiếp. | Một sự kiện được phát hiện hoặc nhận vào. | Có một tác vụ được tạo và chuyển cho cơ chế thực thi. |
| **Đơn vị được quan sát?** | Lời gọi/hàm/bước trong một luồng xử lý. | Sự kiện và trình xử lý sự kiện. | Tác vụ với trạng thái và vòng đời riêng. |
| **Bên yêu cầu có phải chờ?** | Thường chờ lời gọi hoàn tất trước khi đi tiếp tại điểm gọi. | Không nhất thiết; nơi phát sự kiện và nơi xử lý có thể tách nhau. | Không nhất thiết; có thể chờ, kiểm tra trạng thái hoặc nhận thông báo kết quả. |
| **Ai quyết định xử lý tiếp?** | Luồng điều khiển và kết quả lời gọi trước. | Bộ phân phối sự kiện hoặc cơ chế đăng ký handler. | Bộ điều phối/lập lịch tác vụ, hàng đợi hoặc worker. |
| **Ví dụ gần gũi** | Đọc cấu hình xong mới khởi tạo dịch vụ. | Có kết nối mới thì chạy handler nhận kết nối. | Đưa tệp vào hàng đợi chuyển đổi để worker thực hiện. |

**Sự kiện (event)** là thông tin rằng *một tình huống đã xảy ra* hoặc *một điều kiện đã thay đổi*, như “nhận yêu cầu”, “thiết bị báo dữ liệu” hay “kết thúc I/O”. **Tác vụ (task)** là *một đơn vị công việc cần làm*, như “tạo ảnh xem trước” hoặc “tổng hợp báo cáo”. Sự kiện có thể dẫn đến nhiều tác vụ; một tác vụ có thể phát sinh nhiều sự kiện.

Từ **task** còn được dùng trong hệ điều hành, thư viện đồng thời, công cụ lập lịch và hệ thống xử lý phân tán với nghĩa cụ thể khác nhau. Trong bài này, *tác vụ* được hiểu rộng là **đơn vị công việc mà cơ chế runtime/hệ thống có thể điều phối**; không đồng nhất nó với một luồng hệ điều hành, một tiến trình hay một CPU riêng biệt.

## 3. Thực thi đồng bộ: bước sau phụ thuộc kết quả bước trước

### 3.1. Luồng điều khiển

Trong một chuỗi lời gọi đồng bộ, bên gọi yêu cầu thao tác và thường chỉ thực hiện bước phụ thuộc kế tiếp khi lời gọi đã trả về. Điều này tạo ra quan hệ thứ tự dễ đọc và dễ suy luận.

~~~mermaid
sequenceDiagram
    participant A as Luồng ứng dụng
    participant B as Thao tác B
    participant C as Thao tác C
    A->>B: Gọi B
    activate B
    B-->>A: Kết quả B hoặc lỗi
    deactivate B
    A->>C: Gọi C dựa trên kết quả B
    activate C
    C-->>A: Kết quả C hoặc lỗi
    deactivate C
~~~

Ví dụ logic độc lập ngôn ngữ:

~~~text
đầu_vào = đọc_tệp_cấu_hình()
cấu_hình = kiểm_tra(đầu_vào)
kết_nối = khởi_tạo_kết_nối(cấu_hình)
trả_về kết_nối
~~~

Việc kiểm tra cần dữ liệu đọc xong; việc khởi tạo kết nối cần cấu hình hợp lệ. Chuỗi đồng bộ giúp thể hiện trực tiếp quan hệ phụ thuộc ấy.

**Lưu ý:** đồng bộ không có nghĩa “mọi thành phần trên máy đều phải đứng yên”. Khi một luồng chờ I/O, hệ điều hành vẫn có thể chạy luồng/tiến trình khác. Một hệ thống nhiều luồng có thể có nhiều chuỗi gọi đồng bộ đang diễn ra đồng thời. **Đồng bộ mô tả cách bên gọi phối hợp với một thao tác**, không tự quyết định số luồng hoặc số lõi CPU.

### 3.2. Chờ đợi và lỗi

Với thao tác đọc mạng theo kiểu chờ kết quả, luồng gọi có thể bị chặn trong lúc chờ dữ liệu hoặc chờ điều kiện sẵn sàng. Tuy nhiên, *đồng bộ* và *chặn luồng (blocking)* không hoàn toàn đồng nghĩa: một thao tác có thể trả ngay kết quả/lỗi, hoặc thực hiện cơ chế đợi khác nhau tùy triển khai. Điểm cốt lõi vẫn là **luồng điều khiển không đi qua điểm phụ thuộc trước khi có kết quả cần thiết**.

Khi lời gọi B thất bại, bên gọi nhận lỗi hoặc giá trị báo thất bại tại điểm gọi. Điều này thuận lợi cho luồng xử lý và dọn dẹp theo trình tự; đổi lại, một tác vụ phụ thuộc chậm có thể kéo dài **đường chờ (critical path)** của toàn yêu cầu.

Trong ví dụ có ba bước phụ thuộc hoàn toàn với thời gian lần lượt 20 ms, 80 ms, 30 ms, tổng thời gian xử lý tuần tự xấp xỉ **130 ms** chưa kể chi phí bổ sung. Không thể làm bước thứ ba sớm chỉ bằng cách đổi tên lời gọi thành bất đồng bộ nếu dữ liệu của nó thực sự phụ thuộc bước thứ hai.

### 3.3. Khi nào phù hợp?

Luồng đồng bộ hữu ích cho khởi tạo hệ thống, kiểm tra dữ liệu bắt buộc theo thứ tự, xử lý giao dịch ngắn hoặc những bước có quan hệ phụ thuộc rõ. Khi dùng ở yêu cầu nhiều người dùng hoặc giao diện tương tác, cần chú ý thao tác chờ lâu, timeout và số luồng/bộ nhớ bị giữ trong thời gian chờ.

## 4. Thực thi hướng sự kiện: phản ứng khi điều gì đó xảy ra

### 4.1. Nguồn sự kiện, hàng đợi và bộ xử lý

Hệ thống hướng sự kiện xoay quanh việc **phát hiện hoặc tiếp nhận sự kiện** rồi kích hoạt một hoặc nhiều thành phần đã đăng ký xử lý. Nguồn sự kiện có thể là người dùng, thiết bị, bộ hẹn giờ, hệ điều hành, mạng hoặc một thành phần phần mềm khác.

~~~mermaid
flowchart LR
    S["Nguồn sự kiện<br/>UI, timer, I/O, cảm biến"]
    Q["Hàng đợi / bộ phân phối sự kiện<br/>nếu kiến trúc sử dụng"]
    H1["Handler A"]
    H2["Handler B"]
    S -->|"Phát sự kiện"| Q
    Q -->|"Chọn handler"| H1
    Q -->|"Chọn handler"| H2
~~~

Sơ đồ mô tả một cách triển khai thường gặp; **không phải sự kiện nào cũng cần hàng đợi**. Có hệ thống gọi handler ngay trong tiến trình phát sự kiện, có hệ thống đưa sự kiện qua vòng lặp, broker hoặc luồng truyền thông. Tùy thiết kế, cùng một sự kiện có thể được đưa đến một handler, nhiều handler, hoặc bị bỏ qua nếu không có nơi đăng ký nhận.

Ví dụ logic:

~~~text
khi_nhận_sự_kiện("tệp_mới", thông_tin):
    kiểm_tra_tệp(thông_tin)
    cập_nhật_danh_sách(thông_tin)

khi_nhận_sự_kiện("kết_nối_ngắt", kết_nối):
    ghi_nhận_trạng_thái(kết_nối)
~~~

Đoạn mã minh họa **cách khai báo phản ứng** theo loại sự kiện; không ngụ ý hai handler chạy song song hoặc nền tảng có tính năng cụ thể nào.

### 4.2. Vòng lặp sự kiện và thời điểm thực thi

Một triển khai phổ biến là **event loop**: lấy sự kiện hoặc công việc đã sẵn sàng từ nguồn/queue, gọi handler thích hợp, rồi lặp lại. Khi một luồng đơn xử lý tuần tự các handler, một handler tính toán lâu hoặc gọi I/O chặn lâu có thể làm các sự kiện khác bị trễ.

~~~text
lặp_khi_hệ_thống_đang_chạy:
    sự_kiện = chờ_hoặc_lấy_sự_kiện_sẵn_sàng()
    nếu có sự_kiện:
        gọi_handler_tương_ứng(sự_kiện)
~~~

**Hướng sự kiện không mặc định là bất đồng bộ, không chặn hay đơn luồng.** Có hệ thống điều phối handler trên nhiều worker; có handler thực hiện lời gọi đồng bộ; cũng có hệ thống dùng thông báo hoàn tất I/O không chặn để tránh giữ luồng chờ. Cần đọc cơ chế thực thi thật để biết điều gì xảy ra.

### 4.3. Trạng thái, thứ tự và quá tải sự kiện

Sự kiện thường đến ở những thời điểm khó dự đoán trước. Do đó người thiết kế cần trả lời:

- Handler có cần biết **trạng thái hiện tại** và có thể nhận sự kiện lặp lại không?
- Nhiều sự kiện đến gần nhau có được xử lý theo thứ tự nguồn phát không? Hệ thống có nhiều queue/worker thì thứ tự nào được đảm bảo?
- Nếu sự kiện đến nhanh hơn khả năng xử lý, queue có tăng vô hạn, bị giới hạn, gộp sự kiện hoặc áp dụng **backpressure** không?
- Nếu handler lỗi, sự kiện có được thử lại, đưa vào nơi lưu lỗi hay bị mất không?
- Handler có thao tác tạo tác dụng phụ, như ghi bản ghi hay gửi thông báo, cần chống xử lý trùng không?

Chẳng hạn, ứng dụng nhận liên tiếp sự kiện “nhiệt độ thay đổi” có thể cần giữ giá trị mới nhất thay vì xử lý tất cả sự kiện cũ. Nhưng sự kiện “phát sinh giao dịch” không thể bị bỏ tùy tiện. **Chính ý nghĩa nghiệp vụ của sự kiện** quyết định chính sách lưu, gộp, đặt thứ tự hoặc thử lại.

### 4.4. Khi nào phù hợp?

Hướng sự kiện hữu ích cho giao diện người dùng, luồng dữ liệu từ cảm biến, hệ thống mạng nhiều kết nối, thông báo trạng thái hoặc các thành phần muốn phản ứng với nhau mà không gọi trực tiếp tất cả nơi nhận. Chi phí đổi lại là luồng xử lý có thể phân tán qua nhiều handler, khiến việc theo dấu thứ tự và trạng thái phức tạp hơn một chuỗi gọi tuyến tính.

## 5. Thực thi theo tác vụ: biến công việc thành đơn vị điều phối

### 5.1. Tác vụ có vòng đời riêng

Trong mô hình theo tác vụ, phần mềm biểu diễn công việc dưới dạng một **task/job/work item**, có thể kèm dữ liệu đầu vào, mức ưu tiên, thời hạn, chính sách thử lại và cách nhận kết quả. Một bộ điều phối chọn tác vụ đủ điều kiện để chạy; worker hoặc bộ thực thi thực hiện công việc đó.

~~~mermaid
flowchart LR
    A["Thành phần tạo tác vụ"] --> Q["Hàng đợi / bộ lập lịch"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    W1 --> R["Kết quả / trạng thái"]
    W2 --> R
~~~

Task có thể nằm trong cùng một tiến trình, trong một pool luồng hoặc trên các máy khác nhau. **Worker** cũng không nhất thiết là tiến trình hay máy riêng; nó chỉ là thực thể được giao thực hiện công việc trong kiến trúc đang xét.

Một vòng đời minh họa:

~~~mermaid
stateDiagram-v2
    [*] --> Pending: tạo tác vụ
    Pending --> Running: được cấp lượt chạy
    Running --> Succeeded: hoàn tất
    Running --> Failed: thất bại
    Running --> Pending: thử lại nếu được phép
    Pending --> Cancelled: hủy trước khi chạy
    Running --> Cancelled: hủy được chấp nhận
    Succeeded --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

Đây là mô hình khái quát, không có nghĩa mọi hệ thống đều hỗ trợ hủy tác vụ đang chạy hoặc có thể hoàn tác tác dụng phụ đã xảy ra. Một số runtime không lưu lại trạng thái sau khi tiến trình kết thúc; hệ thống khác ghi trạng thái tác vụ vào kho lưu trữ bền vững.

### 5.2. Các kiểu điều phối

- **Theo thứ tự:** chạy tác vụ A rồi B khi B cần kết quả A.
- **Độc lập:** các tác vụ không phụ thuộc nhau có thể ở trạng thái sẵn sàng đồng thời.
- **Theo ưu tiên:** tác vụ cần phản hồi nhanh được ưu tiên hơn nếu bộ lập lịch hỗ trợ, nhưng phải cân nhắc khả năng tác vụ ưu tiên thấp bị chờ quá lâu.
- **Theo thời điểm:** tác vụ được kích hoạt định kỳ hoặc theo lịch nếu nền tảng có bộ hẹn giờ/bộ lập lịch.
- **Theo đồ thị phụ thuộc:** nhiều tác vụ có quan hệ cần hoàn thành trước/sau, chẳng hạn A hoàn tất thì mới bắt đầu B và C.

Ví dụ:

~~~text
tác_vụ_A = tạo_tác_vụ("đọc_dữ_liệu")
tác_vụ_B = tạo_tác_vụ("tính_thống_kê", phụ_thuộc=[tác_vụ_A])
tác_vụ_C = tạo_tác_vụ("tạo_biểu_đồ", phụ_thuộc=[tác_vụ_A])
chạy_các_tác_vụ_đủ_điều_kiện()
đợi_B_và_C_hoàn_tất_nếu_cần_kết_quả()
~~~

Đây là mã giả về quan hệ công việc, không quy định một API hay cú pháp. Nếu B và C độc lập sau A, hệ thống **có khả năng** chạy chúng chồng lấn; việc có chạy song song trên nhiều lõi hay không còn phụ thuộc số worker, chính sách lập lịch và phần cứng.

### 5.3. Tác vụ không tự tạo độ tin cậy

Đưa công việc vào queue không tự đảm bảo nó sẽ được xử lý đúng một lần, không mất, không lặp hoặc hoàn thành trước hạn. Nếu tiến trình chết khi đang xử lý, cơ chế cần xác định liệu tác vụ được cấp lại, đánh dấu lỗi hay bỏ qua. Với queue có xác nhận nhận việc, tác vụ có thể được giao lại sau sự cố, tạo khả năng **xử lý trùng**.

Một hệ thống tác vụ đáng tin cậy thường phải chủ động thiết kế theo yêu cầu: lưu bền vững (nếu cần), xác nhận hoàn tất, giới hạn thử lại, phát hiện tác vụ kẹt, kiểm soát số worker, lưu kết quả và **tính idempotent** cho thao tác có thể lặp. Những đặc tính này phụ thuộc sản phẩm/kiến trúc, không phải mặc định của mọi task runtime.

### 5.4. Khi nào phù hợp?

Mô hình theo tác vụ thích hợp cho công việc dài, xử lý nền, công việc có thể chia nhỏ, tính toán nhiều phần độc lập hoặc quy trình nhiều bước cần biết trạng thái riêng. Nếu công việc có quan hệ thời hạn chặt hay sử dụng nhiều bộ nhớ, bộ điều phối cần tránh phát quá nhiều tác vụ so với tài nguyên cho phép.

## 6. Một tình huống, ba cách tổ chức

Xét một dịch vụ nhận **tệp ảnh** rồi tạo ảnh xem trước (*thumbnail*). Yêu cầu gồm: tiếp nhận tệp, kiểm tra hợp lệ, chuyển đổi ảnh, lưu kết quả và thông báo trạng thái. Ba cách dưới đây mô tả cách tổ chức, không áp đặt cách cài đặt bằng ngôn ngữ nào.

### 6.1. Chuỗi đồng bộ

~~~text
khi_nhận_yêu_cầu(tệp):
    kiểm_tra_tệp(tệp)
    ảnh_nhỏ = chuyển_đổi(tệp)
    lưu_ảnh(ảnh_nhỏ)
    trả_kết_quả("đã_hoàn_tất")
~~~

Bên yêu cầu nhận kết quả hoàn tất sau khi toàn bộ chuỗi kết thúc. Luồng này dễ hiểu nhưng thời gian phản hồi phải chờ cả bước chuyển đổi và lưu dữ liệu. Nếu quá trình này lâu, cần cân nhắc timeout, tài nguyên giữ trong lúc chờ và trải nghiệm người dùng.

### 6.2. Phản ứng theo sự kiện

~~~text
khi_nhận_sự_kiện("tệp_đã_được_nhận", thông_tin):
    nếu tệp_hợp_lệ(thông_tin):
        phát_sự_kiện("ảnh_cần_tạo_bản_xem_trước", thông_tin)

khi_nhận_sự_kiện("ảnh_cần_tạo_bản_xem_trước", thông_tin):
    tạo_và_lưu_bản_xem_trước(thông_tin)
    phát_sự_kiện("ảnh_xem_trước_đã_sẵn_sàng", thông_tin)
~~~

Luồng xử lý được kích hoạt bởi các thay đổi trạng thái. Dù trình phát sự kiện có thể hoàn tất sớm, phải xác định sự kiện được truyền và lưu thế nào, handler được phép chạy bao lâu, có thứ tự ra sao và lỗi được báo về đâu.

### 6.3. Phân công bằng tác vụ

~~~text
khi_nhận_yêu_cầu(tệp):
    kiểm_tra_tệp(tệp)
    mã_tác_vụ = đưa_vào_hàng_đợi("tạo_ảnh_xem_trước", tệp)
    trả_kết_quả("đã_tiếp_nhận", mã_tác_vụ)

worker_nhận_tác_vụ(tác_vụ):
    ảnh_nhỏ = chuyển_đổi(tác_vụ.tệp)
    lưu_ảnh(ảnh_nhỏ)
    ghi_trạng_thái(tác_vụ, "hoàn_tất")
~~~

Bên yêu cầu nhận **xác nhận tiếp nhận**, không phải xác nhận tác vụ đã hoàn tất. Cần có cách xem trạng thái hoặc nhận thông báo kết quả, và phải xử lý trường hợp worker lỗi, tác vụ quá hạn hoặc queue đầy.

Ba cách trên có thể **kết hợp**: yêu cầu đến là một sự kiện; handler chạy kiểm tra đồng bộ; nếu tệp hợp lệ, handler tạo tác vụ; worker thực hiện chuỗi đồng bộ rồi phát sự kiện “đã hoàn tất”. Việc kết hợp không tạo mâu thuẫn vì mỗi cơ chế giải quyết một khía cạnh khác nhau.

## 7. Đồng bộ, bất đồng bộ, đồng thời và song song

Những thuật ngữ này thường bị trộn lẫn:

| Thuật ngữ | Ý nghĩa đang xét | Không tự suy ra |
| --- | --- | --- |
| **Đồng bộ (synchronous)** | Bên gọi cần kết quả của thao tác trước khi đi qua điểm phụ thuộc. | Toàn hệ thống chỉ có một luồng hoặc không xử lý việc khác. |
| **Bất đồng bộ (asynchronous)** | Bên gọi có thể tiếp tục mà chưa cần kết quả cuối; kết quả được nhận qua cơ chế hoàn tất, thông báo hoặc truy vấn trạng thái. | Tác vụ chắc chắn chạy trên CPU khác hoặc nhanh hơn. |
| **Đồng thời (concurrent)** | Nhiều công việc cùng có tiến triển trong một khoảng thời gian; có thể xen kẽ lượt chạy. | Chúng luôn thực hiện lệnh ở đúng cùng thời điểm. |
| **Song song (parallel)** | Nhiều công việc thực sự thực thi đồng thời trên các tài nguyên xử lý khác nhau. | Chúng không tranh chấp bộ nhớ, dữ liệu, I/O hoặc không cần đồng bộ hóa. |
| **Chặn (blocking)** | Thực thể gọi phải đợi điều kiện/kết quả trước khi có thể tiếp tục công việc tại chỗ chờ. | Toàn bộ chương trình hoặc OS ngừng thực thi. |

Ví dụ, trên **một luồng event loop**, tác vụ A có thể yêu cầu I/O không chặn, sau đó event loop xử lý tác vụ B khi A chờ kết quả. A và B có tiến triển xen kẽ (**đồng thời**), nhưng không nhất thiết có hai đoạn lệnh của chúng chạy **song song**. Khi A thực hiện tính toán CPU rất lâu mà không nhường quyền cho event loop, B có thể phải chờ. Nếu có nhiều worker trên nhiều lõi, một số phần việc có thể thực sự chạy song song.

Các công việc cũng có thể có **lời gọi đồng bộ bên trong một luồng bất đồng bộ lớn hơn**. Ví dụ: một tác vụ nền nhận đầu vào qua queue nhưng khi bắt đầu sẽ tuần tự kiểm tra, tính toán và lưu dữ liệu. “Giao việc bất đồng bộ” và “xử lý nội bộ đồng bộ” cùng đúng.

### Ai thực sự lập lịch?

Các cơ chế runtime có thể quyết định sự kiện nào được xử lý trước, tác vụ logic nào được chạy hoặc worker nào nhận việc. Hệ điều hành lập lịch **các luồng và tiến trình OS** lên CPU; phần cứng thực thi lệnh. Một tác vụ logic có thể được chạy trên một luồng đang tồn tại, chuyển qua các lượt chạy hoặc thực hiện trên một tiến trình khác tùy runtime.

Vì vậy, tăng số lượng task không đồng nghĩa tăng số lõi; tạo queue không tự làm giảm tổng lượng tính toán; và dùng event loop không thay thế được giới hạn CPU, bộ nhớ hay thiết bị I/O.

## 8. Thứ tự, trạng thái, lỗi và độ tin cậy

### 8.1. Thứ tự xử lý phải được xác định theo nhu cầu

Chuỗi lời gọi đồng bộ thể hiện trực tiếp một quan hệ thứ tự trong luồng gọi: B chỉ bắt đầu sau khi lời gọi A trả về, nếu chương trình viết như vậy. Nhưng nếu A và B là hai yêu cầu độc lập trên nhiều luồng, không tự có thứ tự toàn cục.

Với sự kiện và tác vụ, thứ tự còn tùy **nguồn phát, hàng đợi, số worker, cơ chế phát lại, khóa và phụ thuộc**. Không nên giả định “đã gửi trước thì luôn hoàn tất trước” khi có nhiều luồng xử lý hoặc một tác vụ phải thử lại.

Ví dụ, nếu có hai sự kiện “đổi địa chỉ giao hàng” và “xác nhận đơn”, chương trình phải xác định thứ tự nào hợp lệ theo nghiệp vụ. Việc có queue không tự đảm bảo thứ tự đúng giữa mọi nguồn phát.

### 8.2. Khi một bước thất bại

| Mô hình đang xét | Lỗi có thể xuất hiện ở đâu? | Cần thiết kế điều gì? |
| --- | --- | --- |
| **Đồng bộ** | Trả về lỗi ngay tại điểm gọi, hoặc ném lỗi trong chuỗi gọi tùy môi trường. | Ngừng bước phụ thuộc, dọn dẹp, timeout, thử lại có kiểm soát. |
| **Hướng sự kiện** | Trong handler, kênh nhận sự kiện hoặc khi truyền/phân phối sự kiện. | Ghi nhận lỗi, thử lại hoặc đưa sự kiện vào nơi xử lý lỗi, quan sát chuỗi sự kiện. |
| **Theo tác vụ** | Trong worker, bộ lập lịch, queue, lưu trạng thái hoặc khi nhận kết quả. | Phát hiện tác vụ thất bại/kẹt, giới hạn retry, cập nhật trạng thái, chống tác dụng phụ lặp. |

Nếu một tác vụ gửi thông báo thành công nhưng chết trước khi ghi trạng thái hoàn tất, bộ điều phối có thể giao lại tác vụ. Việc thử lại **có thể gửi trùng**. Hệ thống cần thiết kế idempotency, khóa nhận dạng hoặc các biện pháp nghiệp vụ phù hợp. Nhãn trạng thái “thất bại” cũng không chứng minh chắc chắn chưa có tác dụng phụ.

### 8.3. Timeout và hủy

Một bên gọi hết thời gian chờ có thể **chỉ ngừng chờ kết quả**, còn thao tác thực tế vẫn tiếp tục. Tương tự, yêu cầu hủy một task có thể đến khi task đã chạy hoặc đã ghi kết quả. Cần xác định quyền hủy ở đâu, thời điểm có thể hủy, cách giải phóng tài nguyên và cách tránh trạng thái nửa chừng.

Với công việc có nhiều bước phụ thuộc, nên đặt giới hạn thời gian cho toàn chuỗi và cho từng thao tác cần thiết, thay vì cho phép một bước chờ không giới hạn. Cũng cần phân biệt **hủy việc chưa khởi chạy**, **dừng xử lý đang chạy** và **hoàn tác tác dụng phụ đã xảy ra**: ba việc đó không tương đương.

## 9. Khả năng chịu tải và ảnh hưởng đến hiệu năng

Một trong các nguyên tắc là **công việc đến nhanh hơn tốc độ xử lý thì phải có chính sách điều tiết**. Đổi sang hướng sự kiện hay theo tác vụ chỉ thay đổi cách sắp xếp và chờ đợi; nó không làm CPU, RAM, mạng hoặc đĩa có năng lực vô hạn.

### 9.1. Ví dụ về tốc độ đến và tốc độ xử lý

Giả sử trung bình có **100 yêu cầu/giây**, trong khi hệ thống hiện tại chỉ có thể xử lý **80 yêu cầu/giây**. Nếu đầu vào cứ tiếp tục như vậy, hàng đợi chưa xử lý tăng xấp xỉ **20 yêu cầu mỗi giây** trong điều kiện đơn giản hóa; sau 60 giây có thể tích lũy khoảng **1.200 yêu cầu** chưa giải quyết. Queue giúp hấp thụ tải ngắn hạn, nhưng **không giải quyết tải vượt công suất kéo dài**.

Những biện pháp thường phải cân nhắc:

- **Giới hạn đầu vào:** kiểm soát số yêu cầu hoặc số tác vụ đang chờ; từ chối có thông báo khi quá tải.
- **Backpressure:** truyền tín hiệu để nguồn phát làm chậm hoặc tạm dừng.
- **Giới hạn mức đồng thời:** không khởi chạy nhiều công việc hơn số tài nguyên cho phép.
- **Ưu tiên hoặc gộp:** chỉ áp dụng khi ý nghĩa nghiệp vụ chấp nhận bỏ qua/gộp công việc cũ.
- **Tăng năng lực xử lý:** thêm worker/tài nguyên hoặc tối ưu chi phí mỗi công việc; cần đo xem điểm nghẽn thực sự là CPU, I/O hay dịch vụ phụ thuộc.

### 9.2. Độ trễ và thông lượng

**Độ trễ (latency)** là thời gian một yêu cầu/công việc mất từ điểm bắt đầu được xét đến kết quả. **Thông lượng (throughput)** là số công việc hoàn tất trong một đơn vị thời gian. Hai chỉ số liên quan nhưng không đồng nhất.

Một API nhận việc qua queue có thể phản hồi “đã tiếp nhận” rất nhanh, nhưng **thời gian hoàn tất nghiệp vụ** vẫn gồm thời gian chờ queue, thực thi và lưu/truyền kết quả. Vì vậy khi đo cần tách ít nhất:

1. Thời gian phản hồi xác nhận tiếp nhận.
2. Thời gian chờ được thực thi.
3. Thời gian thực thi và phụ thuộc.
4. Thời gian từ lúc yêu cầu đầu tiên đến khi kết quả thật sự sẵn sàng.

Không được kết luận mô hình theo tác vụ “nhanh hơn” chỉ bằng cách so thời gian trả xác nhận với thời gian trả kết quả cuối của mô hình đồng bộ.

## 10. Chọn và kết hợp mô hình trong thiết kế thực tế

| Nhu cầu | Cách tổ chức đáng cân nhắc | Điều phải kiểm tra |
| --- | --- | --- |
| Một chuỗi bước ngắn có phụ thuộc dữ liệu rõ ràng | Lời gọi đồng bộ và xử lý lỗi tại điểm gọi. | Chặn chờ có kéo dài đường phản hồi không? |
| Phản ứng với thao tác UI, ngắt thiết bị, kết nối hay thông báo trạng thái | Hướng sự kiện. | Handler có quá dài, thứ tự và queue có được kiểm soát không? |
| Công việc dài hoặc có thể làm sau, chẳng hạn xử lý ảnh, tạo báo cáo | Tác vụ nền có trạng thái. | Ai nhận kết quả, queue đầy thì sao, worker lỗi có thể thử lại không? |
| Xử lý nhiều mảnh dữ liệu độc lập | Nhiều task được điều phối với giới hạn đồng thời. | Nút thắt nằm ở CPU, bộ nhớ hay I/O? Kết quả được tổng hợp thế nào? |
| Hệ thống có nhiều thành phần cần phản ứng độc lập | Sự kiện để thông báo, task để thực hiện các công việc phù hợp. | Trùng sự kiện, theo dõi trạng thái, ranh giới dữ liệu, lỗi từng thành phần. |
| Điều khiển có thời hạn cứng | Luồng điều khiển/lịch tác vụ được thiết kế theo giới hạn thời gian của hệ thống đích. | Phải kiểm chứng thời gian xấu nhất, ngắt, ưu tiên, tài nguyên và hành vi khi lỗi. |

### Một kiến trúc kết hợp

Giả sử chương trình xử lý yêu cầu gửi email thông báo sau khi một đơn hàng được xác nhận:

~~~mermaid
flowchart TD
    A["Yêu cầu xác nhận đơn"]
    B["Kiểm tra đồng bộ<br/>và lưu trạng thái giao dịch"]
    C["Sự kiện: đơn hàng được xác nhận"]
    D["Tác vụ: gửi thông báo"]
    E["Worker gửi thông báo"]
    F["Ghi nhận kết quả / phát sự kiện hoàn tất"]
    A --> B --> C --> D --> E --> F
~~~

Ở đây, **điều kiện nghiệp vụ cần xác nhận trước** được xử lý trong chuỗi đồng bộ; **thông tin một trạng thái đã thay đổi** được công bố dưới dạng sự kiện; **gửi thông báo**, vốn có thể mất thời gian hoặc cần thử lại, trở thành tác vụ. Nếu tính đúng đắn đòi hỏi lưu trạng thái và phát sự kiện không bị lệch nhau khi có sự cố, phải chọn cơ chế ghi nhận/phát phù hợp; sơ đồ đơn giản không tự đảm bảo tính nhất quán.

Trên máy cục bộ, thiết bị nhúng hoặc máy chủ từ xa, nguyên tắc kết hợp vẫn tương tự, nhưng cách hiện thực khác nhau. Event loop có thể là một vòng lặp trong firmware; task có thể là một đơn vị công việc trên RTOS; hoặc sự kiện/tác vụ được truyền giữa nhiều dịch vụ qua mạng. Không nên đồng nhất các cách tổ chức này với một ngôn ngữ lập trình hay một sản phẩm runtime cụ thể.

## 11. Chẩn đoán sự cố theo mô hình thực thi

Khi kết quả bị trễ, mất hoặc trùng, trước tiên cần xác định **đường đi của công việc** và điểm đang chờ.

| Triệu chứng | Giả thuyết cần xác minh | Quan sát hữu ích |
| --- | --- | --- |
| Một yêu cầu đồng bộ phản hồi chậm | Lời gọi phụ thuộc chậm, chờ khóa, I/O hoặc tính toán kéo dài. | Thời gian từng bước, log lỗi, trạng thái luồng, I/O. |
| Giao diện nhận sự kiện nhưng phản hồi giật | Handler giữ luồng xử lý sự kiện quá lâu hoặc queue đang dồn. | Thời gian handler, độ sâu queue, thời gian từ phát đến xử lý. |
| Tác vụ được nhận nhưng rất lâu mới chạy | Không đủ worker, giới hạn đồng thời, ưu tiên thấp hoặc queue tồn đọng. | Thời gian chờ, số tác vụ pending/running, năng lực worker. |
| Tác vụ bị xử lý hai lần | Giao lại sau timeout/sự cố, retry hoặc hai nguồn cùng tạo công việc. | Mã tác vụ, lần thử, xác nhận, dấu vết tác dụng phụ. |
| Handler và tác vụ cho kết quả khác nhau theo từng lần chạy | Trạng thái chia sẻ, thứ tự, thời điểm và điều kiện tranh chấp. | Dòng thời gian có timestamp, correlation ID, khóa và trạng thái phiên bản. |

Các phép đo nên phân biệt **thời gian tạo, bắt đầu, chờ, kết thúc**, đồng thời lưu một mã định danh để liên kết lời gọi, sự kiện và tác vụ của cùng hoạt động nghiệp vụ. Chỉ nhìn lỗi ở cuối chuỗi mà không theo dõi điểm kích hoạt có thể dẫn đến chẩn đoán nhầm lớp gây sự cố.

## 12. Tình huống tự kiểm tra

**Tình huống A.** Một chương trình tuần tự đọc tệp, kiểm tra nội dung rồi ghi kết quả; trên máy vẫn có nhiều tiến trình khác chạy. Đây có phải không còn là xử lý đồng bộ vì CPU chuyển giữa các tiến trình? **Không.** Chuỗi phụ thuộc của chương trình vẫn đồng bộ; hệ điều hành có thể lập lịch những tiến trình khác xen kẽ.

**Tình huống B.** Một event loop dùng một luồng xử lý sự kiện. Handler A thực hiện tính toán CPU trong 5 giây liên tục, không nhường quyền; sự kiện B đã tới sau 1 giây. B có nhất thiết được xử lý ngay? **Không.** Nếu cơ chế phân phối cần A kết thúc trước khi lấy sự kiện kế tiếp, B phải chờ dù dữ liệu đã đến.

**Tình huống C.** Dịch vụ nhận tác vụ gửi hóa đơn, trả mã tác vụ và sau đó worker mới gửi. Phản hồi “đã tiếp nhận” có chứng minh hóa đơn đã gửi? **Không.** Cần phân biệt trạng thái được xếp hàng, đang chạy, thành công hoặc thất bại.

**Tình huống D.** Có hai tác vụ độc lập và hai worker, nhưng thiết bị chỉ có một lõi CPU. Hai tác vụ có thể tiến triển đồng thời không? **Có thể**, nhờ lập lịch xen kẽ. Chúng không thể đồng thời thực hiện hai luồng lệnh CPU trên đúng một lõi tại cùng một thời điểm theo mô hình đơn giản đang xét.

**Tình huống E.** Hệ thống phát sự kiện “đơn đã thanh toán”, tạo task gửi biên nhận rồi worker phát sự kiện “đã gửi biên nhận”. Đây là mô hình nào? **Kết hợp hướng sự kiện và theo tác vụ.** Nếu handler dùng lời gọi đồng bộ bên trong, mô hình đồng bộ cũng có mặt ở cấp thao tác.

**Tình huống F.** Hàng đợi nhận 100 công việc mỗi giây nhưng worker chỉ hoàn tất 80, liên tục trong nhiều phút. Tăng dung lượng queue có giải quyết bền vững không? **Không.** Queue chỉ kéo dài thời gian chịu tải; cần giảm tải đến, tăng năng lực xử lý hoặc áp dụng chính sách điều tiết có kiểm soát.

## 13. Ghi nhớ

**Đồng bộ** nhấn mạnh *khi nào bên gọi có thể đi tiếp theo kết quả*. **Hướng sự kiện** nhấn mạnh *điều gì đã xảy ra và ai cần phản ứng*. **Theo tác vụ** nhấn mạnh *công việc nào cần làm, được lên lịch và theo dõi như thế nào*. Ba mô hình cùng có thể tồn tại trong một chương trình.

Để phân tích một runtime hoặc kiến trúc phần mềm, hãy lần theo **nguồn kích hoạt → đơn vị công việc → nơi xếp hàng/chờ → cơ chế điều phối → nơi thực thi → kết quả/lỗi**. Sau đó kiểm tra thứ tự, trạng thái, thời hạn, tài nguyên, khả năng thử lại và tác dụng phụ. Cách nhìn này áp dụng được cho chương trình trên máy cá nhân, thiết bị nhúng lẫn hệ thống từ xa, **độc lập với ngôn ngữ lập trình**.
