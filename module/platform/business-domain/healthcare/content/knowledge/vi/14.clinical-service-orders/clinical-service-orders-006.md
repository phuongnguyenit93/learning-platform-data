# Nhận diện chỉ định trùng để người có thẩm quyền xác nhận xử lý

> **Trọng tâm bài học:** Hệ thống tập hợp bằng chứng về khả năng trùng, trình đúng người xác nhận và kiểm soát tác động đến dòng thu. **Nguyên tắc cốt lõi:** Cảnh báo chỉ mở việc xác minh, không cho phép phần mềm tự quyết định làm, bỏ hay thay đổi chỉ định; quyết định, phiên bản và các tác động sửa/hoàn phải truy nguyên được riêng.

## Mục tiêu học tập

Sau bài này, người học có thể thực hiện các việc sau trên dữ kiện giả lập:

- Phân loại một tập tình huống thành gửi lặp kỹ thuật, nghi trùng nghiệp vụ, lặp có chủ đích hoặc chưa đủ bằng chứng.
- Chỉ ra khóa nguồn, phiên bản và quan hệ cần đối chiếu mà không dùng tiêu chí chuyên môn y tế.
- Mô tả một hồ sơ xác minh có người phụ trách, quyết định được phân quyền và các bước sửa/hoàn tách biệt.
- Xác định dòng thu nào bị chặn, tại sao bị chặn, ai được gỡ chặn và bằng chứng cần có khi đóng vụ việc.
- Đối chiếu một ví dụ giả lập từ bản ghi chỉ định tới khoản người bệnh trả, phần bên bảo hiểm chịu và nhật ký xử lý.

## 1. Bối cảnh và phạm vi

Trong chuỗi lịch hẹn → tiếp nhận → lượt → chỉ định → kết quả → viện phí/bảo hiểm, một yêu cầu xuất hiện hai lần có thể do truyền lại thông điệp, nhập lại trên hai màn hình hoặc hai yêu cầu độc lập có chủ đích. Nếu chỉ so mã dịch vụ rồi xóa bản ghi thứ hai, hệ thống có thể làm mất yêu cầu hợp lệ và đứt dấu vết tiền, kết quả hoặc trách nhiệm xử lý.

Bài chỉ đề cập vận hành y tế, không cung cấp tiêu chí trùng lâm sàng, chẩn đoán hoặc điều trị.

Các kiến thức BA nền tảng như cách lập yêu cầu, mô hình trạng thái và tiêu chí chấp nhận đã có trong BUSINESS_ANALYSIS. Bài này vận dụng chúng cho **BUSINESS_DOMAIN_HEALTHCARE**, tập trung vào ranh giới vận hành và trách nhiệm giữa các bộ phận. Toàn bộ mã, giá, tỷ lệ và chính sách trong ví dụ là dữ liệu giả lập, không đại diện cho chính sách viện phí, quyền lợi bảo hiểm hoặc quy định pháp luật thực tế.

## 2. Ba loại hiện tượng cần phân biệt

| Loại | Bằng chứng vận hành điển hình | Cách hệ thống phản ứng | Điều không được suy ra |
|---|---|---|---|
| Gửi lặp kỹ thuật | Cùng phạm vi nguồn, cùng định danh thao tác, cùng phiên bản và cùng nội dung nghiệp vụ theo hợp đồng tích hợp | Trả lại kết quả xử lý đã có; không tạo thêm chỉ định, dòng thu hoặc phiếu hoàn | Mọi yêu cầu giống tên dịch vụ đều là gửi lặp |
| Nghi trùng nghiệp vụ | Hai định danh yêu cầu khác nhau nhưng có dấu hiệu vận hành cần đối chiếu, chẳng hạn cùng lượt và mã dịch vụ đã ánh xạ | Tạo hồ sơ nghi trùng, hiển thị bằng chứng và chuyển người được phân quyền | Chỉ định thứ hai sai hoặc không còn cần thiết |
| Lặp có chủ đích | Người có thẩm quyền xác nhận đây là các yêu cầu độc lập hoặc các lần được chủ động tách; có quan hệ và lý do được ghi nhận | Giữ các yêu cầu độc lập; xử lý trạng thái, thực hiện và tài chính theo quyết định/chính sách phù hợp | Mọi cảnh báo sau này của cặp đó đều được bỏ qua, hoặc mặc nhiên được thu hai lần |

**Chưa đủ bằng chứng** là một kết quả hợp lệ của việc phân loại. Ví dụ, nguồn gửi thiếu mã yêu cầu hoặc danh tính chưa được xác minh. Không ép trường hợp này thành “không trùng” để vượt qua kiểm soát.

### 2.1. Gửi lặp khác với thay đổi phiên bản

Giả sử nguồn `SRC-A` gửi yêu cầu `REQ-101`, phiên bản `1`, lần đầu qua thông điệp `MSG-01`. Phản hồi bị mất nên nguồn gửi lại bằng `MSG-02`.

- Hai mã thông điệp khác nhau chỉ cho biết có hai lần truyền.
- Nếu hợp đồng xác định `SRC-A + REQ-101 + phiên bản 1 + loại thao tác tạo` là cùng một thao tác và nội dung nghiệp vụ khớp, đích trả lại `ORD-101` đã tạo.
- Nếu cùng khóa thao tác nhưng nội dung thay đổi, đây là **xung đột**, không phải một gửi lặp an toàn. Hệ thống từ chối tự ghi đè và chuyển kiểm tra nguồn.
- Nếu nhận phiên bản `2` của `REQ-101`, phải áp dụng quy tắc cập nhật và kiểm tra thứ tự phiên bản. Không tự coi đó là chỉ định mới, cũng không bỏ qua mọi thay đổi chỉ vì mã nguồn giống nhau.

Khả năng xử lý lại cùng thao tác mà không tạo thêm tác động được gọi là **tính lũy đẳng**. Nó giải quyết lặp truyền tin theo hợp đồng, không chứng minh hai yêu cầu khác mã có cùng ý nghĩa nghiệp vụ.

### 2.2. Nghi trùng không đồng nghĩa với sai

Hai yêu cầu cùng mã dịch vụ và cùng lượt chỉ đủ làm ứng viên rà soát trong chính sách giả lập. Có thể có yêu cầu mới độc lập, một yêu cầu thay thế, dữ liệu ánh xạ sai hoặc nhập lặp. Hệ thống cần trình mối quan hệ và chờ xác nhận, thay vì ghi thông báo khẳng định “chỉ định thừa”.

Không xây dựng quy tắc kiểu “cùng dịch vụ trong N giờ thì tự hủy”. Khoảng thời gian, nếu được chủ quy trình phê duyệt để khoanh vùng tìm kiếm dữ liệu, chỉ là giới hạn truy vấn; không phải căn cứ kết luận trùng hoặc quyết định chuyên môn.

## 3. Giữ đúng ranh giới đối tượng

