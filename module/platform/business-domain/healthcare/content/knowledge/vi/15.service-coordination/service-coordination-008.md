# Xác nhận dịch vụ không thực hiện được và gửi yêu cầu xử lý viện phí

> **Trọng tâm bài học:** Xác nhận dịch vụ không thực hiện được bằng nguồn, phạm vi và phiên bản có thể kiểm chứng, rồi bàn giao đúng chủ việc viện phí. **Nguyên tắc cốt lõi:** Thông báo, xác minh, phê duyệt điều chỉnh và giao dịch hoàn là các bằng chứng khác nhau; phần đã làm và lịch sử tiền không được ghi đè để làm khớp một nhãn trạng thái.

## Mục tiêu học tập

- Phân biệt ít nhất năm đối tượng liên quan và chỉ ra đối tượng nào được phép đổi trạng thái trong một thông báo có phạm vi cụ thể.
- Mô tả các điểm bàn giao: nhận thông báo, xác minh phạm vi, viện phí nhận việc, duyệt xử lý và xác nhận giao dịch.
- Lập yêu cầu xử lý viện phí có đủ tham chiếu, phiên bản, phần việc đã làm/chưa làm và bên chịu tiền.
- Tính riêng phí cần điều chỉnh, công nợ từng bên và khoản thực sự cần hoàn trong một ca số liệu.
- Xử lý thông báo lặp, sai phiên bản, đến muộn hoặc chỉ ảnh hưởng một phần mà vẫn giữ chủ việc, quyền và lịch sử.

## 1. Phạm vi bài học

Trong điều phối dịch vụ, một đơn vị có thể gửi thông báo rằng toàn bộ hoặc một phần dịch vụ đã được giao không thực hiện được. Thông báo này cần đi qua việc xác minh nguồn, xác minh phạm vi, phân công chủ việc và bàn giao sang viện phí. Sai sót thường xuất hiện khi hệ thống gộp tất cả các bước thành một nút “Hủy và hoàn tiền”.

Bài học thuộc `BUSINESS_DOMAIN_HEALTHCARE`, tập trung vào vận hành từ lịch, tiếp nhận, lượt, chỉ định, kết quả đến viện phí/bảo hiểm. Kiến thức BA nền tảng như phân tích bên liên quan, quy tắc nghiệp vụ, trạng thái, tiêu chí nghiệm thu và truy vết yêu cầu được vận dụng từ `BUSINESS_ANALYSIS`.

> **Ranh giới nghiệp vụ:** Chỉ tiếp nhận kết luận không thực hiện được từ nguồn có thẩm quyền theo quy trình của cơ sở. Bài học không xác định nguyên nhân, điều kiện hay tiêu chí lâm sàng; không chỉ dẫn quyết định chuyên môn. Tất cả mã, số tiền, vai trò và diễn biến dưới đây là giả lập phục vụ thiết kế hệ thống, không phải quy định về viện phí, bảo hiểm hay hóa đơn đang áp dụng.

## 2. Các đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa trong bài | Điều không được tự suy ra từ thông báo |
|---|---|---|
| Hồ sơ người bệnh | Định danh người được phục vụ trong dữ liệu giả lập | Không xóa hồ sơ hoặc gộp với hồ sơ khác |
| Lịch hẹn | Cam kết về thời gian và nguồn lực dự kiến | Không mặc định mọi lịch cùng ngày đều bị hủy |
| Lượt tiếp nhận/phục vụ | Bối cảnh vận hành tập hợp các hoạt động của một lượt | Không đóng toàn bộ lượt khi chỉ một dòng dịch vụ bị ảnh hưởng |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu được tạo bởi vai trò có thẩm quyền | Không để điều phối viên tự thu hồi hay sửa nội dung ngoài quyền |
| Đơn vị/phần thực hiện | Phạm vi nhỏ cần xác nhận đã làm, còn chờ hoặc không thực hiện được | Không coi “có một phần không làm” là “chưa làm gì” |
| Kết quả | Sản phẩm đầu ra có định danh, trạng thái và phiên bản riêng | Không xóa, vô hiệu hay ghi đè kết quả đã có để khớp trạng thái viện phí |
| Dòng phí, khoản phải thu, khoản thu | Các đối tượng tài chính có liên kết nhưng khác vòng đời | Không coi giảm phí là một giao dịch hoàn tiền thành công |
| Yêu cầu xử lý viện phí | Công việc gửi đến đầu mối viện phí để xem xét | Không coi được nhận việc là được duyệt hoặc đã trả tiền |

Một lịch có thể liên quan nhiều dịch vụ. Một yêu cầu có thể có nhiều đơn vị thực hiện. Một dòng phí có thể liên quan phần người bệnh trả, phần bên bảo hiểm trả và các khoản thu đã ghi nhận. Vì vậy, khóa xác định phạm vi phải nhỏ đến mức thực sự bị ảnh hưởng, không chỉ dùng mã hồ sơ hay mã lượt.

Ví dụ: `CD-SIM-B` có ba đơn vị `B.1`, `B.2`, `B.3`. Thông báo chỉ xác nhận `B.2` và `B.3` không thực hiện được. Đơn vị `B.1` đã có dấu vết hoàn tất vẫn phải được giữ nguyên. Dịch vụ `A` cùng lượt nằm ngoài phạm vi thông báo.

## 3. Bốn loại xác nhận khác nhau

### 3.1. Xác nhận sự việc từ nguồn hợp lệ

Nguồn chịu trách nhiệm cung cấp thông báo về phần thực hiện. Điều phối viên kiểm tra nguồn và liên kết đúng đối tượng, không tự tạo kết luận dựa trên việc thấy lịch trống, kết quả chưa xuất hiện hoặc một lời nhắn chuyển tiếp.

“Chưa có kết quả”, “không thấy trong hàng đợi” và “người dùng bấm hủy trên màn hình” chưa đủ để kết luận dịch vụ không thực hiện được. Nếu mới là phản ánh, hệ thống lập công việc xác minh và giữ nội dung ở trạng thái chưa xác nhận.

### 3.2. Xác nhận phạm vi vận hành

Cần trả lời: thông báo áp dụng cho yêu cầu nào, đơn vị nào, số lượng nào, tại phiên bản nào? Phần nào đã làm, còn chờ hay vẫn có thể tiếp tục theo một công việc khác? Có lịch, yêu cầu thay thế hoặc kết quả liên quan cần chuyển chủ việc xử lý hay không?

Điều phối chỉ xác minh tính nhất quán nghiệp vụ và chuyển đúng người có quyền. Việc quyết định tiếp tục, đổi hay thu hồi một yêu cầu thuộc quy trình và thẩm quyền riêng, không được suy diễn trong bài học này.

### 3.3. Xác nhận yêu cầu viện phí đã được tiếp nhận

Bên viện phí cấp mã nhận việc, nhận chủ sở hữu và phản hồi phạm vi đã nhận. Nếu thiếu dữ kiện, họ trả yêu cầu bổ sung có nêu rõ thiếu gì, ai bổ sung. Một thông báo kỹ thuật “đã gửi” không thay cho việc có người/đơn vị nhận trách nhiệm.

### 3.4. Xác nhận kết quả tài chính

Sau đánh giá và phê duyệt, có thể phát sinh giảm dòng phí, điều chỉnh chứng từ, giảm công nợ hoặc hoàn một khoản đã thu. Mỗi loại có bằng chứng hoàn tất riêng. Chỉ đánh dấu hoàn tiền thành công khi đã có kết quả giao dịch đáng tin cậy và đối chiếu đúng khoản, đúng người nhận, đúng số tiền.

Ví dụ hiển thị nên phân biệt rõ:

- “Đã nhận thông báo; đang xác minh phạm vi.”
- “Yêu cầu `VP-SIM-008` đã được bộ phận viện phí tiếp nhận.”
- “Đã duyệt điều chỉnh; khoản hoàn đang chờ xác nhận.”
- “Khoản hoàn `HT-SIM-008` đã được xác nhận thành công và đối chiếu.”

## 4. Nguồn hợp lệ và nội dung tối thiểu của thông báo

### 4.1. Kiểm tra nguồn theo vai trò, kênh và phạm vi

Một nguồn hợp lệ trong mô hình giả lập cần thỏa cả ba nhóm kiểm tra:

1. **Danh tính và kênh:** thông báo đến từ tài khoản hoặc hệ thống đã được xác thực qua kênh tích hợp được cấu hình. Tên hiển thị hay ảnh chụp tin nhắn không thay thế danh tính đã xác minh.
2. **Thẩm quyền:** nguồn được phép xác nhận phần thực hiện cho đơn vị/cơ sở liên quan, có hiệu lực tại thời điểm phát hành. Quyền đọc lịch không đồng nghĩa quyền xác nhận không thực hiện.
3. **Ngữ cảnh và tính toàn vẹn:** có mã thông báo, phiên bản, tham chiếu yêu cầu và phần thực hiện; dữ liệu không mâu thuẫn với nguồn đã lưu hoặc thông báo khác cùng định danh.

Khi không qua kiểm tra, hệ thống vẫn có thể lưu dấu vết tiếp nhận trong vùng hạn chế và giao việc xác minh. Không đưa thông báo chưa được xác thực thành căn cứ tự động điều chỉnh viện phí.

### 4.2. Trường dữ liệu gợi ý

Đây là mô hình nghiệp vụ nội bộ giả lập, không phải thông điệp chuẩn bắt buộc.

| Nhóm | Trường cần mô tả | Mục đích |
|---|---|---|
| Nhận diện thông báo | Mã, phiên bản, thông báo được thay thế nếu có | Phân biệt lặp với bản sửa |
| Nguồn | Tài khoản/hệ thống gửi, vai trò, đơn vị xác nhận | Kiểm tra thẩm quyền |
| Thời gian | Thời điểm sự việc, phát hành, hệ thống nhận | Phát hiện thông báo đến muộn |
| Đối tượng | Mã hồ sơ giả lập, lượt, yêu cầu, dòng và đơn vị thực hiện | Khoanh đúng phạm vi |
| Phiên bản nền | Phiên bản yêu cầu và phần thực hiện đang được xác nhận | Tránh xử lý trên ảnh chụp đã cũ |
| Phân hoạch số lượng | Đã làm, không thực hiện được, còn chờ | Không xóa phần đã làm hoặc bỏ sót phần còn lại |
| Bằng chứng | Tham chiếu bản ghi vận hành được phép truy cập | Có căn cứ kiểm tra, không sao chép toàn bộ hồ sơ |
| Phân loại | Mã lý do vận hành được cơ sở cho phép dùng | Định tuyến và thống kê mà không lộ chi tiết không cần thiết |
| Chủ việc | Người/nhóm gửi, đầu mối xác minh, đầu mối nhận tài chính | Tránh hàng đợi vô chủ |

Trong bài học, mã `OPS-UNAVAILABLE` chỉ là nhãn vận hành giả lập. Không dùng nó để mô tả hoặc suy ra nguyên nhân chuyên môn.

### 4.3. Kiểm tra số lượng và xung đột

Với một phạm vi yêu cầu tại một phiên bản, các đơn vị đã làm, không thực hiện được và còn chờ phải được phân biệt, không đếm trùng. Nếu hệ thống dùng số lượng thay vì mã đơn vị, phải có cùng đơn vị tính và quy tắc tách phần được thống nhất. Không lấy “số còn lại” bằng phép trừ trên hai nguồn khác phiên bản.

Nếu đã có kết quả hoặc dấu vết hoàn tất gắn với một đơn vị bị thông báo không thực hiện được, chuyển nhánh xung đột. Chủ nguồn kiểm tra lại và phát hành xác nhận/bản sửa có thẩm quyền. Điều phối không xóa bằng chứng cũ để làm cho dữ liệu có vẻ nhất quán.

## 5. Vai trò và trách nhiệm tại các điểm bàn giao

| Vai trò giả lập | Chịu trách nhiệm | Ranh giới quyền |
|---|---|---|
| Đầu mối đơn vị thực hiện | Phát hành/xác nhận thông báo đúng phần việc và bản sửa | Không tự điều chỉnh khoản thu |
| Điều phối dịch vụ | Xác minh nguồn, đối tượng, phạm vi; lập yêu cầu; theo dõi bàn giao | Không tự phê duyệt hoàn tiền hoặc đổi quyết định chuyên môn |
| Chủ yêu cầu có thẩm quyền | Xử lý việc thay đổi yêu cầu theo quy trình riêng khi cần | Không mặc định là người có quyền xuất tiền |
| Nhân sự viện phí | Nhận việc, xác minh dòng phí, khoản thu và công nợ từng bên; lập phương án | Không suy ra phần thực hiện chỉ từ số tiền đã thu |
| Người phê duyệt tài chính | Duyệt/từ chối theo quyền và quy tắc hiệu lực | Không vượt phạm vi, hạn mức hoặc tự duyệt nếu bị cấm kiêm nhiệm |
| Người thực hiện thu/hoàn | Thực hiện giao dịch được duyệt, ghi mã giao dịch và kết quả | Không đánh dấu thành công chỉ vì đã gửi lệnh |
| Đầu mối bảo hiểm/công nợ | Xử lý ảnh hưởng hồ sơ yêu cầu thanh toán và công nợ bên chi trả | Không cam kết bên chi trả đã chấp thuận khi chưa có xác nhận |
| Kiểm soát/đối soát | Đối chiếu chuỗi chứng từ, số tiền, trạng thái và nhật ký | Quyền kiểm tra không mặc nhiên bao gồm quyền sửa giao dịch |

Mỗi công việc mở có một chủ sở hữu hiện tại và một đầu mối dự phòng theo cấu hình. Khi chuyển việc, cần ghi người giao, người nhận, phạm vi, thời điểm và trạng thái chấp nhận. Người giao tiếp tục theo dõi cho đến khi có xác nhận nhận việc hoặc cơ chế định tuyến được quy định đã tiếp quản.

Tách người đề nghị và người phê duyệt là một kiểm soát có thể được thiết kế theo mức rủi ro. Trong ca giả lập của bài, hai vai trò này phải khác nhau. Đây là giả định thiết kế, không phải khẳng định mọi cơ sở đều có cùng quy trình.

## 6. Luồng xử lý đề xuất cho mô hình giả lập

```mermaid
flowchart TD
    A["Nhận thông báo vận hành"] --> B{"Nguồn, đối tượng và phiên bản hợp lệ?"}
    B -- Không hoặc chưa rõ --> C["Giao việc xác minh; chưa tạo hiệu lực tài chính"]
    C --> B
    B -- Có --> D{"Phạm vi nhất quán với phần đã làm?"}
    D -- Xung đột --> E["Chủ nguồn và chủ việc kiểm tra; giữ lịch sử"]
    E --> B
    D -- Có --> F["Xác nhận phần bị ảnh hưởng và phần giữ nguyên"]
    F --> G["Lập yêu cầu xử lý viện phí"]
    G --> H["Viện phí xác nhận nhận việc"]
    H --> I{"Đủ căn cứ và đúng quyền?"}
    I -- Chưa đủ --> J["Yêu cầu bổ sung có chủ việc"]
    J --> I
    I -- Đủ --> K["Đánh giá điều chỉnh, công nợ, khoản hoàn"]
    K --> L{"Được phê duyệt?"}
    L -- Không --> M["Ghi lý do; bàn giao việc tồn hoặc kết thúc có căn cứ"]
    L -- Có --> N["Ghi nhận điều chỉnh và các giao dịch được duyệt"]
    N --> O{"Mỗi việc có bằng chứng hoàn tất?"}
    O -- Chưa --> P["Đối soát hoặc xử lý lỗi; không tuyên bố đã hoàn"]
    P --> O
    O -- Có --> Q["Đối chiếu các bên; đóng yêu cầu đúng phạm vi"]
```

### Bước 1: Tiếp nhận và chống xử lý trùng

Lưu định danh thông báo, phiên bản, thời điểm nhận và dấu kiểm tra nguồn. Tra cứu xem cùng thông báo/phiên bản đã có kết quả xử lý chưa. Một bản gửi lại hợp lệ được liên kết về kết quả cũ, không tạo yêu cầu tài chính mới.

### Bước 2: Xác minh đối tượng và phiên bản

Đối chiếu mã hồ sơ, lượt, yêu cầu, đơn vị thực hiện và trạng thái nguồn đang có. Nếu chỉ có mã hồ sơ hoặc tên người bệnh, yêu cầu bổ sung định danh trước khi xác nhận phạm vi. Thay đổi mã hồ sơ sau một quy trình hợp nhất đã được duyệt phải được giải quyết bằng liên kết truy vết, không tìm gần đúng theo tên để sửa tiền.

