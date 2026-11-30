# Đánh đổi thiết kế, giả định và ghi lại quyết định quan trọng

Trong phát triển phần mềm, hiếm có thiết kế nào tốt nhất trên mọi phương diện. Một hệ thống phản hồi nhanh hơn có thể cần thêm bộ nhớ; một cơ chế xử lý bất đồng bộ có thể tăng khả năng chịu tải nhưng khiến dữ liệu được cập nhật chậm hơn; một kiến trúc chia nhiều dịch vụ có thể giúp triển khai độc lập nhưng tăng độ phức tạp khi vận hành. Kỹ năng thiết kế quan trọng là **biết mình đang đánh đổi điều gì, dựa trên giả định nào, và vì sao đã chọn phương án hiện tại**.

Chủ đề này kết nối tư duy thuật toán, độ phức tạp, cơ sở dữ liệu, hệ điều hành, mạng và hệ phân tán với quy trình ra quyết định khi xây dựng phần mềm. Một lựa chọn kỹ thuật chỉ có ý nghĩa khi đặt trong yêu cầu, tải thực tế, nguồn lực và rủi ro cụ thể.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **yêu cầu**, **ràng buộc**, **giả định**, **quyết định**, **đánh đổi** và **rủi ro**.
- So sánh các phương án thiết kế theo tiêu chí có thể kiểm chứng thay vì sở thích công nghệ.
- Xác định giả định chưa được xác thực và thiết kế cách đo lường hoặc thử nghiệm chúng.
- Ghi lại quyết định quan trọng bằng *Architecture Decision Record* (ADR) để người đến sau hiểu bối cảnh và hệ quả.
- Nhận biết thời điểm cần xem xét lại một quyết định khi dữ liệu hoặc điều kiện thay đổi.

## 2. Đánh đổi thiết kế là gì?

**Đánh đổi thiết kế (design trade-off)** là việc chấp nhận chi phí hoặc giới hạn ở một số thuộc tính để cải thiện những thuộc tính khác, trong phạm vi yêu cầu cho phép.

Ví dụ, một chương trình tìm kiếm dữ liệu có thể duyệt tuần tự `O(n)` phần tử, dùng ít cấu trúc phụ trợ; thêm chỉ mục dạng cây giúp nhiều truy vấn có thể tìm trong khoảng `O(log n)` bước nhưng phải trả chi phí không gian lưu trữ, cập nhật chỉ mục và bảo trì dữ liệu. Ký hiệu độ phức tạp mô tả xu hướng khi đầu vào tăng; tốc độ thực tế vẫn phụ thuộc kích thước dữ liệu, phần cứng, thao tác I/O và cách triển khai.

Không phải thuộc tính nào cũng được tùy ý hy sinh. **Tính đúng đắn, quyền truy cập và các nghĩa vụ bảo vệ dữ liệu là điều kiện bắt buộc khi đã được xác định thành yêu cầu**. Nếu một phương án không đáp ứng ràng buộc bắt buộc, nó bị loại trước khi so sánh hiệu năng hoặc chi phí.

| Khía cạnh | Câu hỏi khi thiết kế | Ví dụ về chi phí có thể phát sinh |
| --- | --- | --- |
| Hiệu năng | Một yêu cầu mất bao lâu, đặc biệt ở phân vị cao như p95? | Cache giảm số lần truy cập đĩa nhưng cần quản lý dữ liệu cũ. |
| Thông lượng và mở rộng | Hệ thống xử lý bao nhiêu yêu cầu/giây khi tải tăng? | Xử lý song song cần đồng bộ trạng thái và kiểm soát cạnh tranh. |
| Tính nhất quán | Người dùng đọc dữ liệu mới nhất vào thời điểm nào? | Đồng bộ ngay có thể tăng độ trễ hoặc giảm khả năng sẵn sàng khi có lỗi mạng. |
| Khả năng phục hồi | Một thành phần lỗi thì dữ liệu và dịch vụ chịu ảnh hưởng ra sao? | Retry và hàng đợi yêu cầu xử lý trùng, thứ tự và giám sát. |
| Khả năng bảo trì | Sửa lỗi hoặc thêm tính năng cần hiểu bao nhiêu thành phần? | Tách lớp giúp cô lập thay đổi nhưng tạo thêm giao diện và mã kết nối. |
| Khả năng vận hành | Có thể quan sát, triển khai, sao lưu và khôi phục hệ thống không? | Nhiều dịch vụ cần log, metric, tracing và quản lý cấu hình đồng bộ. |
| Chi phí | Tốn bao nhiêu công phát triển, tài nguyên và vận hành? | Dự phòng tài nguyên tăng độ sẵn sàng nhưng tăng hóa đơn và công quản trị. |