| Đối tượng | Vai trò trong xác minh | Ranh giới cần giữ |
|---|---|---|
| Hồ sơ người bệnh | Xác định đối tượng được tham chiếu và chất lượng liên kết định danh | Nghi hồ sơ trùng phải qua quy trình xác minh hồ sơ; không tự gộp vì chỉ định giống nhau |
| Lịch hẹn | Cho biết kế hoạch tiếp nhận | Hai lịch trùng không tự chứng minh có hai chỉ định; hủy lịch không tự hủy mọi chỉ định |
| Lượt | Ngữ cảnh vận hành của yêu cầu | Cùng người bệnh có thể có nhiều lượt; không chuyển chỉ định giữa lượt để làm mất cảnh báo |
| Chỉ định | Yêu cầu có định danh, nguồn, tác giả, phiên bản và vòng đời | Mã dịch vụ không phải định danh duy nhất của chỉ định |
| Công việc thực hiện | Trạng thái tiếp nhận/đang xử lý/hoàn tất của từng đầu việc | Cảnh báo không được tự thay đổi quyết định hoặc trạng thái thực hiện chuyên môn |
| Kết quả | Sản phẩm có mã, phiên bản và liên kết chỉ định thực sự đã được đáp ứng | Hai kết quả không phải hai bản sao chỉ vì chỉ định có vẻ giống nhau |
| Dòng phí và phân bổ trách nhiệm | Khoản phải thu gắn với sự kiện tính phí và bên chịu trách nhiệm | Không xóa phiếu thu hoặc chuyển phần bảo hiểm sang người bệnh chỉ để cân số |
| Hồ sơ nghi trùng | Tập bằng chứng, người xử lý, kết luận và các tác vụ khắc phục | Trạng thái “đã kết luận” không có nghĩa mọi khoản hoàn đã xong |

Trong thiết kế tích hợp, FHIR R4 phân biệt `ServiceRequest` với `Task`; tài liệu cũng có các trường định danh, nhóm yêu cầu và quan hệ thay thế. Đây là điểm tham khảo cho việc giữ riêng yêu cầu, công việc và quan hệ giữa yêu cầu, không phải một bộ quy tắc xác nhận trùng sẵn dùng. [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html)

## 4. Dữ liệu cần có trước khi trình người xác nhận

### 4.1. Bằng chứng định danh và nguồn

Một bản ghi ứng viên nên hiển thị tối thiểu:

| Nhóm | Dữ liệu minh họa | Mục đích |
|---|---|---|
| Phạm vi nguồn | Cơ sở giả lập `FAC-DEMO`, hệ thống `SRC-A`, miền định danh | Tránh nhầm hai mã cùng giá trị do hai nơi cấp |
| Định danh | `source_order_id`, `source_line_id`, `target_order_id` | Đối chiếu đúng yêu cầu và đúng dòng, không chỉ phiếu nhóm |
| Phiên bản | Phiên bản tại nguồn, phiên bản tại đích, thời điểm phát sinh và tiếp nhận có múi giờ | Phân biệt cập nhật, sự kiện đến muộn và ảnh chụp bằng chứng cũ |
| Truyền tin | Mã thông điệp, mã tương quan, khóa lũy đẳng nếu có | Tìm đường đi và phát hiện xử lý lại cùng thao tác |
| Ngữ cảnh | Hồ sơ đã xác minh, lượt, lịch liên quan nếu có, đơn vị yêu cầu | Phân biệt các bối cảnh vận hành; chỉ hiển thị trong phạm vi được phép |
| Dịch vụ | Mã nguồn, mã chuẩn nội bộ, phiên bản ánh xạ, đơn vị và số lượng | Nhận diện khác biệt do ánh xạ; cùng nhãn hiển thị không đủ kết luận |
| Quan hệ | Thuộc nhóm nào, thay thế yêu cầu nào, tách từ dòng nào, lần độc lập nào | Không nhầm gói với thành phần hoặc bản thay thế với gửi lặp |
| Tác động | Công việc, kết quả, dòng phí, phiếu thu, hồ sơ bảo hiểm và trạng thái từng đối tượng | Xác định đầu mối khắc phục và tránh thao tác trên chứng từ không liên quan |

**Ba loại phiên bản không được đánh đồng:** phiên bản chỉ định, phiên bản ánh xạ dịch vụ và phiên bản chính sách nhận diện. Một cảnh báo phải ghi được cả ba khi chúng ảnh hưởng đến bằng chứng. Dấu thời gian mới hơn không tự thay thế cho số phiên bản hoặc quan hệ cập nhật được nguồn xác nhận.

### 4.2. Dữ liệu thiếu hoặc mâu thuẫn

- Thiếu mã yêu cầu nguồn: đánh dấu chất lượng dữ liệu không đạt; không dùng họ tên và mã dịch vụ để tự tạo khóa thay thế.
- Cùng mã yêu cầu nhưng khác người bệnh hoặc khác lượt ngoài quy tắc cập nhật: giữ nguyên bằng chứng, chặn thao tác ghi không an toàn và chuyển kiểm tra nguồn/định danh.
- Phiên bản cũ đến sau phiên bản mới: ghi nhận nhận tin nhưng không làm lùi trạng thái đã xác nhận.
- Nguồn không có phiên bản: hợp đồng tích hợp phải nêu cơ chế nhận diện thay đổi, thứ tự và xung đột. Nếu chưa có, đưa vào hàng đợi xác minh, không tự đoán bằng giờ nhận.
- Cùng dịch vụ nhưng hai phiên bản danh mục ánh xạ khác nhau: trình người phụ trách danh mục xác minh. Một thay đổi ánh xạ không được âm thầm đổi bằng chứng cũ.

Chỉ đọc dữ liệu cần cho nhiệm vụ. Màn hình thu ngân có thể cần mã dòng phí, số tiền và trạng thái chặn; không vì tham gia hoàn tiền mà được mở toàn bộ hồ sơ hoặc nội dung kết quả.

## 5. Quy tắc nhận diện theo tầng

### Tầng A: ngăn phát sinh lặp kỹ thuật

Hợp đồng tích hợp xác định khóa lũy đẳng và nội dung dùng để so khớp. Trong ví dụ:

```text
Phạm vi khóa: FAC-DEMO / SRC-A / thao tác CREATE
Khóa thao tác: REQ-101 / dòng L1 / phiên bản 1

Cùng khóa + cùng nội dung nghiệp vụ:
  Trả kết quả xử lý cũ; không phát sinh tác động mới.
Cùng khóa + nội dung khác:
  Báo xung đột; không ghi đè; lưu dấu vết và chuyển kiểm tra.
Khóa mới:
  Tiếp tục kiểm tra ngữ cảnh và nhận diện ứng viên nghiệp vụ.
```

Phải xử lý cả hai thông điệp đến đồng thời. Nếu chỉ kiểm tra “đã có chưa” trên màn hình rồi tạo, hai phiên có thể cùng vượt qua. Yêu cầu nghiệp vụ cần nói rõ kết quả cuối: chỉ một yêu cầu đích và một tác động tính phí cho cùng thao tác nguồn; lần sau nhận lại kết quả trước, kể cả sau mất kết nối. Đây là yêu cầu nhất quán, không phải chỉ một thông báo giao diện.

