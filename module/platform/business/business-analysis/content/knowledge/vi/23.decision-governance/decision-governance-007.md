# Phân tích tác động khi chính sách hoặc nguồn dữ liệu thay đổi

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- mô tả chính xác điều gì thay đổi trong chính sách hoặc hợp đồng dữ liệu;
- truy từ nguồn thay đổi tới quyết định, quy trình, hệ thống, ca chấp nhận và chỉ số bị ảnh hưởng;
- phân biệt cần sửa, cần xác minh, chưa rõ và có căn cứ không bị ảnh hưởng;
- xác định nhóm hồ sơ có thể đổi kết quả và điều kiện chuyển tiếp còn phải được quyết định;
- đề xuất phạm vi kiểm thử, trách nhiệm và bằng chứng trước khi cho thay đổi có hiệu lực;
- trình bày giới hạn của ước lượng tác động và kế hoạch theo dõi sau thay đổi.

Một thay đổi nhỏ về câu chữ hoặc tên trường có thể gây tác động lớn. Ngược lại, một thay đổi lớn về cách tổ chức mô hình có thể giữ nguyên hành vi nghiệp vụ. BA cần đi từ ý nghĩa trước và sau, không đánh giá phạm vi chỉ bằng số dòng bảng hoặc số tệp phải sửa.

Các phương án thay đổi, mã định danh và cơ chế chuyển tiếp trong bài là giả lập hoặc đề xuất để học tập. Phân tích tác động không tự cho phép sửa chính sách, triển khai phần mềm hoặc định tuyến lại hồ sơ đang xử lý. Những hành động đó cần quyền và điều kiện được tổ chức xác lập.

## 2. Phân biệt thay đổi chính sách với thay đổi nguồn dữ liệu

### 2.1. Hai điểm bắt đầu khác nhau

| Loại thay đổi | Ví dụ giả lập | Câu hỏi tác động chính |
|---|---|---|
| Chính sách/nguồn quy tắc | đề xuất đổi ngưỡng chọn cấp duyệt | kết luận nghiệp vụ nào được phép đổi, cho ai và từ khi nào? |
| Cấu trúc dữ liệu | đổi tên trường, chia một trường thành hai | thành phần nào đọc trường cũ, ánh xạ nào phải sửa? |
| Ý nghĩa dữ liệu | trạng thái trước đây nghĩa “đã xác minh đủ”, nay nghĩa “đã tải tệp” | quy tắc nào đang suy ra một kết luận không còn đủ căn cứ? |
| Kiểu hoặc đơn vị | số tiền chuyển từ đồng sang nghìn đồng | giá trị sau chuẩn hóa có còn cùng ý nghĩa và độ chính xác không? |
| Độ đầy đủ/độ mới | bản đồng bộ có thể thiếu hồ sơ hoặc chậm hơn | quyết định nào phải chờ, xác minh hoặc báo dữ liệu chưa sẵn sàng? |
| Định danh và lịch sử | mã sự kiện đổi phạm vi duy nhất | chống trùng, đối soát và truy vết có còn đúng không? |
| Cách cung cấp | thay truy vấn đồng bộ bằng sự kiện API | thời điểm dữ liệu sẵn sàng, thứ tự và lỗi khôi phục thay đổi thế nào? |

Thay đổi nguồn dữ liệu không nhất thiết thay đổi chính sách. Nếu ý nghĩa đầu vào chuẩn hóa giữ nguyên, kết quả nghiệp vụ trên cùng dữ kiện nên giữ nguyên. Tuy nhiên, bộ ánh xạ, kiểm tra dữ liệu, xử lý lỗi và log có thể vẫn cần sửa.

Ngược lại, nguồn dữ liệu giữ nguyên tên trường không chứng minh hành vi giữ nguyên. `docsStatus = "FULL"` mà đổi nghĩa từ “đã xác minh đủ” sang “có ít nhất một tệp” là thay đổi ngữ nghĩa có thể làm phiếu chưa đủ chứng từ được chọn cấp.

### 2.2. Nguồn quy tắc và nguồn dữ liệu không cùng vai trò

Nguồn quy tắc trả lời vì sao phải áp dụng một điều kiện, ngưỡng hoặc kết quả. Nguồn dữ liệu cung cấp sự thật của một trường hợp để áp dụng quy tắc đó. Cần giữ riêng:

- ai có quyền giải thích hoặc thay chính sách;
- ai sở hữu định nghĩa và hợp đồng dữ liệu;
- ai thực hiện ánh xạ và cung cấp dữ liệu;
- ai sở hữu quyết định và điều phối phân tích;
- ai rà soát và xác nhận phần bị ảnh hưởng.

Người đổi một API không tự có quyền thay ngưỡng duyệt. Người duyệt chính sách cũng không thể chỉ nói “đổi nguồn” rồi bỏ qua độ đầy đủ và ý nghĩa của dữ liệu mới.

### 2.3. Phân tích trước khi thực hiện

Đầu ra mong muốn là một đánh giá có căn cứ: cần sửa gì, cần xác minh gì, ai xử lý, có những lựa chọn nào và điều kiện nào chưa được chốt. Nó giúp người có thẩm quyền quyết định cách hành động, thay vì chỉ có một danh sách tệp bị thay đổi.

