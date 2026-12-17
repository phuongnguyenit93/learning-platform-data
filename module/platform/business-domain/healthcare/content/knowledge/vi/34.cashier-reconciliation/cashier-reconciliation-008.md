# Phê duyệt xử lý thừa thiếu quỹ có chứng cứ và người chịu trách nhiệm

> **Trọng tâm bài học:** Thiết kế quyết định rà soát chênh lệch điểm mô phỏng, gắn từng kết luận với mệnh đề được chứng cứ hỗ trợ và đúng phiên bản phiếu. **Nguyên tắc cốt lõi:** Chỉ phê duyệt bước kiểm tra có phạm vi, vai nhận hành động và điều kiện hoàn tất rõ ràng; chỉ đóng phiên bản sau khi kết quả đã được xác nhận, không suy ra trách nhiệm cá nhân từ chênh lệch.

> **Phạm vi bài học:** Đây là bài tập phân tích luồng rà soát chênh lệch trong lớp học. Cụm “thừa thiếu quỹ” trong tiêu đề chỉ được biểu diễn bằng **điểm mô phỏng không quy đổi**, không phải tiền, tài sản, khoản phải trả hay số liệu kế toán. “Người chịu trách nhiệm” được hiểu là **vai trò nhận hành động rà soát tiếp theo**, không phải người chịu trách nhiệm tài chính. Bài không xác định lỗi cá nhân, không phân bổ, chuyển giao hoặc thu hồi nghĩa vụ tài chính; không hướng dẫn vận hành quỹ, thanh toán, kế toán, chẩn đoán hay điều trị.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và phiếu rà soát trong gói dữ liệu hư cấu.
2. Tính chênh lệch điểm theo đúng phạm vi và quy tắc bài tập; tách phát hiện đã có chứng cứ khỏi giả thuyết còn thiếu dữ kiện.
3. Lập quyết định nêu rõ phiên bản đã xét, lý do, vai nhận hành động, hạn và điều kiện hoàn tất.
4. Kiểm chứng các bước phê duyệt, xác nhận kết quả và đóng phiên bản bằng tiêu chí chấp nhận cụ thể.
5. Xử lý đúng phiên bản thay đổi, quyết định gửi lặp và chứng cứ mới sau đóng mà vẫn giữ lịch sử, không quy đổi điểm mô phỏng thành nghĩa vụ thật.

## 1. Bài toán nghiệp vụ cần phân tích

Trong mô hình lớp học về vận hành cơ sở y tế, một gói dữ liệu giả lập có thể trình bày cùng sự kiện ở hai góc nhìn khác nhau. Chẳng hạn, bảng tham chiếu của bài tập ghi 100 điểm, còn bảng quan sát ghi 112 điểm. Chênh lệch 12 điểm là tín hiệu cần rà soát **tính nhất quán của dữ liệu mô phỏng**, không chứng minh rằng ai đó đã gây mất mát hoặc phải thực hiện một nghĩa vụ tài chính.

Một quyết định phê duyệt có chất lượng phải trả lời được bốn câu hỏi:

1. Hai giá trị đang được so sánh có cùng phạm vi, phiên bản và quy tắc tính điểm của bài tập không?
2. Chứng cứ được phép dùng trong lớp học xác nhận được điều gì, và chưa xác nhận được điều gì?
3. Quyết định là yêu cầu bổ sung, đồng ý với một kết luận dữ liệu, hay cho phép thực hiện bước kiểm tra tiếp theo?
4. Vai trò nào nhận hành động tiếp theo, hạn rà soát là khi nào và điều kiện nào chứng minh hành động ấy hoàn tất?

“Đã có người phê duyệt” không đồng nghĩa với “đã giải thích được chênh lệch”. Tương tự, “đã gán người phụ trách” không biến một giả thuyết thành kết luận.

Mục đích của bài là thiết kế hồ sơ và luồng quyết định có thể kiểm chứng trong ứng dụng học tập. Kiến thức BA tổng quát không được trình bày lại; trọng tâm là quan hệ giữa các đối tượng nghiệp vụ y tế giả lập và các bước rà soát của tình huống.

## 2. Xác định đúng đối tượng trước khi so sánh

Một chênh lệch có thể bị diễn giải sai nếu coi mã lịch hẹn là mã lượt khám, hoặc coi phiên bản kết quả là một lần thực hiện dịch vụ mới.

| Đối tượng giả lập | Ý nghĩa trong bài tập | Điều không được tự suy ra |
|---|---|---|
| Hồ sơ người bệnh `PAT-DEMO-17` | Định danh một nhân vật hư cấu trong dữ liệu lớp học | Hai hồ sơ có thông tin gần giống chắc chắn là cùng người |
| Lịch hẹn `APT-DEMO-17A` | Một kế hoạch tiếp nhận được mô phỏng | Có lịch hẹn đồng nghĩa đã có lượt khám hoặc dịch vụ hoàn tất |
| Lượt khám `ENC-DEMO-17` | Một lần tương tác vận hành giả lập | Mọi lịch hẹn liên quan đều tạo thành các lượt khám riêng biệt |
| Chỉ định `ORD-DEMO-17` | Đối tượng dịch vụ được đề cập trong bài tập | Hai liên kết trỏ đến cùng chỉ định là hai lần thực hiện |
| Kết quả `RES-DEMO-17` | Một đối tượng kết quả giả lập có phiên bản | Phiên bản kết quả mới làm tăng số lượng chỉ định |
| Phiếu rà soát `REV-DEMO-A` | Hồ sơ xem xét một chênh lệch dữ liệu | Phiếu này là chứng từ thanh toán hoặc quyết định về nghĩa vụ tài chính |

Các mã trên chỉ là nhãn học tập, không liên kết tới hồ sơ thật. Bài không cần tên, thông tin liên hệ, tình trạng sức khỏe hoặc dữ liệu nhận diện của bất kỳ người thật nào.

### Những nhánh tình huống phải giữ tách biệt