Điểm quan trọng là **không có xếp hạng cố định** kiểu “microservices luôn tốt hơn monolith” hoặc “NoSQL luôn nhanh hơn SQL”. Các lựa chọn chỉ tốt hoặc chưa tốt **đối với một bộ yêu cầu cụ thể**. Một ứng dụng nhỏ có thể hưởng lợi từ kiến trúc đơn giản; khi đội ngũ và tải tăng, cùng lựa chọn đó có thể cần điều chỉnh.

## 3. Phân biệt dữ kiện, giả định, ràng buộc và quyết định

Nhầm lẫn giữa các khái niệm này làm nhóm xây dựng thiết kế trên những điều chưa từng được xác minh.

| Khái niệm | Ý nghĩa | Ví dụ trong nền tảng học tập |
| --- | --- | --- |
| Yêu cầu | Điều hệ thống phải thực hiện hoặc chất lượng cần đạt. | Người học đánh dấu hoàn thành bài; tải lại trang phải thấy trạng thái vừa lưu. |
| Ràng buộc | Giới hạn không được vi phạm khi chọn phương án. | Chỉ tài khoản có quyền mới được thay đổi tiến độ của mình. |
| Dữ kiện | Điều đã có bằng chứng đáng tin cậy, trong phạm vi đo xác định. | Quan sát trong 7 ngày cho thấy tải cao nhất là 60 lượt ghi/giây. |
| Giả định | Điều tạm tin là đúng nhưng chưa đủ bằng chứng. | Sáu tháng tới tải có thể lên tới 200 lượt ghi/giây. |
| Quyết định | Phương án được chọn cùng bối cảnh và trách nhiệm thực hiện. | Ghi hoàn thành bài học bằng một giao dịch cơ sở dữ liệu đồng bộ. |
| Đánh đổi | Lợi ích nhận được và nhược điểm chấp nhận. | Đơn giản và đọc thấy ngay, đổi lại đường ghi phụ thuộc độ sẵn sàng của cơ sở dữ liệu. |
| Rủi ro | Sự kiện không mong muốn có thể xảy ra, kèm tác động. | Khi cơ sở dữ liệu quá tải, thời gian phản hồi ghi tiến độ tăng. |

Một **giả định tốt phải có khả năng bị bác bỏ**. Câu “hệ thống sẽ đủ nhanh” quá mơ hồ; câu “với 200 lần ghi/giây, p95 của API ghi tiến độ dưới 300 ms trên cấu hình kiểm thử đã định” có thể thử tải và xác nhận hoặc bác bỏ. Những con số trong ví dụ này **là giả định minh họa**, không phải số đo của một hệ thống đang hoạt động.

Phân biệt thêm ba loại thông tin thường bị gộp làm một:

- **Điều đã đo**: kèm thời điểm, môi trường, cách thu thập và phạm vi áp dụng. Chỉ số đo trên máy cá nhân không tự động đại diện cho môi trường sản xuất.
- **Điều được dự báo**: kèm nguồn dự báo, độ tin cậy và ngưỡng phải kiểm tra lại.
- **Điều bắt buộc theo sản phẩm**: do người có trách nhiệm xác nhận; không thay bằng dự báo kỹ thuật. Chẳng hạn, “phải thấy tiến độ ngay” là quyết định về hành vi người dùng, không phải thuộc tính có thể tùy ý bỏ để đổi lấy thông lượng.

## 4. Quy trình ra quyết định có thể kiểm chứng

### Bước 1: Diễn đạt bài toán và tiêu chí thành công

Viết thành câu cụ thể: **“Đối với tác vụ nào, dưới điều kiện nào, hệ thống phải đáp ứng điều gì?”** Ví dụ: “Sau khi API xác nhận lưu thành công, người học đọc lại tiến độ phải thấy bài đã hoàn thành”. Xác định phạm vi: tác vụ ghi, màn hình tổng hợp, cơ sở dữ liệu chính hay báo cáo phân tích có thể có yêu cầu khác nhau.