FHIR R4 mô tả `conditional create`, trong đó điều kiện tìm kiếm xác định tài nguyên tương đương; một kết quả khớp không tạo mới, nhiều kết quả khớp trả lỗi điều kiện không đủ chọn lọc. Tính năng này phụ thuộc khả năng máy chủ và không thay cho xác minh trùng nghiệp vụ hoặc kiểm soát thu tiền của toàn hệ thống. [HL7 FHIR R4: Conditional create](https://hl7.org/fhir/R4/http.html#ccreate)

### Tầng B: lập ứng viên nghi trùng nghiệp vụ

Chính sách mô phỏng `DUP-OPS-v1` dùng các tín hiệu hành chính để **mở hồ sơ rà soát**, chẳng hạn:

1. Định danh yêu cầu khác nhau.
2. Cùng người bệnh đã xác minh và cùng lượt.
3. Mã dịch vụ được ánh xạ về cùng mã nội bộ theo phiên bản danh mục đã biết.
4. Chưa có quan hệ độc lập/thay thế được xác nhận giải thích tình huống.

Các tín hiệu trên không phải tiêu chí y khoa. Không tính điểm từ triệu chứng, kết quả hoặc khoảng cách giữa các lần dịch vụ để suy ra có cần chỉ định hay không. Nếu không tìm thấy ứng viên trong phạm vi truy vấn, giao diện chỉ được nói “chưa phát hiện ứng viên theo chính sách này”, không khẳng định “không có trùng”.

Một cặp có thể nằm trong nhóm ba hay nhiều bản ghi. Hồ sơ cần giữ toàn bộ thành viên và các kết luận theo cặp khi cần; không tự áp dụng tính bắc cầu để kết luận mọi thành viên đều trùng. Ví dụ A liên quan B và B liên quan C chưa chứng minh A, B, C là cùng một yêu cầu.

### Tầng C: xác nhận bởi con người

Màn hình trình người có thẩm quyền phải cho thấy:

- Định danh và phiên bản đang được so sánh, cùng các khác biệt cụ thể.
- Vì sao hồ sơ được mở, chính sách và dữ liệu nguồn tạo cảnh báo.
- Trạng thái thực hiện và tài chính mới nhất; các điểm đang thiếu hoặc còn xung đột.
- Các lựa chọn: xác nhận bản ghi phát sinh trùng, xác nhận yêu cầu độc lập/lặp có chủ đích, xác nhận quan hệ thay thế hoặc chưa đủ bằng chứng.
- Phạm vi quyết định: yêu cầu nào, dòng nào, phiên bản nào; không có nút “xóa mọi bản trùng”.

Người xác nhận phải nhập lý do và tham chiếu bằng chứng phù hợp. Nếu việc xác nhận liên quan đến nhu cầu chuyên môn, chỉ vai trò có thẩm quyền chuyên môn tương ứng mới được quyết định. BA, nhân viên tích hợp và thu ngân không được quyết định thay. Không gợi ý mặc định “hủy bản mới nhất”; bản mới nhất không mặc nhiên là bản sai.

## 6. Vai trò, trạng thái và kiểm soát quyết định

### 6.1. Phân quyền theo trách nhiệm

| Vai trò giả lập | Được làm | Không được làm chỉ vì có vai trò này |
|---|---|---|
| Nhân viên tiếp nhận/điều phối | Báo nghi trùng, bổ sung mã lịch/lượt, theo dõi hàng đợi trong phạm vi phụ trách | Tự kết luận nhu cầu chuyên môn hoặc sửa người bệnh của chỉ định |
| Người được phân quyền xác nhận chỉ định | Đối chiếu và ghi quyết định đúng phạm vi thẩm quyền; yêu cầu xác minh thêm | Tự sửa chứng từ đã thu nếu không có quyền tài chính |
| Đơn vị thực hiện | Xác nhận trạng thái công việc, bàn giao thông tin thay đổi | Xóa kết quả để phù hợp kết luận trùng |
| Thu ngân | Xem phần tiền, dừng giao dịch thu bị chặn, thực hiện khoản hoàn đã được duyệt | Gỡ cảnh báo để thu hoặc tự chuyển nghĩa vụ bảo hiểm |
| Kế toán/bộ phận bảo hiểm | Đối chiếu phân bổ, điều chỉnh công nợ và hồ sơ theo quyền | Chọn chỉ định nào nên được thực hiện |
| Quản trị tích hợp | Truy vết nguồn, xử lý thông điệp lỗi theo quy trình | Sửa lịch sử hoặc giả danh người phê duyệt nghiệp vụ |
| Kiểm soát/kiểm toán | Đọc bằng chứng được cấp quyền và đối chiếu chuỗi thao tác | Chỉnh sửa nhật ký để đóng hồ sơ |

Trong chính sách giả lập, người đề xuất điều chỉnh tài chính và người duyệt điều chỉnh được tách khi có chứng từ đã thu. Đơn vị triển khai phải xác định cách phân nhiệm phù hợp của mình; bảng này không phải yêu cầu pháp lý chung.

### 6.2. Tách trạng thái hồ sơ khỏi trạng thái các đối tượng

```mermaid
flowchart TD
    A["Tiếp nhận thông điệp hoặc báo nghi trùng"] --> B{"Cùng thao tác nguồn?"}
    B -->|Khớp khóa và nội dung| C["Trả kết quả cũ, ghi nhận lần gửi lại"]
    B -->|Xung đột hoặc không đủ dữ liệu| D["Hàng đợi xác minh nguồn"]
    B -->|Hai yêu cầu khác nhau| E{"Có tín hiệu vận hành?"}
    E -->|Có| F["Mở hồ sơ nghi trùng và kiểm soát dòng thu liên quan"]
    E -->|Chưa có| G["Tiếp tục quy trình theo quyền, không khẳng định không trùng"]
    F --> H["Người có thẩm quyền đối chiếu phiên bản hiện tại"]
    H --> I{"Kết luận"}
    I -->|Chưa đủ bằng chứng| J["Chờ bổ sung, có chủ sở hữu và hạn xử lý"]
    I -->|Độc lập hoặc lặp có chủ đích| K["Ghi quan hệ và quyết định, xem xét gỡ chặn"]
    I -->|Bản ghi phát sinh trùng| L["Tạo các tác vụ sửa trạng thái và tài chính được duyệt"]
    I -->|Quan hệ thay thế| M["Xử lý theo quy trình thay thế có liên kết"]
    L --> N["Đối chiếu thực hiện, kết quả, thu, hoàn và công nợ"]
    K --> N
    M --> N
    N --> O{"Các tác vụ bắt buộc hoàn tất?"}
    O -->|Chưa| P["Đã kết luận nhưng còn khắc phục"]
    O -->|Đủ bằng chứng| Q["Đóng hồ sơ, giữ lịch sử"]
```

Hồ sơ có thể qua các trạng thái nội bộ `OPEN`, `IN_REVIEW`, `WAITING_EVIDENCE`, `DECIDED`, `REMEDIATION_PENDING`, `CLOSED`. Đây là nhãn mô phỏng của **hồ sơ xác minh**, không phải bảng mã FHIR và không được gán trực tiếp thành trạng thái chỉ định, kết quả hay thanh toán.

Mọi quyết định phải kiểm tra lại phiên bản trước khi áp dụng. Nếu người A đang xem chỉ định phiên bản 1 còn đơn vị thực hiện đã cập nhật phiên bản 2, hệ thống báo bằng chứng đã đổi và yêu cầu đối chiếu lại. Không tự áp quyết định cũ lên phiên bản mới. Quyết định điều chỉnh sai phải được sửa bằng quyết định tiếp nối, không sửa đè nội dung phê duyệt cũ.

Hồ sơ chờ lâu cần có người nhận, hạn xử lý theo chính sách và tuyến chuyển cấp. Cảnh báo tài chính không được âm thầm trở thành lệnh ngừng dịch vụ; mọi thay đổi liên quan công việc thực hiện phải theo quy trình có thẩm quyền riêng. Luồng ngoại lệ có kiểm soát phải nêu rõ tác động nào được phép tiếp tục, ai duyệt, trong thời hạn nào và nghĩa vụ đối chiếu sau đó.

## 7. Chặn thu trùng ở đúng dòng và đúng thời điểm

### 7.1. Hai loại chặn khác nhau

1. **Ngăn tái tạo một tác động đã biết:** cùng khóa sự kiện tính phí hoặc giao dịch thanh toán đã xử lý thì không tạo thêm. Đây là kiểm soát chống lặp kỹ thuật.
2. **Tạm giữ giao dịch tài chính đang nghi vấn:** với hai yêu cầu khác mã, chính sách có thể chặn dòng thu ứng viên để chờ xác nhận. Trạng thái hiển thị là “chờ xác minh”, không phải “đã xác nhận không phải trả”.

Trong ca giả lập của bài, quy tắc là: khi mở hồ sơ, đặt chặn đối với **dòng thu ứng viên phát sinh sau**, không đóng băng các khoản không liên quan. Dòng gốc chỉ tiếp tục nếu liên kết và phân bổ đã được xác minh. Nếu chưa xác định được dòng nào là gốc, chuyển xác minh cả nhóm bị ảnh hưởng, không tự chọn theo thời điểm. Chính sách khác phải được chủ quy trình phê duyệt trước khi áp dụng.

### 7.2. Điều kiện kiểm tra khi thu

Một giao dịch thu mới cho dòng bị rà soát chỉ được tiếp tục khi:

- Quyền của người thao tác hợp lệ và dòng phí thuộc đúng hồ sơ/lượt/bên trả.
- Không còn chặn đang hiệu lực, hoặc có ngoại lệ tài chính được duyệt đúng phạm vi.
- Quyết định gỡ chặn áp dụng đúng tập yêu cầu và phiên bản đã xác nhận.
- Số phải thu còn lại được tính từ số đã ghi nhận, phân bổ và điều chỉnh hợp lệ; không lấy lại tổng phí ban đầu.
- Khóa giao dịch thu chưa được xử lý; tiền nhận từ kênh ngoài đã được đối chiếu để tránh thu lần nữa khi mất phản hồi.

Các điều kiện phải kiểm tra ngay tại lúc cam kết giao dịch, không chỉ lúc mở màn hình. Nếu chặn được tạo sau khi màn hình thanh toán đã mở, nút thu cũ cũng không được vượt qua. Hai cửa sổ thanh toán đồng thời phải không làm tăng tổng thu vượt nghĩa vụ hợp lệ.

Thu ngân không được bỏ cảnh báo bằng cách tạo dòng “dịch vụ khác”, chuyển sang lượt khác hoặc ghi khoản thu ngoài liên kết. Quyền ngoại lệ phải chỉ rõ dòng, số tiền, lý do và người duyệt; vẫn phải lưu chứng từ và tiếp tục đối chiếu.

### 7.3. Khi đã phát sinh tiền hoặc hồ sơ bảo hiểm

| Trạng thái liên quan | Việc cần kiểm tra sau quyết định được duyệt |
|---|---|
| Chưa tính phí | Ngăn phát sinh mới cho bản ghi đã được xác nhận xử lý; giữ bằng chứng nguồn |
| Đã tính phí, chưa thu | Điều chỉnh dòng phí/phân bổ theo quyền; không chỉ ẩn khỏi giao diện |
| Đã thu người bệnh | Lập điều chỉnh và nghĩa vụ hoàn theo số thực thu, người nhận, kênh và điều kiện được duyệt |
| Đã gửi hồ sơ bảo hiểm, chưa nhận tiền | Tạo tác vụ sửa/thu hồi/đối chiếu theo quy trình bên nhận; theo dõi xác nhận, chưa coi là hoàn tất chỉ vì đã gửi yêu cầu sửa |
| Đã nhận tiền từ một bên thanh toán | Xác định nghĩa vụ hoàn/khấu trừ/đối trừ được duyệt cho đúng bên; không tự bù sang người khác |
| Đã có kết quả hoặc công việc đang xử lý | Bổ sung đánh giá của đơn vị có thẩm quyền; không suy ra kết quả nào sai và không xóa kết quả |

Một quyết định “bản ghi phát sinh trùng” không tự xác định số hoàn. Khoản phí hợp lệ còn lại, sự kiện thực hiện, chứng từ, hợp đồng và khoản đã thanh toán phải được đối chiếu. Không mặc định mọi trường hợp đều được miễn, hoàn toàn bộ hay chuyển nghĩa vụ giữa các bên.

## 8. Sản phẩm mẫu: gửi lại, nhập lặp và sửa khoản đã thu

### 8.1. Dữ kiện cố định

Cơ sở `FAC-DEMO` dùng hồ sơ giả lập `PAT-032`, lịch `APT-032` và lượt `VIS-032`. Các liên kết định danh đã được xác minh, không có thao tác gộp hồ sơ trong ca này.

Dịch vụ minh họa `SV-DEMO-X` không mô tả kỹ thuật hay chỉ định y khoa. Mỗi dòng có số lượng 1, đơn giá 300.000 đồng theo bảng giá mô phỏng `PRICE-v1`. Phân bổ giả lập đã được duyệt cho từng dòng: người bệnh 120.000 đồng, bên bảo hiểm mô phỏng 180.000 đồng. Đây không phải tỷ lệ bảo hiểm áp dụng thực tế. Không có thuế, giảm giá, phí khác hoặc khoản thanh toán ngoài bảng.

| Bản ghi | Nguồn và phiên bản | Liên kết | Trạng thái ban đầu |
|---|---|---|---|
| `ORD-101` | `SRC-A / REQ-101 / L1 / v1` | `PAT-032`, `VIS-032`, `SV-DEMO-X` | Dòng phí `CHG-101` đã ghi nhận; người bệnh đã trả 120.000 đồng |
| `ORD-102` | `SRC-A / REQ-102 / L1 / v1` | Cùng hồ sơ, lượt và mã dịch vụ | Được nhập qua một phiên khác, chưa có công việc thực hiện hoặc kết quả; dòng phí `CHG-102` đã thu 120.000 đồng do kiểm soát cũ chưa có chặn |
| `MSG-101B` | Gửi lại thao tác tạo `REQ-101 / L1 / v1` | Nội dung nghiệp vụ khớp bản đầu | Chỉ là lần truyền lại sau mất phản hồi, chưa có bản ghi đích mới |
| `CLM-102` | Hồ sơ bảo hiểm mô phỏng gắn `CHG-102` | Đã gửi phần yêu cầu thanh toán 180.000 đồng | Chưa nhận tiền; cần theo dõi xác nhận điều chỉnh |

Với `CHG-101`, phần bảo hiểm 180.000 đồng cũng chưa được thanh toán. Cả hai dòng đều đã được ghi nhận phải thu trong sổ mô phỏng. Hai phiếu thu người bệnh là `RCPT-101` và `RCPT-102`, mỗi phiếu 120.000 đồng. Không có dữ kiện nào cho phép người học suy ra nhu cầu chuyên môn từ hai mã dịch vụ giống nhau.

### 8.2. Xử lý theo thứ tự sự kiện

**Bước 1. Nhận thông điệp gửi lại.** Hệ thống kiểm tra phạm vi nguồn, khóa thao tác và nội dung của `MSG-101B`; trả lại kết quả tạo `ORD-101`. Không tạo `ORD-103`, dòng phí hoặc phiếu thu mới. Nhật ký nhận tin vẫn giữ cả lần đầu và lần gửi lại.

**Bước 2. Mở hồ sơ nghi trùng.** Chính sách `DUP-OPS-v1` phát hiện `ORD-101` và `ORD-102` có cùng liên kết vận hành nhưng khác yêu cầu nguồn. Tạo `DUP-CASE-01`, ghi phiên bản bằng chứng và chặn mọi khoản thu bổ sung cho `CHG-102`. Vì đã thu trước khi mở hồ sơ, chặn này không tự hoàn ngược tiền cũ.

**Bước 3. Xác nhận bằng con người.** Người được phân quyền tại cơ sở đối chiếu hai yêu cầu nguồn, quan hệ giữa chúng và trạng thái thực hiện mới nhất. Trong dữ kiện giả lập, người này xác nhận `ORD-102` là bản ghi phát sinh do nhập lặp, giữ tham chiếu tới `ORD-101`; quyết định được lưu là `DEC-01`. Bài không đưa ra tiêu chí chuyên môn dẫn đến kết luận đó. Nếu người có thẩm quyền chưa kết luận được, phải giữ hồ sơ chờ xác minh thay vì tiếp tục các bước dưới như thể đã trùng.

**Bước 4. Áp dụng quyết định đúng phiên bản.** Hệ thống đối chiếu lại phiên bản. Khi không có thay đổi, tạo phiên bản tiếp nối của `ORD-102` để ghi việc ngừng hiệu lực theo quy trình đã được duyệt, giữ nguyên bản v1 và nguồn gốc. Không xóa `REQ-102`, không đổi mã người bệnh và không viết đè `ORD-101`. Trạng thái của `ORD-101` không bị thay đổi tự động bởi thao tác này.

**Bước 5. Điều chỉnh tài chính theo phê duyệt.** Người phụ trách tài chính duyệt chứng từ `ADJ-102`, giảm 300.000 đồng nghĩa vụ của `CHG-102`: người bệnh giảm 120.000 đồng, bảo hiểm giảm 180.000 đồng. Phiếu thu cũ vẫn còn. Khoản 120.000 đồng đã thu trở thành nghĩa vụ phải hoàn cho người bệnh, không được coi là “chưa từng thu”.

**Bước 6. Thực hiện hoàn và sửa hồ sơ bảo hiểm.** Tác vụ `REF-102` hoàn 120.000 đồng cho đúng người nhận/kênh được xác nhận; chỉ ghi hoàn thành khi có kết quả thanh toán đã đối chiếu. Bộ phận bảo hiểm gửi điều chỉnh `CLM-102` và theo dõi xác nhận. Trong sổ nội bộ, phần phải thu của `CHG-102` đã giảm theo `ADJ-102`; trạng thái đối chiếu bên ngoài vẫn chờ cho tới khi có xác nhận điều chỉnh. Nếu bên nhận chưa xác nhận, hồ sơ chưa được đóng.

**Bước 7. Đối chiếu rồi đóng.** Có bằng chứng hoàn thành hoàn tiền, xác nhận điều chỉnh bảo hiểm và kiểm tra không còn tác vụ thực hiện/kết quả mồ côi liên quan `ORD-102`. `DUP-CASE-01` mới chuyển đóng. `ORD-101`, `CHG-101` và phần bảo hiểm của dòng hợp lệ vẫn được theo dõi theo quy trình riêng.

### 8.3. Bảng kiểm số liệu của ca

| Chỉ tiêu | Trước điều chỉnh | Điều chỉnh/hoàn | Sau hoàn tất |
|---|---:|---:|---:|
| Tổng phí được ghi nhận cho hai dòng | 600.000 | −300.000 | 300.000 |
| Trách nhiệm người bệnh | 240.000 | −120.000 | 120.000 |
| Trách nhiệm bảo hiểm mô phỏng | 360.000 | −180.000 | 180.000 |
| Tiền đã thu từ người bệnh, ghi nhận lũy kế | 240.000 | Không xóa phiếu thu | 240.000 |
| Tiền đã hoàn cho người bệnh, ghi nhận lũy kế | 0 | +120.000 | 120.000 |
| Tiền thuần giữ lại từ người bệnh | 240.000 | −120.000 | 120.000 |
| Tiền bảo hiểm đã nhận | 0 | 0 | 0 |
| Phải thu bảo hiểm còn lại | 360.000 | −180.000 | 180.000 |

Đối chiếu sau cùng:

```text
Phí hợp lệ còn lại = 300.000
                  = 120.000 trách nhiệm người bệnh + 180.000 trách nhiệm bảo hiểm

Tiền người bệnh thuần = 240.000 đã thu - 120.000 đã hoàn = 120.000
Người bệnh còn phải trả = 120.000 - 120.000 = 0
Bảo hiểm còn phải trả = 180.000 - 0 đã nhận = 180.000

Tiền thuần + phải thu còn lại = 120.000 + 180.000 = 300.000
```

Tại thời điểm đã duyệt điều chỉnh nhưng hoàn tiền chưa thành công, 120.000 đồng là **khoản còn phải hoàn**, không phải tiền thuần cuối cùng đã giảm. Màn hình và báo cáo phải phân biệt số được duyệt hoàn với số thực hoàn.

### 8.4. Các nhánh ngoại lệ của cùng ca

- **Xác nhận lặp có chủ đích:** Nếu quyết định của người có thẩm quyền là hai yêu cầu độc lập, không dùng `DEC-01` và không tự thực hiện các chứng từ điều chỉnh trên. Ghi quyết định khác cùng bằng chứng; phần thu được rà soát và gỡ chặn theo quyền. Không mặc định miễn phí hoặc tính hai khoản chỉ từ kết luận độc lập.
- **Phiên bản thay đổi trong lúc duyệt:** Nếu `ORD-102` phát sinh công việc hoặc kết quả trong khi màn hình xác nhận còn mở, từ chối áp dụng quyết định dựa trên phiên bản cũ, chuyển đối chiếu lại. Không suy luận kết quả đó phải bị xóa hay gán sang `ORD-101`.
- **Hoàn tiền mất phản hồi:** Giữ `REF-102` ở trạng thái chờ đối chiếu, kiểm tra mã giao dịch với kênh thanh toán. Gửi lại có cùng khóa tác vụ không được tạo thêm một khoản hoàn 120.000 đồng.
- **Bảo hiểm từ chối điều chỉnh:** Giữ tác vụ mở và chuyển bộ phận chịu trách nhiệm xử lý tranh lệch. Không tự tăng phần người bệnh lên 300.000 đồng.
- **Lịch `APT-032` bị hủy:** Không suy ra trạng thái của hai chỉ định hoặc phiếu thu. Cần kiểm tra quyết định và quan hệ riêng của từng đối tượng.
- **Sau đóng phát hiện quyết định sai:** Mở hồ sơ/phiên bản xử lý tiếp nối có liên kết tới `DUP-CASE-01`, ghi lý do và người duyệt; không xóa lịch sử hoàn, cũng không tự thu lại nếu chưa xác lập nghĩa vụ và quyền xử lý.

### 8.5. Điểm phân tích thiết kế và đầu ra bàn giao

1. **Khóa thao tác khác bằng chứng nghi trùng:** `MSG-101B` trả lại `ORD-101`, còn `REQ-102` cần `DUP-CASE-01` và người xác nhận. Chọn hai tầng này để không tạo phí từ lần gửi lại nhưng cũng không loại nhầm yêu cầu độc lập chỉ vì giống mã dịch vụ.
2. **Quyết định có phạm vi và phiên bản:** `DEC-01` chỉ áp dụng lên các phiên bản đã đối chiếu; mọi biến động cần được kiểm tra lại. Chọn kiểm soát này để một màn hình cũ không ghi đè công việc vừa phát sinh hoặc sửa dòng ngoài thẩm quyền.
3. **Kết luận tách khỏi khắc phục:** `ADJ-102`, `REF-102` và phản hồi sửa `CLM-102` được theo dõi riêng. Chọn thiết kế này vì duyệt giảm nghĩa vụ, thực hoàn và xác nhận bên ngoài là ba bằng chứng khác nhau; không bước nào được suy ra từ bước khác.
4. **Chặn tài chính đúng đối tượng:** Chặn thu bổ sung `CHG-102` không biến thành lệnh ngừng công việc hoặc đóng băng mọi khoản của `VIS-032`. Nhờ vậy kiểm soát tiền không vượt sang quyết định chuyên môn và không ảnh hưởng các dòng không liên quan.

Bộ sản phẩm vận hành hoàn chỉnh của ca gồm hồ sơ `DUP-CASE-01` với nguồn/phiên bản, quyết định `DEC-01`, liên kết từ phiên bản tiếp nối của `ORD-102` về v1 và `ORD-101`, cùng bộ chứng từ `RCPT-101`, `RCPT-102`, `ADJ-102`, `REF-102` và xác nhận sửa `CLM-102`. Đầu ra số học là bảng mục 8.3; đầu ra hành vi có thể kiểm thử là AC-01–AC-10 dưới đây. Chỉ khi các bằng chứng bắt buộc khớp, hồ sơ mới có đầu ra `CLOSED`; khoản bảo hiểm 180.000 đồng của dòng hợp lệ vẫn là công nợ theo dõi riêng, không cản đóng hồ sơ nghi trùng đã được khắc phục đầy đủ.

## 9. Yêu cầu nghiệm thu theo hành vi vận hành

Những tiêu chí dưới đây là yêu cầu của **hệ thống giả lập trong bài**, cần được chủ quy trình xác nhận nếu vận dụng ở một đơn vị thật.

| Mã | Điều kiện và hành vi cần quan sát |
|---|---|
| AC-01 | Khi nhận lại cùng thao tác nguồn với nội dung khớp, trả cùng mã đích; tổng chỉ định và tổng dòng phí không tăng, kể cả hai lần đến đồng thời |
| AC-02 | Cùng khóa thao tác nhưng khác nội dung tạo xung đột có mã tra cứu; không ghi đè người bệnh, lượt hoặc dịch vụ |
| AC-03 | Hai yêu cầu khác mã đáp ứng tín hiệu hành chính tạo hồ sơ nghi trùng và hiển thị lý do; không tự kết luận hay tự hủy chỉ định |
| AC-04 | Người không có quyền chỉ xem được phần được cấp và không thể xác nhận hoặc gỡ chặn qua bất kỳ kênh thao tác nào |
| AC-05 | Quyết định có người xác nhận, thời điểm, lý do, bằng chứng và phiên bản; dữ liệu đổi sau lúc mở màn hình buộc đối chiếu lại |
| AC-06 | Khi `CHG-102` đang bị chặn, một màn hình thu đã mở trước đó cũng không cam kết thêm giao dịch cho dòng này |
| AC-07 | Một quyết định chỉ điều chỉnh đúng yêu cầu/dòng và trách nhiệm được duyệt; không sửa khoản khác của cùng lượt |
| AC-08 | `ADJ-102` giữ phiếu thu gốc, `REF-102` có liên kết và chỉ thực hiện một lần; thông điệp phản hồi hoàn bị gửi lại không làm tăng tiền hoàn |
| AC-09 | Chưa nhận xác nhận sửa `CLM-102` hoặc chưa đối chiếu được hoàn tiền thì hồ sơ ở trạng thái còn khắc phục, không báo đã hoàn tất |
| AC-10 | Người kiểm soát được cấp quyền lần theo được từ cảnh báo đến quyết định, phiên bản nguồn, điều chỉnh và chứng từ mà không cần sửa lịch sử |

Không lấy chỉ tiêu “giảm số chỉ định” làm thước đo thành công. Các chỉ số vận hành phù hợp hơn gồm tỷ lệ hồ sơ có người nhận, thời gian chờ xác nhận theo tuyến, số tác động tài chính lặp bị ngăn, số hồ sơ đóng thiếu bằng chứng và tỷ lệ cảnh báo được xác nhận là độc lập. Cần đọc chúng theo ngữ cảnh, không gây áp lực buộc người xác nhận kết luận trùng.

## 10. Audit và truy nguyên: giữ được lý do lẫn hậu quả

Mỗi sự kiện quan trọng nên trả lời được: ai hoặc hệ thống nào, với vai trò nào, làm gì, trên đối tượng/phiên bản nào, lúc nào, vì lý do gì, theo quyết định/chính sách nào và kết quả ra sao.

Ví dụ bản ghi nghiệp vụ giả lập:

```text
case_id: DUP-CASE-01
activity: CONFIRM_DUPLICATE_RECORD
actor_id: AUTH-DEMO-07
actor_role: Người được phân quyền xác nhận
source_refs: SRC-A/REQ-101/L1/v1 ; SRC-A/REQ-102/L1/v1
target_refs: ORD-101/v1 ; ORD-102/v1
policy_version: DUP-OPS-v1
mapping_version: MAP-DEMO-v1
decision_id: DEC-01
reason_code: INPUT_REPEAT_CONFIRMED
financial_follow_up: ADJ-102 ; REF-102 ; CLM-102
outcome: DECISION_RECORDED_REMEDIATION_REQUIRED
```

Khi triển khai phải có thời điểm sự kiện, thời điểm ghi nhận, định danh giao dịch tương quan và kết quả thành công/thất bại. Không dùng bản minh họa trên làm schema đầy đủ. Nhật ký xác nhận không thay thế chứng từ tài chính; mã `REF-102` tồn tại cũng chưa chứng minh tiền đã hoàn.

Cần giữ các lớp dấu vết khác nhau:

- **Truy nguyên nội dung:** dữ liệu/phiên bản đến từ đâu, được biến đổi theo ánh xạ nào, ai tạo hoặc ký quyết định. FHIR R4 `Provenance` là nguồn tham khảo về hoạt động tạo, sửa và các tác nhân của một phiên bản tài nguyên. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html)
- **Audit thao tác:** ai truy cập, xác nhận, bị từ chối, gỡ chặn hoặc gửi điều chỉnh. FHIR R4 `AuditEvent` cung cấp mô hình sự kiện audit và lưu ý về bảo vệ tính toàn vẹn cùng giới hạn truy cập nhật ký. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html)
- **Chứng từ và đối chiếu:** khoản thu, khoản hoàn, phân bổ người trả và xác nhận bên ngoài. Đây là bằng chứng tác động tài chính, không thể thay bằng một dòng log “đã xử lý”.