- **Đặt trùng lịch:** Hai lịch hẹn xuất hiện trong dữ liệu không tự chứng minh có hai lượt khám hay hai chỉ định. Người học phải chỉ ra đúng quan hệ mà gói chứng cứ xác nhận.
- **Hồ sơ nghi trùng:** Không hợp nhất chỉ vì thấy hai nhãn gần giống. Trong bài tập, chỉ sử dụng phiên bản dữ liệu hợp nhất đã được giảng viên xác nhận để đối chiếu; giữ nguyên dấu vết các nhãn trước đó. Bài này không thực hiện hoặc hướng dẫn gộp hồ sơ thật.
- **Hủy dịch vụ sau sự kiện ghi nhận giả lập:** Đây là nhánh kiểm tra thứ tự sự kiện và cách hai góc nhìn biểu diễn trạng thái hủy. Điểm mô phỏng không đại diện số tiền, khoản hoàn lại hay phần bên nào phải chịu.
- **Điều chỉnh kết quả:** `RES-DEMO-17/v2` thay thế cách trình bày của `v1` nhưng không được mặc nhiên tính thành một dịch vụ bổ sung. Quan hệ phiên bản phải còn nhìn thấy trong hồ sơ học tập.

Không dùng một nhánh đã được xác nhận để suy diễn rằng các nhánh còn lại cũng đã được chứng minh.

## 3. Lập một phiếu rà soát có thể phê duyệt

Phiếu cần đủ dữ kiện để người thẩm tra hiểu đúng vấn đề mà không phải đoán từ một con số chênh lệch.

| Nhóm thông tin | Trường gợi ý trong ứng dụng học tập | Ý nghĩa kiểm chứng |
|---|---|---|
| Định danh | `review_id`, `scenario_id` | Không lẫn hai tình huống độc lập |
| Phạm vi so sánh | Tập đối tượng giả lập, phiên bản hai góc nhìn, mốc cắt dữ liệu của đề | Biết chính xác hai giá trị được tạo từ cùng phạm vi hay chưa |
| Quy tắc điểm | Mã quy tắc bài tập và đơn vị “điểm mô phỏng không quy đổi” | Không áp dụng ngầm công thức của bài khác |
| Giá trị đầu vào | Điểm tham chiếu, điểm quan sát | Có thể tính lại chênh lệch từ đề bài |
| Phát hiện | Mô tả sự khác nhau có thể quan sát được | Tách sự kiện đã biết khỏi giả thuyết |
| Chứng cứ | Danh sách mã tham chiếu mờ và phiên bản gói chứng cứ | Xác định đúng bộ chứng cứ lớp học được dùng |
| Giả thuyết | Điều đang nghi ngờ, trạng thái đã/chưa được hỗ trợ | Không biến nghi ngờ thành kết luận |
| Đề nghị | Bổ sung dữ kiện hoặc rà soát một quan hệ đối tượng cụ thể | Người phê duyệt biết mình đang xét điều gì |
| Quyết định | Loại quyết định, lý do, phiên bản phiếu được xét | Không phê duyệt một phiên bản khác với bản đã đọc |
| Hành động tiếp theo | Vai trò nhận việc, việc cần kiểm tra, hạn và điều kiện hoàn tất | Có đầu mối theo dõi, không quy trách nhiệm tài chính |
| Lịch sử | Các lần đổi trạng thái, quyết định, mở lại | Không mất những kết luận đã được thay thế |

Chênh lệch được định nghĩa riêng cho bài tập:

```text
Chênh lệch điểm = Điểm quan sát - Điểm tham chiếu

Dương: góc nhìn quan sát có nhiều điểm hơn góc nhìn tham chiếu.
Âm: góc nhìn quan sát có ít điểm hơn góc nhìn tham chiếu.
Bằng 0: hai tổng bằng nhau, chưa đủ chứng minh từng quan hệ dữ liệu đều đúng.
```

Không cộng gộp chênh lệch của hai tình huống độc lập. Một tình huống +12 điểm và một tình huống -7 điểm vẫn là hai phiếu cần được giải thích riêng, không phải một phiếu +5 điểm.

### Chứng cứ là tham chiếu mờ, không phải dữ liệu thật

Bài chỉ sử dụng các mã như `REF-7Q2`, `REF-M4K`, `REF-T8P`. Chúng là tham chiếu mờ tới bộ chứng cứ giả lập do giảng viên chuẩn bị. Không đính kèm nội dung chứng từ thật, ảnh, đường dẫn, vị trí lưu trữ, thông tin tài khoản hoặc chỉ dẫn tìm dữ liệu thật.

Mỗi gói bài tập công bố một số mệnh đề được phép sử dụng. Ví dụ, mệnh đề “hai liên kết đều trỏ đến cùng `ORD-DEMO-17`” có thể được gắn với `REF-M4K`. Mệnh đề này không tự xác nhận trạng thái hoàn thành, trạng thái hủy hay bất kỳ nghĩa vụ tài chính nào.

Một mã có mặt trong phiếu chưa đủ làm chứng cứ hợp lệ. Trong mô phỏng cần biết:

- Mã thuộc đúng tình huống và đúng phiên bản gói chứng cứ.
- Mệnh đề được công bố có liên quan trực tiếp đến kết luận cần xét.
- Có hay không một tham chiếu khác đưa ra thông tin mâu thuẫn.
- Phần nào vẫn chưa có dữ kiện trong đề bài.

Nếu thiếu chứng cứ, ghi “chưa đủ dữ kiện”. Không tự tạo thêm mệnh đề để làm cho kết luận khớp với tổng điểm.

## 4. Phân vai theo hành động, không theo quy kết

Phân vai dưới đây chỉ xác định quyền thao tác với **phiếu mô phỏng trong lớp học**, không mô tả quyền tiếp cận quỹ, tài sản hoặc hệ thống thật.