Tách các tiêu chí bắt buộc (quyền truy cập, không xác nhận thành công khi chưa lưu, độ nhất quán cần thiết) khỏi mục tiêu tối ưu (giảm p95, giảm chi phí, dễ triển khai). Nếu thiếu tiêu chí này, nhóm dễ tối ưu một đại lượng không ảnh hưởng nhiều đến người dùng.

### Bước 2: Liệt kê phương án đủ khác nhau

Thông thường cần ít nhất hai lựa chọn khả thi và phương án duy trì thiết kế hiện tại khi phù hợp. Với mỗi phương án, mô tả đường dữ liệu, thành phần mới, trường hợp lỗi và thay đổi cần thực hiện. Tránh so sánh một phương án được mô tả kỹ với phương án còn lại chỉ được gọi là “phức tạp”.

### Bước 3: So sánh trên cùng bộ tiêu chí

Đối chiếu từng phương án theo những câu hỏi giống nhau: đáp ứng yêu cầu nào, chi phí triển khai và vận hành, hành vi khi lỗi, khả năng đo, mức độ khó đảo ngược. Với các tiêu chí định lượng, ghi **đơn vị và điều kiện đo**: yêu cầu/giây, dung lượng dữ liệu, p95 tính từ API, thời gian khôi phục, chi phí/tháng. Trung bình 50 ms không có nghĩa p95 cũng là 50 ms.

Có thể dùng điểm có trọng số để hỗ trợ thảo luận, nhưng trọng số và điểm số là nhận định của nhóm. **Không dùng tổng điểm cao để hợp thức hóa một phương án vi phạm tiêu chí bắt buộc.** Khi dữ liệu còn ít, bảng lý do và độ tin cậy thường hữu ích hơn con số chính xác giả tạo.

### Bước 4: Đánh giá rủi ro và khả năng thay đổi

Hỏi: Nếu giả định sai, hệ thống hỏng ở đâu? Có thể quay về phương án cũ với chi phí nào? Thay đổi chỉ trong một mô-đun hay lan sang API, dữ liệu lưu trữ và trải nghiệm người dùng? Một lựa chọn dễ thay đổi có thể hợp lý khi độ bất định cao; lựa chọn làm thay đổi dữ liệu hoặc hợp đồng API thường cần đánh giá kỹ hơn.

### Bước 5: Chọn phương án, ghi hệ quả và cách kiểm tra

Quyết định cần trả lời ba câu: **Vì sao chọn? Chấp nhận điều gì? Điều gì sẽ khiến ta xem xét lại?** Gắn quyết định với người chịu trách nhiệm, bằng chứng hiện có, các giả định cần kiểm tra và tín hiệu giám sát. Sau đó ghi lại trong ADR.

### Bước 6: Theo dõi trong thực tế

Quyết định thiết kế là một kết luận theo **thời điểm và bối cảnh**, không phải chân lý vĩnh viễn. Quan sát chỉ số, sự cố, thay đổi yêu cầu hoặc chi phí; khi vượt ngưỡng đã định, mở lại cuộc đánh giá và tạo quyết định mới nếu cần.

```mermaid
flowchart TD
    A[Đặt vấn đề và yêu cầu] --> B[Phân loại dữ kiện và giả định]
    B --> C[Đề xuất các phương án]
    C --> D[So sánh lợi ích, chi phí, trường hợp lỗi]
    D --> E{Đáp ứng ràng buộc bắt buộc?}
    E -- Không --> C
    E -- Có --> F[Ra quyết định và viết ADR]
    F --> G[Đo lường và theo dõi tín hiệu]
    G --> H{Bối cảnh hoặc bằng chứng thay đổi?}
    H -- Chưa --> G
    H -- Có --> B
```

## 5. Ví dụ xuyên suốt: lưu tiến độ hoàn thành bài học

Giả sử một nền tảng học tập có tính năng người học nhấn **“Hoàn thành”**. API cập nhật trạng thái bài học, sau đó người học mở lại danh sách bài để xem tiến độ. Nhóm cần chọn cách xử lý thao tác ghi.

### 5.1. Nêu bối cảnh, không biến số giả định thành số đo

Các yêu cầu và mục tiêu *giả định cho bài tập*:

1. Máy chủ chỉ trả về **đã hoàn thành** sau khi trạng thái được lưu bền vững theo cơ chế lưu trữ đã chọn. Sau phản hồi thành công, lần đọc tiếp theo qua API tiến độ phải thấy cập nhật.
2. Tài khoản A không được ghi hay xem dữ liệu riêng của tài khoản B nếu không có quyền tương ứng.
3. Mục tiêu ban đầu: p95 thời gian phản hồi API ghi dưới **300 ms** ở tải đỉnh **200 lần ghi/giây**; cần kiểm thử để biết hạ tầng hiện tại có đạt không.
4. Một thao tác gửi lặp lại do người dùng nhấn nhiều lần hoặc do retry không được tạo nhiều bản ghi hoàn thành cho cùng một cặp người học–bài học.

Giả định chưa kiểm chứng: tải đỉnh 200 lần ghi/giây; cơ sở dữ liệu quan hệ hiện có đủ khả năng đáp ứng; nhóm đủ nguồn lực vận hành CSDL nhưng chưa cần vận hành thêm hàng đợi. Mỗi giả định phải được kiểm tra độc lập trước khi coi là dữ kiện.

### 5.2. Hai phương án và khác biệt về ngữ nghĩa

**Phương án A — ghi đồng bộ vào cơ sở dữ liệu quan hệ.** API xác thực và phân quyền, ghi bằng giao dịch cơ sở dữ liệu, chờ commit thành công rồi trả về kết quả. Lần đọc tiếp theo lấy từ nguồn dữ liệu có khả năng hiển thị giao dịch vừa commit.

```mermaid
sequenceDiagram
    participant U as Người học
    participant API as API
    participant DB as CSDL chính
    U->>API: POST hoàn thành bài học
    API->>API: Xác thực và kiểm tra quyền
    API->>DB: Ghi tiến độ
    DB-->>API: Commit thành công
    API-->>U: 200 Đã hoàn thành
    U->>API: GET tiến độ
    API->>DB: Đọc trạng thái mới
    DB-->>API: Đã hoàn thành
    API-->>U: Hiển thị trạng thái mới
```

**Phương án B — đưa sự kiện vào hàng đợi bền vững để worker ghi sau.** API có thể phản hồi nhanh sau khi hàng đợi xác nhận nhận sự kiện, còn worker sẽ cập nhật dữ liệu ở thời điểm sau đó. Cách này hấp thụ các đợt tăng tải và tách một phần công việc khỏi yêu cầu người dùng; tuy nhiên **hàng đợi đã nhận sự kiện không đồng nghĩa bản ghi tiến độ đã commit**. Nếu phản hồi “đã hoàn thành” ngay, thiết kế có thể vi phạm yêu cầu đọc thấy ngay. Để dùng B, cần thay đổi hợp đồng API thành “đã tiếp nhận, đang xử lý” và xử lý trạng thái chờ trên giao diện, hoặc bổ sung một cách đảm bảo tính nhất quán phù hợp.

| Tiêu chí | A: Ghi đồng bộ | B: Hàng đợi rồi ghi bất đồng bộ |
| --- | --- | --- |
| Người dùng đọc thấy cập nhật ngay sau phản hồi thành công | Có thể bảo đảm khi đọc từ nguồn dữ liệu phù hợp | Không tự bảo đảm nếu phản hồi trước lúc worker commit |
| Đường xử lý | API → CSDL → phản hồi | API → hàng đợi → worker → CSDL |
| Trễ phản hồi | Phụ thuộc thời gian ghi/commit CSDL | Có thể trả lời sau khi hàng đợi nhận; hoàn tất ghi diễn ra sau |
| Khả năng hấp thụ tải tăng đột ngột | Bị giới hạn trực tiếp bởi năng lực đường ghi | Hàng đợi có thể đệm tạm; backlog vẫn cần được xử lý |
| Khi CSDL lỗi | Yêu cầu ghi không hoàn thành; API phải báo lỗi phù hợp | Sự kiện có thể chờ nếu hàng đợi còn hoạt động; dữ liệu chưa được cập nhật |
| Phức tạp mới | Quản lý giao dịch, khóa, chỉ mục, retry | Thêm hàng đợi, worker, retry, trùng lặp, thứ tự, backlog và quan sát |

Lưu ý: phương án B **không tự động có độ tin cậy cao hơn**. Cần thiết kế bền vững của hàng đợi, cơ chế xác nhận, xử lý lại sau lỗi, chống ghi trùng và kiểm soát trường hợp sự kiện bị xử lý nhiều lần. Nếu một yêu cầu phải ghi đồng thời vào CSDL và gửi sự kiện sang hàng đợi, thao tác “ghi kép” còn có thể tạo trạng thái lệch khi một bước thành công và bước kia thất bại; mô hình *transactional outbox* là một giải pháp thường được xem xét khi thực sự có nhu cầu phát sự kiện tin cậy.