Quản trị viên kỹ thuật không được sửa audit để che một cảnh báo sai hoặc một lần hoàn thất bại. Cần ghi sự kiện sửa sai tiếp nối, giới hạn người đọc nhật ký, không ghi toàn bộ nội dung kết quả hay dữ liệu riêng tư vào thông báo lỗi khi không cần thiết. Một thông điệp gửi lại có thể có nhiều dấu vết truyền tin nhưng chỉ một tác động nghiệp vụ; không xóa các dấu vết đó vì nhìn có vẻ trùng.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa trong yêu cầu nghiệp vụ |
|---|---|---|
| Dùng tên dịch vụ làm khóa duy nhất | Nhầm tên đồng nghĩa, phiên bản danh mục hoặc yêu cầu độc lập | Dùng định danh nguồn cho chống gửi lặp; mã/ánh xạ chỉ là bằng chứng lập ứng viên |
| Tự hủy chỉ định mới nhất | Vượt quyền và có thể tác động yêu cầu hợp lệ | Trình bằng chứng cho người có thẩm quyền; áp quyết định đúng dòng/phiên bản |
| Hợp nhất hồ sơ và chỉ định trong cùng nút xử lý | Mất liên kết và làm sai chủ thể chịu phí | Tách quy trình xác minh hồ sơ, lượt và chỉ định; liên kết các hồ sơ công việc nếu cần |
| Chỉ kiểm tra trùng lúc tạo | Bỏ lọt nhập đồng thời, cập nhật phiên bản và gửi lại sau lỗi | Kiểm soát lũy đẳng xuyên luồng, kiểm tra lại khi cam kết giao dịch và áp quyết định |
| Cảnh báo nhưng nút thu vẫn hoạt động bình thường | Người dùng có thể thu thêm trong khi chờ xác minh | Xác định chặn theo dòng và kiểm tra tại điểm ghi nhận tiền |
| Đã thu rồi chỉ đổi trạng thái thành hủy | Báo cáo che mất tiền đã nhận và khoản phải hoàn | Giữ phiếu thu, tạo điều chỉnh, nghĩa vụ hoàn và đối chiếu thực hoàn |
| Đã gửi sửa bảo hiểm là đóng vụ việc | Bỏ sót công nợ/tranh lệch ngoài hệ thống | Tách gửi yêu cầu với nhận xác nhận; giao chủ sở hữu tác vụ tồn |
| Xóa kết quả gắn bản ghi nghi trùng | Mất lịch sử và không còn truy nguyên | Giữ kết quả và các phiên bản; mọi sửa liên kết/nội dung qua quy trình được duyệt riêng |
| Một lần xác nhận độc lập làm tắt mọi cảnh báo tương lai | Những lần nhập lặp khác không còn được phát hiện | Giới hạn quyết định theo đúng tập yêu cầu và phiên bản; thay đổi quan trọng cần rà soát lại |
| Dùng số cảnh báo đã đóng làm KPI duy nhất | Khuyến khích đóng sớm khi chưa có bằng chứng | Theo dõi việc hoàn tất tác vụ và chất lượng quyết định, không chỉ số lượng đóng |