| Vai trò mô phỏng | Việc được giao | Ranh giới |
|---|---|---|
| Vai lập phiếu | Ghi nhận chênh lệch, liệt kê tham chiếu, tách giả thuyết khỏi phát hiện | Không tự phê duyệt đề nghị của mình |
| Vai thẩm tra | Kiểm tra phạm vi, phép tính, liên kết đối tượng và mức hỗ trợ của chứng cứ | Không bổ sung dữ kiện không có trong gói bài tập |
| Vai phê duyệt | Chọn quyết định có lý do trên đúng phiên bản phiếu | Không xác định ai có lỗi hoặc phải chịu nghĩa vụ tài chính |
| Vai nhận hành động tiếp theo | Thực hiện một việc rà soát cụ thể, báo kết quả theo điều kiện đã nêu | Không phải người bị quy trách nhiệm về chênh lệch |
| Giảng viên | Cung cấp hoặc xác nhận phiên bản gói bài tập kế tiếp | Không được dùng như lý do để bỏ qua dữ kiện còn thiếu |

Một vai trò có thể xuất hiện nhiều lần trong vòng đời phiếu, nhưng tại một hành động đang mở phải có **một vai trò đầu mối rõ ràng**. “Cả nhóm xử lý” không xác định được ai cần phản hồi ở vòng tiếp theo.

Ví dụ đúng:

> Vai thẩm tra nhận việc kiểm tra quan hệ giữa hai nhãn lịch hẹn và một mã chỉ định trong gói chứng cứ lớp học v2; phản hồi trước cuối vòng thảo luận kế tiếp bằng kết luận có dẫn mã tham chiếu.

Ví dụ không đạt:

> Người tạo sự kiện phải chịu chênh lệch vì tên vai trò xuất hiện trên dòng dữ liệu.

Dòng dữ liệu chỉ cho biết một quan hệ trong mô phỏng. Nó không xác định lỗi, động cơ, nghĩa vụ hay biện pháp đối với cá nhân.

## 5. Tách kết luận dữ liệu, quyết định và kết quả thực hiện

Ba nội dung này không thể thay thế cho nhau:

| Nội dung | Câu hỏi cần trả lời | Ví dụ giới hạn trong lớp học |
|---|---|---|
| Kết luận dữ liệu | Gói chứng cứ xác nhận điều gì? | Hai liên kết trong phiên bản v1 cùng trỏ tới một chỉ định giả lập |
| Quyết định | Cho phép bước rà soát nào tiếp tục, hoặc cần bổ sung gì? | Đồng ý kiểm tra lại tính nhất quán trên gói bài tập v2 |
| Kết quả thực hiện | Bước kiểm tra được giao đã hoàn tất ra sao? | Vai nhận việc đã kiểm tra đủ các quan hệ theo điều kiện và ghi nhận kết quả |

Một phiếu có thể có kết luận bước đầu hợp lý nhưng chưa được phê duyệt vì phiên bản chứng cứ không khớp. Một quyết định có thể đã được phê duyệt nhưng hành động tiếp theo vẫn chưa hoàn tất. Vì vậy, ứng dụng không nên chỉ có một ô “đã xử lý” cho cả ba ý nghĩa.

### Các loại quyết định phù hợp với mô phỏng

1. **Yêu cầu bổ sung:** Nêu cụ thể dữ kiện nào còn thiếu và vai trò nào nhận việc rà soát tiếp.
2. **Không chấp thuận đề nghị hiện tại:** Nêu điểm không được chứng cứ hỗ trợ. Giữ nguyên lịch sử đề nghị, không quy lỗi cho vai lập phiếu.
3. **Chấp thuận bước rà soát tiếp theo:** Nêu đúng phạm vi kiểm tra được chấp thuận và điều kiện cần đạt.
4. **Xác nhận kết quả kiểm tra:** Chỉ thực hiện sau khi có kết quả hành động và người thẩm tra đã đối chiếu các điều kiện của bài tập.

Không có quyết định nào trong bài có hiệu lực thay đổi tiền, khoản phải trả, số liệu kế toán hoặc quyền lợi của người thật.

## 6. Luồng trạng thái có điều kiện rõ ràng

```mermaid
flowchart TD
    A[Nháp phiếu mô phỏng] --> B[Chờ thẩm tra]
    B --> C{Dữ kiện đủ và cùng phiên bản?}
    C -- Chưa --> D[Cần bổ sung]
    D --> E[Phiên bản phiếu mới]
    E --> B
    C -- Có --> F[Chờ phê duyệt đề nghị]
    F --> G{Quyết định}
    G -- Chưa chấp thuận --> D
    G -- Chấp thuận bước rà soát --> H[Đang rà soát theo quyết định]
    H --> I[Chờ xác nhận kết quả]
    I --> J{Đạt điều kiện đóng?}
    J -- Chưa --> D
    J -- Có --> K[Đã đóng phiên bản rà soát]
    K --> L{Có chứng cứ mới liên quan?}
    L -- Có --> M[Mở lại với phiên bản mới]
    M --> B
```

### Điều kiện của từng lần chuyển quan trọng

- **Nháp → Chờ thẩm tra:** Có tình huống, hai giá trị đầu vào, quy tắc điểm, phạm vi và ít nhất một phát hiện mô tả được. Nếu đề chưa cung cấp chứng cứ, phiếu phải nêu rõ điều đó, không giả vờ đã đủ.
- **Chờ thẩm tra → Chờ phê duyệt:** Phép tính kiểm tra được; các mệnh đề dùng để hỗ trợ đề nghị đều có tham chiếu hợp lệ; phần chưa biết được nêu riêng.
- **Chờ phê duyệt → Đang rà soát:** Có quyết định, lý do, phiên bản phiếu và chứng cứ đã xét, vai nhận hành động, hạn và điều kiện hoàn tất.
- **Đang rà soát → Chờ xác nhận kết quả:** Vai nhận việc đã nộp kết quả đúng hành động được giao, không chỉ ghi “xong”.
- **Chờ xác nhận kết quả → Đã đóng:** Đã giải thích được chênh lệch trong phạm vi đề, xác nhận kết quả kiểm tra và không còn hành động bắt buộc đang mở của phiên bản đó.
- **Đã đóng → Mở lại:** Có mệnh đề mới làm thay đổi kết luận hoặc cho thấy phạm vi so sánh cũ không còn phù hợp. Bản đóng cũ vẫn tồn tại trong lịch sử và không được coi là kết luận hiện hành.