IIBA mô tả truy vết như cách theo dõi quan hệ từ nhu cầu tới yêu cầu, thiết kế và thành phần giải pháp để nhận biết tác động liên quan. Xem [IIBA — Understanding Requirements and Designs](https://www.iiba.org/knowledgehub/the-business-analysis-standard/4-implementing-business-analysis/4-4-understanding-requirements-and-designs/). Đánh giá thay đổi cũng cần xem hệ quả của yêu cầu và thiết kế đề xuất, không chỉ khả năng sửa chúng. Xem phần Assess Requirement and Design Changes trong [The Business Analysis Standard](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf).

## 3. Chốt trạng thái hiện hành trước khi so sánh

### 3.1. Quy tắc hiện hành của tình huống giả lập

Trong bài, trạng thái hiện hành luôn là:

1. Trước tiên, số tiền phải là số nguyên dương theo đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng; giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng `20000000` thuộc giám đốc. Không làm tròn số tiền lẻ để biến một đầu vào sai thành hợp lệ. Chọn cấp không đồng nghĩa đã phê duyệt cuối cùng, đã chỉ định một cá nhân hoặc đã thanh toán.

Để phân tích dữ liệu thiếu, bài đề xuất thêm trạng thái chứng từ `UNKNOWN` hoặc `null`: cần xác minh và chưa chọn cấp. Đây là cách xử lý bổ sung cần được chuyên gia xác nhận khi áp dụng thực tế; không tự coi trạng thái chưa biết là đủ.

### 3.2. Ranh giới quyết định đề xuất

| Mã giả lập | Câu hỏi | Đầu ra chính | Điều kiện gọi |
|---|---|---|---|
| D1-AMOUNT | số tiền đã chuẩn hóa có hợp lệ không? | hợp lệ hoặc lý do không hợp lệ | đầu vào từ bước tiếp nhận |
| D2-DOCS | chứng từ đã đủ, thiếu hay chưa rõ? | đủ, trả bổ sung hoặc cần xác minh | số tiền đã hợp lệ |
| D3-LEVEL | phiếu đủ điều kiện thuộc cấp nào? | trưởng bộ phận hoặc giám đốc | số tiền hợp lệ và chứng từ đủ |

Một BKM giả lập K-LEVEL có thể chứa hàm chọn cấp theo số tiền. Nếu nhiều quyết định dùng chung hàm này, thay đổi hàm có thể tác động tới nhiều nơi gọi. Cần kiểm tra tham số, đơn vị, tiền đề và phiên bản của từng nơi gọi; không chỉ tìm tên bảng chính.

### 3.3. Hồ sơ hiện hành cần nhận diện được

Trước khi phân tích, ghi đủ các định danh liên quan:

```text
Nguồn quy tắc và phiên bản đang áp dụng:
Phạm vi loại phiếu, đơn vị, kênh:
Mô hình quyết định và các phụ thuộc:
Hợp đồng dữ liệu, ánh xạ và bộ danh mục:
Quy trình/hệ thống đang sử dụng kết quả:
Cách chọn phiên bản tại thời điểm đánh giá:
Bộ ca và kết quả được xác nhận:
Định nghĩa chỉ số và nguồn log:
Các vấn đề hoặc giới hạn đã biết:
```

Một tên tệp không đủ nếu nội dung có thể thay đổi mà không giữ phiên bản. Một sơ đồ chỉ mô tả hệ thống mục tiêu cũng không đủ để biết luồng đang chạy. Nếu thiếu bằng chứng hiện hành, ghi phần đó là chưa xác minh; không biến bản mô tả mong muốn thành sự thật vận hành.

## 4. Viết chênh lệch thay đổi bằng ngôn ngữ có thể kiểm tra

### 4.1. Mẫu mô tả thay đổi

```text
Mã thay đổi và người đề xuất:
Lý do, vấn đề cần giải quyết:
Loại thay đổi: chính sách / dữ liệu / cấu trúc / chất lượng / kết hợp
Trạng thái: đề xuất / đã duyệt, chưa hiệu lực / đang hiệu lực / khác
Trước: ý nghĩa và hành vi hiện hành
Sau: ý nghĩa và hành vi được đề xuất
Phạm vi: loại hồ sơ, đơn vị, kênh, thời kỳ
Điều giữ nguyên và các bất biến phải bảo vệ:
Nguồn, người có quyền xác nhận:
Mốc hiệu lực đề nghị và cách chọn mốc cho hồ sơ:
Giả định, câu hỏi mở, điều kiện chưa có bằng chứng:
```

Viết “nâng ngưỡng” chưa đủ. Cần biết ngưỡng nào, từ bao nhiêu tới bao nhiêu, biên được tính ra sao, thay đổi áp dụng cho phiếu mới hay cả phiếu đang xử lý và ai có quyền xác nhận.

### 4.2. Đề xuất P1: thay đổi ngưỡng để phân tích

**P1 chỉ là phương án giả lập chưa được phê duyệt:** xét đổi ngưỡng chọn giám đốc từ `20000000` sang `25000000` đồng. Nếu được chấp thuận trong một phạm vi cụ thể, logic dự kiến là dưới `25000000` thuộc trưởng bộ phận, từ `25000000` thuộc giám đốc.

Trong P1, các điều giữ nguyên để phân tích là: tiền phải nguyên dương; tiền được kiểm tra trước; thiếu chứng từ trả bổ sung trước chọn cấp; chưa biết chứng từ thì chưa được coi là đủ. Quy tắc hiện hành trong bài vẫn là ngưỡng `20000000`.

| Nhóm phiếu hợp lệ, đủ chứng từ | Hiện hành 20 triệu | P1 giả định 25 triệu | Có đổi cấp? |
|---|---|---|---|
| `amount < 20000000` | trưởng bộ phận | trưởng bộ phận | không |
| `20000000 <= amount < 25000000` | giám đốc | trưởng bộ phận | có |
| `amount >= 25000000` | giám đốc | giám đốc | không |

Bảng xác định miền có thể đổi kết quả, chưa cho biết có bao nhiêu phiếu trong miền đó và không chứng minh thời gian chờ sẽ giảm. Phiếu sai tiền hoặc thiếu chứng từ không được chuyển cấp chỉ vì thay ngưỡng.

### 4.3. Đề xuất S1: đổi nguồn tiền và chứng từ

S1 là một phương án nguồn dữ liệu giả lập, độc lập với P1:

| Thành phần | Nguồn cũ giả lập | Nguồn mới đề xuất | Điều cần phân tích |
|---|---|---|---|
| Số tiền | `amountVnd`: số theo đồng | `amountValue` và `currencyUnit` | quy tắc chuyển về đồng, độ chính xác và miền được nhận |
| Ví dụ đúng 20 triệu | `20000000` | `20000`, đơn vị `THOUSAND_VND` | phải chuẩn hóa thành `20000000`, không so trực tiếp `20000` với ngưỡng |
| Chứng từ | `FULL` nghĩa đã xác minh đủ | `UPLOADED` chỉ nghĩa đã tải tệp | không được ánh xạ `UPLOADED` thành `FULL` khi chưa có kết quả xác minh |
| Khả năng nhận dữ liệu | ảnh chụp đồng bộ đã xác định | bản cập nhật có thể đến chậm | cần trạng thái dữ liệu chưa sẵn sàng và quy tắc thời điểm đánh giá |

Giả định các đơn vị `VND`, `THOUSAND_VND` là mã hợp đồng đề xuất, không phải tiêu chuẩn bắt buộc của mọi API. Nếu chưa nhận diện được đơn vị, không đoán từ độ lớn số tiền. Nếu phép chuyển tạo ra số lẻ đồng hoặc vượt giới hạn xử lý, phải chặn và báo dữ liệu không hợp lệ theo hợp đồng; không làm tròn để đi tiếp.

S1 không có quyền đổi ngưỡng. Sau chuẩn hóa đúng, số tiền và trạng thái chứng từ tương đương phải cho kết quả theo quy tắc hiện hành. Nếu đồng thời xem P1 và S1, phân tích từng thay đổi riêng trước, rồi phân tích tổ hợp; không trộn hai nguyên nhân vào một báo cáo không thể giải thích.

## 5. Dựng mạng phụ thuộc và đi tới bên sử dụng cuối

### 5.1. Phụ thuộc trong và ngoài mô hình

DMN phân biệt phụ thuộc vào dữ liệu/đầu ra quyết định, phụ thuộc tri thức được gọi và phụ thuộc nguồn thẩm quyền. DRD giúp thấy cấu trúc quyết định nhưng một góc nhìn có thể chỉ hiển thị một phần mạng. Xem phần 6 của [OMG DMN 1.3](https://www.omg.org/spec/DMN/1.3/PDF).

Để phân tích tác động đầy đủ, cần bổ sung các quan hệ nằm ngoài DRD: form nhập, API, ánh xạ, tác vụ quy trình, danh mục người xử lý, thông báo, báo cáo và bộ ca. Một nút không xuất hiện trong sơ đồ không có nghĩa không bị ảnh hưởng.

Sơ đồ khái niệm sau là mạng truy vết đề xuất, không phải DRD hoặc BPMN thực thi đầy đủ:

```mermaid
flowchart LR
    P[Nguồn quy tắc] --> D3[D3 Chọn cấp]
    S[Nguồn dữ liệu] --> A[Ánh xạ và kiểm tra hợp đồng]
    A --> D1[D1 Kiểm tra tiền]
    D1 --> D2[D2 Kiểm tra chứng từ]
    D2 --> D3
    A --> D3
    K[K-LEVEL dùng lại] --> D3
    D3 --> R[Quy trình định tuyến]
    R --> U[Danh mục vai trò và người xử lý]
    R --> N[Thông báo và giao diện]
    R --> L[Log cấp lần đầu và mốc chờ]
    L --> M[Báo cáo chờ và sai cấp]
    P --> T[Bộ ca và chuẩn được xác nhận]
    D1 --> T
    D2 --> T
    D3 --> T
```

Mũi tên trong sơ đồ biểu thị liên hệ cần xét, không tự ấn định thứ tự thực thi của một engine. Thứ tự tiền → chứng từ → chọn cấp vẫn phải được thể hiện trong logic hoặc cơ chế gọi quyết định phù hợp.

### 5.2. Đi theo hai hướng

**Đi ngược về nguồn:** điều bị sửa dựa trên nguồn nào, người nào có quyền xác nhận, dữ liệu nào làm căn cứ? Cách này phát hiện một thay đổi chưa có thẩm quyền hoặc một trường không còn đúng nghĩa.

**Đi xuôi tới bên sử dụng:** ai đọc đầu ra, tạo hành động hoặc tổng hợp chỉ số từ nó? Tiếp tục cho đến khi có căn cứ kết luận hết quan hệ liên quan. Ví dụ D3 đổi cấp có thể làm đổi hàng đợi, thông báo và tập số liệu phân theo cấp, dù cấu trúc đầu ra không đổi.

Nếu K-LEVEL dùng chung ở một dịch vụ khác, cần thêm dịch vụ đó và đầu mối của nó vào phạm vi xác minh. Tìm quan hệ qua đăng ký dịch vụ, mã tích hợp, cấu hình và xác nhận của người sở hữu theo quy trình dự án; một phép tìm tên trong mô hình chính chưa chứng minh đã đủ nơi dùng.

### 5.3. Phân loại tác động và độ chắc chắn

| Nhãn đề xuất | Cách hiểu | Ví dụ |
|---|---|---|
| Cần sửa | có chênh lệch cụ thể và quan hệ đã xác minh | hằng ngưỡng trong K-LEVEL nếu P1 được duyệt |
| Cần xác minh | có quan hệ nhưng chưa biết hành vi thực tế | ứng dụng có hard-code ngưỡng ngoài mô hình hay không |
| Chưa rõ | thiếu thông tin để kết luận phạm vi | chưa có danh sách nơi dùng BKM |
| Không cần sửa, cần kiểm tra | hợp đồng dự kiến giữ nguyên nhưng có thể bị ảnh hưởng | D1 khi chỉ đổi ngưỡng, phải giữ kiểm tra nguyên dương |
| Có căn cứ không bị ảnh hưởng | đã xác minh không có quan hệ hoặc phạm vi loại trừ | một báo cáo độc lập không dùng dữ liệu/đầu ra liên quan |

Đừng ghi “không ảnh hưởng” chỉ vì chưa tìm thấy liên kết. Mỗi kết luận nên có lý do, nguồn bằng chứng, người xác minh và câu hỏi còn mở. Một ma trận nhiều ô “chưa rõ” phản ánh việc cần làm, không phải thất bại cần che bằng dấu tích.

## 6. Lập ma trận tác động có việc làm và bằng chứng

### 6.1. Ma trận cho đề xuất P1 đổi ngưỡng

Bảng sau chỉ đánh giá P1 giả định. Ngưỡng hiện hành vẫn là 20 triệu; mục “cần sửa” là việc phải làm nếu phương án được phê duyệt và chọn triển khai.

| Đối tượng | Tác động dự kiến | Việc cần làm | Người/phạm vi cần xác nhận |
|---|---|---|---|
| Nguồn quy tắc | thay miền giám đốc/trưởng bộ phận | có nội dung, phạm vi và mốc hiệu lực được phép | người có quyền đối với ngưỡng |
| K-LEVEL hoặc D3 | thay điểm phân loại từ 20 sang 25 triệu | sửa đúng nơi giữ logic; kiểm tra mọi nơi dùng | chủ sở hữu mô hình, người rà soát logic |
| D1 kiểm tra tiền | không cần đổi ý nghĩa nguyên dương | kiểm tra không bị bỏ qua khi sửa luồng | người rà soát nghiệp vụ và dữ liệu |
| D2 chứng từ | không cần đổi điều kiện đủ | kiểm tra vẫn chặn trước D3 | người quản lý chứng từ và kiểm thử |
| Hệ thống gọi | có thể lưu ngưỡng riêng hoặc gọi bản cũ | xác minh cấu hình, bộ nhớ đệm, liên kết phiên bản | đầu mối từng ứng dụng |
| Hàng đợi cấp duyệt | nhóm 20 đến dưới 25 triệu đổi hàng đợi | đánh giá tải, cách phân công và hồ sơ đang mở | chủ quy trình và vận hành |
| Form/thông báo/hướng dẫn | có thể chứa diễn giải ngưỡng 20 triệu | xác minh và sửa nội dung trong phạm vi hiệu lực | người sở hữu kênh và nội dung |
| Ca chấp nhận/chuẩn | một số đầu ra thay có chủ ý | giữ bộ cũ; tạo chuẩn mới và xác nhận | chuyên gia đúng phạm vi |
| Báo cáo sai cấp | cấp mong đợi phụ thuộc quy tắc áp dụng | lưu phiên bản dùng, không tính lại sai lịch sử | chủ chỉ số và đội dữ liệu |
| Báo cáo chờ | cơ cấu phiếu ở mỗi cấp thay đổi | phân nhóm, giữ mốc đo và giới hạn so sánh | chủ quy trình và phân tích dữ liệu |
| Quyền truy cập/phân công | người ở cấp nhận mới có thể chưa đủ quyền xem loại hồ sơ | xác minh quyền hiện hành, không tự cấp thêm | đầu mối quản lý quyền và chủ quy trình |

Một hàng có thể phát sinh nhiều nhiệm vụ. Chẳng hạn “sửa thông báo” không thay cho “xác minh ứng dụng gọi đúng phiên bản”. Mỗi việc cần đầu mối, điều kiện hoàn tất và bằng chứng, không chỉ một dấu tích “đã xem”.

### 6.2. Ma trận cho đề xuất S1 đổi nguồn

| Đối tượng | Tác động cần xét | Điều kiện để bảo toàn ý nghĩa hiện hành |
|---|---|---|
| Hợp đồng đầu vào | đơn vị, kiểu, trường bắt buộc, mã trạng thái | có định nghĩa và quy tắc từ chối dữ liệu không thể hiểu |
| Ánh xạ tiền | có thể lệch hệ số 1000 hoặc mất phần lẻ | chuẩn hóa chính xác về đồng, giữ số tiền gốc và đơn vị nguồn |
| Kiểm tra tiền | so sánh trước hay sau chuẩn hóa | xác nhận số tiền theo đồng là nguyên dương trước nghiệp vụ |
| Trạng thái chứng từ | `UPLOADED` chưa phải xác minh đủ | chỉ tạo `FULL` từ bằng chứng xác minh đủ đã được thống nhất |
| Dữ liệu chưa sẵn sàng | bản tin đến chậm hoặc thiếu trường | trả trạng thái rõ, không mặc định đủ điều kiện |
| Cấu hình mô hình | có nhận trường chuẩn hóa hay trường thô? | một hợp đồng thống nhất cho từng giao diện |
| Log và truy vết | khó tái hiện nếu chỉ giữ giá trị sau đổi | ghi nguồn, đơn vị, phiên bản ánh xạ và mốc dữ liệu cần thiết |
| Replay dữ liệu cũ | dữ liệu cũ có thể không có trường đơn vị | không đoán; dùng adapter cũ hoặc bổ sung từ nguồn đáng tin |
| Báo cáo/SQL đối soát | cùng tên số tiền có thể khác nghĩa | xác định rõ cột thô, cột chuẩn hóa và phạm vi dữ liệu |
| Ca chấp nhận | ca cũ gửi thẳng đồng chưa kiểm tra adapter mới | thêm ca tương đương và ca dữ liệu lỗi của S1 |

Nếu giữ tên trường `amount` nhưng đổi đơn vị bên trong, nguy cơ khó nhận biết tăng. Một hợp đồng có tên và mô tả rõ giúp phát hiện sai, nhưng đổi tên cũng phải kiểm tra mọi nơi dùng; không chỉ dựa vào cách đặt tên để bảo đảm an toàn dữ liệu.

### 6.3. Phân tích tổ hợp

P1 và S1 có thể tương tác: số `20000` theo nghìn đồng bị so trực tiếp với ngưỡng 25 triệu sẽ vẫn trông như “dưới ngưỡng”, nhưng do hai lý do khác nhau. Nếu chỉ chạy một ca và thấy trưởng bộ phận, nhóm có thể tưởng P1 đúng trong khi S1 đang sai hệ số.

Cách đối chiếu đề xuất gồm ba bước riêng:

1. Quy tắc hiện hành với nguồn cũ và dữ liệu hiện hành.
2. Quy tắc hiện hành với dữ liệu mới đã chuẩn hóa: kỳ vọng bảo toàn kết quả khi sự thật tương đương.
3. P1 giả định với đầu vào chuẩn hóa đúng: kỳ vọng chỉ đổi cấp trong miền 20 đến dưới 25 triệu.

Sau đó mới kiểm tra tổ hợp trên toàn luồng. Giữ phiên bản nguồn, ánh xạ, mô hình và chuẩn tương ứng để biết khác biệt xuất phát từ đâu.

## 7. Ước lượng phạm vi hồ sơ bị ảnh hưởng

### 7.1. Tách số hồ sơ đổi đầu ra khỏi số thành phần phải sửa

Một thay đổi có thể chỉ cần sửa một tham số nhưng làm nhiều phiếu đổi cấp. Ngược lại, đổi tên trường có thể cần sửa nhiều chỗ mà không làm đổi cấp nếu ánh xạ đúng. Báo cáo nên tách:

- số và loại thành phần có việc phải làm;
- nhóm hồ sơ có thể đổi kết quả;
- số hồ sơ chưa đủ dữ liệu để đánh giá;
- nguồn ước lượng, thời gian và giả định;
- mức độ chắc chắn và điều kiện chuyển tiếp chưa chốt.

Đếm phiếu cần dùng khóa phiếu duy nhất và ảnh chụp phù hợp. Một phiếu có nhiều sự kiện cập nhật không phải nhiều phiếu. Không cộng số lần gọi quyết định với số hồ sơ rồi gọi là tổng số người dùng bị ảnh hưởng.

### 7.2. Ví dụ giả lập để tính phạm vi P1

Tập dưới đây chỉ dùng để đánh giá miền tác động, độc lập với các ví dụ chỉ số ở phần sau. Không có dữ liệu sản xuất trong bài.

| Phiếu | Số tiền đồng | Chứng từ | Kết quả hiện hành | Kết quả P1 giả định |
|---|---:|---|---|---|
| A1 | `15000000` | `FULL` | trưởng bộ phận | trưởng bộ phận |
| A2 | `20000000` | `FULL` | giám đốc | trưởng bộ phận |
| A3 | `22000000` | `FULL` | giám đốc | trưởng bộ phận |
| A4 | `24999999` | `FULL` | giám đốc | trưởng bộ phận |
| A5 | `25000000` | `FULL` | giám đốc | giám đốc |
| A6 | `30000000` | `FULL` | giám đốc | giám đốc |
| A7 | `22000000` | `MISSING` | trả bổ sung, chưa chọn cấp | trả bổ sung, chưa chọn cấp |
| A8 | `0` | `FULL` | sai tiền, chưa chọn cấp | sai tiền, chưa chọn cấp |
| A9 | `12500000.50` | `FULL` | sai tiền, chưa chọn cấp | sai tiền, chưa chọn cấp |
| A10 | `22000000` | `UNKNOWN` | cần xác minh, chưa chọn cấp | cần xác minh, chưa chọn cấp |

Có sáu phiếu hiện đủ điều kiện chọn cấp, ba phiếu trong số đó đổi cấp theo P1: `3 / 6 = 50%`. Trên toàn bộ mười phiếu của ảnh chụp, có ba phiếu đổi cấp ngay trong trạng thái hiện tại: `3 / 10 = 30%`.

Hai tỷ lệ trả lời hai câu hỏi khác nhau; phải ghi mẫu số. A7 có thể trở thành thuộc miền đổi cấp sau khi bổ sung đủ chứng từ, nhưng hiện chưa được chọn cấp. A10 cần xác minh trước khi xác định đủ điều kiện. Không cộng A7/A10 vào số phiếu đổi cấp hiện tại; có thể báo riêng nhóm có khả năng bị ảnh hưởng về sau.

Các tỷ lệ trên mô tả chính tập giả lập. Không suy ra một nửa phiếu doanh nghiệp sẽ đổi cấp nếu chưa có dữ liệu đại diện và quy tắc hiệu lực. Chưa biết hồ sơ đang xử lý sẽ dùng bản nào, nên chưa thể kết luận ba phiếu đã tồn tại sẽ được chuyển hàng đợi.

### 7.3. Replay giữ vai trò gì?

Đánh giá lại một ảnh chụp bằng logic cũ và logic đề xuất có thể cho biết khác biệt đầu ra dự kiến. Cần cố định dữ liệu, phiên bản nguồn, đơn vị, trạng thái và mốc tham chiếu. Nếu nguồn mới được dùng cho một bên nhưng dữ liệu cũ cho bên còn lại, kết quả có thể phản ánh cả thay đổi dữ liệu chứ không chỉ thay đổi logic.

Replay để phân tích nên được thực hiện trong chế độ không phát sinh tác dụng ngoài mong muốn. Đánh giá một quyết định khác với phát lại một lệnh thanh toán hoặc tạo lại tác vụ duyệt. Nếu phải kiểm tra tích hợp có ghi dữ liệu, cần môi trường và cơ chế cô lập phù hợp theo phạm vi dự án.

Replay không thể cho biết một giám đốc giả định sẽ bắt đầu xử lý lúc nào nếu phiếu đổi sang trưởng bộ phận. Nó không tự ước lượng được thời gian chờ mới, hành vi người dùng, tải đồng thời hoặc công việc khác của hai cấp. Muốn dự báo các yếu tố đó cần dữ liệu và phương pháp bổ sung, nêu rõ giả định.

### 7.4. Kết luận ước lượng phải có giới hạn

Một cách viết có thể kiểm tra được:

> Trên ảnh chụp giả lập mười phiếu, ba trong sáu phiếu hiện đủ điều kiện đổi từ giám đốc sang trưởng bộ phận dưới P1. Hai phiếu khác đang thiếu hoặc chưa rõ chứng từ cần theo dõi riêng. Chưa đánh giá tải người xử lý, hồ sơ chuyển tiếp và thời gian chờ sau thay đổi.

Không viết “P1 giảm 50% tải và giảm 30% thời gian chờ”. Đếm phiếu đổi cấp không bằng đo khối lượng công việc, và hai tỷ lệ ví dụ không phải tỷ lệ cải thiện hiệu suất.

## 8. Phân tích mốc hiệu lực và hồ sơ chuyển tiếp

### 8.1. Ngày triển khai chưa đủ để chọn quy tắc

Các mốc khác nhau có thể tồn tại:

- lúc người dùng tạo phiếu;
- lúc gửi phiếu;
- lúc phiếu hợp lệ và đủ chứng từ;
- lúc đánh giá chọn cấp;
- lúc bắt đầu xử lý;
- lúc sửa, gửi lại hoặc mở lại phiếu.

Người có thẩm quyền phải xác định mốc nào quyết định phiên bản chính sách áp dụng. BA cần làm lộ lựa chọn và hệ quả, không mặc định dùng ngày hiện tại hoặc bản “mới nhất” cho mọi lần gọi.

Ví dụ một phiếu tạo trước mốc hiệu lực nhưng bổ sung chứng từ sau đó có thể dùng quy tắc khác nhau tùy cách xác định. Nếu chưa chốt cách chọn mốc, kết quả chuẩn cho ca chuyển tiếp chưa thể xác nhận.

### 8.2. Các nhóm cần có quyết định chuyển tiếp

| Nhóm | Câu hỏi cần chốt |
|---|---|
| Phiếu mới sau mốc hiệu lực | điều kiện xác định mới và phiên bản nào? |
| Phiếu tạo trước nhưng chưa gửi | dùng mốc tạo hay mốc gửi? |
| Phiếu đang chờ bổ sung chứng từ | lần đủ điều kiện đầu tiên hay lần gửi lại quyết định phiên bản? |
| Phiếu đã vào hàng đợi nhưng chưa xử lý | giữ cấp cũ hay đánh giá lại, ai cho phép? |
| Phiếu đang xử lý | có chuyển người/cấp không, xử lý trạng thái đang dở thế nào? |
| Phiếu đã hoàn tất | có chỉ phân tích lại, hay được phép có hành động điều chỉnh riêng? |
| Bản gửi lại hoặc sự kiện đến muộn | áp mốc sự kiện hay mốc nhận; làm sao không tạo tác vụ lặp? |
| Phiếu được sửa nội dung | thay số tiền/chứng từ có kích hoạt đánh giá lại không? |

Có thể có nhiều phương án hợp lệ về thiết kế, nhưng không được tự chọn trong lớp ánh xạ chỉ vì dễ lập trình. Đầu ra phân tích phải nêu phương án, người có quyền chốt và các ca kiểm tra tương ứng.

### 8.3. Lưu được lý do một cấp từng là đúng

Log đề xuất cần đủ để truy vết:

```text
caseId, evaluationId
mốc nghiệp vụ dùng để chọn chính sách
policyVersion, modelVersion
dataContractVersion, mappingVersion
ảnh chụp đầu vào hoặc tham chiếu tái hiện được
code, nextAction, targetLevel
cấp định tuyến lần đầu và thời điểm
lý do/nguồn cho đánh giá lại, nếu có
liên kết kết quả trước và sau
```

Danh sách này là yêu cầu thông tin đề xuất, cần điều chỉnh theo hệ thống và phạm vi lưu dữ liệu của tổ chức. Mục đích là tránh chấm một cấp cũ thành sai chỉ vì đem so với quy tắc mới.

Nếu đánh giá lại để phân tích, giữ riêng “kết quả thực tế lúc đó” và “kết quả giả định theo bản mới”. Không ghi đè cấp ban đầu hoặc phiên bản cũ bằng kết quả mô phỏng. Một chỉ số hồi cứu cần xác định đang đo tuân thủ chính sách thời điểm đó hay mô phỏng chính sách mới.

### 8.4. Phương án quay lui cần xét cả dữ liệu và hành động

Khôi phục tệp mô hình cũ không tự đảo ngược tác vụ đã tạo, thông báo đã gửi, việc đã giao người xử lý hoặc dữ liệu đã chuyển đổi. Khi phân tích chuyển tiếp, nêu:

- bản cũ có đọc được dữ liệu từ nguồn mới không;
- adapter và danh mục nào phải giữ để tương thích;
- hồ sơ nào đã được xử lý bằng bản mới;
- hành động nào cần điều chỉnh thủ công hoặc quy trình riêng;
- ai có quyền quyết định dừng, quay lui hoặc sửa tiếp;
- bằng chứng nào dùng để đối soát trạng thái sau xử lý.

Đây là các câu hỏi để chuẩn bị một phương án khả thi, không phải yêu cầu tự triển khai quay lui trong mọi trường hợp. Không hứa “hoàn nguyên toàn bộ” chỉ vì kho mã có lịch sử phiên bản.

## 9. Chọn phạm vi kiểm thử từ tác động

### 9.1. Ba loại bằng chứng khác nhau

| Loại kiểm tra | Mục đích | Ví dụ |
|---|---|---|
| Khác biệt có chủ ý | xác nhận đúng phần cần đổi | P1 đổi cấp ở miền từ 20 đến dưới 25 triệu |
| Bảo toàn hành vi | xác nhận phần cần giữ không đổi | tiền sai và chứng từ thiếu vẫn bị chặn |
| Tương thích và chuyển tiếp | xác nhận dữ liệu, phiên bản, hồ sơ đang mở cùng hoạt động theo quy tắc đã chốt | nguồn mới, bản cũ, bản gửi lại sau mốc hiệu lực |

Không chỉ viết ca cho kết quả mới. Một thay đổi có thể đúng ở điểm ngưỡng mới nhưng phá điều kiện tiếp nhận hoặc báo cáo lịch sử.

Kết quả mong đợi phải được suy từ quy tắc và hợp đồng đã xác nhận, gắn phiên bản. Đầu ra của mô hình đang sửa không tự làm chuẩn cho chính nó. Các bảng dưới đây là đề xuất ca chấp nhận, không phải kết quả kiểm thử đã thực hiện.

### 9.2. Bộ ca tối thiểu cho P1 giả định

Tất cả ca có chứng từ `FULL` đã xác minh, trừ khi ghi khác:

| Đầu vào | Chuẩn hiện hành 20 triệu | Chuẩn P1 giả định 25 triệu |
|---|---|---|
| `19999999` | trưởng bộ phận | trưởng bộ phận |
| `20000000` | giám đốc | trưởng bộ phận |
| `20000001` | giám đốc | trưởng bộ phận |
| `24999999` | giám đốc | trưởng bộ phận |
| `25000000` | giám đốc | giám đốc |
| `25000001` | giám đốc | giám đốc |
| `22000000`, `MISSING` | trả bổ sung, cấp `null` | trả bổ sung, cấp `null` |
| `0`, `FULL` | sai tiền, cấp `null` | sai tiền, cấp `null` |
| `12500000.50`, `FULL` | sai tiền, cấp `null` | sai tiền, cấp `null` |
| `-100`, `MISSING` | sai tiền trước, cấp `null` | sai tiền trước, cấp `null` |

Nếu đầu ra gồm mã, hành động và cấp, so cả ba trường. Cùng thông báo “bổ sung chứng từ” nhưng vẫn trả cấp giám đốc là sai hợp đồng, vì hệ thống phía sau có thể dùng trường cấp để tạo công việc.

Khi thay BKM dùng chung, kiểm tra các nơi gọi với đúng tiền đề. Một nơi gọi truyền giá trị theo nghìn đồng vào hàm nhận đồng có thể cho kết quả sai dù hàm được sửa đúng ngưỡng.

### 9.3. Bộ ca cho S1 bảo toàn nghĩa

Trong bảng sau, vẫn dùng quy tắc hiện hành 20 triệu. Giả định adapter S1 cho phép số thập phân ở đơn vị nghìn đồng khi chuyển ra chính xác số nguyên đồng; đây là lựa chọn hợp đồng đề xuất cần xác nhận, không phải yêu cầu tự có của nguồn.

| Nguồn mới | Số tiền chuẩn hóa | Chứng từ/căn cứ | Kết quả theo hiện hành |
|---|---:|---|---|
| `20000`, `THOUSAND_VND` | `20000000` | đã xác minh đủ | giám đốc |
| `19999.999`, `THOUSAND_VND` | `19999999` | đã xác minh đủ | trưởng bộ phận |
| `20000.0005`, `THOUSAND_VND` | `20000000.5` | đã xác minh đủ | sai tiền vì không nguyên đồng |
| `20000000`, `VND` | `20000000` | đã xác minh đủ | giám đốc |
| `20000`, đơn vị vắng | chưa xác định | đã xác minh đủ | chặn dữ liệu chưa rõ đơn vị, chưa chọn cấp |
| `20000`, đơn vị không được hỗ trợ | chưa xác định | đã xác minh đủ | chặn hợp đồng dữ liệu, chưa chọn cấp |
| `20000`, `THOUSAND_VND` | `20000000` | chỉ `UPLOADED` | chưa chứng minh đủ; cần xác minh, chưa chọn cấp |
| `20000`, `THOUSAND_VND` | `20000000` | đã xác định thiếu | trả bổ sung, chưa chọn cấp |

Chuỗi `"20000"` không tự là số nếu hợp đồng không cho phép chuyển chuỗi. Nếu cho phép, cần thêm ca định dạng và lỗi chuyển đổi ở adapter. Nếu nguồn chỉ cung cấp số nguyên nghìn đồng, nó không thể biểu diễn mọi số nguyên đồng; cần phân tích mất độ chính xác và phạm vi nghiệp vụ trước khi coi hai nguồn tương đương.

Kiểm tra cả dữ liệu gốc và dữ liệu gửi vào quyết định. Chỉ thấy quyết định trả giám đốc chưa chứng minh adapter đã chuyển đúng, vì một giá trị bị nhân dư vẫn có thể nằm phía trên ngưỡng và cho cùng cấp.

### 9.4. Ca chuyển tiếp và tích hợp

Sau khi người có thẩm quyền chốt cách chọn phiên bản, bổ sung:

- ca trước, đúng và sau mốc hiệu lực, với múi giờ và độ chính xác đã thống nhất;
- phiếu tạo trước nhưng đủ chứng từ sau mốc;
- phiếu đã định tuyến trước mốc được gửi lại sau mốc;
- phiếu thay số tiền, được mở lại hoặc đang chờ bổ sung;
- bản tin nguồn cũ và nguồn mới cùng tồn tại trong giai đoạn chuyển;
- hồ sơ có kết quả cũ được xem lại trên giao diện mới;
- báo cáo sai cấp dùng đúng chính sách áp dụng cho từng phiếu;
- ứng dụng và bộ nhớ đệm chọn đúng phiên bản, không chỉ mô hình chạy trực tiếp;
- trường hợp nguồn mới chưa sẵn sàng, adapter lỗi hoặc thiếu dữ liệu lịch sử.

Không ghi một kết quả mong đợi cho ca chuyển tiếp khi cách chọn phiên bản vẫn chưa được quyết định. Giữ ca ở trạng thái chờ làm rõ, ghi người cần trả lời và tác động của việc chưa chốt.

### 9.5. Điều kiện hoàn tất phân tích không phải mọi nơi đều sửa

Với mỗi hàng ma trận, cần có một kết luận và việc tiếp theo rõ ràng. Có thể kết luận “không sửa, kiểm tra bảo toàn đã đủ” hoặc “chưa rõ, cần xác minh nơi dùng”. Phần chưa rõ có thể là điều kiện chặn việc chấp nhận phạm vi, hoặc một giới hạn được người có quyền xem xét; không tự xóa nó để báo đủ tiến độ.

Khi kiểm thử thực tế, lưu mô hình, nguồn, adapter, bộ ca, chuẩn, môi trường và kết quả của cùng một lượt. Nếu sửa logic hoặc ánh xạ tiếp, chọn phạm vi chạy lại từ quan hệ bị tác động, không chỉ chạy ca vừa bị phát hiện lỗi.

## 10. Đánh giá tác động tới thời gian chờ và tỷ lệ sai cấp

### 10.1. Định nghĩa đo phải giữ được nghĩa

Định nghĩa đề xuất cho tình huống:

```text
Thời gian chờ đã kết thúc = lúc bắt đầu xử lý − lúc vào hàng đợi cấp duyệt
Tuổi hàng đợi đang mở = mốc báo cáo − lúc vào hàng đợi cấp duyệt
```

Hàng đợi cấp duyệt bắt đầu sau khi phiếu hợp lệ và đủ chứng từ. Thời điểm phê duyệt xong là một mốc khác, không dùng thay thời điểm bắt đầu xử lý nếu mục tiêu là đo chờ.

Ví dụ giả lập cùng ngày, múi giờ: Q1 vào 08:00, bắt đầu 08:30 thì chờ `30` phút. Q2 vào 08:10, trạng thái đang mở đã xác nhận tại 11:00 thì có tuổi hàng đợi `170` phút; thời gian chờ đã kết thúc chưa có, không phải `0`.

S1 có thể đổi cách nguồn ghi timestamp: thời điểm sự kiện xảy ra, thời điểm nguồn ghi nhận và thời điểm hệ thống nhận không cùng nghĩa. Nếu báo cáo đổi từ mốc nghiệp vụ sang mốc tiếp nhận mà không nói rõ, chênh lệch chỉ số có thể do cách đo thay đổi.

### 10.2. Đo sai cấp theo chính sách áp dụng lúc đó

Định nghĩa đề xuất:

```text
Tỷ lệ sai cấp lần đầu =
  số phiếu hợp lệ, đủ chứng từ bị định tuyến sai ngay lần đầu
  / số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu × 100%
```

Ví dụ độc lập với tập A1–A10: bốn phiếu đủ điều kiện theo quy tắc hiện hành, một phiếu đúng `20000000` bị đưa đến trưởng bộ phận. Tỷ lệ sai cấp lần đầu là `1 / 4 = 25%`. Sửa cấp về sau không xóa sự kiện lần đầu.

Nếu P1 được duyệt trong tương lai, một phiếu `22000000` được đưa đến giám đốc trước mốc hiệu lực không tự trở thành sai vì bản mới chọn trưởng bộ phận. Phải so với chính sách áp dụng cho lần định tuyến đó. Tương tự, không lấy bản mới để “sửa đẹp” lịch sử bằng cách biến các ca sai trước đây thành đúng.

Phiếu thiếu chứng từ nhưng được chọn cấp là vi phạm tiếp nhận riêng, không đưa vào mẫu số phiếu đủ điều kiện. Cấp thực tế bị thiếu log là chưa xác định, không mặc định đúng; báo độ bao phủ và giới hạn tỷ lệ. Khi không có phiếu đủ dữ liệu để tính, giá trị tỷ lệ chưa có, không phải `0%`.

### 10.3. So sánh trước/sau cần nhìn cơ cấu tập phiếu

P1 có thể đổi cả số lượng và thành phần phiếu của từng cấp. Sau thay đổi, hàng đợi trưởng bộ phận có thêm nhóm 20 đến dưới 25 triệu; nhóm giám đốc có thể còn các phiếu giá trị lớn hơn. Trung bình thời gian chờ theo cấp thay đổi không tự chứng minh mọi nhóm đã được xử lý nhanh hơn.

Kế hoạch theo dõi đề xuất:

- ghi khoảng đo trước/sau và các phiên bản đang áp dụng;
- giữ cùng định nghĩa mốc, đơn vị và cách xử lý phiếu còn mở;
- phân nhóm số tiền, loại phiếu, trạng thái chứng từ và cấp nhận;
- báo số phiếu hoàn tất, đang mở, thiếu log và độ bao phủ;
- kiểm tra thay đổi về nhân sự, lịch làm việc, lưu lượng hoặc độ trễ nguồn;
- tách tác động của thay chính sách khỏi thay adapter nếu chúng có thể triển khai và đo riêng;
- ghi điều chưa đủ dữ liệu để kết luận về nguyên nhân hoặc mức cải thiện.

Không có đường cơ sở và dữ liệu sau thay đổi trong bài, nên không công bố phần trăm giảm chờ hay sai cấp. Ước lượng miền đổi đầu ra chỉ hỗ trợ lập kế hoạch, không thay cho đánh giá giá trị thực tế.

## 11. Vai trò, đề xuất và hồ sơ bàn giao phân tích

### 11.1. Ai tham gia phần nào?

| Vai trò đề xuất | Phần cần chịu trách nhiệm hoặc xác nhận |
|---|---|
| Chủ sở hữu quyết định | phạm vi phân tích, phụ thuộc, vấn đề mở và khuyến nghị |
| Người có quyền với chính sách | nội dung thay đổi, phạm vi, mốc hiệu lực và quy tắc chuyển tiếp thuộc quyền |
| Chủ dữ liệu/nguồn | ý nghĩa trường, đơn vị, chất lượng, độ mới và khả năng truy xuất lịch sử |
| BA | chênh lệch trước/sau, ma trận truy vết, lựa chọn và tiêu chí chấp nhận |
| Đội mô hình/tích hợp | khả năng thực hiện, phụ thuộc, adapter, cấu hình và cơ chế chọn phiên bản |
| Chuyên gia nghiệp vụ/kiểm thử | chuẩn kết quả, ca biên và hành vi phải bảo toàn |
| Vận hành/dữ liệu báo cáo | tải dự kiến, hàng đợi, log và định nghĩa chỉ số |
| Người có quyền phát hành | điều kiện triển khai theo quy trình đã được giao |

Người duyệt một phiếu từ 20 triệu không tự được suy là người có quyền thay ngưỡng. Người quản trị nguồn mới cũng không tự quyết định phiếu đang mở phải được chuyển cấp. Ghi rõ quyền nào đã xác lập, quyền nào cần làm rõ.

### 11.2. Khuyến nghị có lựa chọn và điều kiện

Một hồ sơ có thể đề xuất chấp nhận, cần chỉnh phương án, hoãn để bổ sung dữ liệu hoặc không tiếp tục trong phạm vi hiện tại. Nêu lý do theo mục tiêu và bằng chứng, không chỉ nhãn mức ảnh hưởng.

Ví dụ khuyến nghị giả lập cho S1:

> Có thể tiếp tục thiết kế adapter nếu hợp đồng xác định được đơn vị và bằng chứng xác minh chứng từ. Chưa đủ căn cứ thay nguồn toàn bộ vì `UPLOADED` chưa thay được `FULL` và chưa chốt độ trễ. Cần chủ dữ liệu xác nhận hợp đồng, chủ quy trình chốt hành động khi chưa có bằng chứng và hoàn tất bộ ca tương đương trước khi xét bước có hiệu lực.

Đây là khuyến nghị phân tích, không phải một lệnh triển khai hoặc kết luận đã được duyệt. Điều kiện cần đo được: “có tài liệu ánh xạ được xác nhận, ca đơn vị và trạng thái chưa biết khớp chuẩn” rõ hơn “hệ thống phải ổn”.

### 11.3. Mẫu hồ sơ phân tích tác động

```text
Mã thay đổi, trạng thái, người đề xuất:
Mục tiêu và vấn đề cần giải quyết:
Trạng thái hiện hành và bằng chứng:
Chênh lệch trước/sau, phạm vi và bất biến:
Nguồn thay đổi, người có quyền xác nhận:
Mạng phụ thuộc và giới hạn mức bao phủ:
Ma trận tác động:
  đối tượng / kết luận / lý do / bằng chứng / việc làm / người xác nhận
Nhóm hồ sơ có thể đổi đầu ra:
  tập dữ liệu / thời kỳ / tử số / mẫu số / giả định / phần chưa rõ
Các phương án và đánh đổi:
Mốc hiệu lực, hồ sơ chuyển tiếp và lịch sử:
Hợp đồng dữ liệu và tính tương thích:
Phạm vi kiểm thử, chuẩn kết quả và điều kiện chấp nhận:
Kế hoạch theo dõi chờ, sai cấp và độ bao phủ log:
Phương án xử lý lỗi, dừng hoặc quay lui cần chuẩn bị:
Ước lượng công việc và mức chắc chắn:
Câu hỏi mở, người trả lời, điều kiện cần hoàn tất:
Khuyến nghị và bằng chứng để người có quyền quyết định:
```

Ước lượng thời gian và chi phí cần đến từ người thực hiện cùng giả định. Khi chưa có khảo sát kỹ thuật hoặc danh sách nơi dùng đầy đủ, ghi mức chắc chắn phù hợp. Không bịa số ngày hoặc ngân sách để hồ sơ trông hoàn chỉnh.

## 12. Áp dụng tư duy tác động vào các tình huống độc lập

### 12.1. Hoàn tiền: đổi nguồn lịch sử có thể làm sai chống lặp

Dữ kiện giả lập: đơn `900000` đồng, hai lần hoàn gốc R1 `300000`, R2 `200000`; R2 gửi lại với cùng mã. Sau hai lần hoàn đã ghi nhận, số dư phải là `400000`, bản gửi lại không tạo lần hoàn thứ ba.

Nếu nguồn lịch sử chuyển sang dịch vụ mới, cần phân tích:

- mã yêu cầu có giữ ổn định và duy nhất trong đúng phạm vi đơn hàng không;
- dịch vụ mới đã có đủ R1 và R2 hay còn đang đồng bộ;
- trạng thái “được yêu cầu”, “đã chấp thuận” và “đã ghi nhận tiền” có giữ nghĩa không;
- dữ liệu cũ và mới có thể cùng trả một lần hoàn dưới hai mã khác nhau không;
- bản gửi lại sau chuyển nguồn có bị xem là mới do lịch sử chưa tải được không.

Không thay lịch sử chưa sẵn sàng bằng danh sách rỗng. Kiểm tra cả số dư, số lần ghi nhận và khóa yêu cầu; cùng số dư cuối chưa chứng minh không có hành động xử lý lặp giữa chừng. Thay nguồn không tự cho phép thực hiện lại giao dịch đã hoàn tất.

### 12.2. Fit-Gap hai CRM và ba hồ sơ nhà cung cấp

Fit-Gap dùng hai phương án CRM giả lập. Nếu nguồn bằng chứng tính năng thay đổi, cần kiểm tra phiên bản sản phẩm, phạm vi yêu cầu, ý nghĩa `FIT/GAP/UNKNOWN` và các kết luận đã dựa vào bằng chứng cũ. Thiếu bằng chứng mới không tự chứng minh tính năng không đáp ứng; bằng chứng cũ cũng không tự đúng cho một phiên bản khác.

Bài lựa chọn nhà cung cấp dùng ba hồ sơ khác, độc lập với hai CRM. Khi đổi nguồn chứng minh điều kiện tham gia, phải đánh giá hồ sơ nào còn chứng minh đủ trước khi cho vào bước chấm. Không lấy điểm Fit-Gap để thay bằng chứng điều kiện và không gán điểm cho bên chưa được phép chấm. Nếu tiêu chí hoặc trọng số thật sự đổi, cần xem cả thứ hạng, điều kiện dự vòng và quyền xác nhận thay đổi.

Hai bài có thể dùng cùng kỹ thuật truy vết, nhưng không được chia sẻ dữ kiện hoặc kết luận chỉ vì cùng nói về phương án và nhà cung cấp.

### 12.3. API giao hàng: đổi nguồn phát không chỉ đổi địa chỉ API

Đối soát theo cặp mã vận đơn và mã sự kiện. Giả định minh họa: vận đơn WB001 kỳ vọng E1, E2, E3 theo thứ tự nghiệp vụ 1, 2, 3; thực nhận E1, E3, gửi lại E3, rồi E2.

Khi thay nguồn hoặc phiên bản API, xem ít nhất:

| Thuộc tính | Tác động nếu đổi |
|---|---|
| Phạm vi duy nhất của `eventId` | mã trùng giữa vận đơn khác có thể bị loại nhầm |
| Sự ổn định mã qua lần gửi lại | cùng sự kiện có mã mới có thể bị xử lý lặp |
| Thứ tự nghiệp vụ và thời điểm nhận | bản đến muộn có thể làm lùi trạng thái nếu dùng thứ tự nhận |
| Danh sách sự kiện kỳ vọng | không thể suy thiếu sự kiện nếu nguồn mới không có cùng chuỗi |
| Thời hạn và cơ chế gửi lại | khoảng trống tạm thời khác nghi thất lạc sau mốc đối soát |
| Nội dung cùng mã | bản trùng thật khác với xung đột nội dung cần xác minh |
| Nguồn cũ và mới cùng phát | một sự kiện có thể có hai định danh, cần ánh xạ có căn cứ |

Sau E1 và E3, E2 chưa nhận có thể đến muộn; không kết luận thất lạc ngay. Bản E3 gửi lại không tăng số sự kiện duy nhất. Khi E2 đến, khép khoảng trống và đối soát theo hợp đồng nghiệp vụ. Nếu E2 không đến, muốn đánh dấu nghi thất lạc phải có nguồn kỳ vọng và mốc chờ đã thống nhất.

Không đoán thứ tự từ chữ số trong mã sự kiện nếu hợp đồng không quy định. Không đổi khóa chống trùng rồi phát lại toàn bộ lịch sử mà chưa biết tác động tới trạng thái và tác vụ đã phát sinh. Các câu hỏi này cần có trong phân tích trước khi chuyển nguồn, cùng ca cho đến muộn, trùng và thiếu.

## 13. Bài tập

### Bài 1 — Phân tích miền đổi cấp

Dùng P1 giả định đổi ngưỡng từ 20 lên 25 triệu, các kiểm tra tiền và chứng từ giữ nguyên:

1. viết miền phiếu đủ điều kiện đổi cấp;
2. phân loại A1–A10 thành đổi cấp hiện tại, không đổi cấp hiện tại và cần theo dõi sau khi có thêm dữ liệu;
3. tính tỷ lệ trên tập đủ điều kiện và toàn bộ ảnh chụp;
4. nêu hai kết luận về hiệu suất chưa được phép rút ra.

P1 vẫn là phương án chưa phê duyệt; quy tắc hiện hành là ngưỡng 20 triệu.

### Bài 2 — Đổi nguồn có giữ được nghĩa không?

Nguồn mới gửi `amountValue = 20000`, `currencyUnit = THOUSAND_VND`, `docsStatus = UPLOADED`. Quy tắc hiện hành chưa đổi.

1. xác định số tiền sau chuẩn hóa và cấp nếu đã có bằng chứng đủ chứng từ;
2. giải thích vì sao bản tin hiện có chưa được chọn cấp chỉ dựa vào `UPLOADED`;
3. nêu ít nhất bốn đối tượng cần xác minh ngoài bảng D3;
4. nêu kết quả cần có khi đơn vị vắng, không đoán từ độ lớn số.

### Bài 3 — Phụ thuộc và chuyển tiếp

K-LEVEL được D3 và một dịch vụ khác dùng chung, nhưng hồ sơ mới chỉ liệt kê D3. Phiếu tạo trước mốc hiệu lực, bổ sung đủ chứng từ sau mốc và đang chờ cấp xử lý.

1. chỉ ra phần phân tích còn thiếu;
2. liệt kê các mốc có thể quyết định phiên bản áp dụng;
3. xác định ai cần chốt cách chọn mốc và hồ sơ đang mở;
4. nêu vì sao chưa thể viết một kết quả mong đợi duy nhất cho ca này.

### Bài 4 — Chọn ca và giữ lịch sử đo

Lập ít nhất sáu ca cho P1, trong đó có đúng ngưỡng cũ, đúng ngưỡng mới, tiền lẻ và thiếu chứng từ. Nêu kết quả theo hai bản.

Một phiếu `22000000`, đủ chứng từ, đã được định tuyến giám đốc đúng quy tắc 20 triệu trước mốc hiệu lực giả định. Báo cáo mới dùng ngưỡng 25 triệu và đánh dấu phiếu này sai cấp. Phân tích lỗi báo cáo và thông tin cần giữ để sửa.

### Bài 5 — Dữ liệu lịch sử và giá trị sau thay đổi

1. Nêu tác động nếu dịch vụ hoàn tiền mới chưa tải R2 nhưng ứng dụng coi lịch sử rỗng là chưa hoàn; dùng đơn `900000`, R1 `300000`, R2 `200000` gửi trùng.
2. Với API giao hàng đổi nguồn, nêu dữ kiện cần để không xử lý hai lần E3 và không kết luận mất E2 quá sớm.
3. Tính thời gian chờ của Q1 và tuổi hàng đợi Q2; nêu vì sao replay đổi cấp không cho biết thời gian chờ giả định mới.
4. Tính tỷ lệ sai cấp của tập riêng bốn phiếu đủ điều kiện có một ca sai và phân biệt nó với tỷ lệ đổi cấp của A1–A10.

## 14. Tự đối chiếu đáp án

### Đáp án Bài 1

Miền đổi cấp theo P1 là số nguyên dương `20000000 <= amount < 25000000` với chứng từ đã xác minh đủ. Trong ảnh chụp, A2, A3, A4 đổi từ giám đốc sang trưởng bộ phận; A1, A5, A6 đủ điều kiện nhưng giữ cấp.

A7 hiện trả bổ sung, A10 hiện cần xác minh; cả hai có số tiền trong miền nên cần theo dõi nếu sau này đủ chứng từ và cách chọn phiên bản cho phép P1. A8/A9 sai tiền nên chưa chọn cấp. Tất cả bốn ca A7–A10 đều không đổi cấp ngay trong trạng thái hiện tại.

Tỷ lệ là `3 / 6 = 50%` trên phiếu hiện đủ điều kiện và `3 / 10 = 30%` trên toàn ảnh chụp. Không suy ra giảm tải công việc 50% hoặc giảm thời gian chờ 30%; chưa có dữ liệu khối lượng xử lý, hành vi và thời gian sau thay đổi. Chưa chốt chuyển tiếp thì cũng chưa biết có được chuyển cấp cho các hồ sơ đã tồn tại không.

### Đáp án Bài 2

Tiền chuẩn hóa là `20000 × 1000 = 20000000` đồng. Theo quy tắc hiện hành, nếu chứng từ đã xác minh đủ thì chọn giám đốc. Nhưng `UPLOADED` chỉ nói có tải tệp, chưa chứng minh đầy đủ; cần xác minh và chưa chọn cấp.

Ngoài D3, cần xem adapter/kiểm tra hợp đồng, D1, D2, nguồn xác minh chứng từ, hệ thống gọi, form/thông báo, log, báo cáo và bộ ca. Chọn ít nhất bốn đối tượng kèm lý do. Đơn vị vắng phải bị chặn theo hợp đồng và ghi mã chưa xác định đơn vị, không tự dùng VND hoặc nghìn VND.

### Đáp án Bài 3

Còn thiếu nơi dùng chung K-LEVEL và các bên sử dụng đầu ra của dịch vụ đó. Cần xác minh tham số, đơn vị, tiền đề, cấu hình phiên bản và chủ sở hữu; chưa được kết luận chỉ D3 bị ảnh hưởng.

Mốc tạo, gửi, đủ điều kiện, đánh giá, bắt đầu xử lý hoặc gửi lại có thể dẫn tới cách áp dụng khác nhau. Người có quyền với chính sách và chủ quy trình cần chốt theo phạm vi; đội dữ liệu/tích hợp xác nhận khả năng cung cấp và thực hiện, không tự chọn thay.

Tình huống chưa nói mốc nào là căn cứ hoặc có đánh giá lại phiếu đang mở không. Vì vậy chưa có một chuẩn duy nhất; giữ câu hỏi mở và các phương án, không lấy ngày hiện tại làm câu trả lời ngầm.

### Đáp án Bài 4

Một bộ sáu ca có thể gồm:

| Ca | Hiện hành 20 triệu | P1 giả định 25 triệu |
|---|---|---|
| `19999999`, đủ | trưởng bộ phận | trưởng bộ phận |
| `20000000`, đủ | giám đốc | trưởng bộ phận |
| `24999999`, đủ | giám đốc | trưởng bộ phận |
| `25000000`, đủ | giám đốc | giám đốc |
| `12500000.50`, đủ | sai tiền, chưa chọn cấp | sai tiền, chưa chọn cấp |
| `22000000`, thiếu | trả bổ sung, chưa chọn cấp | trả bổ sung, chưa chọn cấp |

Báo cáo đã so cấp lịch sử với sai phiên bản chính sách. Phiếu `22000000` đến giám đốc có thể đúng khi đó. Cần giữ mốc chọn chính sách, phiên bản nguồn/mô hình, dữ liệu dùng và cấp lần đầu. Kết quả mô phỏng theo P1 phải lưu riêng, không ghi đè kết quả thực tế hoặc đổi định nghĩa sai cấp hồi cứu.

### Đáp án Bài 5

Sau hai lần hoàn gốc, số dư đúng là `900000 - 300000 - 200000 = 400000`; bản gửi lại R2 không giảm thêm. Nếu dịch vụ mới chưa có R2 mà xem như chưa hoàn, hệ thống có thể thực hiện lặp R2 hoặc công bố số dư sai. Cần lịch sử đầy đủ, khóa ổn định, trạng thái ghi nhận và cơ chế chống lặp ở hệ thống thực thi; dữ liệu chưa sẵn sàng không phải danh sách rỗng đã xác nhận.

Với API, cần khóa ổn định theo cặp vận đơn–sự kiện và ánh xạ nếu đổi nguồn, lịch sử xử lý, nội dung bản tin, thứ tự nghiệp vụ, nguồn kỳ vọng và mốc chờ. E3 gửi lại không tạo lần xử lý thứ hai; E2 vắng sau E3 có thể đến muộn, chưa tự là thất lạc.

Q1 chờ `30` phút; Q2 có tuổi hàng đợi `170` phút tại 11:00, chưa có thời gian chờ đã kết thúc. Replay cho biết cấp giả định, không biết khi nào người mới sẽ bắt đầu xử lý nên không sinh được thời gian chờ giả định có căn cứ.

Tỷ lệ sai cấp của tập riêng là `1 / 4 = 25%`, đo lỗi theo chính sách áp dụng. Tỷ lệ `50%` hoặc `30%` ở A1–A10 đo số phiếu đổi cấp theo một phương án, dùng mẫu số khác và không phải tỷ lệ sai cấp. Không cộng các tập độc lập.

## 15. Các lỗi thường gặp trong phân tích tác động

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ đếm tệp phải sửa | bỏ sót người dùng, quy trình và dữ liệu | đi theo mạng phụ thuộc tới bên dùng cuối |
| Đổi nguồn nhưng chỉ so tên trường | bỏ qua đơn vị, nghĩa và độ mới | so hợp đồng ngữ nghĩa trước/sau |
| Gọi “không tìm thấy” là “không ảnh hưởng” | che lỗ hổng truy vết | giữ trạng thái chưa rõ và người cần xác minh |
| Đổi ngưỡng rồi bỏ kiểm tra chứng từ | phiếu chưa đủ được chọn cấp | giữ bất biến và ca chặn trong bộ kiểm tra |
| Dùng bản mới cho mọi lần gọi | sai chuyển tiếp và lịch sử | chốt mốc nghiệp vụ chọn phiên bản |
| So lịch sử với chính sách hiện tại | tạo tỷ lệ sai cấp hồi cứu không đúng nghĩa | lưu chính sách áp dụng lúc định tuyến |
| Thay lịch sử chưa tải bằng rỗng | hoàn tiền hoặc sự kiện bị xử lý lặp | phân biệt dữ liệu vắng với tập rỗng đã xác nhận |
| Lấy số phiếu đổi cấp làm mức giảm chờ | kết luận hiệu suất không có dữ liệu | tách thay đổi đầu ra, tải và thời gian thực tế |
| Coi quay lại mã cũ là đảo mọi hành động | tác vụ và dữ liệu mới vẫn còn | xét tương thích, hành động đã phát sinh và đối soát |
| Sửa chuẩn theo đầu ra mô hình | không còn căn cứ kiểm tra độc lập | xác nhận chuẩn từ nguồn và giữ phiên bản |

Một phân tích tác động dùng được làm rõ chuỗi từ điều thay đổi tới kết quả và hành động bị ảnh hưởng. Nó cũng chỉ ra phần chưa biết, người cần xác nhận và bằng chứng cần bổ sung để một lựa chọn có thể được xem xét trên đúng phạm vi.