## Bài thực hành

Các bài dưới đây độc lập với ca ở mục 8, không cộng tiền giữa các bài. Chỉ giải bằng dữ kiện vận hành; nếu cần kết luận chuyên môn thì câu trả lời phải chỉ ra vai trò có thẩm quyền cần tiếp nhận.

### Bài 1: Phân loại bốn sự kiện

1. Hai thông điệp cùng phạm vi `FAC-T/SRC-T`, cùng khóa tạo `REQ-T1/L1/v1`, nội dung nghiệp vụ khớp, phản hồi lần đầu bị mất.
2. Hai yêu cầu khác mã, cùng hồ sơ/lượt đã xác minh và cùng mã dịch vụ; chưa có xác nhận mối quan hệ.
3. Hai yêu cầu khác mã đã được người có thẩm quyền xác nhận là độc lập; quyết định ghi rõ hai mã và phiên bản.
4. Hai thông điệp cùng khóa như sự kiện 1 nhưng một bản tham chiếu người bệnh khác.

Với mỗi sự kiện, ghi loại xử lý, thông tin cần giữ và một điều hệ thống không được tự làm.

### Bài 2: Quyết định đã cũ

Người duyệt mở hồ sơ ở `ORD-T2/v1`. Trước khi họ xác nhận, đích nhận `v2` với thay đổi trạng thái công việc. Giao diện vẫn gửi xác nhận cho v1. Hãy nêu phản hồi mong đợi, trạng thái hồ sơ và cách bảo đảm có người theo dõi tiếp. Không suy đoán nội dung hay giá trị chuyên môn của công việc.