Nếu phiếu hoặc gói chứng cứ đổi phiên bản trong khi chờ phê duyệt, quyết định chưa được dùng cho phiên bản mới. Phiếu phải được thẩm tra lại phần thay đổi. Gửi lại cùng một quyết định cho cùng phiên bản không tạo thêm một lần phê duyệt hoặc hành động trùng.

Việc quá hạn chỉ kích hoạt nhắc trạng thái hoặc yêu cầu phân công lại hành động rà soát trong lớp học. Quá hạn không chứng minh ai gây ra chênh lệch và không làm phát sinh nghĩa vụ tài chính.

## 7. Sản phẩm mẫu: tình huống A có tổng điểm quan sát lớn hơn tham chiếu

### 7.1. Dữ kiện đề bài

Tình huống độc lập `SCN-DEMO-A` dùng quy tắc `RULE-CLASS-A`. Tất cả các giá trị sau là điểm mô phỏng không quy đổi.

| Dữ kiện | Giá trị được đề bài cung cấp |
|---|---|
| Phiếu | `REV-DEMO-A`, phiên bản phiếu 1 |
| Góc nhìn tham chiếu v1 | 100 điểm |
| Góc nhìn quan sát v1 | 112 điểm |
| Chênh lệch | `112 - 100 = +12` điểm |
| Quan hệ đối tượng | `APT-DEMO-17A` và `APT-DEMO-17B` liên quan cùng `ENC-DEMO-17`; hai liên kết đang xét cùng trỏ tới `ORD-DEMO-17` |
| Mệnh đề được `REF-7Q2` hỗ trợ | Hai tổng điểm thuộc cùng phạm vi bài tập và cùng quy tắc điểm |
| Mệnh đề được `REF-M4K` hỗ trợ | Một liên kết tới `ORD-DEMO-17` bị biểu diễn lặp trong góc nhìn quan sát v1; phần biểu diễn lặp có trọng số 12 điểm theo đề |
| Mệnh đề chưa được cung cấp | Không có dữ kiện nào về lỗi của cá nhân hoặc nghĩa vụ tài chính; các nội dung này cũng nằm ngoài mục tiêu bài |

`REF-M4K` hỗ trợ một kết luận về biểu diễn liên kết trong bộ dữ liệu lớp học. Không được khái quát thành “mọi lịch hẹn trùng đều gây chênh lệch 12 điểm”.

### 7.2. Phiếu đề nghị và quyết định mẫu

Vai lập phiếu ghi phát hiện: “Góc nhìn quan sát v1 có một biểu diễn lặp được gói chứng cứ xác nhận; trọng số của biểu diễn này bằng chênh lệch đang thấy”.

Đề nghị không phải sửa một số tổng cho bằng nhau. Đề nghị là: **kiểm tra lại tính nhất quán của quan hệ đối tượng và tổng điểm trên gói dữ liệu lớp học v2 do giảng viên cung cấp**, đồng thời giữ nguyên hai góc nhìn v1 trong lịch sử phiếu.

Vai thẩm tra xác nhận phép tính và kiểm tra rằng hai tham chiếu hỗ trợ đúng các mệnh đề đã nêu. Vai phê duyệt đưa ra quyết định:

| Thành phần quyết định | Nội dung mẫu |
|---|---|
| Phiên bản được xét | Phiếu 1, gói chứng cứ 1 |
| Quyết định | Chấp thuận bước rà soát trên gói bài tập v2 |
| Lý do | Phạm vi thống nhất; chứng cứ mô phỏng xác nhận một biểu diễn lặp có trọng số 12 điểm |
| Vai nhận hành động | Vai thẩm tra tiếp theo |
| Hành động | Đối chiếu số liên kết hợp lệ của chỉ định và hai tổng điểm trong v2, kiểm tra quan hệ với các nhãn lịch hẹn |
| Hạn rà soát | Trước cuối vòng thảo luận kế tiếp |
| Điều kiện hoàn tất | Có kết quả đối chiếu trên v2, có tham chiếu hỗ trợ, không còn biểu diễn lặp và không phát sinh quan hệ thiếu |

Vai nhận hành động chịu trách nhiệm phản hồi bước kiểm tra đã giao. Vai này không chịu trách nhiệm tài chính về 12 điểm và không bị coi là nguyên nhân của phát hiện.

### 7.3. Kết quả kiểm tra và đóng phiên bản

Đề bài tiếp tục cung cấp gói v2 cùng tham chiếu `REF-T8P`:

- Góc nhìn tham chiếu v2: 100 điểm.
- Góc nhìn quan sát v2: 100 điểm.
- `REF-T8P` xác nhận chỉ còn một biểu diễn hợp lệ cho quan hệ đang xét và không thiếu liên kết trong phạm vi tình huống.
- Các nhãn cũ và phiên bản v1 vẫn được tham chiếu từ phiếu; không xóa dấu vết của phát hiện ban đầu.

Vai nhận việc ghi kết quả `100 - 100 = 0` điểm và dẫn `REF-T8P`. Vai xác nhận kết quả kiểm tra đủ cả **tổng điểm** lẫn **quan hệ đối tượng**. Sau đó mới đóng phiên bản rà soát.

Nếu chỉ có hai tổng bằng nhau mà không có mệnh đề xác nhận quan hệ đối tượng, hồ sơ chưa đủ điều kiện đóng. Hai sai lệch ngược chiều trong cùng tập dữ liệu vẫn có thể cho một tổng bằng nhau.

### 7.4. Tiêu chí chấp nhận và lựa chọn thiết kế

Bộ phiếu ở mục 7.1–7.3 là đầu ra đầu-cuối: phát hiện, thẩm tra, quyết định, giao kiểm tra, báo kết quả, xác nhận và đóng. Các tiêu chí sau nghiệm thu hành vi ứng dụng lớp học, không áp dụng trên hệ thống thật.