### 5.3. Quyết định cho bối cảnh hiện tại

**Chọn A trong giai đoạn đầu**, với điều kiện kiểm thử xác nhận đạt mục tiêu tải và độ trễ. Lý do chính là yêu cầu đọc thấy ngay sau khi ghi thành công và hệ thống chưa có bằng chứng cần khả năng đệm tải của hàng đợi. Thiết kế sử dụng giao dịch và ràng buộc duy nhất để bảo vệ tính đúng đắn khi gửi lại yêu cầu.

Ví dụ dưới đây dùng cú pháp PostgreSQL để làm rõ tính *idempotent*: cùng một cặp `learner_id`, `lesson_id` chỉ có một bản ghi hoàn thành.

```sql
CREATE TABLE lesson_completion (
    learner_id BIGINT NOT NULL,
    lesson_id BIGINT NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (learner_id, lesson_id)
);

-- Chỉ thực thi sau khi API đã xác thực và kiểm tra quyền.
INSERT INTO lesson_completion (learner_id, lesson_id)
VALUES (:learner_id, :lesson_id)
ON CONFLICT (learner_id, lesson_id) DO NOTHING;
```

Đây là ví dụ về **lưu trạng thái “đã hoàn thành” một lần**; nếu sản phẩm cần ghi lịch sử nhiều lần học, điểm số hoặc hành động hoàn tác, mô hình dữ liệu và tính idempotent phải được thiết kế lại theo ngữ nghĩa tương ứng. Đối với API thật, cần xử lý lỗi giao dịch, timeout và phân quyền phía máy chủ. Nếu timeout khiến máy khách không biết giao dịch đã commit chưa, thao tác lặp lại vẫn không tạo bản ghi trùng.

Hệ quả được chấp nhận: nếu CSDL chính không khả dụng, yêu cầu cập nhật không thể được xác nhận thành công; tải lớn có thể làm p95 tăng. Nhóm phải đo thông lượng, độ trễ, tỷ lệ lỗi, kết nối đang dùng và các điểm nghẽn của CSDL. Không áp dụng cache cho đường đọc yêu cầu “thấy ngay” nếu chưa có cơ chế bảo đảm dữ liệu mới được hiển thị; cache không phù hợp có thể phá vỡ chính tiêu chí đã dùng để chọn A.

### 5.4. Sổ đăng ký giả định và điều kiện xem xét lại

| Mã | Giả định hoặc điều kiện | Cách xác minh | Khi nào cần hành động |
| --- | --- | --- | --- |
| A1 | Tải đỉnh khoảng 200 lần ghi/giây | Đo số lượt ghi thực tế và kiểm thử tải bằng dữ liệu đại diện | Lưu lượng quan sát vượt dải đã kiểm thử hoặc dự báo tăng đáng kể |
| A2 | Ghi đồng bộ đạt p95 dưới 300 ms ở tải mục tiêu | Đo đầu cuối API; theo dõi p95 và tỷ lệ lỗi trong kiểm thử và vận hành | Vi phạm mục tiêu liên tục theo cửa sổ theo dõi được nhóm xác định |
| A3 | Người dùng phải thấy kết quả ngay sau xác nhận thành công | Xác nhận cùng chủ sản phẩm, viết kiểm thử hành vi API | Yêu cầu sản phẩm thay đổi và cho phép trạng thái chờ |
| A4 | Chưa cần duy trì thêm hạ tầng hàng đợi cho thao tác này | Ước lượng chi phí triển khai, vận hành và sự cố cùng đội phụ trách | Thêm nhu cầu bất đồng bộ đủ lớn để bù chi phí vận hành |

Nếu A1 hoặc A2 sai, **không mặc định chuyển thẳng sang hàng đợi**. Trước hết xác định điểm nghẽn: chỉ mục, giao dịch, khóa cạnh tranh, kết nối, I/O, truy vấn đọc hoặc cấu hình. Có thể tối ưu đường ghi, tách tải đọc, nâng tài nguyên hoặc đổi mô hình khi dữ liệu cho thấy phù hợp. Nếu sản phẩm chấp nhận xử lý sau và tải tăng đột biến, nhóm mới có căn cứ cân nhắc phương án B cùng những thay đổi về API và giao diện.