### Bước 3: Chốt phạm vi và chủ việc vận hành

Lập ảnh chụp phạm vi tại phiên bản đã xác minh: phần không thực hiện được, phần đã làm được giữ nguyên và phần còn chờ được giao cho ai. Mọi thay đổi lịch/yêu cầu liên quan phải đi qua quyền riêng tương ứng. Có thể ghi công việc phối hợp chứ không ép tất cả đối tượng sang một trạng thái chung.

### Bước 4: Lập và bàn giao yêu cầu viện phí

Điều phối lập yêu cầu có mã riêng, gửi đến hàng đợi đúng đơn vị và chờ xác nhận tiếp nhận. Nếu hệ thống đích không nhận được, công việc giữ trạng thái chờ bàn giao, có cảnh báo và chủ việc. Không để người dùng tưởng viện phí đang làm chỉ vì thông điệp đã rời hệ thống nguồn.

### Bước 5: Viện phí đánh giá và trình duyệt

Viện phí tìm đúng dòng phí và chứng từ, kiểm tra số đã thu, số còn phải thu, các điều chỉnh trước đó và trách nhiệm từng bên. Kết quả có thể là không điều chỉnh, cần bổ sung hoặc đề nghị một tập hành động tài chính. Số điều phối đề xuất chỉ là đầu vào tham khảo, chưa có hiệu lực sổ theo dõi.

### Bước 6: Thực hiện từng hành động đã được duyệt

Ví dụ một yêu cầu gồm ba hành động độc lập: giảm phí, giảm công nợ bảo hiểm và hoàn khoản người bệnh đã trả. Hệ thống theo dõi từng hành động để biết điều gì đã xong. Nếu bước hoàn bị lỗi, giữ dấu vết điều chỉnh đã thực hiện, không xóa nó rồi chạy lại cả chuỗi.

### Bước 7: Đối chiếu và đóng yêu cầu

Yêu cầu chỉ hoàn tất khi phạm vi, chứng từ và mọi hành động bắt buộc đã có kết quả cuối cùng được kiểm tra. Trường hợp chưa hoàn tiền được phải để trạng thái xử lý một phần hoặc chờ đối soát, kèm chủ việc, không dùng trạng thái hoàn tất để làm sạch hàng đợi. Nếu chuyển sang một công việc khác, phải có liên kết và quy tắc đóng/chuyển trách nhiệm rõ ràng; không che phần còn tồn.

## 7. Trạng thái vận hành, trạng thái công việc và trạng thái tiền

Các nhãn dưới đây là từ vựng nội bộ minh họa. Không phải bộ mã FHIR và không được gán trực tiếp vào tài nguyên chuẩn khi chưa có ánh xạ được thẩm định.

| Lớp | Ví dụ trạng thái | Đang trả lời câu hỏi gì? |
|---|---|---|
| Thông báo | Mới nhận, chờ xác minh, đã xác minh, xung đột, bị thay thế | Thông tin nguồn đã đủ căn cứ sử dụng chưa? |
| Phần thực hiện | Chờ, đã làm, xác nhận không thực hiện được | Đã xảy ra điều gì với đúng phần này? |
| Yêu cầu viện phí | Nháp, đã gửi, đã nhận, chờ bổ sung, đang thẩm định, được duyệt, từ chối, xử lý một phần, hoàn tất | Công việc đang ở đâu, ai giữ? |
| Hành động điều chỉnh | Đề nghị, được duyệt, đã ghi nhận, thất bại, cần đối soát | Biến động phải thu/chứng từ đã được ghi nhận chưa? |
| Giao dịch hoàn | Chưa gửi, đang xử lý, thành công, thất bại, chưa xác định | Tiền đã được trả thành công hay chưa? |

Một tổ hợp hợp lệ có thể là: thông báo đã xác minh; phần `B.2`/`B.3` không thực hiện được; yêu cầu viện phí xử lý một phần; giảm phí đã ghi nhận; hoàn tiền chưa xác định. Không được ép tổ hợp này thành “đã hoàn”.