| Mã | Given: dữ kiện đã có | When: hành động mô phỏng | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-A1 | Phiếu 1 và gói chứng cứ 1 đã thẩm tra theo `REF-7Q2`, `REF-M4K` | Vai phê duyệt chấp thuận bước rà soát | Lưu phiên bản, lý do, vai nhận, hành động, hạn và điều kiện ở mục 7.2; chưa đóng phiếu |
| AC-A2 | Quyết định đó đã được ghi nhận | Cùng quyết định cho cùng phiên bản được gửi lại | Không tạo thêm quyết định hoặc hành động đang mở; ghi nhận gửi lặp không thay đổi kết quả |
| AC-A3 | Gói v2 có hai tổng 100 điểm và `REF-T8P` xác nhận đủ quan hệ hợp lệ | Kết quả được báo rồi đối chiếu điều kiện | Ghi 0 điểm, dẫn tham chiếu v2, xác nhận và đóng phiên bản; giữ lịch sử v1 |
| AC-A4 | Chỉ có hai tổng v2 bằng nhau, chưa có mệnh đề về quan hệ | Nhóm đề nghị đóng | Chưa đóng; nêu thiếu xác nhận tập quan hệ và giao bước bổ sung, không đoán từ tổng |
| AC-A5 | Phiếu hoặc gói chứng cứ đổi sau thẩm tra | Có yêu cầu dùng xác nhận cũ cho bản mới | Không dùng lại xác nhận cũ cho phần thay đổi; đưa phần đó trở lại thẩm tra đúng phiên bản |

**Ba điểm phân tích thiết kế:**

1. **Gắn quyết định vào phiên bản:** Kết luận chỉ có cơ sở trên dữ kiện đã xét. Lưu cả phiên bản phiếu và gói chứng cứ giúp chặn phê duyệt lệch dữ kiện ở AC-A5.
2. **Tách giao việc, thực hiện và xác nhận:** Vai nhận hành động chỉ là đầu mối phản hồi bước rà soát. AC-A1 chưa cho đóng; AC-A3 cần kết quả và xác nhận riêng, không tạo suy diễn về lỗi hoặc nghĩa vụ của vai đó.
3. **Kiểm tra tổng và quan hệ, không ghi đè lịch sử:** Hai sai lệch đối nghịch có thể cho cùng tổng. Vì vậy AC-A3 cần `REF-T8P` còn AC-A4 giữ việc mở; v1 được bảo toàn để giải thích vì sao kết luận đổi.

Nhánh ngoại lệ AC-A4 chỉ yêu cầu thêm mệnh đề của lớp học. Mã chứng cứ vẫn là tham chiếu mờ; không truy tìm hoặc đính kèm dữ liệu người thật.

## 8. Tình huống B: thiếu dữ kiện về trạng thái hủy

`SCN-DEMO-B` là tình huống khác, không cộng dồn với A. Hai góc nhìn được đề bài cho sẵn cùng phạm vi: tham chiếu 70 điểm, quan sát 63 điểm; chênh lệch `63 - 70 = -7` điểm.

Gói chứng cứ lớp học chỉ cung cấp `REF-K9L`, xác nhận có một chỉ định giả lập được gắn nhãn hủy sau một sự kiện ghi nhận giả lập. Gói hiện tại **không xác nhận** cách trạng thái hủy được phản ánh trong cả hai góc nhìn, cũng chưa xác nhận trọng số của sự kiện liên quan trong quy tắc tính điểm.

Do đó:

- Phát hiện chắc chắn: hai tổng khác nhau 7 điểm và có một nhãn hủy trong phạm vi tình huống.
- Giả thuyết chưa được chứng minh: nhãn hủy là nguyên nhân duy nhất của chênh lệch 7 điểm.
- Quyết định phù hợp: **yêu cầu bổ sung dữ kiện của bài tập**, không chấp thuận một kết luận nguyên nhân.
- Vai nhận hành động tiếp theo: vai thẩm tra, kiểm tra gói mệnh đề bổ sung do giảng viên cung cấp ở vòng học kế tiếp.
- Điều kiện để xét lại: đề cung cấp mệnh đề về cách biểu diễn trạng thái hủy ở cả hai góc nhìn và quy tắc điểm liên quan.

Phiếu B ở trạng thái “Cần bổ sung”. Không ghi “đã xử lý” vì đã có người nhận việc. Không suy ra khoản hoàn lại, phần bất kỳ bên nào phải chịu hay tác động tới người thật từ nhãn hủy trong bài tập.

## 9. Các tình huống ngoại lệ khi phê duyệt

| Ngoại lệ trong lớp học | Cách mô hình hóa đúng | Điều không được làm |
|---|---|---|
| Mã tham chiếu không thuộc gói hiện hành | Đánh dấu chưa kiểm chứng, yêu cầu đúng phiên bản mệnh đề | Dùng kết luận từ trí nhớ của nhóm |
| Hai tham chiếu hỗ trợ các mệnh đề mâu thuẫn | Giữ cả hai trong lịch sử, nêu chính xác điểm mâu thuẫn và giao việc làm rõ | Chọn mệnh đề khiến tổng dễ khớp hơn |
| Phiếu bị thay đổi sau lần thẩm tra | Tạo phiên bản phiếu mới và thẩm tra lại phần thay đổi | Giữ chữ “đã thẩm tra” như thể không có thay đổi |
| Người phê duyệt phát hiện sai đối tượng | Trả về với lý do phân biệt lịch hẹn, lượt khám, chỉ định hoặc kết quả | Đổi mã đối tượng tùy ý để hợp thức hóa đề nghị |
| Hành động được giao quá rộng | Viết lại thành một kiểm tra có đầu vào và điều kiện hoàn tất cụ thể | Giao “xử lý toàn bộ vấn đề” mà không có phạm vi |
| Vai nhận việc không tiếp tục vòng học | Phân công lại hành động, lưu lịch sử vai nhận cũ và mới | Chuyển giao một nghĩa vụ tài chính tưởng tượng |
| Có kết quả phiên bản mới | Kiểm tra quan hệ thay thế giữa các phiên bản theo dữ kiện đề | Tự đếm thêm một chỉ định vì kết quả có v2 |
| Có bộ dữ liệu hợp nhất hồ sơ giả lập mới | Chỉ dùng bộ đã được giảng viên xác nhận, giữ quan hệ nhãn cũ và mới | Tự hợp nhất hồ sơ từ dấu hiệu giống nhau |
| Gửi lại quyết định do thao tác lặp | Nhận diện cùng phiếu, cùng phiên bản, cùng quyết định để không tạo việc trùng | Tạo hai hành động đang mở cho cùng một quyết định |
| Chứng cứ mới xuất hiện sau đóng | Mở phiên bản rà soát mới có liên hệ với lần đóng cũ | Âm thầm thay lý do của quyết định đã đóng |