## 6. Ghi lại quyết định bằng ADR

**Architecture Decision Record (ADR)** là tài liệu ngắn ghi lại một quyết định kiến trúc hoặc thiết kế có tác động đáng kể. ADR bổ sung lý do và hệ quả mà mã nguồn thường không truyền đạt được. Một commit có thể cho biết *đã đổi gì*; ADR lý giải *vì sao đổi trong bối cảnh ấy*.

Không phải mỗi tên biến hoặc hàm đều cần ADR. Nên ghi khi lựa chọn ảnh hưởng đến nhiều thành phần, dữ liệu hoặc hợp đồng API; gây chi phí đáng kể nếu đổi lại; chứa đánh đổi dễ bị hiểu sai; hoặc quyết định sẽ được nhiều người khác dựa vào.

### 6.1. Cấu trúc ADR tối thiểu

```markdown
# ADR-NNN: <Tên quyết định, diễn đạt như một hành động>

- Ngày: <YYYY-MM-DD>
- Trạng thái: Proposed | Accepted | Superseded
- Người chịu trách nhiệm: <Nhóm hoặc vai trò>

## Bối cảnh và vấn đề
Yêu cầu, ràng buộc, dữ kiện đo được và các giả định chưa kiểm chứng.

## Các lựa chọn
Phương án A, B, ...; lợi ích, chi phí và cách chúng xử lý lỗi.

## Quyết định và lý do
Chọn gì, tại sao phù hợp nhất với các ưu tiên hiện tại.

## Hệ quả
Điểm được cải thiện, chi phí phải chịu, rủi ro còn lại.

## Xác minh và điều kiện xem xét lại
Chỉ số, thử nghiệm, người phụ trách, tín hiệu cần mở ADR mới.
```

Tên và trạng thái là quy ước của nhóm. Một vòng đời phổ biến là `Proposed` (đang thảo luận) → `Accepted` (đã chấp nhận) → `Superseded` (được quyết định mới thay thế). Nhóm cũng có thể dùng `Deprecated` khi một quyết định không còn áp dụng mà chưa có phương án thay thế trực tiếp. Cần định nghĩa rõ các trạng thái trong dự án.

### 6.2. Ví dụ ADR rút gọn cho tình huống trên

> **ADR-004 — Ghi hoàn thành bài học đồng bộ vào CSDL**  
> **Trạng thái:** Accepted (ví dụ minh họa)  
> **Bối cảnh:** API phải xác nhận sau khi lưu thành công; lần đọc kế tiếp cần thấy cập nhật. Tải 200 lần ghi/giây và p95 dưới 300 ms là mục tiêu thử nghiệm, chưa được chứng minh.  
> **Lựa chọn:** (A) ghi đồng bộ bằng giao dịch; (B) nhận sự kiện qua hàng đợi rồi ghi bất đồng bộ.  
> **Quyết định:** Chọn A; ràng buộc khóa chính `(learner_id, lesson_id)` để gửi lại không tạo bản ghi trùng.  
> **Hệ quả:** Đơn giản hơn và phù hợp ngữ nghĩa đọc thấy ngay; phản hồi phụ thuộc CSDL và cần đo hiệu năng tại tải cao.  
> **Xem xét lại:** Khi kiểm thử không đạt mục tiêu, tỷ lệ lỗi tăng, tải vượt dự báo hoặc chủ sản phẩm thay đổi yêu cầu nhất quán. Trước khi thay kiến trúc phải xác định nguyên nhân thực tế.

Một ADR có ích phải nêu **phương án không được chọn và lý do**. Câu “chọn PostgreSQL vì quen dùng” thiếu tiêu chí và giới hạn; câu “chọn cơ sở dữ liệu quan hệ vì cần ràng buộc duy nhất và giao dịch cho đường ghi, đồng thời đội có khả năng vận hành; sẽ đo lại khi tải tăng” giúp người đọc đánh giá trong điều kiện mới.

Khi quyết định thay đổi, nên giữ ADR cũ như lịch sử và tạo ADR mới dẫn chiếu bản cũ, giải thích **bằng chứng hoặc yêu cầu nào đã đổi**. Sửa âm thầm phần lý do cũ làm mất dấu quá trình ra quyết định. Đặt ADR trong hệ thống quản lý phiên bản cùng mã nguồn (chẳng hạn thư mục `docs/adr/`) giúp lịch sử được review và tìm kiếm; vị trí cụ thể tùy quy ước dự án.