Tham khảo mô hình dữ liệu: HL7 FHIR R4 phân biệt trạng thái yêu cầu trong `ServiceRequest` với hoạt động thực hiện, có thể theo dõi bằng `Task`. Đây là cơ sở tham khảo để tách lớp khi phân tích, không phải kết luận rằng mọi thông báo trong bài phải làm `ServiceRequest` chuyển một mã cụ thể. Xem [ServiceRequest R4, mô tả chi tiết](https://hl7.org/fhir/R4/servicerequest-definitions.html) và [Task R4](https://hl7.org/fhir/R4/task.html).

## 8. Yêu cầu xử lý viện phí cần mang theo gì?

Một yêu cầu tốt đủ để bên viện phí xác định công việc mà không cần đọc lại toàn bộ hồ sơ.

| Thành phần | Nội dung gợi ý |
|---|---|
| Mã yêu cầu và phiên bản | Mã riêng; bản thay thế và lý do sửa nếu có |
| Căn cứ nguồn | Tham chiếu thông báo đã xác minh và phiên bản cụ thể |
| Phạm vi xác nhận | Yêu cầu, đơn vị thực hiện, số lượng và phiên bản nền |
| Phần giữ nguyên | Dòng/đơn vị đã làm hoặc không bị ảnh hưởng |
| Liên kết tài chính | Tài khoản viện phí, dòng phí, chứng từ, khoản thu, hồ sơ thanh toán có liên quan |
| Hiện trạng tiền | Phải thu/đã thu/còn nợ theo từng bên; nguồn và thời điểm số liệu |
| Đề nghị | Loại việc cần xem xét; số tiền dự kiến nếu đủ căn cứ; ghi rõ chưa duyệt |
| Kiểm soát | Phiên bản tài chính kỳ vọng, yêu cầu đang mở có trùng phạm vi không |
| Trách nhiệm | Người lập, nhóm nhận, người nhận việc, đầu mối bổ sung và quy tắc nhắc việc |
| Kết quả cần trả | Được duyệt/từ chối; mã điều chỉnh; mã giao dịch; phần còn tồn |

Ví dụ rút gọn, chỉ thể hiện hợp đồng dữ liệu nghiệp vụ giả lập:

```yaml
requestId: VP-SIM-008
requestVersion: 1
sourceNotice:
  id: TB-SIM-008
  version: 1
  verification: verified
context:
  patientId: NB-SIM-1508
  encounterId: LUOT-SIM-1508
  serviceRequestId: CD-SIM-B
  expectedExecutionVersion: 7
  expectedFinanceVersion: 3
scope:
  unableUnits: [B.2, B.3]
  retainedCompletedUnits: [B.1]
  otherUnaffectedServices: [CD-SIM-A]
proposal:
  status: proposed-not-approved
  chargeReductionVnd: 600000
  patientRefundVnd: 240000
  insurerReceivableReductionVnd: 360000
ownership:
  requesterRole: service-coordinator
  receivingQueue: simulated-billing-review
  receiver: pending-acceptance
```

Đây chưa phải lệnh hoàn tiền. Trước khi duyệt và trước khi ghi nhận biến động, viện phí cần kiểm tra lại dữ liệu hiện hành. Nếu phiên bản tài chính đã đổi, phải đối chiếu lại phương án; không tiếp tục dùng số tiền cũ chỉ vì mã yêu cầu giống nhau.

Các tham chiếu đến bằng chứng nên được kiểm soát truy cập ở nơi lưu gốc. Không đính kèm bản sao toàn bộ kết quả hoặc thông tin chuyên môn vào yêu cầu viện phí nếu nhiệm vụ không cần đến chúng.

## 9. Sản phẩm mẫu: hai đơn vị không thực hiện được, một đơn vị đã làm

### 9.1. Dữ kiện ban đầu

Cơ sở giả lập `CS-SIM-15` đang phục vụ hồ sơ `NB-SIM-1508` trong lượt `LUOT-SIM-1508`. Dịch vụ chỉ được đặt tên `A`, `B` để không đưa nội dung chuyên môn vào bài. Tiền dùng VND, không xét thuế, chiết khấu, lãi hoặc phí hoàn. Việc phân bổ theo đơn vị đã được xác nhận trong dữ liệu học tập, không phải quy tắc bảo hiểm thật.

| Dịch vụ | Số lượng | Đơn giá | Thành tiền | Người bệnh chịu | Bảo hiểm giả lập chịu |
|---|---:|---:|---:|---:|---:|
| A | 1 | 500.000 | 500.000 | 200.000 | 300.000 |
| B | 3 | 300.000 | 900.000 | 360.000 | 540.000 |
| **Tổng** | | | **1.400.000** | **560.000** | **840.000** |

Mỗi đơn vị `B` được phân bổ 120.000 cho người bệnh và 180.000 cho bảo hiểm giả lập. Trước thông báo:

- Người bệnh đã nộp đủ 560.000.
- Đã nhận 300.000 từ bảo hiểm giả lập và phân bổ riêng cho dịch vụ `A`.
- Bảo hiểm giả lập còn nợ 540.000, toàn bộ thuộc dịch vụ `B`.
- Tổng tiền đã nhận là 860.000; tổng phải thu còn lại là 540.000.
- Trong mô hình học tập, chưa gửi hồ sơ yêu cầu thanh toán cho phần `B`. Ca có hồ sơ đã gửi được xét ở mục ngoại lệ.

Đơn vị có thẩm quyền phát hành `TB-SIM-008`, phiên bản 1, tham chiếu `CD-SIM-B` và phần thực hiện phiên bản 7:

| Phần thực hiện | Xác nhận vận hành | Tác động đề nghị |
|---|---|---|
| A.1 | Đã làm, không bị ảnh hưởng | Giữ nguyên |
| B.1 | Đã làm | Giữ phần phí và dấu vết/kết quả liên quan |
| B.2 | Xác nhận không thực hiện được | Gửi xem xét giảm phần phí liên quan |
| B.3 | Xác nhận không thực hiện được | Gửi xem xét giảm phần phí liên quan |

### 9.2. Các quyết định thiết kế cần thấy được

1. Điều phối kiểm tra nguồn và phiên bản trước khi xác nhận phạm vi `B.2`, `B.3`.
2. Không hủy toàn bộ `CD-SIM-B` như thể chưa làm đơn vị nào. Việc phản ánh phần còn lại trên yêu cầu gốc phải theo mô hình và quyền đã thống nhất.
3. Không đóng lượt, không đổi lịch hay dịch vụ `A` chỉ vì chúng cùng hồ sơ.
4. Không xóa kết quả/dấu vết của `B.1`.
5. `VP-SIM-008` đề xuất giảm 600.000 nhưng không đề xuất hoàn tiền mặt toàn bộ 600.000.
6. Người viện phí nhận việc xác minh lại các khoản thu/phân bổ rồi mới trình duyệt. Người lập không tự duyệt trong ca này.

### 9.3. Tính phương án tài chính

Phần không thực hiện được:

```text
Giảm phí = 2 × 300.000 = 600.000
Giảm nghĩa vụ người bệnh = 2 × 120.000 = 240.000
Giảm nghĩa vụ bảo hiểm giả lập = 2 × 180.000 = 360.000
240.000 + 360.000 = 600.000
```

Vì người bệnh đã trả đủ, khoản 240.000 được đề nghị hoàn sau kiểm tra và duyệt. Vì 360.000 phía bảo hiểm nằm trong khoản chưa thu, phương án là giảm công nợ tương ứng, không tạo giao dịch trả 360.000 cho bên chưa nộp khoản đó.

| Chỉ tiêu | Trước xử lý | Biến động được duyệt | Sau xử lý thành công |
|---|---:|---:|---:|
| Phí ròng phải trả | 1.400.000 | -600.000 | 800.000 |
| Người bệnh chịu | 560.000 | -240.000 | 320.000 |
| Bảo hiểm giả lập chịu | 840.000 | -360.000 | 480.000 |
| Tiền người bệnh đã nộp, trừ khoản hoàn | 560.000 | -240.000 | 320.000 |
| Tiền đã nhận từ bảo hiểm giả lập | 300.000 | 0 | 300.000 |
| Công nợ bảo hiểm giả lập | 540.000 | -360.000 | 180.000 |
| Tổng tiền đã nhận, trừ khoản hoàn | 860.000 | -240.000 | 620.000 |

Đối chiếu cuối ca:

```text
Phí còn lại = A.1 + B.1 = 500.000 + 300.000 = 800.000
Nghĩa vụ các bên = 320.000 + 480.000 = 800.000
Tiền ròng đã nhận + công nợ còn lại = 620.000 + 180.000 = 800.000
```

Các đẳng thức này kiểm tra phạm vi và phân bổ của ca giả lập. Chúng không thay thế phương pháp hạch toán, quy định chứng từ hoặc quyết định chi trả ngoài thực tế.

### 9.4. Dấu vết bàn giao và kết thúc ca

| Mốc nghiệp vụ | Bằng chứng cần có | Điều chưa được khẳng định ở mốc đó |
|---|---|---|
| Nhận `TB-SIM-008/v1` | Dấu kiểm tra nguồn, phiên bản, thời điểm nhận | Chưa được nói đã giảm phí |
| Xác minh phạm vi | Xác nhận `B.2`, `B.3`; giữ `B.1` và `A.1` | Chưa được nói đã duyệt hoàn |
| Viện phí nhận `VP-SIM-008/v1` | Mã nhận việc và chủ việc | Chưa được nói tiền đã về người nhận |
| Duyệt phương án | Người duyệt, phiên bản dữ liệu, các hành động và số tiền | Chưa được nói giao dịch thành công |
| Ghi điều chỉnh `DC-SIM-008` | Biến động 600.000 gắn hai đơn vị và hai bên chịu tiền | Chưa đủ để đóng yêu cầu nếu khoản hoàn còn chờ |
| Hoàn `HT-SIM-008` | Kết quả đáng tin cậy, người nhận được xác minh, 240.000 | Nếu chưa đối soát thì không che tình trạng còn tồn |
| Đối chiếu cuối | Các liên kết và số dư khớp; không có hành động bắt buộc chưa rõ | Chỉ lúc này mới đóng hoàn tất đúng phạm vi |

Việc điều chỉnh chứng từ đã phát hành phải qua quy trình tài chính/chứng từ phù hợp do cơ sở xác định. Không sửa trực tiếp số tiền của chứng từ gốc để xóa lịch sử. Tài nguyên [Invoice R4](https://hl7.org/fhir/R4/invoice.html) là nguồn tham khảo về dữ liệu hóa đơn, không phải quy định pháp lý về điều chỉnh hóa đơn hay bằng chứng rằng một khoản hoàn đã thực hiện.

### 9.5. Bộ đầu ra nghiệm thu và lý do thiết kế

Bộ bàn giao hoàn chỉnh của ca gồm: ảnh chụp phạm vi đã xác minh, yêu cầu `VP-SIM-008/v1` ở mục 8, quyết định có người duyệt, chứng từ `DC-SIM-008`, giao dịch `HT-SIM-008` và biên bản đối chiếu dưới đây. Đây là các bản ghi mô phỏng có tham chiếu, không phải lệnh gọi hệ thống hay giao dịch thật.

| Phần biên bản cuối ca | Giá trị phải thể hiện sau nhánh thành công |
|---|---|
| Phạm vi và căn cứ | `TB-SIM-008/v1`, `CD-SIM-B`, phần thực hiện v7; `B.2/B.3` không thực hiện được; giữ `B.1` và `A.1` |
| Tiếp nhận và phân quyền | Viện phí có mã nhận `VP-SIM-008/v1` và chủ xử lý; người duyệt khác người lập; bằng chứng quyền và phiên bản tại lúc ghi được liên kết |
| Điều chỉnh đã ghi | `DC-SIM-008` giảm phí 600.000: NB giảm 240.000, BH giảm 360.000; tham chiếu dòng gốc, không xóa phí ban đầu |
| Dòng tiền | `HT-SIM-008` hoàn NB 240.000 đã có xác nhận thành công và đối soát người nhận/khoản thu gốc; tiền NB ròng 320.000; BH thực nhận 300.000 |
| Kiểm soát tổng | Phí 800.000 = NB 320.000 + BH 480.000 = tiền ròng 620.000 + công nợ BH 180.000 |
| Kết luận và phần còn mở | Yêu cầu xử lý giảm/hoàn hoàn tất đúng phạm vi. Công nợ BH 180.000 còn theo dõi bởi đầu mối công nợ, không báo toàn lượt đã thanh toán đủ |

Bốn lựa chọn thiết kế giúp kiểm tra được sản phẩm này:

1. **Chốt phạm vi đến đơn vị:** `B.2/B.3` là đầu vào của điều chỉnh, không phải toàn bộ `CD-SIM-B` hoặc hồ sơ. Nhờ vậy giữ được `B.1` đã làm và tránh giảm nhầm 300.000 cho phần vẫn hợp lệ.
2. **Tách các hành động có bằng chứng riêng:** nhận việc không cho quyền chi; `DC-SIM-008` không chứng minh `HT-SIM-008` thành công. Thiết kế này biểu diễn được ca giảm phí đã xong nhưng hoàn còn tồn mà không chạy giảm phí lần nữa.
3. **Đối chiếu theo từng bên và nguồn thu:** chỉ 240.000 thuộc khoản NB đã nộp cần hoàn trong ca; 360.000 của BH là giảm phần chưa thu. Nếu chỉ lưu tổng 600.000 sẽ không giải thích được dòng tiền thực tế hoặc người có quyền nhận.
4. **Gắn phiên bản và chủ việc xuyên chuỗi:** mọi kết quả xử lý nối về đúng bản thông báo/phương án, còn yêu cầu gửi lặp nối về hành động đã có. Bản sửa hoặc dữ liệu nền mới phải được đánh giá, không bị khóa chống trùng loại bỏ và cũng không tự tạo tác động tiền mới.

**Nhánh biên tại mốc trước xác nhận hoàn:** giả sử đã ghi giảm phí nhưng nguồn chi chưa trả kết quả cuối cho `HT-SIM-008`. Theo sổ hiện có, tiền nhận ròng chưa được ghi giảm nên vẫn là 860.000, phải thu BH còn 180.000, khoản phải hoàn NB là 240.000; đối chiếu `800.000 = 860.000 + 180.000 - 240.000`. Ghi yêu cầu “xử lý một phần/chờ đối soát”, giữ một chủ việc tra giao dịch gốc và không gửi lệnh mới khác mã. Đây là số đang ghi nhận chờ đối soát, không phải khẳng định nguồn chi chắc chắn chưa trả tiền. Chỉ dùng bảng sau xử lý thành công khi xác nhận chi đã đủ; hai mốc này không được cộng dồn.

| Mã nghiệm thu | Given — dữ kiện | When — sự kiện | Then — đầu ra kiểm chứng |
|---|---|---|---|
| AC-01 | `TB-SIM-008/v1` hợp lệ cho `B.2/B.3`; `B.1/A.1` đã làm | Xác minh và lập đề nghị | Đề nghị chỉ ảnh hưởng hai đơn vị; không xóa kết quả, không đổi phạm vi còn lại |
| AC-02 | Đề nghị dựa tài chính v3, dữ liệu nay đã sang v4 | Duyệt hoặc ghi biến động | Yêu cầu đối chiếu lại dữ liệu bị ảnh hưởng và duyệt phương án phù hợp; không âm thầm dùng số cũ |
| AC-03 | `DC-SIM-008` đã ghi; `HT-SIM-008` chưa rõ kết quả | Nhận lại thông báo hoặc yêu cầu hoàn | Liên kết lần nhận với hồ sơ cũ; không giảm/chi lần hai; giữ nghĩa vụ hoàn 240.000 có chủ việc |
| AC-04 | Nguồn chi xác nhận đúng `HT-SIM-008` thành công 240.000 | Đối soát rồi nhận lại cùng phản hồi | Chỉ ghi một lần hoàn; tiền ròng 620.000, phải thu BH 180.000; lưu dấu vết nhận lặp |
| AC-05 | Người chỉ có quyền điều phối | Yêu cầu tự duyệt hoặc xuất toàn bộ kết quả sang viện phí | Từ chối hành động vượt quyền, có dấu vết phù hợp; việc bổ sung/phê duyệt vẫn có chủ, không gửi dữ liệu thừa |

## 10. Ngoại lệ phiên bản, lặp, muộn và xử lý một phần

| Tình huống | Cách xử lý nghiệp vụ trong mô hình | Sai lầm cần tránh |
|---|---|---|
| Cùng mã thông báo, cùng phiên bản, cùng nội dung gửi lại | Ghi nhận lần nhận; trả/liên kết kết quả xử lý trước; không sinh tác động tài chính mới | Dùng mỗi lần nhận làm một yêu cầu hoàn |
| Cùng mã và phiên bản nhưng khác nội dung | Đánh dấu xung đột; yêu cầu nguồn làm rõ bằng phiên bản hợp lệ; chưa dùng phần tranh chấp để ghi tiền | Tự lấy bản đến sau làm đúng |
| Phiên bản cũ đến sau phiên bản mới | Lưu dấu vết đến muộn và quan hệ phiên bản; không hạ trạng thái hay ghi đè bản đang hiệu lực | Xếp thứ tự nghiệp vụ chỉ theo thời điểm nhận |
| Bản mới sửa phạm vi trước khi duyệt | Đối chiếu, thay thế đề nghị cũ có lưu vết và duyệt trên phiên bản mới | Giữ số tiền cũ trong màn hình duyệt |
| Bản mới đến sau khi đã điều chỉnh/hoàn | Mở công việc đánh giá chênh lệch; nếu được duyệt thì tạo xử lý bù có liên kết | Xóa giao dịch cũ hoặc tự thu hồi tiền từ người nhận |
| Chỉ một phần không thực hiện được | Tách rõ phần ảnh hưởng, phần đã làm và còn chờ; giữ liên kết về yêu cầu gốc | Hoàn toàn bộ giá dịch vụ/gói mà chưa có quy tắc phân bổ |
| Phần còn lại chưa được nguồn xác nhận | Để phần đó ở công việc chờ làm rõ với chủ việc riêng | Coi mọi phần chưa có kết quả đều không làm |
| Thông báo tới sau khi lượt đóng | Mở công việc hậu kiểm có quyền, đối chiếu phiên bản và chứng từ hiện hành | Mở lại toàn bộ lượt chỉ để sửa một dòng tiền |
| Hồ sơ thanh toán bên chi trả đã gửi/đã có phản hồi | Giao đầu mối bảo hiểm/công nợ xử lý việc điều chỉnh liên quan; theo dõi xác nhận riêng | Coi giảm trong nội bộ là bên chi trả đã nhận/chấp nhận |
| Khoản hoàn gửi đi nhưng chưa biết kết quả | Tra cứu/đối soát theo cùng mã hành động; giữ trạng thái chưa xác định | Gửi khoản hoàn mới với khóa khác để “chắc đã hoàn” |
| Giảm phí đã xong nhưng hoàn thất bại | Đánh dấu xử lý một phần, lưu bước đã xong, phân công xử lý giao dịch còn tồn | Chạy lại toàn bộ giảm phí và hoàn từ đầu |
| Có kết quả xuất hiện cho phần bị báo không làm | Giao kiểm tra xung đột cho nguồn có thẩm quyền; chưa tự diễn giải kết quả | Xóa kết quả hoặc dùng viện phí để quyết định tính hợp lệ chuyên môn |

Thông báo tới muộn có thể làm thay đổi cách xử lý tài chính vì khoản thu, công nợ hoặc chứng từ đã đổi. Chậm không có nghĩa thông báo mất giá trị, nhưng cũng không cho phép bỏ qua kiểm tra mới.

Với dịch vụ theo gói hoặc quy tắc phân bổ chưa rõ, viện phí không tự chia đều giá gói theo số phần. Yêu cầu giữ ở trạng thái chờ quy tắc được xác nhận; số tiền chưa xác định phải được hiển thị như vậy thay vì gán bằng không.

## 11. Chống tác động trùng và kiểm soát thay đổi đồng thời

### 11.1. Không dùng một khóa cho mọi việc

BA cần xác định ít nhất các tầng nhận diện sau:

- **Lần truyền:** phục vụ theo dõi việc gửi/nhận. Hai lần truyền có thể mang cùng một thông báo.
- **Thông báo nghiệp vụ:** mã thông báo và phiên bản, kèm dấu kiểm tra nội dung. Dùng để biết bản nào là lặp, bản nào là bản sửa.
- **Yêu cầu xử lý:** mã yêu cầu, phạm vi và phiên bản được tiếp nhận. Hai yêu cầu khác mã vẫn có thể trùng cùng phần tiền.
- **Hành động tài chính:** mã hành động và phần nghĩa vụ cụ thể được phép tác động. Cần ngăn hai yêu cầu cùng giảm/hoàn trùng một phạm vi chưa được kiểm soát.
- **Giao dịch:** mã giao dịch, mã tham chiếu của hệ thống thanh toán nếu có và quan hệ với hành động đã duyệt.

Một bản sửa hợp lệ không được bỏ qua chỉ vì trùng mã thông báo gốc. Ngược lại, đổi mã thông báo không làm khoản hoàn lần hai trở nên hợp lệ. Cần kiểm tra cả phạm vi nghĩa vụ, các hành động đã duyệt/đã ghi nhận và phần còn được xử lý.

### 11.2. Kiểm tra phiên bản tại lúc tạo hiệu lực

Giả sử điều phối lập đề nghị khi tài chính ở phiên bản 3. Trong lúc chờ duyệt, một khoản thu mới làm dữ liệu sang phiên bản 4. Khi duyệt/ghi nhận, hệ thống phải phát hiện dữ liệu nền đã đổi, yêu cầu tính lại và duyệt lại nếu phương án bị ảnh hưởng. Không chỉ kiểm tra một lần ở màn hình đầu.

Cần kiểm soát tính nguyên vẹn của việc xác nhận quyền, phiên bản và tạo hành động, tránh hai người cùng thao tác vượt phần còn xử lý. Cơ chế kỹ thuật có thể khác nhau; tiêu chí nghiệp vụ vẫn là không ghi trùng, không ghi trên dữ liệu lỗi thời và truy được quyết định đã sử dụng phiên bản nào.

### 11.3. Ranh giới giữa hệ thống nguồn và thanh toán

Không giả định một thao tác nội bộ và một giao dịch thanh toán bên ngoài luôn thành công cùng lúc. Khi bị gián đoạn:

1. Giữ mã hành động đã tạo và trạng thái cuối đã biết.
2. Tra cứu/đối chiếu kết quả của lần thực hiện trước.
3. Chỉ thử lại khi đã biết cách bảo đảm không tạo thêm hiệu lực tiền ngoài ý muốn.
4. Nếu không xác định được, giao người có quyền xử lý đối soát; hiển thị rõ đang chờ.

Việc nhận phản hồi kỹ thuật thành công có thể chỉ là đã nhận yêu cầu. Hợp đồng với hệ thống đích phải nói rõ phản hồi nào xác nhận giao dịch đã hoàn tất.

## 12. Quyền truy cập và audit

### 12.1. Quyền tối thiểu theo công việc

Điều phối cần thấy định danh, phạm vi thực hiện, trạng thái và phần tiền đủ để bàn giao. Người xử lý viện phí cần dữ liệu tài chính và căn cứ vận hành cần thiết. Không vì cùng tham gia một lượt mà mọi vai trò đều được đọc toàn bộ kết quả hay dữ liệu chuyên môn.

Quyền phải xét cả hành động, đơn vị/cơ sở và đối tượng. Một người có quyền lập đề nghị ở cơ sở này chưa chắc có quyền duyệt cho cơ sở khác. Chuyển việc hay chuyển ca không được tự mở rộng quyền trên các liên kết đính kèm.

### 12.2. Dấu vết tối thiểu

Mỗi bước quan trọng cần truy được:

- Ai/hệ thống nào thực hiện, với vai trò và phạm vi quyền nào.
- Hành động, thời điểm sự việc và thời điểm hệ thống ghi nhận.
- Đối tượng, phiên bản trước/sau và căn cứ nguồn được sử dụng.
- Kết quả chấp nhận/từ chối/xung đột; lý do nghiệp vụ phù hợp.
- Mã liên kết từ thông báo đến yêu cầu, phê duyệt, điều chỉnh và giao dịch.
- Bằng chứng nhận việc, thay đổi chủ việc, truy cập bằng chứng và quyết định từ chối quyền.

Không ghi thông tin thẻ, bí mật xác thực, toàn văn hồ sơ hoặc chi tiết chuyên môn không cần thiết vào nhật ký. Nhật ký cũng có thể chứa dữ liệu nhạy cảm, phải được hạn chế truy cập và bảo vệ khỏi sửa/xóa tùy tiện theo chính sách.

Khi cần sửa một dữ kiện đã phát hành, ghi phiên bản/bản sửa hoặc hành động bù có liên kết, thay vì làm biến mất sự kiện cũ. Nhật ký an ninh không thay thế sổ giao dịch tài chính và cũng không tự chứng minh khoản tiền đã được trả.

Về tài liệu tham khảo, [AuditEvent R4](https://hl7.org/fhir/R4/auditevent.html) mô tả việc ghi nhận sự kiện phục vụ audit; [Provenance R4](https://hl7.org/fhir/R4/provenance.html) mô tả nguồn gốc và hoạt động tạo/sửa phiên bản tài nguyên. Hai khái niệm hỗ trợ truy vết theo các góc khác nhau, cần được thiết kế cùng dữ liệu nghiệp vụ và chứng từ gốc.

## 13. Quy tắc và tiêu chí nghiệm thu gợi ý cho BA

Các quy tắc dưới đây thuộc mô hình giả lập; khi áp dụng cho một dự án, BA phải xác minh chủ sở hữu, chính sách và nguồn dữ liệu có thẩm quyền tương ứng.

| Mã | Quy tắc | Tiêu chí kiểm tra quan sát được |
|---|---|---|
| QD-01 | Chỉ thông báo từ nguồn hợp lệ, đúng phạm vi mới được xác nhận | Thông báo ngoài quyền không tạo căn cứ điều chỉnh và có việc xác minh |
| QD-02 | Xác định phạm vi đến đơn vị/số lượng có thể kiểm tra | `B.2`, `B.3` bị ảnh hưởng; `B.1`, `A.1` giữ nguyên trong ca mẫu |
| QD-03 | Mỗi điểm bàn giao có chủ việc và trạng thái nhận việc | Có mã nhận và người/nhóm giữ việc; lỗi gửi không được hiển thị là đã nhận |
| QD-04 | Đề nghị không phải phê duyệt | Người lập không thể tự duyệt trong cấu hình ca mẫu |
| QD-05 | Điều chỉnh và hoàn tiền được theo dõi riêng | Đã giảm phí nhưng hoàn chưa rõ thì yêu cầu còn xử lý một phần |
| QD-06 | Tránh ghi trùng ở cả mức thông báo và tác động tiền | Gửi lại thông báo/nhận lại phản hồi không tạo khoản giảm/hoàn lần hai |
| QD-07 | Kiểm tra lại phiên bản trước khi tạo hiệu lực | Phiên bản nền đổi làm phát sinh đối chiếu; không âm thầm ghi theo phương án cũ |
| QD-08 | Mỗi bên chỉ được xử lý phần nghĩa vụ/khoản thu liên quan | Ca mẫu giảm công nợ bảo hiểm 360.000, không hoàn tiền 360.000 cho bảo hiểm |
| QD-09 | Hoàn tất phải có căn cứ cho từng hành động bắt buộc | Không đóng ca khi khoản hoàn ở trạng thái chưa xác định |
| QD-10 | Sửa dữ liệu không phá lịch sử | Bản sửa nối được về nguồn cũ và mọi hành động đã phát sinh |

Ví dụ kịch bản nghiệm thu:

```text
Cho trước:
  TB-SIM-008/v1 đã được xác minh cho B.2 và B.3.
  VP-SIM-008 đã được duyệt trên đúng phiên bản hiện hành.
  DC-SIM-008 đã giảm phí 600.000 và công nợ bảo hiểm 360.000.
Khi:
  Gửi khoản hoàn 240.000 nhưng phản hồi cuối chưa xác định.
Thì:
  Khoản hoàn giữ trạng thái chưa xác định.
  Yêu cầu viện phí không được đóng hoàn tất.
  Có chủ việc đối soát và liên kết tới mã giao dịch đã gửi.
  Không tự tạo khoản hoàn mới hoặc ghi giảm phí lần nữa.
```

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Một nút đổi mọi trạng thái thành “đã hủy, đã hoàn” | Không biết bước nào thực sự xong; che giao dịch còn chờ | Tách thông báo, phạm vi thực hiện, yêu cầu viện phí, điều chỉnh và hoàn; mỗi lớp dùng bằng chứng riêng |
| Dùng mã người bệnh làm phạm vi hoàn | Đụng cả dịch vụ ngoài thông báo | Đi từ thông báo tới yêu cầu, đơn vị thực hiện và dòng nghĩa vụ; ca mẫu chỉ `B.2/B.3` |
| Hoàn toàn bộ giá trị không thực hiện | Lẫn giảm phí với tiền đã thu; trả cho bên chưa nộp | Lập bảng từng bên: ca mẫu giảm 600.000 nhưng chỉ hoàn NB 240.000, BH giảm nợ 360.000 |
| Dùng trạng thái cuối để đoán lịch sử | Xóa dấu phần đã làm khi dòng bị gắn “không thực hiện” | Lưu phân hoạch đơn vị và phiên bản; giữ `B.1` cùng dấu vết/kết quả |
| Đóng yêu cầu khi viện phí bấm nhận | Mất đầu mối phê duyệt/giao dịch còn tồn | Chỉ đóng theo đầu ra được kiểm tra; nhận việc là mốc bàn giao, chưa là hoàn tất |
| Lấy thông báo đến sau làm đúng | Bản cũ hoặc cùng mã nhưng khác nội dung ghi đè bản hiện hành | So phiên bản và quan hệ thay thế; xung đột chuyển chủ nguồn làm rõ |
| Tạo giao dịch mới khi mất phản hồi | Lần cũ có thể đã chi, gây hoàn đôi | Giữ trạng thái chưa xác định và mã cũ, đối soát trước mọi thử lại; không ghi giảm phí lần nữa |
| Đưa toàn bộ hồ sơ vào audit | Lộ dữ liệu không cần thiết mà không tăng căn cứ | Chỉ lưu tham chiếu, hành động, phiên bản và kết quả cần thiết; kiểm soát quyền đọc nguồn |

## Bài thực hành

Các bài dưới đây độc lập, đều dùng dữ liệu giả lập. Không cộng số tiền của các bài vào ca xuyên suốt.

### Bài 1: Nguồn chưa đủ căn cứ

Điều phối nhận ảnh chụp tin nhắn ghi “không làm phần còn lại”, chỉ có mã hồ sơ, không có mã yêu cầu, không xác minh được người gửi. Trên lượt có hai yêu cầu dịch vụ đang mở.

Hãy xác định: việc nào có thể ghi nhận ngay, việc nào chưa được tạo hiệu lực, cần bổ sung những tham chiếu gì và ai giữ công việc xác minh. Không đề xuất nguyên nhân hay tiêu chí chuyên môn.

### Bài 2: Phân biệt giảm phí và hoàn tiền

Một dòng có bốn đơn vị, giá mỗi đơn vị 200.000. Người bệnh chịu 80.000 và bên chi trả giả lập chịu 120.000 trên mỗi đơn vị. Đã nhận toàn bộ 320.000 từ người bệnh; chưa nhận tiền từ bên chi trả. Hai đơn vị đã làm, hai đơn vị được nguồn hợp lệ xác nhận không thực hiện được. Chưa có điều chỉnh nào khác.

Lập phương án đề nghị gồm: phí giảm, phần nghĩa vụ mỗi bên giảm, khoản có thể đề nghị hoàn sau duyệt, công nợ còn lại và các phép đối chiếu. Nêu rõ vì sao tổng giảm không bằng tiền hoàn trong ca này.

### Bài 3: Bản sửa sau khi đã xử lý một phần

Một yêu cầu đã ghi giảm phí theo bản thông báo 1; khoản hoàn đang chưa xác định kết quả. Sau đó nguồn hợp lệ gửi bản 2 sửa phạm vi và tham chiếu thay thế bản 1.

Hãy mô tả các công việc cần mở để kiểm tra bản sửa, khoản hoàn đã gửi và chênh lệch tài chính. Xác định dữ kiện không được xóa, điều gì phải ngăn xử lý trùng và những trạng thái không được hiển thị là hoàn tất.

### Bài 4: Thiết kế bàn giao và nghiệm thu toàn luồng

Ca này độc lập. `ORD-EX4/v2` gồm hai đơn vị `X.1/X.2`, mỗi đơn vị 250.000 đồng; NB chịu 100.000 và bảo hiểm giả lập chịu 150.000 trên mỗi đơn vị. `X.1` đã thực hiện, `X.2` được nguồn có quyền xác nhận không thực hiện bằng `NOTICE-EX4/v1`. Người bệnh đã nộp 200.000, BH chưa trả; chưa có điều chỉnh hoặc khoản tiền nào khác. Chính sách ca đã cho phép giảm toàn bộ phí `X.2` và hoàn đúng khoản NB đã nộp sau phê duyệt.

Điều phối `DP-EX4` chỉ được lập đề nghị; `VP-EX4` nhận việc và lập phương án; `DUYET-EX4` duyệt độc lập; `TN-EX4` thực hiện hoàn. Dữ liệu nền lúc duyệt vẫn đúng phiên bản đã xác minh. Sau ghi giảm, giao dịch hoàn mất phản hồi, rồi nhận được xác nhận cuối thành công đúng số tiền. Thông báo thành công ấy được gửi lại một lần.

Đầu ra cần nộp:

1. Bản bàn giao có căn cứ, phạm vi giữ/giảm, đề nghị tiền, chủ việc và phần dữ liệu không cần gửi.
2. Bảng trước chi hoàn và sau xác nhận thành công: phí, nghĩa vụ từng bên, tiền ròng, phải thu và phải hoàn.
3. Bốn tiêu chí Given–When–Then cho: quyền duyệt; mất phản hồi; xác nhận thành công lặp; kết luận còn công nợ. Không thực hiện giao dịch thật.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Có thể ghi phản ánh chưa xác minh trong phạm vi hạn chế, lưu nguồn được cung cấp và giao một chủ xác minh cho điều phối. Chưa được xác nhận không thực hiện, thay đổi yêu cầu, giảm phí hay hoàn tiền. Cần mã yêu cầu/dòng và đơn vị cụ thể, phiên bản, thời điểm sự việc, nguồn có thẩm quyền, bằng chứng phần đã làm/không làm/còn chờ và liên kết đúng lượt. Do đang có hai yêu cầu mở, riêng mã hồ sơ không khoanh được phạm vi; chủ nguồn có quyền phải làm rõ, điều phối giữ theo dõi đến khi bàn giao hợp lệ.

**Bài 2.** Phí ban đầu 800.000 = NB 320.000 + bên chi trả 480.000. Hai đơn vị không làm tạo đề nghị giảm phí 400.000: NB giảm 160.000, bên chi trả giảm 240.000. Sau duyệt, nghĩa vụ còn 400.000 = NB 160.000 + bên chi trả 240.000. Đề nghị hoàn NB 160.000 từ khoản đã thu; không hoàn bên chi trả vì chưa nhận tiền của họ. Trước chi: tiền giữ 320.000, phải thu 240.000, phải hoàn 160.000; `400.000 = 320.000 + 240.000 - 160.000`. Sau chi được xác nhận: tiền ròng 160.000, phải thu 240.000, phải hoàn 0. Tổng giảm lớn hơn hoàn vì có 240.000 giảm nghĩa vụ chưa thu. Lúc mới lập phương án không được gọi số đề nghị là bút toán hoặc tiền đã hoàn.

**Bài 3.** Chủ nguồn xác minh nội dung/thẩm quyền và quan hệ thay thế của bản 2; điều phối khoanh phạm vi thay đổi cùng việc còn mở; viện phí so sánh phương án cũ với dữ liệu hiện hành; đầu mối giao dịch tra khoản hoàn đã gửi bằng đúng mã tham chiếu. Giữ bản 1, bản 2, quyết định/điều chỉnh đã ghi và trạng thái cuối đã biết của giao dịch. Chưa biết kết quả thì giữ phần tiền đang xử lý, không tạo một khoản hoàn mới để áp bản 2. Sau xác minh mới trình quyết định chênh lệch/hành động bù có liên kết; không tự thu hồi tiền. Yêu cầu vẫn xử lý một phần hoặc chờ đối soát, không báo đã hoàn/tất toán khi bằng chứng chưa đủ. Đề không cho số tiền bản 2 nên không thể tự tính khoản chênh hoặc mặc định bằng 0.

**Bài 4.** Bản bàn giao nối `NOTICE-EX4/v1 → ORD-EX4/v2 → X.2 → dòng phí/khoản thu nguồn`; giữ `X.1` và bằng chứng đã làm. Đề nghị giảm phí 250.000, giảm NB 100.000/BH 150.000, hoàn NB 100.000 sau duyệt. `DP-EX4` theo dõi đến nhận việc; `VP-EX4` chịu phương án; `DUYET-EX4` duyệt; `TN-EX4` giữ việc hoàn khi mất phản hồi. Viện phí không cần nội dung kết quả chuyên môn hoặc toàn bộ hồ sơ; chỉ tham chiếu và dữ liệu đủ kiểm chứng phạm vi/quyền.

| Mốc sau điều chỉnh phí | Phí/nghĩa vụ còn | Tiền NB ròng đã ghi nhận | BH thực nhận | Phải thu BH | Phải hoàn NB |
|---|---:|---:|---:|---:|---:|
| Chưa có xác nhận chi | 250.000 = 100.000 + 150.000 | 200.000 | 0 | 150.000 | 100.000 |
| Chi hoàn xác nhận thành công | 250.000 = 100.000 + 150.000 | 100.000 | 0 | 150.000 | 0 |

Trước chi: `250.000 = 200.000 + 150.000 - 100.000`; sau chi: `250.000 = 100.000 + 150.000`. Việc nhận lặp thông báo thành công không đổi các số này.

- **GWT-1:** Given DP chỉ có quyền lập, When tự duyệt, Then từ chối và ghi dấu vết, giữ phương án chờ đúng người duyệt.
- **GWT-2:** Given giảm đã ghi và hoàn mất phản hồi, When hỏi kết quả, Then hiển thị chờ đối soát, giữ chủ TN, tra giao dịch cũ và chưa ghi giảm tiền giữ theo sổ.
- **GWT-3:** Given xác nhận thành công đúng khoản hoàn đã đối chiếu, When nhận lại cùng thông báo, Then chỉ một lần chi 100.000; giữ lịch sử nhận lặp, không chi/giảm lần hai.
- **GWT-4:** Given hoàn đã xong nhưng BH còn 150.000, When đóng việc giảm/hoàn, Then có thể kết luận hoàn tất đúng phạm vi với công nợ còn mở có đầu mối; không công bố đã thu đủ toàn lượt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lịch hẹn không xuất hiện và chưa có kết quả chưa đủ để xác nhận dịch vụ không thực hiện được?
2. Cần giữ riêng những trạng thái nào khi giảm phí đã xong nhưng hoàn tiền chưa rõ kết quả?
3. Trong ca xuyên suốt, vì sao không hoàn 600.000 cho người bệnh và không trả 360.000 cho bảo hiểm giả lập?
4. Một thông báo cùng mã/phiên bản nhưng khác nội dung có được tự lấy bản đến sau không? Chủ việc tiếp theo là ai?
5. Bản sửa đến sau khi đã ghi tiền phải được truy vết thế nào để không phá lịch sử?
6. Phản hồi “đã nhận yêu cầu” từ một hệ thống thanh toán còn thiếu gì để kết luận hoàn tiền thành công?
7. Việc xác nhận nguồn, xác nhận phạm vi và phê duyệt tài chính có thể thuộc cùng một quyền duy nhất không? Cần phân tích rủi ro gì nếu gộp?

<details>
<summary>Đáp án gợi ý cho 7 câu tự kiểm tra</summary>

1. Hai dấu hiệu thiếu vắng chỉ nói dữ liệu đang chưa thấy, không chứng minh sự việc không xảy ra. Cần nguồn có quyền xác nhận đúng yêu cầu, phần và phiên bản; nếu chưa đủ thì mở việc xác minh.
2. Giữ riêng trạng thái thông báo/phạm vi, yêu cầu viện phí xử lý một phần, điều chỉnh đã ghi và giao dịch chưa xác định. Phần giảm không chạy lại; phần hoàn còn chủ đối soát và chưa được ghi như tiền đã ra.
3. Tổng 600.000 gồm NB 240.000 đã nộp và BH 360.000 chưa thu. Chỉ 240.000 là khoản hoàn NB trong giả định ca; 360.000 giảm công nợ BH, không tạo tiền chi cho bên chưa trả.
4. Không tự lấy bản đến sau. Đó là xung đột định danh/phiên bản; chủ nguồn làm rõ bằng bản hợp lệ, điều phối theo dõi, viện phí chưa dùng phần tranh chấp tạo thêm hiệu lực tiền.
5. Lưu cả nguồn cũ/mới, quan hệ thay thế, quyết định và chứng từ đã phát sinh. Đánh giá phần chênh trên dữ liệu hiện hành rồi trình hành động bù có quyền nếu cần; không sửa/xóa tiền đã ghi để làm như chưa có việc trước đó.
6. Cần kết quả cuối đáng tin cậy theo hợp đồng với nguồn chi, đối chiếu mã giao dịch, khoản thu gốc, người nhận và số tiền. “Đã nhận yêu cầu” mới là tiếp nhận xử lý, không chứng minh chi thành công.
7. Không gộp chỉ vì đều liên quan cùng một lượt. Phải phân tích rủi ro tự tạo căn cứ, tự duyệt sai phạm vi/hạn mức, sửa trạng thái để vượt kiểm soát và lộ dữ liệu; ca giả lập tách người lập/người duyệt, quyền xác nhận vận hành khác quyền xuất tiền.

</details>

## Checklist nghiệm thu

- [ ] Thông báo nối đúng hồ sơ, lượt, yêu cầu và đơn vị thực hiện; không chỉ dùng mã người bệnh.
- [ ] Có bằng chứng danh tính nguồn, thẩm quyền, phiên bản và thời điểm.
- [ ] Phạm vi đã làm, không thực hiện được và còn chờ không đếm trùng hoặc bị mất.
- [ ] Phần giữ nguyên trong ca gồm `A.1/B.1`, cùng lịch sử/kết quả liên quan.
- [ ] Các mốc gửi, nhận việc, duyệt, ghi điều chỉnh và giao dịch có chủ/bằng chứng riêng.
- [ ] Người lập không tự duyệt trong ca; quyền được kiểm lại đúng phạm vi và lúc tạo hiệu lực.
- [ ] Dữ liệu nền đổi phiên bản dẫn tới đối chiếu lại, không dùng âm thầm phương án cũ.
- [ ] Đối chiếu riêng phí 800.000, nghĩa vụ 320.000/480.000, thu ròng 620.000 và BH còn 180.000 ở nhánh thành công.
- [ ] Khoản hoàn chưa rõ vẫn là phải hoàn 240.000, chưa được trừ khỏi tiền đang giữ.
- [ ] Nhận lặp không ghi giảm/chi hai lần; bản sửa hợp lệ vẫn có luồng đánh giá chênh lệch.
- [ ] Việc còn mở có chủ xử lý; hoàn tất giảm/hoàn không bị ghi thành đã thu đủ công nợ.
- [ ] Nhật ký và bàn giao chỉ chứa dữ liệu cần thiết; nguồn gốc, từ chối quyền và hành động bù truy vết được.

## Tài liệu tham khảo

Các tài liệu HL7 chính thức dưới đây dùng phiên bản cố định R4 (4.0.1) để người học đối chiếu khái niệm dữ liệu. Các trạng thái và mã nội bộ của bài không được coi là ánh xạ chuẩn đã hoàn thành.

- [HL7 FHIR R4: ServiceRequest, Detailed Descriptions](https://hl7.org/fhir/R4/servicerequest-definitions.html): tham khảo yêu cầu dịch vụ, định danh và quan hệ giữa các yêu cầu.
- [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html): tham khảo theo dõi công việc, chủ thể tham gia và tiến trình thực hiện.
- [HL7 FHIR R4: Invoice](https://hl7.org/fhir/R4/invoice.html): tham khảo đối tượng hóa đơn và liên kết dữ liệu tài chính; không thay quy định chứng từ địa phương.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo ghi nhận sự kiện audit và kiểm soát truy cập nhật ký.
- [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo nguồn gốc, tác nhân và phiên bản dữ liệu được tạo/sửa.

Quy trình, số tiền, phân bổ và tiêu chí nghiệm thu trong bài là đề xuất thiết kế cho dữ liệu học tập. Trước triển khai thực tế phải được các chủ nghiệp vụ có thẩm quyền xác nhận, đặc biệt ở quyền thay đổi yêu cầu, phân bổ nghĩa vụ, chứng từ, giao dịch và trao đổi với bên chi trả.