## 10. Ghi lịch sử đủ để hiểu quyết định

Lịch sử của ứng dụng học tập cần cho biết sự thay đổi về **nhận định và hành động**, không phải để tạo danh sách quy lỗi.

Ví dụ chuỗi sự kiện của tình huống A:

```text
E1 | Phiếu 1 được tạo: phát hiện +12 điểm mô phỏng.
E2 | Phiếu 1 được thẩm tra với REF-7Q2 và REF-M4K.
E3 | Chấp thuận một bước rà soát trên gói bài tập v2.
E4 | Vai thẩm tra tiếp theo nhận hành động và điều kiện hoàn tất.
E5 | Kết quả kiểm tra v2 được ghi nhận với REF-T8P.
E6 | Xác nhận đủ điều kiện, đóng phiên bản rà soát.
```

Mỗi sự kiện gắn với phiên bản phiếu, thứ tự sự kiện, vai trò mô phỏng và mã quyết định hoặc hành động liên quan. Khi một kết luận bị thay thế, ghi sự kiện mới cùng lý do; không sửa quá khứ thành một câu chuyện chưa từng có chênh lệch.

Dòng lịch sử không chứa thông tin nhận diện người thật, chi tiết chứng từ thật hoặc thông tin của hệ thống thật. Ứng dụng lớp học chỉ cần thể hiện vai trò nào được ghi đề nghị, ghi thẩm tra hoặc ghi quyết định trên phiếu mô phỏng.

## Lỗi thường gặp và cách sửa

### Chỉ tìm một người để gắn tên vào chênh lệch

Cách này bỏ qua câu hỏi quan trọng hơn: đang thiếu kiểm tra nào để giải thích dữ liệu? Cách sửa là viết hành động trước, rồi gán vai trò có nhiệm vụ thực hiện hành động đó. Nhãn “chịu trách nhiệm” trong bài luôn là trách nhiệm phản hồi công việc rà soát.

### Dùng con số bằng nhau làm bằng chứng duy nhất

Tổng bằng nhau có thể che việc đếm thiếu một đối tượng và đếm lặp đối tượng khác. Cách sửa là kiểm tra cả tổng điểm, tập quan hệ đối tượng và điều kiện của gói bài tập.

### Ghi một tham chiếu cho mọi kết luận

Tham chiếu xác nhận liên kết không tự xác nhận trạng thái hủy hay phiên bản kết quả. Cách sửa là lập quan hệ rõ giữa từng mệnh đề và tham chiếu hỗ trợ nó; ghi phần chưa có chứng cứ.

### Đóng phiếu ngay sau khi phê duyệt

Phê duyệt một bước kiểm tra chưa chứng minh bước đó đã diễn ra. Cách sửa là tách “được chấp thuận”, “đã báo kết quả” và “đã xác nhận kết quả” thành các trạng thái khác nhau.

### Biến điểm mô phỏng thành nghĩa vụ thật

Điểm trong bài chỉ để luyện phát hiện khác biệt giữa hai góc nhìn. Không quy đổi điểm ra tiền, không tính phần bên nào phải chịu, không xây dựng yêu cầu thanh toán hoặc biện pháp với cá nhân từ bài tập này. Hệ quả của việc quy đổi là làm sai đơn vị và biến vai nhận việc thành đối tượng bị quy kết. Cách sửa cụ thể: thay nhãn “bên chịu phần chênh lệch” bằng “vai nhận bước rà soát”, giữ đơn vị điểm mô phỏng không quy đổi và điều kiện phản hồi.

## Bài thực hành

Bốn bài dưới đây độc lập; không lấy mệnh đề hoặc điểm của bài này để điền vào bài khác. Mọi mã chứng cứ đều là tham chiếu mờ của lớp học.

### Bài 1. Lập phát hiện theo đúng phạm vi

**Đầu vào:** `SCN-DEMO-C` có phiếu `REV-DEMO-C/1`, hai góc nhìn v1 cùng quy tắc `RULE-CLASS-C`: tham chiếu 48 điểm, quan sát 52 điểm. `REF-C6X` chỉ xác nhận hai tổng cùng phạm vi và quy tắc. Chưa có mệnh đề giải thích chênh lệch.

**Đầu ra:** Ghi phép tính, một phát hiện chắc chắn, một kết luận chưa được phép đưa ra và đề nghị bước rà soát tiếp theo có một vai đầu mối, hạn và điều kiện phản hồi. Không gán trọng số cho liên kết khi đề chưa cho.

### Bài 2. Quyết định khi thiếu dữ kiện về nhãn hủy

Dùng tình huống B ở trên, không lấy dữ kiện từ A để bổ sung cho B.

1. Viết một phát hiện chỉ gồm điều đề đã xác nhận và một giả thuyết chưa được xác nhận.
2. Lập quyết định yêu cầu bổ sung, nêu đúng dữ kiện còn thiếu, một vai nhận hành động và điều kiện để được trình lại.
3. Giả sử gói bài tập thay đổi sau khi phiếu đã được thẩm tra nhưng chưa phê duyệt. Mô tả phiên bản nào cần được xét lại và vì sao.
4. Một nhóm đề nghị đóng B vì đã phân công người phụ trách. Hãy chỉ ra điều kiện còn thiếu mà không quy lỗi cho bất kỳ vai trò nào.
5. Một nhóm khác lấy +12 của A bù với -7 của B. Hãy giải thích vì sao cách này làm mất phạm vi kiểm chứng.

### Bài 3. Chặn phê duyệt lệch phiên bản và gửi lặp