### Bài 3: Đối chiếu điều chỉnh

Một bài tập riêng có hai dòng minh họa, mỗi dòng 250.000 đồng; mỗi dòng phân bổ người bệnh 100.000 đồng, bên trả thứ ba 150.000 đồng. Người bệnh đã trả đủ cả hai dòng, bên trả thứ ba chưa trả. Một dòng được người có thẩm quyền xác nhận là bản ghi phát sinh trùng; quyết định tài chính đã duyệt giảm toàn bộ dòng đó và hoàn đúng 100.000 đồng đã thu. Tác vụ hoàn đã đối chiếu thành công, điều chỉnh bên trả thứ ba đã được xác nhận.

Tính phí hợp lệ còn lại, trách nhiệm mỗi bên, thu người bệnh thuần, công nợ bên trả thứ ba và nêu các chứng từ không được xóa.

### Bài 4: Còn việc nhưng đã kết luận

Hồ sơ giả lập `CASE-T4` đã có quyết định `DEC-T4` đúng phiên bản, điều chỉnh nội bộ đã duyệt, nhưng kênh hoàn tiền chưa rõ kết quả và bên bảo hiểm chưa xác nhận sửa. Dòng phí ứng viên vẫn bị chặn; có một cửa sổ thu mở trước lúc đặt chặn và thông báo hoàn tiền có thể được gửi lại. Không có quyền ngoại lệ nào được duyệt.