## 7. Các sai lầm thường gặp và cách tránh

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chọn công nghệ theo độ phổ biến | Thêm phức tạp không phục vụ yêu cầu | Bắt đầu từ hành vi cần đạt, tải và kỹ năng vận hành. |
| Coi giả định là dữ kiện | Thiết kế phình to hoặc hụt khả năng chịu tải | Ghi nguồn, mức độ tin cậy và kế hoạch xác minh. |
| Chỉ so sánh tốc độ khi không lỗi | Bỏ sót mất dữ liệu, retry và phục hồi | Mô tả đường lỗi và ngữ nghĩa xác nhận thành công. |
| Chỉ đo thời gian trung bình | Không nhìn thấy người dùng gặp phản hồi rất chậm | Theo dõi p95/p99 cùng tỷ lệ lỗi và tải tương ứng. |
| Chấm điểm rồi bỏ qua ràng buộc bắt buộc | Phương án “điểm cao” nhưng sai yêu cầu | Loại phương án không đạt trước khi tối ưu. |
| Không ghi lý do bác bỏ phương án | Người sau lặp lại tranh luận hoặc thay đổi sai bối cảnh | Ghi lựa chọn thay thế và hệ quả trong ADR. |
| Ghi ADR nhưng không theo dõi điều kiện | Quyết định cũ tồn tại sau khi giả định không còn đúng | Gắn chỉ số, người theo dõi và thời điểm xem xét lại. |

## 8. Bài tập thực hành

Một hệ thống bán vé đang cần cập nhật số ghế còn lại. Nhóm đề xuất hai phương án: (A) cập nhật trực tiếp trong giao dịch cơ sở dữ liệu với cơ chế chống bán trùng; (B) đưa lệnh đặt vé vào hàng đợi rồi xử lý sau. Hãy trả lời:

1. Những điều nào phải được xác nhận với chủ sản phẩm trước khi so sánh A và B? Phân biệt rõ “đặt vé thành công” với “đã nhận yêu cầu đặt vé”.
2. Nêu ít nhất ba giả định có thể kiểm chứng (ví dụ tải đặt vé lúc mở bán, thời gian chờ được chấp nhận, tỷ lệ lệnh bị gửi lại).
3. Với mỗi phương án, mô tả điều gì xảy ra khi cơ sở dữ liệu lỗi hoặc người dùng gửi cùng yêu cầu hai lần.
4. Viết một ADR ngắn: bối cảnh, lựa chọn, quyết định, hệ quả và một tín hiệu buộc phải đánh giá lại.

**Gợi ý tự kiểm tra:** Nếu API trả “đặt vé thành công”, cần định nghĩa chính xác lúc nào chỗ ngồi được giữ hoặc xác nhận; chỉ đưa thông điệp vào hàng đợi chưa chắc bảo đảm đã có ghế. Nếu dùng xử lý sau, giao diện và hợp đồng API phải phản ánh trạng thái chờ và cách trả kết quả. Dù chọn phương án nào, cần cơ chế bảo vệ bất biến “một ghế không được xác nhận bán cho hai người” cùng xử lý retry an toàn.

## 9. Danh sách kiểm tra trước khi chốt thiết kế

- [ ] Đã mô tả rõ vấn đề, người dùng bị ảnh hưởng và hành vi bắt buộc.
- [ ] Đã phân biệt dữ kiện đo được, giả định và ràng buộc không thể vi phạm.
- [ ] Đã so sánh ít nhất hai phương án theo cùng tiêu chí và trường hợp lỗi.
- [ ] Đã xác định chi phí vận hành, khả năng mở rộng và độ khó thay đổi sau này.
- [ ] Đã chọn phương án phù hợp bối cảnh hiện tại, nêu rõ hệ quả phải chấp nhận.
- [ ] Đã ghi ADR, giả định cần kiểm chứng, người phụ trách và tín hiệu xem xét lại.

**Ghi nhớ:** Thiết kế tốt không có nghĩa loại bỏ mọi đánh đổi. Thiết kế tốt là làm cho đánh đổi **rõ ràng, có lý do, có bằng chứng khi có thể và có đường điều chỉnh khi bối cảnh thay đổi**.