**Đầu vào:** Tình huống độc lập `SCN-DEMO-D` có hai tổng 60 điểm cùng phạm vi theo `REF-D3N` của gói 1. Phiếu `REV-DEMO-D/1` đã thẩm tra, đang chờ phê duyệt, chưa có quyết định. Gói 2 do giảng viên cung cấp thay đổi mệnh đề về hai lịch hẹn liên quan một lượt khám; nhóm lập phiếu 2 phản ánh thay đổi nhưng chưa thẩm tra gói 2. Sau khi phần thay đổi của phiếu 2 được thẩm tra đầy đủ, vai phê duyệt chấp thuận một bước rà soát với mã `DEC-DEMO-D2`. Cùng yêu cầu ghi quyết định này được gửi lần thứ hai.

**Đầu ra:** Viết ba quy tắc xử lý: yêu cầu phê duyệt phiếu 2 bằng thẩm tra cũ; điều kiện trình lại phiếu 2; lần gửi lặp `DEC-DEMO-D2`. Nêu sự kiện lịch sử cần giữ ở từng bước. Không suy ra nguyên nhân từ việc có hai lịch hẹn.

### Bài 4. Mở lại vì mệnh đề mới về phiên bản kết quả

**Đầu vào:** Tình huống độc lập `SCN-DEMO-E` có phiếu `REV-DEMO-E/1` đã đóng: hai tổng 80 điểm, tập quan hệ hợp lệ theo `REF-E4Z` trong gói 1, không còn hành động bắt buộc. Gói 2 do giảng viên cung cấp có `REF-E8R`, xác nhận `RES-DEMO-E/v2` thay thế `v1`, cùng trỏ đến một `ORD-DEMO-E`; một góc nhìn trong gói 2 còn đánh dấu v1 là hiện hành. Đề chưa cung cấp hai tổng của gói 2.

**Đầu ra:** Lập phiếu mở lại gồm phiên bản mới, lý do, phát hiện được hỗ trợ, phần chưa biết, vai nhận bước tiếp theo, hành động, hạn và điều kiện hoàn tất. Viết một tiêu chí Given–When–Then ngăn việc coi kết quả v2 là chỉ định mới. Không sửa bản đóng trên gói 1 thành kết luận trên gói 2.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** `52 - 48 = +4` điểm mô phỏng không quy đổi. Phát hiện: góc nhìn quan sát cao hơn 4 điểm trong cùng phạm vi; `REF-C6X` hỗ trợ khả năng so sánh. Chưa thể kết luận biểu diễn lặp hoặc xác định một vai trò gây chênh lệch vì chưa có mệnh đề đó. Giao vai thẩm tra rà soát gói mệnh đề bổ sung về tập quan hệ trước cuối vòng học kế tiếp; điều kiện phản hồi là nêu mệnh đề được hỗ trợ, phần còn thiếu và tham chiếu đúng phiên bản. Chưa đóng vì chưa giải thích chênh lệch.

**Bài 2:**

1. Phát hiện: `63 - 70 = -7` điểm và có nhãn hủy theo `REF-K9L`. Giả thuyết: nhãn hủy giải thích toàn bộ -7 điểm. Giả thuyết chưa được hỗ trợ vì thiếu cách biểu diễn trạng thái và trọng số.
2. Yêu cầu bổ sung mệnh đề về cách hai góc nhìn phản ánh nhãn hủy và quy tắc điểm; giao vai thẩm tra rà soát gói do giảng viên cung cấp trước cuối vòng học kế tiếp. Trình lại khi có tham chiếu đúng phiên bản cho dữ kiện cần thiết và tách riêng phần chưa biết; không ghi nguyên nhân như đã xác nhận.
3. Xét lại phiên bản phiếu phản ánh gói mới, gắn phiên bản gói mới; giữ thẩm tra cũ cho bản cũ. Dữ kiện thay đổi có thể làm đổi kết luận nên phần thay đổi phải được thẩm tra lại.
4. Còn thiếu mệnh đề giải thích, kết quả rà soát, xác nhận điều kiện và việc kết thúc các hành động bắt buộc. Gán vai chỉ xác định đầu mối, không chứng minh kiểm tra hoàn tất.
5. A và B có phạm vi, quy tắc và chứng cứ độc lập. Bù điểm làm mất hai câu hỏi kiểm chứng riêng; giữ +12 ở A và -7 ở B, không lập kết luận +5 cho cả hai.

**Gợi ý tự đối chiếu:** Chênh lệch B là -7 điểm; nguyên nhân vẫn chưa xác định. Quyết định cần yêu cầu mệnh đề về trạng thái hủy trong hai góc nhìn và trọng số theo quy tắc bài tập. Vai nhận việc chỉ chịu trách nhiệm kiểm tra dữ kiện bổ sung. Phiếu chỉ được trình lại sau khi có đủ dữ kiện để thẩm tra đúng phiên bản, không phải sau khi có một tên vai trò trong ô phân công.

**Bài 3:** (1) Không phê duyệt phiếu 2 bằng thẩm tra phiếu 1/gói 1; ghi sự kiện nhận gói 2 và lý do cần xét lại phần thay đổi. (2) Trình phiếu 2 sau khi thẩm tra phần thay đổi với gói 2, nêu phạm vi, phát hiện và phần chưa biết; lưu liên hệ bản 1. (3) Gửi lặp cùng `DEC-DEMO-D2` cho cùng phiếu 2 chỉ trả kết quả đã có, không tạo quyết định hoặc hành động đang mở thứ hai; ghi nhận gửi lặp không thay đổi quyết định. Hai tổng cùng 60 không thay thế kiểm tra quan hệ vì tập quan hệ khác nhau vẫn có thể cho cùng tổng.

**Bài 4:** Tạo `REV-DEMO-E/2` liên hệ bản 1, trạng thái cần thẩm tra; lý do: gói 2 làm thay đổi kết luận về nhãn hiện hành. Phát hiện: một góc nhìn còn dùng nhãn v1 trong khi v2 thay thế v1 theo `REF-E8R`. Chưa biết hai tổng/chênh lệch gói 2, không mang số 0 từ gói 1 sang. Giao vai thẩm tra kiểm tra nhãn hiện hành, tập liên kết tới `ORD-DEMO-E` và hai tổng khi giảng viên cung cấp, trước cuối vòng học kế tiếp. Hoàn tất bước này khi báo kết quả có tham chiếu cho từng điều kiện hoặc nêu rõ phần thiếu; chỉ đóng sau khi đủ dữ kiện và xác nhận kết quả, không còn hành động bắt buộc. Given v2 thay thế v1 cùng một chỉ định, When rà soát số chỉ định, Then giữ một `ORD-DEMO-E` và quan hệ phiên bản kết quả, không tạo chỉ định thứ hai. Giữ nguyên bản đóng 1 vì bản đó phản ánh gói 1, không phải gói 2.