Hãy thiết kế đầu ra gồm: trạng thái hồ sơ, hai tác vụ cần giao ai theo dõi và bằng chứng còn thiếu; tiếp đó viết bốn tiêu chí Given–When–Then kiểm tra cửa sổ thu cũ, thông báo hoàn gửi lại, nỗ lực đóng khi còn thiếu xác nhận và điều kiện đóng khi đã đủ bằng chứng. Không tự đổi phần bảo hiểm sang người bệnh để đóng hồ sơ.

## Câu hỏi tự kiểm tra

1. Tại sao hai mã thông điệp khác nhau có thể chỉ tương ứng một chỉ định?
2. Cùng hồ sơ, lượt và mã dịch vụ có đủ để tự hủy một chỉ định không?
3. Vì sao cần giữ riêng trạng thái hồ sơ nghi trùng, chỉ định, kết quả và thanh toán?
4. Quyết định xác nhận lặp có chủ đích có tự cho phép thu thêm không?
5. Khi cùng khóa lũy đẳng nhưng khác nội dung, vì sao không nên trả lại kết quả cũ như gửi lặp bình thường?
6. Phê duyệt hoàn tiền khác thực hoàn thế nào, và khác biệt này ảnh hưởng gì tới đóng hồ sơ?
7. Cần làm gì nếu kết luận trước đó bị phát hiện sai sau khi đã hoàn tiền?

## Đáp án gợi ý

<details>
<summary>Mở đáp án bốn bài thực hành</summary>

**Bài 1:**

1. Gửi lặp kỹ thuật theo hợp đồng đã nêu; giữ cả hai lần nhận tin và tham chiếu cùng kết quả; không tạo chỉ định/dòng thu mới.
2. Nghi trùng nghiệp vụ; giữ nguồn, phiên bản, ngữ cảnh và lập hồ sơ; không tự kết luận hay hủy yêu cầu.
3. Độc lập/lặp có chủ đích đã được xác nhận trong đúng phạm vi quyết định; giữ hai yêu cầu và bằng chứng; không tắt mọi kiểm tra tương lai hoặc tự thu thêm.
4. Xung đột dữ liệu; giữ hai bản bằng chứng, báo lỗi/chuyển kiểm tra nguồn; không đổi người bệnh hoặc dùng kết quả xử lý cũ để che khác biệt.

**Bài 2:** Từ chối áp dụng quyết định trên bằng chứng cũ; hiển thị phiên bản đã thay đổi và yêu cầu đối chiếu lại bởi đúng người có quyền. Hồ sơ vẫn mở hoặc chờ xác minh, có người phụ trách và thời hạn xử lý; không tự cho rằng công việc mới chứng minh trùng hay không trùng.

**Bài 3:** Phí hợp lệ còn 250.000 đồng; người bệnh chịu 100.000 đồng, bên thứ ba chịu 150.000 đồng. Tiền thu người bệnh lũy kế 200.000 đồng, đã hoàn 100.000 đồng, thuần 100.000 đồng; người bệnh không còn phải trả. Bên thứ ba chưa trả nên còn phải thu 150.000 đồng. Giữ cả phiếu thu gốc, chứng từ điều chỉnh, chứng từ hoàn và xác nhận điều chỉnh bên thứ ba; không cộng ca này vào mục 8.

**Bài 4:** `CASE-T4` ở `REMEDIATION_PENDING`, chưa được đóng. Giao người phụ trách thanh toán/thu ngân theo quyền đối chiếu mã giao dịch hoàn và kết quả thực hoàn; giao bộ phận bảo hiểm theo dõi phản hồi điều chỉnh. Mỗi tác vụ có người nhận và hạn xử lý theo chính sách. Còn thiếu bằng chứng thực hoàn cùng xác nhận sửa bên ngoài, nên quyết định `DEC-T4` và phê duyệt điều chỉnh chưa đủ chứng minh khắc phục xong.

| Given | When | Then |
|---|---|---|
| Dòng phí còn chặn, không có ngoại lệ được duyệt | Cửa sổ thu mở trước lúc chặn gửi lệnh cam kết thu | Từ chối ghi nhận giao dịch mới cho dòng đó, giữ chặn và ghi audit, vì phải kiểm tra tại điểm cam kết |
| Một giao dịch hoàn đã được đối chiếu và gắn khóa tác vụ | Cùng thông báo thành công được gửi lại | Đối chiếu về giao dịch cũ, không tăng tiền đã hoàn, vẫn giữ dấu vết nhận lại |
| Hoàn tiền còn chưa rõ hoặc bảo hiểm chưa xác nhận sửa | Người xử lý yêu cầu đóng `CASE-T4` | Từ chối đóng, nêu tác vụ thiếu và người phụ trách, không tự chuyển nghĩa vụ sang người bệnh |
| Thực hoàn và xác nhận sửa đã khớp, quyết định đúng phiên bản, mọi tác vụ bắt buộc đã xong | Người có quyền yêu cầu đóng | Chuyển `CLOSED`, ghi audit và giữ toàn bộ chứng từ, vì đã đủ bằng chứng thay vì chỉ có lệnh đã gửi |

</details>

<details>
<summary>Mở đáp án bảy câu hỏi tự kiểm tra</summary>

**Tự kiểm tra:**

1. Mã thông điệp nhận diện lần truyền; khóa yêu cầu nguồn và phiên bản mới nhận diện thao tác nghiệp vụ theo hợp đồng.
2. Không. Đây chỉ là tín hiệu hành chính lập ứng viên; cần người có thẩm quyền xác nhận.
3. Mỗi đối tượng có vòng đời và bằng chứng riêng; kết luận ở một đối tượng không chứng minh các hậu quả khác đã xong.
4. Không. Quyền thu phụ thuộc nghĩa vụ còn lại, phân bổ, chặn/ngoại lệ và chính sách được duyệt.
5. Vì có xung đột có thể làm sai đối tượng hoặc nội dung yêu cầu; phải ngăn ghi đè và xác minh.
6. Phê duyệt xác lập việc được phép và nghĩa vụ hoàn; thực hoàn cần kết quả giao dịch đã đối chiếu. Chưa rõ thực hoàn thì chưa thể báo hoàn tất.
7. Tạo xử lý tiếp nối có liên kết, lý do và người duyệt; bảo toàn lịch sử. Không tự xóa chứng từ hoặc thu lại khi chưa xác lập nghĩa vụ và quyền xử lý.

</details>

## Checklist nghiệm thu

- [ ] Đã phân biệt lặp truyền tin với hai yêu cầu khác nhau.
- [ ] Đã xác minh phạm vi định danh nguồn, phiên bản và nội dung cần đối chiếu.
- [ ] Hồ sơ, lịch, lượt, chỉ định, công việc và kết quả được giữ riêng, có liên kết rõ.
- [ ] Cảnh báo nêu đúng bằng chứng vận hành, không kết luận thay về chuyên môn.
- [ ] Có người có thẩm quyền nhận xử lý, lý do quyết định và kiểm tra phiên bản khi áp dụng.
- [ ] Mọi chặn/gỡ chặn nêu rõ dòng phí, bên trả, phạm vi và người duyệt; không làm ngừng dịch vụ ngầm.
- [ ] Khoản đã thu, nghĩa vụ hoàn, thực hoàn và công nợ từng bên được đối chiếu riêng.
- [ ] Không xóa bản nguồn, kết quả, phiếu thu hay lịch sử quyết định.
- [ ] Đã nhận đủ xác nhận bên ngoài và hoàn tất các tác vụ bắt buộc trước khi đóng.
- [ ] Nếu chưa đủ dữ liệu, hồ sơ vẫn có chủ sở hữu và tuyến chuyển cấp thay vì bị bỏ quên.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng ở cấp mô hình thông tin và trao đổi dữ liệu. Chính sách nhận diện, quyền xác nhận, kiểm soát thu và toàn bộ số tiền trong bài là thiết kế minh họa, không phải yêu cầu được các tài liệu này áp đặt và không phải hướng dẫn chuyên môn y tế.

- [HL7 FHIR R4, ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): tham khảo định danh yêu cầu, quan hệ giữa yêu cầu và ranh giới với công việc thực hiện.
- [HL7 FHIR R4, RESTful API, conditional create](https://hl7.org/fhir/R4/http.html#ccreate): tham khảo cơ chế tạo có điều kiện; cần xác định rõ điều kiện tương đương và năng lực của máy chủ.
- [HL7 FHIR R4, Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo nguồn gốc, hoạt động và tác nhân tạo/sửa phiên bản tài nguyên.
- [HL7 FHIR R4, AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo sự kiện audit, tính toàn vẹn và giới hạn truy cập dấu vết.