</details>

## Câu hỏi tự kiểm tra

1. Mã tham chiếu có mặt trong phiếu có đủ hỗ trợ mọi kết luận trên phiếu không? Vì sao?
2. Vì sao “đã được phê duyệt” khác với “đã đóng phiên bản rà soát”?
3. Vai nhận hành động tiếp theo thể hiện điều gì và không thể hiện điều gì về chênh lệch?
4. Nếu tổng điểm bằng nhau nhưng chưa kiểm tra quan hệ đối tượng, điều gì còn thiếu để đóng?
5. Vì sao phiên bản kết quả mới không tự làm tăng số lượng chỉ định?
6. Hạn rà soát đã qua mà chưa có kết quả thì ứng dụng lớp học nên thay đổi điều gì và không được suy diễn điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Phải đối chiếu mệnh đề được công bố, tình huống và phiên bản gói. Tham chiếu về liên kết không tự xác nhận trạng thái hủy hay nguyên nhân.
2. Phê duyệt cho phép một bước rà soát. Đóng đòi hỏi kết quả đã báo, xác nhận đúng điều kiện và không còn hành động bắt buộc; không thể dùng chung một trạng thái.
3. Vai đó là đầu mối phản hồi công việc kiểm tra, không xác định người gây chênh lệch hoặc nghĩa vụ. Dữ kiện lớp học chỉ hỗ trợ mệnh đề về quan hệ mô phỏng.
4. Thiếu xác nhận tập quan hệ hợp lệ và không có quan hệ thiếu/lặp trong phạm vi. Hai sai lệch ngược chiều có thể cho cùng tổng nên tổng không thay thế được điều kiện này.
5. Kết quả và chỉ định là hai đối tượng khác nhau. Phải xét liên kết và quan hệ thay thế theo đề; nhiều phiên bản kết quả có thể vẫn tham chiếu cùng một chỉ định.
6. Ghi nhận quá hạn, nhắc trạng thái hoặc phân công lại bước rà soát và giữ lịch sử vai cũ/mới. Quá hạn không cung cấp chứng cứ về nguyên nhân, lỗi hoặc nghĩa vụ từ chênh lệch.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ dùng điểm mô phỏng không quy đổi, không có công thức quy đổi thành tiền hoặc nghĩa vụ.
- [ ] Mỗi phiếu gắn một tình huống, phạm vi, phiên bản hai góc nhìn và quy tắc điểm; không bù điểm giữa các tình huống.
- [ ] Phân biệt hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả và phiếu; không đếm kết quả v2 thành chỉ định mới.
- [ ] Tính lại được chênh lệch từ đầu vào, tách phép tính khỏi kết luận nguyên nhân.
- [ ] Từng kết luận có mã chứng cứ mờ, phiên bản và mệnh đề hỗ trợ; nêu riêng phần thiếu/mâu thuẫn.
- [ ] Vai lập phiếu không tự phê duyệt đề nghị; quyền thao tác chỉ trên phiếu mô phỏng, không quy kết vai nhận việc.
- [ ] Quyết định đủ lý do, phiên bản, một vai nhận hành động, hạn và điều kiện hoàn tất cụ thể.
- [ ] Phần dữ kiện thay đổi được thẩm tra lại; gửi lặp cùng quyết định không tạo việc trùng.
- [ ] Tách chấp thuận, nộp kết quả và xác nhận; chỉ đóng khi đủ tổng, quan hệ và không còn hành động bắt buộc.
- [ ] Chứng cứ mới sau đóng tạo phiên bản mới có liên hệ bản cũ, không âm thầm sửa lịch sử.
- [ ] Không có dữ liệu/chứng từ người thật, chỉ dẫn tìm dữ liệu thật, quy lỗi hoặc hướng dẫn tài chính, pháp lý hay lâm sàng.
- [ ] Bốn bài thực hành và sáu câu hỏi có đáp án khớp, ẩn trong thẻ chi tiết; liên kết nguồn chính thức ở cuối bài truy cập được.


## Kết luận

Phê duyệt xử lý chênh lệch trong bài học này là một chuỗi quyết định về **dữ liệu mô phỏng và hành động rà soát**. Chứng cứ phải hỗ trợ đúng mệnh đề; quyết định phải gắn đúng phiên bản; hành động phải có đầu mối và điều kiện hoàn tất; đóng phiếu phải dựa trên kết quả đã được xác nhận. Không bước nào xác định lỗi cá nhân, nghĩa vụ tài chính hay cách xử lý tiền và hệ thống thật.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng đối chiếu khái niệm công việc, đối tượng và lịch sử trong dữ liệu y tế. Phiếu, trạng thái và tiêu chí lớp học là thiết kế minh họa, không phải ánh xạ bắt buộc hoặc tuyên bố tuân thủ FHIR; không dùng nguồn làm căn cứ quy kết cá nhân hay quyết định nghĩa vụ thật.

1. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): Tra cứu hoạt động, đầu vào/đầu ra và trạng thái hoàn tất để phân biệt giao việc với đã thực hiện và đã có kết quả.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu ngữ cảnh tạo hoặc sửa một phiên bản dữ liệu, quan hệ với thực thể và tác nhân; đối chiếu nhu cầu giữ nguồn gốc phiên bản phiếu.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu bản ghi sự kiện và khác biệt với Provenance; đối chiếu việc giữ dấu vết hành động, không xem lịch sử là kết luận lỗi.
4. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): Tra cứu ranh giới giữa yêu cầu dịch vụ, công việc và kết quả liên quan; chỉ dùng phần mô hình đối tượng, không suy diễn nội dung lâm sàng.
