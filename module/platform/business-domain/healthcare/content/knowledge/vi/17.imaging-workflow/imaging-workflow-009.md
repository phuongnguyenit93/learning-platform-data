# Bàn giao liên kết ảnh và báo cáo với quyền truy cập theo người nhận

> **Trọng tâm bài học:** Phân tích việc bàn giao bộ tham chiếu ảnh và báo cáo theo đúng người nhận, mục đích, đối tượng, hành động và thời hạn bằng dữ liệu hành chính giả lập. **Nguyên tắc cốt lõi:** Tách bằng chứng gửi, kiểm quyền hiện hành, truy cập và xác nhận nghiệp vụ của từng phiên bản; chỉ đóng đúng phần việc có bằng chứng, không suy từ bàn giao sang quyền mở rộng, thu hồi mọi bản sao hoặc tất toán tiền.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt bản ghi nguồn, bộ tham chiếu bàn giao, quyền của người nhận, lần gửi và các loại xác nhận.
- Lập ma trận người nhận–mục đích–đối tượng–hành động–thời hạn cho một gói dữ liệu.
- Mô tả quyền hết hạn, bị thu hồi, người nhận thay đổi và bản báo cáo có phiên bản mới mà không xóa lịch sử.
- Đối chiếu việc gửi, khả năng truy cập hợp lệ và xác nhận nghiệp vụ của đúng phiên bản.
- Tách việc bàn giao khỏi phần tiền người bệnh, bên bảo hiểm và giao dịch hoàn của một ca giả lập.

## 1. Phạm vi: giao đúng tham chiếu chưa có nghĩa đã giao đúng quyền

Một bộ phận gửi được mã liên kết ảnh và báo cáo cho cơ sở tiếp nhận. Kênh truyền báo thành công, người điều phối nhìn thấy tên gói và nhân viên viện phí nhìn thấy tình trạng thanh toán. Ba việc ấy chưa chứng minh người được giao đọc báo cáo có quyền mở đúng phiên bản, cũng chưa chứng minh bên nhận đã xác nhận phần việc thuộc trách nhiệm của mình.

Bài thuộc chương **Luồng hình ảnh** của `BUSINESS_DOMAIN_HEALTHCARE`, nối dữ liệu từ hồ sơ, lịch hẹn, lượt, chỉ định và bản ghi đầu ra đến bàn giao và viện phí/bảo hiểm. Kiến thức BA nền tảng đã có trong `BUSINESS_ANALYSIS`. Ở đây, trọng tâm là các ranh giới đặc thù của việc bàn giao: **đối tượng nào, cho ai, để làm gì, được làm gì, trong thời gian nào và bằng chứng nào chứng minh điều đã xảy ra**.

> **Giới hạn bắt buộc:** Toàn bộ người, cơ sở, vai trò, mã, sự kiện, giờ, số tiền và chính sách dưới đây đều giả lập. “Liên kết” trong bài là ID quy ước như `REF-IMG-901`, không phải URL, đường dẫn mở ảnh hoặc quyền truy cập thật. Ảnh và báo cáo chỉ là các tham chiếu trừu tượng; không mở, diễn giải hoặc chia sẻ nội dung chuyên môn. Bài không hướng dẫn thiết bị, khai thác hệ thống, chẩn đoán hay điều trị. Không liên hệ người nhận, gửi thông báo hoặc xử lý hồ sơ thật theo ví dụ.

Các quyết định chuyên môn được xem là đầu vào đã có từ người có thẩm quyền. Xác nhận trong bài chỉ chứng minh một phạm vi dữ liệu và trách nhiệm hành chính. Nó không chứng minh đã đọc hiểu nội dung chuyên môn, đã có quyết định chăm sóc hoặc đã hoàn tất nghĩa vụ tài chính. Căn cứ chia sẻ, thời hạn lưu giữ và cơ chế thu hồi thực tế phải được đơn vị có thẩm quyền xác nhận; các giả định của bài không phải tư vấn pháp lý hay quy định chung.

## 2. Tách các đối tượng trước khi gọi chung là một “link kết quả”

### 2.1. Những mã không được dùng thay cho nhau

| Đối tượng | Câu hỏi nó trả lời | Mã trong ca giả lập | Điều không thể suy ra chỉ từ mã |
|---|---|---|---|
| Hồ sơ người bệnh | Bộ dữ liệu hành chính thuộc chủ thể nào? | `HS-901` | Không tự xác định mọi tài liệu cùng tên là của hồ sơ này |
| Lịch hẹn | Bố trí thời gian ban đầu là gì? | `LH-901` | Không chứng minh đã có hoạt động hoặc báo cáo |
| Lượt dịch vụ | Ngữ cảnh tiếp nhận và phục vụ nào? | `LK-901` | Lượt kết thúc không có nghĩa mọi bàn giao đã xong |
| Chỉ định dịch vụ | Yêu cầu đã được xác nhận thuộc phạm vi nào? | `CD-901A/v1` | Không chứng minh đầu ra đã phát hành hoặc phí đã được thu đủ |
| Bản ghi tham chiếu ảnh | Tập đầu ra nào do nguồn nào quản lý? | `IMG-901/v1` | Có bản ghi không tự cấp quyền xem nội dung |
| Bản báo cáo | Tài liệu và phiên bản được phát hành là gì? | `REP-901/v1`, sau đó `v2` | Hai phiên bản không phải hai dịch vụ |
| Gói bàn giao | Danh mục tham chiếu nào được chốt cho một lần bàn giao? | `HND-901/v1`, sau đó `v2` | Gói mới không tự cấp lại quyền đã thu hồi |
| Quyền truy cập | Người nhận nào được làm hành động nào trong phạm vi nào? | `G-901`, `G-902`, `G-903` | Có một quyền không cho phép mọi tài khoản cùng cơ sở dùng chung |
| Lần gửi và biên nhận | Một lần chuyển thông tin đã tới đâu? | `SEND-901-01`, `ACK-T-901-01` | ACK kỹ thuật không phải xác nhận nghiệp vụ |
| Xác nhận nghiệp vụ | Ai đã chấp nhận đúng bộ dữ liệu và phần việc nào? | `ACK-B-901-01` | Không thay quyết định chuyên môn hoặc chứng từ tiền |
| Việc theo dõi | Ai xử lý điều còn thiếu và khi nào rà lại? | `TASK-901-V2` | Không đóng chỉ vì hết thời hạn |

Quan hệ từ hồ sơ tới chỉ định và đầu ra cần có căn cứ đã được nguồn xác nhận. BA không chữa một liên kết sai bằng cách sửa tên người bệnh trên gói bàn giao. Nếu có nghi hồ sơ trùng, mở luồng xác minh định danh riêng và giữ các mã nguồn cho đến khi có quyết định được phép áp dụng.

### 2.2. Tham chiếu không phải nội dung và cũng không phải quyền

Một ID có thể giúp người nhận xác định đúng bản ghi mà không chứa nội dung ảnh. Tuy vậy, siêu dữ liệu đi kèm vẫn có thể nhạy cảm: tên tài liệu, loại dịch vụ, mã cơ sở, ngày phát hành hoặc quan hệ với một lượt. Ma trận quyền phải xét cả danh mục và trạng thái được hiển thị, không chỉ xét tệp đính kèm.

FHIR R4 `ImagingStudy` là mô hình thông tin về một nghiên cứu hình ảnh và các tham chiếu liên quan; nội dung ảnh không nằm trực tiếp trong tài nguyên đó. Bài chỉ dùng sự phân biệt giữa bản ghi tham chiếu và nội dung, không thiết kế cách lấy ảnh. [HL7 FHIR R4: ImagingStudy](https://hl7.org/fhir/R4/imagingstudy.html).

Tương tự, báo cáo có định danh, trạng thái và các tham chiếu riêng. Liên kết giữa báo cáo với bản ghi ảnh cần được đối chiếu như một quan hệ dữ liệu, không suy từ việc chúng được gửi trong cùng một tin nhắn. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

## 3. Hợp đồng bàn giao cần chốt theo từng người nhận

### 3.1. Sáu chiều của một phạm vi được phép

Một bản ghi “cơ sở B được xem kết quả” quá rộng để kiểm chứng. Tối thiểu, yêu cầu cần tách:

1. **Người nhận hoặc vai trò nhận:** mã tổ chức, đơn vị, tài khoản và phân công có hiệu lực. Gửi cho một người không tự cho phép người đó chuyển tiếp.
2. **Mục đích:** công việc được giao cần dữ liệu nào. Mục đích điều phối lịch không mặc định cần nội dung báo cáo.
3. **Đối tượng:** hồ sơ, lượt, chỉ định, tham chiếu ảnh, báo cáo và phiên bản nằm trong phạm vi.
4. **Hành động:** xem danh mục, xem trạng thái, mở tham chiếu, xác nhận đã nhận, tải bản sao hoặc chuyển tiếp là các hành động khác nhau.
5. **Thời gian và điều kiện:** bắt đầu, kết thúc, bị thu hồi sớm, người nhận còn thuộc phân công, gói còn là bản được phép sử dụng.
6. **Căn cứ và người chịu trách nhiệm:** quyết định cho phép nào đang áp dụng, ai được duyệt và ai xử lý ngoại lệ.

Đây là mô hình phân tích của ca học tập. Không mặc định mọi trường hợp chỉ cần sự đồng ý, cũng không mặc định một văn bản đồng ý là đủ cho mọi mục đích. Đơn vị quản trị quyền cần xác nhận căn cứ thích hợp và chính sách liên quan trước khi áp dụng vào hệ thống thật.

FHIR R4 `Consent` có thể biểu diễn lựa chọn cho phép hoặc hạn chế theo chủ thể nhận, hành động, mục đích và thời gian. Tài nguyên là dữ liệu để tham khảo, không thay cơ chế thực thi quyền hay tự chứng minh đủ căn cứ pháp lý. [HL7 FHIR R4: Consent](https://hl7.org/fhir/R4/consent.html).

### 3.2. Ma trận tối thiểu của tình huống

Ca học tập có ba vai trò tại bên nhận. Mọi quyền ngoài bảng đều không được cấp trong ca.

| Vai trò nhận tại B | Dữ liệu cần cho nhiệm vụ | Được làm | Không được làm | Bằng chứng hoàn thành phần việc |
|---|---|---|---|---|
| `B-COORD` — điều phối | Mã gói, trạng thái giao nhận, đầu mối và hạn rà soát được phép thấy | Xem danh mục đã giảm thiểu, theo dõi phản hồi | Mở ảnh hoặc nội dung báo cáo; xác nhận thay người đọc được giao | Ghi đã đối soát trạng thái bàn giao, không xác nhận nội dung |
| `B-REVIEW` — người được giao tiếp nhận bộ tham chiếu | Đúng `IMG-901/v1` và đúng bản `REP-901` được cấp trong gói | Xem trong phạm vi và xác nhận đã nhận bộ tham chiếu | Tải bản sao, xuất hàng loạt, chuyển tiếp, sửa nguồn, tự mở phiên bản chưa được cấp | Xác nhận gắn tài khoản, gói, phiên bản, phạm vi và giờ |
| `B-FIN` — phối hợp viện phí | Mã lượt/chứng từ và tóm tắt nghĩa vụ được phép | Xem tình trạng đối soát phần tài chính | Mở ảnh/báo cáo; coi quyền xem tiền là quyền xem hồ sơ đầy đủ; duyệt hoàn tại A | Phản hồi dữ liệu tài chính theo quyền, không nhận thay việc chuyên môn |

Trong cùng vai trò `B-REVIEW`, tài khoản `BR-01` và `BR-02` là hai người nhận khác nhau. Việc thay người xử lý cần một phân công và căn cứ cấp quyền mới. Không truyền ID gói kèm lời nhắn “dùng tài khoản của đồng nghiệp” để vượt đường phân công.

## 4. Chốt gói tham chiếu có phiên bản, không gửi một con trỏ mơ hồ

### 4.1. Danh mục gói là ảnh chụp có thể đối chiếu

Một gói bàn giao tối thiểu cần giúp hai bên trả lời được cùng một câu hỏi: “Tại lúc phát hành, bên gửi đã giao đúng bộ tham chiếu nào?”. Có thể dùng cấu trúc nghiệp vụ sau, không coi đây là schema tích hợp hoàn chỉnh:

```text
Gói: HND-901/v1
Nguồn sở hữu: ORG-A
Hồ sơ/lượt/chỉ định: HS-901 / LK-901 / CD-901A/v1
Danh mục:
  REF-IMG-901 -> IMG-901/v1
  REF-REP-901 -> REP-901/v1
Mục đích: nhận bộ tham chiếu của công việc được giao
Bên nhận: ORG-B
Phạm vi người nhận: các vai trò và tài khoản được duyệt riêng
Phát hành: 09:00 ngày D, UTC+07:00
Căn cứ: AUTH-901/v1
Quan hệ thay thế gói: chưa có
Ghi chú: ID giả lập; không có URL hoặc nội dung ảnh/báo cáo
```

Danh mục không cần chứa toàn bộ hồ sơ, toàn bộ báo cáo lịch sử hoặc thông tin tài chính không liên quan. Nếu một vai trò chỉ được nhìn mã gói và tình trạng, dùng bản tóm tắt theo quyền; không đưa toàn bộ danh mục nhạy cảm vào cùng một thông báo chung.

### 4.2. Hai loại “hiện hành” cần hỏi riêng

- **Hiện hành tại nguồn:** phiên bản mới nhất đã được nguồn có quyền phát hành cho đối tượng.
- **Được bàn giao và cho phép trong gói:** phiên bản đã được kiểm phạm vi, cấp quyền và gửi cho đúng người nhận.

Khi `REP-901/v2` xuất hiện, `REP-901/v1` vẫn là bằng chứng lịch sử của gói v1. Không sửa gói v1 để nó trông như đã chứa v2 từ đầu. Đồng thời, không để màn hình chỉ hiện chữ “mới nhất” mà không cho biết người nhận đã được cấp hoặc đã xác nhận bản nào.

Ca này quy định mỗi bản gói ghim phiên bản. Một thiết kế dùng tham chiếu động tới “bản hiện hành” cũng phải công bố rõ cách xác định phạm vi, thông báo bản mới, điều kiện xác nhận và khả năng tái dựng lịch sử; không được lấy lựa chọn thiết kế đó làm lý do bỏ số phiên bản trong bằng chứng.

## 5. Năm lớp bằng chứng không được nhập thành một cờ đã gửi

| Lớp | Ví dụ điều đã biết | Bằng chứng cần có | Điều chưa chứng minh |
|---|---|---|---|
| Phát hành gói | A đã chốt `HND-901/v1` | Danh mục, nguồn, người duyệt và mốc phát hành | B đã nhận hoặc có quyền mở |
| Nhận kỹ thuật | Điểm nhận đã nhận thông điệp `SEND-901-01` | Mã thông điệp, người nhận kỹ thuật, thời điểm, kết quả | Người được giao đã tiếp cận đúng phiên bản |
| Kiểm tra quyền tại lần dùng | `BR-01` được phép hoặc bị từ chối với một hành động | Quyết định quyền, phạm vi, phiên bản chính sách và thời điểm | Bản ghi chắc chắn tồn tại, nội dung đã được xem hoặc nghiệp vụ đã được nhận |
| Quan sát truy cập hợp lệ | Điểm kiểm soát ghi thành công mở tham chiếu theo quyền | Sự kiện truy cập, đối tượng/phiên bản, kết quả | Người nhận đã xác nhận bàn giao hay hiểu nội dung chuyên môn |
| Xác nhận nghiệp vụ | `BR-01` xác nhận đã nhận đủ bộ tham chiếu của v1 | Tài khoản có quyền, gói/phiên bản, phạm vi, giờ và kết luận | Mọi người tại B đã đọc, công việc chuyên môn đã xong hoặc viện phí đã tất toán |

Nhật ký mở thành công không nên tự được đổi thành “đã xem đầy đủ”. Nếu hệ thống chỉ biết yêu cầu truy cập thành công thì báo đúng điều đó. Ngược lại, người nhận không mở được một tham chiếu phải có đường báo thiếu, không bị buộc chọn “đã nhận đủ” để thoát màn hình.

### 5.1. Một xác nhận hợp lệ cần gắn đúng phạm vi

Ví dụ giả lập:

```text
Xác nhận: ACK-B-901-01
Người xác nhận: BR-01, vai trò B-REVIEW
Gói: HND-901/v1
Phạm vi: REF-IMG-901 -> IMG-901/v1; REF-REP-901 -> REP-901/v1
Kết luận: đã nhận đủ bộ tham chiếu thuộc nhiệm vụ được giao
Thời điểm: 09:12 ngày D, UTC+07:00
Căn cứ quyền đã kiểm tại lưu: G-901 còn hiệu lực
Không khẳng định: đã diễn giải ảnh, quyết định chuyên môn hoặc thanh toán đủ
```

Nếu `B-COORD` gửi ACK về trạng thái kênh truyền, đó là một bằng chứng khác. Không đổi tên bản ghi ấy thành xác nhận của `BR-01`.

## 6. Kiểm quyền khi sử dụng, không cấp quyền bằng việc sở hữu ID

### 6.1. Chuỗi kiểm tra ở góc độ yêu cầu nghiệp vụ

Trước khi cho phép hành động thuộc phạm vi bàn giao, hệ thống cần đối chiếu ít nhất:

- Người yêu cầu hành động được xác định bằng tài khoản và phân công còn hiệu lực.
- Gói, đối tượng và phiên bản thuộc căn cứ cấp quyền đang có hiệu lực.
- Hành động được yêu cầu nằm trong phạm vi, kể cả quyền xem siêu dữ liệu.
- Mục đích và tổ chức nhận phù hợp với nhiệm vụ được giao.
- Thời điểm đang xét nằm trong thời hạn và chưa có quyết định thu hồi có hiệu lực.
- Nguồn có thể cung cấp bằng chứng đủ để quyết định; tình trạng “chưa kiểm được” không bị tự đổi thành “được phép”.

Một quyền đã được kiểm lúc gửi không bảo đảm còn đúng khi sử dụng. Tài khoản có thể bị rút khỏi phân công, quyền bị thu hồi hoặc bản gói đã bị thay thế. Yêu cầu nghiệp vụ phải nói rõ kiểm lại tại điểm nào và trạng thái nào được hiển thị khi chưa xác định được quyền hiện hành. Bài không đưa cấu hình bảo mật hoặc cách kết nối vào hệ thống thật.

### 6.2. Màn hình báo từ chối cũng phải giảm thiểu dữ liệu

Thông báo có thể nêu mã gói được phép thấy, loại vấn đề và đầu mối hỗ trợ. Không hiển thị nội dung báo cáo, tên tài liệu nhạy cảm hoặc chi tiết của một hồ sơ khác để giải thích vì sao truy cập bị từ chối.

Một lần từ chối cần trở thành việc có chủ nếu nó cản bàn giao: ai rà lại phân công, ai kiểm căn cứ và mốc hành chính nào sẽ xem lại. Không tự mở rộng quyền, không đổi người nhận và không tạo bản sao qua kênh khác để làm cho việc bàn giao có vẻ đã xong.

## 7. Vòng đời bàn giao phải tách tiến độ khỏi quyền

Trong ca học tập, gói có thể đi qua các trạng thái nội bộ: `DRAFT`, `ISSUED`, `TECH_RECEIVED`, `BUSINESS_PENDING`, `BUSINESS_ACKNOWLEDGED`, `SUPERSEDED` hoặc `WITHDRAWN`. Quyền có trục riêng như `NOT_YET_VALID`, `ACTIVE`, `EXPIRED`, `REVOKED` và `UNCONFIRMED`. Đây không phải danh sách mã chuẩn FHIR.

Gói có ACK kỹ thuật vẫn có thể chưa có người nhận nghiệp vụ. Gói đã nhận nghiệp vụ có thể cần mở việc theo dõi bản thay thế. Quyền hết hạn không xóa xác nhận đã xảy ra hợp lệ trong quá khứ, còn xác nhận quá khứ không cho phép truy cập mới khi quyền hiện tại đã hết.

```mermaid
flowchart TD
    A["Đề nghị bàn giao có chủ"] --> B["Chốt bộ tham chiếu và phiên bản"]
    B --> C["Kiểm căn cứ và phạm vi từng người nhận"]
    C --> D{"Đủ căn cứ?"}
    D -- Chưa --> E["Giữ ngoại lệ có chủ và mốc rà soát"]
    D -- Đủ --> F["Phát hành gói và quyền được duyệt"]
    F --> G["Gửi và lưu biên nhận kỹ thuật"]
    G --> H["Người nhận yêu cầu hành động"]
    H --> I{"Quyền hiện tại phù hợp?"}
    I -- Không hoặc chưa rõ --> E
    I -- Có --> J["Ghi truy cập đúng phạm vi"]
    J --> K["Người có quyền xác nhận đúng gói"]
    K --> L["Đối chiếu bằng chứng và đóng đúng phần việc"]
    E --> C
```

Sơ đồ mô tả quản trị dữ liệu. Không cạnh nào trong sơ đồ là lệnh thực hiện dịch vụ y tế hoặc lệnh chi tiền. Khi có phiên bản mới, phát sinh một vòng theo dõi mới có quan hệ với vòng cũ thay vì quay lại sửa lịch sử cho khớp.

## 8. Sản phẩm mẫu: bàn giao bản mới trong lúc người nhận bị thu hồi quyền

### 8.1. Dữ kiện đóng của ca học tập

Hai cơ sở giả lập `ORG-A` và `ORG-B` đối chiếu bộ tham chiếu thuộc `HS-901`, `LK-901`, `CD-901A/v1`. Phạm vi dịch vụ A đã được nguồn có thẩm quyền xác nhận; bài không xem nội dung chuyên môn. Nguồn tại A quản lý `IMG-901/v1` và `REP-901/v1`.

Người theo dõi nội bộ A là `A-COORD-01`, không có quyền sửa báo cáo. Quản trị hồ sơ `A-RECORD-01` kiểm căn cứ và duyệt phạm vi. `BR-01` ban đầu được B phân công nhận bộ tham chiếu. `B-COORD-01` chỉ xem trạng thái điều phối đã giảm thiểu. Sau đó B cung cấp phân công thay người cho `BR-02`.

Chính sách của ca:

- Mỗi bản gói ghim phiên bản, chỉ cho đọc trong phạm vi được cấp; không tải, xuất hoặc chuyển tiếp.
- `G-901` cấp cho `BR-01` đối với `HND-901/v1`, từ 09:00 tới 10:00 ngày D nếu chưa thu hồi sớm.
- Mỗi gói mới cần kiểm phạm vi và quyền riêng, không dùng `G-901` để mở v2.
- Quyền điều phối `G-C-901` chỉ cho `B-COORD-01` thấy tình trạng và đầu mối, không thấy nội dung ảnh/báo cáo.
- Xác nhận nghiệp vụ chỉ đóng việc nhận bộ tham chiếu, không đóng công việc chuyên môn, việc thu hồi hoặc công nợ.
- Mọi thời điểm dùng UTC+07:00; các hạn chỉ là dữ liệu hành chính minh họa.

### 8.2. Dòng thời gian và điều được phép kết luận

| Mốc | Sự kiện được cung cấp | Điều được ghi nhận | Điều không được ghi nhận |
|---|---|---|---|
| 09:00 | A duyệt và phát hành `HND-901/v1` cùng `G-901` | Gói v1 gồm `IMG-901/v1`, `REP-901/v1`; `BR-01` là người được cấp | B đã nhận đủ |
| 09:02 | Có `ACK-T-901-01` cho lần gửi `SEND-901-01` | Điểm nhận kỹ thuật nhận v1 | `BR-01` đã nhận nghiệp vụ |
| 09:08 | Lần truy cập của `BR-01` được kiểm quyền và ghi thành công | Truy cập đúng phạm vi v1 | Tự sinh quyết định chuyên môn |
| 09:12 | `BR-01` lưu `ACK-B-901-01` hợp lệ | Việc nhận bộ tham chiếu v1 hoàn thành | Mọi phiên bản tương lai đã được xác nhận |
| 09:20 | Nguồn A phát hành `REP-901/v2` đính chính tham chiếu hành chính | Bản v2 thay v1 theo nguồn, giữ cả hai bản | Có dịch vụ mới hoặc được mở rộng quyền tự động |
| 09:25 | A duyệt `HND-901/v2` với `IMG-901/v1`, `REP-901/v2`; cấp `G-902` cho `BR-01` | Mở `TASK-901-V2`, `A-COORD-01` theo dõi; quyền v2 có phạm vi riêng | Dùng ACK của v1 để đóng v2 |
| 09:26 | Điểm nhận trả ACK kỹ thuật cho gói v2 | Đã nhận thông điệp v2 | Người nhận đã chuyển sang dùng v2 |
| 09:27 | Có quyết định thu hồi `G-901` và `G-902` vì phân công của `BR-01` kết thúc | Hai quyền bị thu hồi từ mốc này; lịch sử trước đó giữ nguyên | Xóa ACK v1 hoặc báo mọi bản sao chắc chắn đã biến mất |
| 09:28 | `BR-01` yêu cầu mở tham chiếu v2 | Từ chối, ghi đúng lý do và phiên bản quyền; giữ việc v2 còn mở | Sao chép báo cáo qua tài khoản khác |
| 09:40 | Phân công mới được xác minh; A duyệt `G-903` cho `BR-02` đối với v2 tới 10:30 | Căn cứ/đối tượng/thời hạn mới có hiệu lực | `BR-02` kế thừa lịch sử đã xem của `BR-01` |
| 09:42 | `BR-02` được kiểm quyền và truy cập thành công phạm vi v2 | Có bằng chứng truy cập của đúng người mới | Tự ghi đã nhận đủ khi chưa có xác nhận |
| 09:45 | `BR-02` lưu `ACK-B-901-02` cho gói v2; A đọc lại và đối chiếu | Đóng phần việc nhận bộ tham chiếu v2, giữ quan hệ với v1 | Đóng việc tài chính hoặc tuyên bố mọi nghĩa vụ đã hết |

Không có bằng chứng `BR-01` đã mở v2 trước 09:27 trong ca. Không được suy ra có một lần xem v2 chỉ vì gói v2 được gửi lúc 09:25. Xác nhận của `BR-01` lúc 09:12 vẫn là sự kiện hợp lệ cho v1, không bị biến thành sai chỉ vì quyền bị thu hồi sau đó.

### 8.3. Bảng kết luận ở hai mốc độc lập

| Phạm vi | 09:28 | 09:45 |
|---|---|---|
| Gói hiện hành đã phát hành | v2, có ACK kỹ thuật | v2, có ACK kỹ thuật |
| Xác nhận nghiệp vụ | v1 có ACK hợp lệ; v2 chưa có | v1 có lịch sử; v2 được `BR-02` ACK |
| Người có quyền nhận v2 | `BR-01` đã bị thu hồi; chưa có người thay được duyệt tại mốc này | `BR-02` với `G-903` |
| Chủ theo dõi phía A | `A-COORD-01`, việc v2 còn mở | Phần nhận v2 được đóng sau đối chiếu |
| Quyền của điều phối B | Chỉ tình trạng và đầu mối | Không mở rộng vì bàn giao đã xong |
| Việc thu hồi | Ghi kết quả thực thi tại các điểm thuộc phạm vi kiểm soát, theo dõi thiếu xác nhận nếu có | Chỉ đóng phần đã đủ bằng chứng; không tự suy từ ACK v2 |
| Tài chính | Sổ riêng, không đổi từ ACK | Vẫn theo dõi công nợ riêng |

Biên bản tại 09:28 không được chứa `ACK-B-901-02` của 09:45 như thể đã biết trước. Nếu cần bổ sung diễn biến, tạo bản biên bản kế tiếp hoặc dòng sự kiện sau, giữ mốc chốt và nguồn của bản cũ.

### 8.4. Đầu ra BA hoàn chỉnh và lý do thiết kế

**Đầu vào** là danh mục ghim phiên bản ở mục 4, phân công/quyền ở mục 8.1 và các sự kiện có mốc tại mục 8.2. **Đầu ra** dưới đây là biên bản hành chính giả lập `MIN-901/v2` chốt lúc **09:45 ngày D, UTC+07:00**, do `A-COORD-01` đối chiếu bằng chứng, không phải ảnh/báo cáo hay quyết định chuyên môn. Quy ước bổ sung cho mẫu: các việc chưa đủ bằng chứng được rà lại lúc 10:15 ngày D; đây là hạn rà, không phải cam kết đã xử lý xong.

| Phần biên bản | Kết quả có thể nghiệm thu tại 09:45 | Bằng chứng và phần việc tiếp theo |
|---|---|---|
| Định danh và gói | `HS-901 / LK-901 / CD-901A/v1`; `HND-901/v2` ghim `IMG-901/v1` và `REP-901/v2` | Giữ `HND-901/v1` và quan hệ thay thế; không sửa nguồn hoặc chuyển ACK cũ sang gói mới |
| Người nhận và mục đích | `BR-02` thuộc `ORG-B`, phân công nhận bộ tham chiếu v2 đã xác minh | Căn cứ phân công mới và `G-903` là phạm vi riêng; không đổi tên `BR-01` trong lịch sử |
| Đối tượng, hành động, hạn | `G-903` cho đúng v2, mở tham chiếu và xác nhận nghiệp vụ, hiệu lực từ 09:40 đến 10:30 nếu không thu hồi sớm | Không tải/xuất/chuyển tiếp; mọi hành động sau phải kiểm điều kiện hiện hành, không dùng biên bản như quyền vĩnh viễn |
| Truyền, truy cập và nhận | ACK kỹ thuật v2 lúc 09:26; truy cập hợp lệ của `BR-02` lúc 09:42; `ACK-B-901-02` lúc 09:45 | `A-COORD-01` đóng `TASK-901-V2` **chỉ ở phạm vi nhận bộ tham chiếu v2** sau đọc lại đúng gói/người/quyền |
| Quyền và ACK lịch sử | `G-901 / G-902` bị thu hồi từ 09:27; lần yêu cầu 09:28 của `BR-01` bị từ chối; ACK v1 lúc 09:12 được giữ | Quản trị quyền theo dõi bằng chứng thực thi của từng điểm; điểm thiếu xác nhận còn mở, rà 10:15; không kết luận tất cả bản sao đã biến mất |
| Hiển thị điều phối | `B-COORD-01` chỉ thấy trạng thái/đầu mối trong `G-C-901`, không thấy nội dung ảnh/báo cáo hoặc nhật ký chi tiết | Màn hình đã nhận v2 không tự mở rộng quyền điều phối; không kế thừa `G-903` |
| Tiền ở đúng mốc | `FIN-901/v1`: phí ròng 900.000; tiền theo sổ 660.000; phải thu BH 340.000; phải hoàn NB 100.000 | Tài chính A giữ việc hoàn/công nợ, rà 10:15; tại 09:45 chưa có bằng chứng chi hoàn thành công, không dùng xác nhận tương lai |

**Bốn quyết định thiết kế và lý do:**

1. **Ghim phiên bản thay vì chỉ trỏ “mới nhất”.** Nhờ vậy, người đối soát biết chính xác `ACK-B-901-01` xác nhận v1, không bị thay nghĩa sau khi nguồn phát hành v2.
2. **Tách tài khoản/phân công khỏi tổ chức nhận.** `BR-02` cần `G-903` vì cùng thuộc B không chứng minh có cùng quyền; điều phối B vẫn chỉ có phần siêu dữ liệu tối thiểu.
3. **Tách thời điểm quyền với thời điểm sự kiện.** Thu hồi 09:27 chặn hành động mới của `BR-01` nhưng không xóa sự kiện hợp lệ 09:12; đọc lại quyền tại hành động tránh dùng ảnh chụp cũ để cho phép.
4. **Đóng theo trục bằng chứng, không đóng toàn ca.** Nhận v2 đã đủ bằng chứng nhưng thực thi thu hồi từng điểm, hoàn NB và phải thu BH cần nguồn riêng. Việc tạo gói/người nhận mới không nhân phí 900.000.

**Kiểm nghiệm sản phẩm mẫu bằng điều kiện đầu vào và kết quả:**

| Mã | Với dữ kiện | Khi đối soát | Kết quả bắt buộc |
|---|---|---|---|
| SP-01 | V2 chỉ có ACK kỹ thuật lúc 09:26 | Chốt biên bản lúc 09:28 | Ghi v2 còn chờ người có quyền xác nhận, không dùng ACK v1 |
| SP-02 | `G-902` đã thu hồi 09:27 | `BR-01` yêu cầu mở lúc 09:28 | Từ chối trong phạm vi, lưu lý do tối thiểu và giữ chủ việc; không nhờ tài khoản khác |
| SP-03 | `BR-02` được cấp `G-903` và ACK đúng v2 lúc 09:45 | Đọc lại gói/người/quyền/giờ | Chỉ phần nhận v2 được đóng; ACK v1 còn nguyên lịch sử |
| SP-04 | `FIN-901/v1` chưa có chi hoàn thành công | Kiểm tiền tại 09:45 | Đúng `900.000 = 660.000 + 340.000 − 100.000`; không ghi tiền thuần 560.000 trước bằng chứng |
| SP-05 | Một điểm thực thi thu hồi chưa trả bằng chứng | Đọc kết luận sau ACK v2 | Giữ phần điểm đó chưa rõ, có quản trị quyền và hạn rà 10:15; không ghi đã thu hồi toàn bộ |

**Biên của mẫu:** Nếu chỉ nhận được phân công `BR-02` nhưng chưa có `G-903`, biên bản phải giữ “chờ cấp/kiểm phạm vi” và `TASK-901-V2` còn mở. Không phát sinh quyền từ việc người nhận được nêu tên, không sửa gói để bỏ thành phần chưa đủ quyền và không cấp quyền rộng hơn nhằm đạt trạng thái hoàn thành. Đây là nhánh giả lập để kiểm yêu cầu, không phải diễn biến đã xảy ra ở dòng thời gian chính.

## 9. Phiên bản mới, hết hạn và thu hồi là ba loại thay đổi khác nhau

### 9.1. Có bản báo cáo mới

Khi nguồn có quyền phát hành bản đính chính, hệ thống bàn giao cần:

1. Giữ định danh và quan hệ thay thế giữa bản cũ/mới từ nguồn.
2. Xác định gói và người nhận nào đã được cấp phiên bản bị thay, trong phạm vi quyền của người đối soát.
3. Tạo việc rà phạm vi cho bản mới; không tự cho rằng quyền cũ bao trùm nội dung mới.
4. Phát hành gói kế tiếp sau khi đủ căn cứ, giữ rõ năm thành phần bằng chứng: nguồn, phiên bản, người nhận, quyền và xác nhận.
5. Theo dõi nhận bản mới như một phần việc riêng; ACK cũ chỉ là lịch sử.

Đơn vị điều phối không tự chỉnh nội dung hoặc trạng thái phát hành của báo cáo để tránh phải xin xác nhận lại. Nếu bản mới liên kết sang lượt khác, đó là bất đồng cần xác minh, không phải một thay đổi “vô hại” được tự áp.

### 9.2. Hết thời hạn

Hết hạn là một điều kiện đã biết từ phạm vi cấp quyền. Sau hạn, hệ thống không cho hành động mới theo quyền cũ. Một đề nghị gia hạn phải có người duyệt, phạm vi và hiệu lực riêng; việc người nhận chưa hoàn thành phần việc không tự kéo dài quyền.

Hồ sơ theo dõi cần cho biết: đã hết hạn truy cập, phần việc nào chưa được nhận và ai xử lý. Không ghi “bàn giao thất bại hoàn toàn” nếu v1 đã nhận hợp lệ và chỉ v2 đang chờ gia hạn. Cũng không tự xóa gói hoặc nhật ký vì đã hết hạn quyền.

### 9.3. Thu hồi trước hạn

Thu hồi cần mã quyết định, người có thẩm quyền, phạm vi, thời điểm hiệu lực và bằng chứng thực thi. Phải phân biệt:

- Đã nhận yêu cầu thu hồi.
- Đã ghi quyết định có hiệu lực.
- Các điểm kiểm soát trong phạm vi đã áp dụng và đọc lại đúng trạng thái.
- Còn điểm nào chưa xác nhận áp dụng hoặc có dữ kiện bất đồng.
- Phần nào không thể chứng minh bằng hệ thống đang quan sát.

Trong ca chính không cho tải bản sao, nên không có bằng chứng phát sinh bản tải hợp lệ. Tuy nhiên, “không có sự kiện tải được ghi” không tự chứng minh chưa từng có dữ liệu lộ ra qua mọi kênh. Kết luận phải giới hạn ở phạm vi nguồn và nhật ký được phép kiểm tra.

**Nhánh độc lập:** Nếu một chính sách khác đã cho tải và người nhận đã tải hợp lệ, khóa quyền truy cập mới không thu lại được bản đã tải. Đơn vị có thẩm quyền phải quyết định cách yêu cầu xử lý bản đã nhận, thời hạn và bằng chứng xác nhận theo quy trình của họ. Bài không hướng dẫn xóa dữ liệu thật; không báo “đã thu hồi hoàn toàn” khi chỉ có bằng chứng khóa một quyền.

## 10. Ngoại lệ phải có chủ, không chỉ có thông báo lỗi

| Ngoại lệ | Xử lý ở mức yêu cầu nghiệp vụ | Chủ theo dõi và bằng chứng đóng | Cách làm sai cần tránh |
|---|---|---|---|
| Đúng ID gói nhưng sai hồ sơ/lượt | Giữ việc xác minh liên kết; chưa phát hành rộng hơn | Quản trị hồ sơ, căn cứ và bản nguồn đã sửa đúng quyền | Sửa tên trên gói cho giống người đang nhận |
| Thiếu tham chiếu ảnh hoặc báo cáo | Ghi đúng thành phần thiếu theo danh mục | Chủ gói phối hợp nguồn, đọc lại đủ phiên bản | Đánh dấu đã nhận đủ để hết cảnh báo |
| Người nhận không còn phân công | Từ chối hành động mới, mở việc thay người | Quản trị phân công/quyền, căn cứ mới và người mới ACK | Chuyển ID cho đồng nghiệp dùng hộ |
| Quyền hết hạn giữa mở danh mục và lưu ACK | Kiểm điều kiện tại lần lưu theo chính sách ca | Người quản lý quyền xử lý phạm vi tiếp theo | Dùng thời điểm mở màn hình làm bằng chứng quyền còn hiệu lực |
| V1 được nhận, v2 mới có ACK kỹ thuật | Hiển thị hai phạm vi, giữ việc v2 mở | Điều phối theo dõi người có quyền ACK v2 | Kế thừa ACK v1 sang v2 |
| Cùng mã lần gửi được nhận lại | Tìm lần gửi và gói gốc, thêm dấu vết lần nhận | Điểm tiếp nhận/đối soát giữ một tác động | Tạo gói, quyền hoặc việc mới từ mỗi lần truyền lại |
| Cùng mã nguồn nhưng nội dung/phạm vi khác | Giữ xung đột và yêu cầu nguồn làm rõ | Nguồn sở hữu, quyết định phiên bản có thẩm quyền | Ghi đè nội dung đã nhận không lưu vết |
| Chưa xác định được quyền hiện hành | Chưa coi là được phép; nêu trạng thái và đầu mối | Quản trị quyền và chủ việc đối chiếu | Mặc định mở để tránh chậm tiến độ |
| Có quyền mở ảnh, không có quyền báo cáo | Cho thấy đúng phạm vi được phép, chưa xác nhận đủ cả gói | Chủ bàn giao xác định yêu cầu còn thiếu | Dùng quyền của một thành phần suy ra cả bộ |
| Đã thu hồi nhưng một điểm chưa ACK | Ghi phần thực thi được và phần chưa rõ | Quản trị quyền theo dõi từng điểm | Báo mọi nơi đã chặn khi chưa có bằng chứng |
| Bản nguồn đổi trong lúc người dùng xác nhận | So phạm vi/phiên bản đã được đối chiếu, giữ đề nghị cũ | Người xác nhận kiểm lại bản liên quan | Tự gắn ACK đang gửi vào bản mới |
| Chỉ có ảnh chụp báo cáo cũ | Giữ mốc quan sát, không biến thành trạng thái hiện tại | Đầu mối nguồn cung cấp ảnh chụp được phép mới | Chép kết luận mới lên biên bản cũ |

Các quy tắc này bảo vệ tính trung thực của dữ liệu và trách nhiệm. Chúng không tạo quyết định dừng hoặc trì hoãn hoạt động chăm sóc ngoài đời; mọi ngoại lệ liên quan hoạt động thật thuộc đúng người có thẩm quyền.

## 11. Audit phải trả lời được ai dùng quyền nào với phiên bản nào

### 11.1. Ba sổ bằng chứng bổ sung cho nhau

| Sổ | Thông tin trọng tâm | Ví dụ | Không thay thế được |
|---|---|---|---|
| Nguồn gốc dữ liệu | Ai tạo/đính chính bản báo cáo, từ nguồn nào, thay bản nào | `REP-901/v2` thay v1 theo quyết định nguồn | Sự kiện người nhận có thực sự được kiểm quyền tại lúc mở |
| Nhật ký quyền và truy cập | Ai yêu cầu hành động, đối tượng/phiên bản, căn cứ quyền và kết quả | `BR-01` mở v2 lúc 09:28 bị từ chối | Xác nhận nghiệp vụ nhận đủ bộ tham chiếu |
| Sổ bàn giao | Gói nào gửi cho ai, xác nhận kỹ thuật/nghiệp vụ, phần còn mở | `HND-901/v2` được `BR-02` ACK 09:45 | Chứng từ thu/hoàn hoặc quyết định chuyên môn |

`Provenance` trong FHIR R4 hỗ trợ mô tả nguồn gốc của một tài nguyên hoặc phiên bản. `AuditEvent` hỗ trợ ghi các sự kiện cần kiểm tra, bao gồm việc dùng dữ liệu. Hai loại bằng chứng có phần giao nhau nhưng không đồng nghĩa. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html), [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

### 11.2. Dòng sự kiện tối thiểu của ca

```text
EventId: EVT-ACCESS-901-09
Actor: BR-01
Organization: ORG-B
AssignmentRef: ASSIGN-BR01/v1, kết thúc hiệu lực 09:27
Action: mở tham chiếu báo cáo
PackageRef: HND-901/v2
TargetRef: REP-901/v2
AuthorizationRef: G-902, đã thu hồi từ 09:27
OccurredAt: 09:28 ngày D, UTC+07:00
RecordedAt: 09:28 ngày D, UTC+07:00
Outcome: từ chối
ReasonCode: REVOKED_GRANT_DEMO
Correlation: TASK-901-V2
Content: không ghi nội dung ảnh hoặc báo cáo
```

Đây là dữ liệu mô phỏng, không phải bản ghi đủ mọi yêu cầu triển khai. Quyền xem nhật ký chi tiết cũng phải được hạn chế. Điều phối B có thể chỉ cần biết “cần đầu mối có quyền mới”, không cần xem mọi lịch sử truy cập của người khác.

Phân tích phải giữ **thời điểm sự kiện**, **thời điểm hệ thống ghi nhận** và **thời điểm hiệu lực của quyền/phiên bản**. Nếu phản hồi thu hồi đến muộn, báo cáo cần nói hệ thống đã biết gì tại từng mốc. Không sửa ngược giờ nhận để làm mọi sự kiện trông như xảy ra đúng thứ tự.

## 12. Tài chính độc lập: bàn giao thành công không làm phát sinh tiền lần hai

### 12.1. Dữ kiện tiền của ca giả lập

Ca có hai dịch vụ trừu tượng cùng thuộc `LK-901`. Giá và phần chịu tiền đã được nguồn có thẩm quyền xác nhận cho tình huống học tập, không phải biểu phí hoặc quyền lợi bảo hiểm thực tế.

| Dòng | Phí ban đầu | Người bệnh chịu | BH giả lập chịu | NB đã nộp | BH đã nộp |
|---|---:|---:|---:|---:|---:|
| A, thuộc `CD-901A` | 900.000 | 360.000 | 540.000 | 360.000 | 200.000 |
| B, thuộc `CD-901B` | 250.000 | 100.000 | 150.000 | 100.000 | 0 |
| **Tổng ban đầu** | **1.150.000** | **460.000** | **690.000** | **460.000** | **200.000** |

A là dịch vụ có bộ tham chiếu được bàn giao ở mục 8. B là dòng độc lập đã được duyệt hủy trước thực hiện theo chính sách giả lập, không phí hủy; toàn bộ phí B được điều chỉnh về 0. B không có bộ ảnh hoặc báo cáo cần bàn giao. Nguồn tài chính giữ cả phí gốc và dòng điều chỉnh, không xóa dòng B.

Sau điều chỉnh, nghĩa vụ còn **900.000 = NB 360.000 + BH 540.000**. NB đã nộp 460.000 nên cần hoàn 100.000 theo căn cứ được duyệt. BH thực nộp 200.000 cho A nên còn phải thu 340.000. Phần BH 150.000 của B bị giảm nghĩa vụ, không phải tiền chi hoàn vì chưa từng nhận.

### 12.2. Bảng tiền trước và sau bằng chứng hoàn

Tại ảnh chụp tài chính `FIN-901/v1` lúc 09:45, điều chỉnh đã ghi và hoàn 100.000 đã duyệt, chưa có xác nhận chi thành công. Lúc 10:00, nguồn thanh toán giả lập cung cấp xác nhận thành công của đúng `REFUND-901`; lập ảnh chụp v2. Hai mốc không cộng dồn.

| Thành phần | 09:45, trước xác nhận chi | 10:00, sau xác nhận chi |
|---|---:|---:|
| Phí ròng | 900.000 | 900.000 |
| Tiền NB đã nhận lũy kế | 460.000 | 460.000 |
| Tiền BH đã nhận lũy kế | 200.000 | 200.000 |
| Tiền đã hoàn có bằng chứng | 0 | 100.000 |
| Tiền thuần theo sổ | 660.000 | 560.000 |
| Phải thu BH | 340.000 | 340.000 |
| Phải trả hoàn NB | 100.000 | 0 |

Đối chiếu trước chi: **900.000 = 660.000 + 340.000 − 100.000**.

Đối chiếu sau chi thành công: **900.000 = 560.000 + 340.000**. Tiền thuần gồm NB 360.000 và BH 200.000; còn phải thu BH 340.000 nên tài khoản chưa tất toán.

Gói v2 được xác nhận lúc 09:45 không chứng minh hoàn đã chi lúc đó. Xác nhận 10:00 cũng không được đưa ngược vào biên bản 09:45. Trong ca, bàn giao v1/v2, đổi người nhận, hai lần kiểm quyền hoặc một lần mở bị từ chối đều không tạo thêm phí. Quyền xem tóm tắt tài chính không cho phép B mở ảnh hoặc tự duyệt hoàn thuộc A.

### 12.3. Những phép suy luận cần chặn

- Không cộng phí B lại chỉ vì dữ liệu hủy được gửi hai lần.
- Không tính thêm 900.000 vì `REP-901` có hai phiên bản hoặc có hai người nhận lịch sử.
- Không hoàn 250.000 cho NB: NB chỉ nộp 100.000 cho B; 150.000 còn lại là phần BH chưa nộp.
- Không lấy khoản cần hoàn NB 100.000 bù cho công nợ BH 340.000 để báo mọi bên đã thanh toán.
- Không coi phải thu là tiền đã nhận, cũng không coi đề nghị/duyệt hoàn là tiền đã chi.
- Nếu hoàn mất phản hồi, giữ trạng thái chưa rõ và đối soát mã giao dịch gốc; không tạo một quyền hoàn mới từ thông báo bàn giao được gửi lại.

## 13. Yêu cầu và tiêu chí nghiệm thu có thể kiểm chứng

| Mã | Dữ kiện/diễn biến | Kết quả quan sát được |
|---|---|---|
| AC-01 | Chốt `HND-901/v1` | Danh mục ghim đúng ảnh v1/báo cáo v1, hồ sơ/lượt/chỉ định, nguồn và căn cứ |
| AC-02 | `B-COORD-01` mở tình trạng gói | Chỉ thấy phần đã cấp; không lộ nội dung ảnh/báo cáo hoặc tên tài liệu ngoài phạm vi |
| AC-03 | Có ACK kỹ thuật 09:02, chưa có ACK nghiệp vụ | Hiện đúng đã nhận kỹ thuật/chờ nhận nghiệp vụ và chủ theo dõi |
| AC-04 | `BR-01` xác nhận v1 lúc 09:12 đúng quyền | Một ACK gắn tài khoản/phạm vi/phiên bản; không tự tạo xác nhận cho v2 |
| AC-05 | Nguồn phát hành báo cáo v2 lúc 09:20 | Giữ báo cáo v1, gói v1 và lịch sử; mở việc kiểm phạm vi/gói mới |
| AC-06 | Gói v2 có ACK kỹ thuật, chưa có xác nhận người nhận | Việc v2 vẫn mở; ACK v1 không được tái sử dụng |
| AC-07 | `BR-01` yêu cầu mở v2 sau thu hồi 09:27 | Bị từ chối; có nhật ký tối thiểu, không lộ nội dung; việc còn chủ |
| AC-08 | Có phân công `BR-02` nhưng chưa có căn cứ quyền v2 | Chưa cho dùng quyền của `BR-01`; chờ kiểm quyền riêng |
| AC-09 | `BR-02` với `G-903` xác nhận v2 hợp lệ 09:45 | Đóng đúng phần nhận bộ tham chiếu v2, giữ phần thu hồi/tài chính chưa đủ bằng chứng |
| AC-10 | Nhận lại cùng mã thông điệp và nội dung | Không thêm gói, quyền, ACK nghiệp vụ hoặc dòng phí; vẫn có lịch sử nhận lặp |
| AC-11 | Cùng mã nhưng nội dung khác hoặc tham chiếu khác | Mở bất đồng và giữ dữ kiện hai phía, không ghi đè nguồn |
| AC-12 | Quyền hết hạn trước lần lưu mới | Không dùng quyền cũ; có đầu mối xử lý gia hạn hoặc thay người theo quyền |
| AC-13 | Chốt tiền tại 09:45 | Phí ròng 900.000, thuần theo sổ 660.000, phải thu 340.000, phải hoàn 100.000; chưa ghi đã chi |
| AC-14 | Xác nhận `REFUND-901` thành công lúc 10:00 rồi nhận lại cùng phản hồi | Chỉ ghi một lần hoàn 100.000; thuần 560.000; khoản BH 340.000 vẫn có chủ theo dõi |

Khi viết tiêu chí, dùng một trạng thái đầu vào rõ và một mốc quan sát rõ. Không ghép “gói nhận thành công, đã thu hồi mọi bản sao, đã trả tiền, đã kết thúc toàn bộ” thành một tiêu chí không biết đang kiểm chứng nguồn nào.

## 14. Báo cáo vận hành: đo đúng phần việc và giới hạn quan sát

### 14.1. Hạt dữ liệu của từng báo cáo

| Báo cáo | Một dòng đại diện cho | Bộ khóa/phạm vi cần giữ | Không cộng nhầm |
|---|---|---|---|
| Gói theo dõi | Một phiên bản gói | Gói, nguồn, phiên bản, quan hệ thay thế, mốc | V1/v2 thành hai dịch vụ |
| Phạm vi người nhận | Một quyền của một người đối với một phạm vi | Người/tổ chức, quyền, mục đích, hành động, phiên bản | Các vai trò trong một cơ sở thành quyền chung |
| Lịch sử truyền | Một lần gửi/nhận kỹ thuật | Mã gửi, mã nhận, tương quan và giờ | Số lần truyền thành số người nhận nghiệp vụ |
| Xác nhận nghiệp vụ | Một xác nhận của người có quyền cho đúng phạm vi | Gói/phiên bản, người, phạm vi, thời điểm | ACK cũ phủ lên bản mới |
| Thu hồi | Một phạm vi cần chặn, có kết quả từng điểm kiểm soát | Quyết định, điểm cần áp dụng, hiệu lực, xác nhận | Khóa truy cập mới thành xóa được bản đã tải |
| Tài chính | Một chứng từ/sự kiện tiền hoặc tổng theo bên | Nguồn phí, điều chỉnh, thu, hoàn, bên chịu | Mỗi dòng quyền thành một khoản tiền |

### 14.2. Chỉ số cần có tử số, mẫu số và mốc

Ví dụ: “Tỷ lệ gói hiện hành đã có xác nhận nghiệp vụ hợp lệ lúc 09:28” cần chỉ rõ những gói nào được tính là hiện hành và đủ phạm vi để yêu cầu ACK. Không lấy mọi bản gói lịch sử làm mẫu số rồi báo v1 bị chậm khi nó đã có ACK và được thay thế.

Với ca chính:

- Lúc 09:28, v2 đã có ACK kỹ thuật nhưng chưa có ACK nghiệp vụ; v1 có ACK trong lịch sử.
- Lúc 09:45, v2 đã được người có quyền mới xác nhận; điều đó không tăng số dịch vụ.
- Quyền `G-901`, `G-902` bị thu hồi còn `G-903` có hiệu lực cho người khác; không mô tả là mọi quyền của B đã bị thu hồi.
- Nếu thiếu giờ ở một nguồn, báo chưa đủ dữ kiện để tính thời gian chờ chính xác; không thay bằng giờ gửi từ nguồn khác.

Màn hình điều phối nên ưu tiên điều còn cần làm: gói nào, thiếu bằng chứng nào, ai giữ việc, rà lại khi nào, phạm vi quyền nào đang cản. Màn hình tài chính và nhật ký chi tiết có phạm vi riêng, không nhất thiết được mở cho mọi người dùng điều phối.

## Lỗi thường gặp và cách sửa

| Cách nghĩ dễ sai | Hệ quả | Hướng sửa yêu cầu |
|---|---|---|
| Có ID liên kết thì ai cầm ID cũng mở được | Quyền bị biến thành việc sở hữu mã | Kiểm theo người, phạm vi, mục đích, thời hạn tại lần dùng |
| Cùng cơ sở nhận thì dùng chung quyền | Lẫn phân công và phạm vi dữ liệu | Ma trận theo vai trò/tài khoản và căn cứ, không cấp quyền lan truyền |
| ACK kỹ thuật là đã nhận kết quả | Đóng việc trước khi đúng người nhận | Tách năm lớp bằng chứng và chủ việc còn chờ |
| Mở được là đã đọc hiểu | Khẳng định vượt khả năng quan sát | Ghi đúng truy cập/ACK nghiệp vụ, không suy quyết định chuyên môn |
| V2 chỉ sửa hành chính nên không cần quản lý gói | Mất lịch sử, ACK trỏ mơ hồ | Gói/phiên bản/căn cứ thay thế rõ; kiểm phạm vi cho bản mới |
| Thu hồi xóa luôn ACK cũ | Không tái dựng được lịch sử hợp lệ | Hiệu lực quyền hiện tại khác sự kiện quá khứ |
| Thay người chỉ đổi tên trên ACK | Sai người chịu trách nhiệm | Tạo căn cứ quyền và xác nhận mới, giữ tên người cũ trong lịch sử |
| Người nhận đang chờ thì tự gia hạn | Quyền vượt thẩm quyền/thời hạn | Mở đề nghị gia hạn có người duyệt và phạm vi riêng |
| Khóa quyền là thu hồi mọi bản sao | Cam kết điều hệ thống không chứng minh | Nêu rõ phạm vi đã chặn, phần đã nhận và việc theo dõi bên ngoài phạm vi |
| Gửi mọi metadata cho mọi vai trò | Lộ thông tin qua danh mục và thông báo | Giảm thiểu cả siêu dữ liệu theo nhiệm vụ |
| Nhân phí theo số bản gói hoặc người nhận | Thu hai lần cùng dịch vụ | Sổ phí theo căn cứ dịch vụ và chứng từ, tách khỏi sổ bàn giao |
| Báo tất toán khi ACK v2 xong | Mất công nợ hoặc nghĩa vụ hoàn | Đóng từng phạm vi bằng bằng chứng riêng, giữ tiền theo từng bên |

## Bài thực hành

Các bài dưới đây là nhánh độc lập, không cộng số hoặc sự kiện vào ca `HND-901`. Chỉ sử dụng mã giả lập; không tạo URL, gửi tệp hay dùng tài khoản thật.

### Bài A — Đúng kênh nhận nhưng thiếu quyền một thành phần

Gói `P-A/v1` ghim `I-A/v1` và `R-A/v2`. Vai trò `UA` được xem danh mục giảm thiểu và tham chiếu ảnh, nhưng chưa được cấp xem báo cáo. Có ACK kỹ thuật lúc 11:02. Lúc 11:05, UA báo chưa mở được `R-A/v2`; điều phối `CO-A` muốn đánh dấu đã nhận đủ vì “ảnh đã mở được”.

Yêu cầu:

1. Lập trạng thái riêng của truyền, quyền và xác nhận nghiệp vụ.
2. Xác định phần việc còn mở, người cần xem lại căn cứ và thông tin tối thiểu CO-A được thấy.
3. Viết hai tiêu chí chấp nhận: một cho yêu cầu mở báo cáo vượt phạm vi, một cho việc không đóng gói bằng ACK kỹ thuật.
4. Nêu điều không được làm với tài khoản hoặc bản sao của người khác.

### Bài B — Hết hạn giữa hai bước và phản hồi cũ đến muộn

Gói `P-B/v1` đã được người nhận `UB` ACK nghiệp vụ lúc 13:30. Lúc 13:40, nguồn có `R-B/v2`; bên gửi phát hành `P-B/v2` và cấp `GB-2` cho UB, hiệu lực từ 13:40 đến 14:00. UB mở danh mục lúc 13:59 nhưng tới 14:01 mới gửi xác nhận v2. Ca quy định kiểm quyền tại lúc lưu và không có gia hạn. Cùng lúc, bản ACK v1 được truyền lại do lỗi kênh cũ.

Yêu cầu:

1. Lập bảng điều được biết ở 13:59 và 14:01; không gộp giờ mở màn hình với giờ lưu.
2. Xử lý ACK đang gửi cho v2 và ACK v1 được truyền lại.
3. Chỉ ra chủ việc trong lúc chờ quyền mới và bằng chứng cần để tiếp tục.
4. Nêu cách giữ v1 như lịch sử hợp lệ mà không coi nó là ACK của v2.

### Bài C — Thu hồi khi có bản tải trong một chính sách khác

Trong ca riêng, `P-C/v1` được cấp cho `UC` có quyền tải một bản phục vụ công việc. Nhật ký nguồn xác nhận UC đã tải hợp lệ lúc 15:10. Quyết định thu hồi có hiệu lực 15:20. Điểm kiểm soát A xác nhận chặn hành động mới lúc 15:21; điểm B chưa trả xác nhận. Chưa có phản hồi về cách UC xử lý bản đã tải. Người điều phối muốn báo “đã thu hồi hoàn toàn”.

Yêu cầu:

1. Tách ít nhất bốn kết luận về quyết định, thực thi, phạm vi chưa rõ và bản đã tải.
2. Viết một câu trạng thái trung thực, không khẳng định điều không quan sát được.
3. Phân công đầu mối xử lý phần chưa được xác nhận theo chính sách giả lập, không yêu cầu người học xóa dữ liệu thật.
4. Liệt kê bằng chứng cần có trước khi đóng từng phần việc; giữ nhật ký cũ.

### Bài D — Gói đã nhận nhưng tiền chưa tất toán

Dịch vụ X có phí 600.000 đồng, NB chịu 240.000 và BH giả lập chịu 360.000. Dịch vụ Y có phí 200.000, NB chịu 80.000 và BH chịu 120.000. NB đã nộp đủ 320.000 cho X/Y; BH mới trả 100.000 cho X. Y được duyệt hủy toàn bộ, không phí hủy, điều chỉnh nghĩa vụ Y về 0. Hoàn NB 80.000 đã duyệt nhưng chưa có xác nhận chi. Gói tham chiếu của X v1/v2 đã được nhận nghiệp vụ hợp lệ, không có dịch vụ mới từ v2 và không thu phí bàn giao.

Yêu cầu:

1. Tính nghĩa vụ hiện hành từng bên, tiền theo sổ, phải thu và phải hoàn trước chi.
2. Tính lại khi hoàn 80.000 được xác nhận thành công.
3. Nêu vì sao không hoàn 200.000 cho NB hoặc hoàn 120.000 cho BH.
4. Viết một dòng biên bản tách “gói v2 nhận đủ” khỏi trạng thái tài chính; nêu quyền nào không được suy ra từ quyền xem tóm tắt tiền.

<details>
<summary>Đáp án và giải thích Bài A–D</summary>

### Đáp án Bài A

1. **Ba trục trạng thái:** Truyền đã có ACK kỹ thuật lúc 11:02 cho `P-A/v1`; quyền của UA đủ phần danh mục/tham chiếu ảnh được cấp nhưng chưa đủ `R-A/v2`; xác nhận nghiệp vụ đủ cả bộ chưa có. Sự kiện 11:05 không phủ nhận ACK kỹ thuật, cũng không chứng minh đã nhận đủ báo cáo.
2. **Việc còn mở:** Chủ bàn giao giữ việc rà thiếu quyền của báo cáo; quản trị hồ sơ/quyền kiểm căn cứ và người được duyệt nhận thành phần còn thiếu. CO-A chỉ thấy mã gói, “chờ phạm vi báo cáo”, đầu mối và hạn rà do chủ việc chốt; không được xem nội dung hoặc toàn nhật ký của UA. Chưa đủ dữ kiện để tự bịa hạn hoặc khẳng định UA chắc chắn sẽ được cấp.
3. **Hai tiêu chí chấp nhận:** (A-AC1) Với UA chưa có quyền `R-A/v2`, khi UA yêu cầu mở thành phần đó, hệ thống từ chối, ghi mã người/gói/thành phần/quyền/thời điểm/kết quả trong phạm vi cho phép, không lộ nội dung báo cáo. (A-AC2) Với chỉ ACK kỹ thuật và thiếu quyền/ACK nghiệp vụ cho phần báo cáo, khi CO-A đề nghị đóng nhận cả bộ, trạng thái còn chờ nhận nghiệp vụ, có chủ xử lý; không tạo ACK thay UA.
4. **Điều cấm suy ra:** Không mượn tài khoản, chia sẻ bản sao hoặc chuyển ID nhằm lách phạm vi. Nếu căn cứ mới được duyệt, tạo/kiểm quyền của đúng người cho đúng thành phần rồi xác nhận đúng gói; khả năng mở ảnh không cấp quyền báo cáo.

### Đáp án Bài B

1. **Hai mốc độc lập:** Lúc 13:59, `GB-2` đang trong hạn cho phạm vi đã cấp và việc mở danh mục đã xảy ra, nhưng chưa có ACK nghiệp vụ v2. Lúc 14:01, quyền hết hạn từ 14:00, không có gia hạn; thao tác lưu ACK v2 phải bị từ chối theo chính sách kiểm lúc lưu. Cả hai mốc đều giữ ACK v1 lúc 13:30 như lịch sử.
2. **Hai phản hồi khác nhau:** Không ghi ACK v2 thành công bằng giờ 13:59. Lưu sự kiện từ chối với đúng lý do và giữ việc nhận v2 mở. ACK v1 truyền lại được đối chiếu mã/gói/phiên bản với bản gốc, ghi dấu nhận lặp nếu cần nhưng không tạo ACK mới cho v2 hoặc tác động mới. Nếu cùng mã mà nội dung bất đồng, mở việc xác minh thay vì ghi đè.
3. **Chủ và bằng chứng tiếp tục:** Chủ bàn giao giữ việc nhận v2 và chốt hạn rà; người có thẩm quyền quản trị quyền xem xét gia hạn/cấp mới hoặc thay người. Chỉ tiếp tục khi có căn cứ quyền hợp lệ cho đúng người/phạm vi/thời gian và được kiểm tại hành động mới. Sau đó cần ACK nghiệp vụ mới đúng v2; đề nghị gia hạn chưa phải quyền được duyệt.
4. **Bảo toàn v1:** ACK 13:30 vẫn gắn `P-B/v1` và UB. Không sửa phiên bản trên ACK cũ, không xóa lịch sử do hết hạn quyền hiện tại và không suy từ v1 sang trạng thái nhận của v2.

### Đáp án Bài C

1. **Bốn kết luận tách biệt:** Quyết định thu hồi có hiệu lực 15:20; điểm A xác nhận chặn hành động mới 15:21; điểm B chưa xác nhận thực thi nên chưa rõ trạng thái tại B; bản tải hợp lệ 15:10 đã tồn tại theo nhật ký và chưa có bằng chứng về cách xử lý sau thu hồi. Khoảng 15:20–15:21 cũng không được mô tả là A đã chặn từ trước bằng chứng.
2. **Câu trạng thái phù hợp:** “Thu hồi có hiệu lực 15:20, đã xác nhận chặn hành động mới tại A lúc 15:21; B và việc xử lý bản tải hợp lệ 15:10 còn chờ xác nhận.” Câu này không hứa truy hồi/xóa được mọi bản sao.
3. **Phân công:** Quản trị quyền theo dõi phản hồi B và phạm vi điểm kiểm soát; đầu mối quản trị dữ liệu phía nhận có thẩm quyền xác định việc xử lý bản đã tải theo chính sách ca; điều phối giữ chủ việc và hạn rà được các vai trò xác nhận. Người học chỉ mô tả yêu cầu và bằng chứng giả lập, không thực hiện xóa hoặc gửi yêu cầu tới người thật.
4. **Bằng chứng đóng từng phần:** Phần quyết định cần mã quyết định/người duyệt/phạm vi/hiệu lực; phần A cần phản hồi áp dụng và đọc lại đúng phạm vi/thời điểm; phần B cần bằng chứng riêng tương ứng, không mượn phản hồi A. Việc bản tải cần quyết định xử lý có thẩm quyền, xác nhận từ đầu mối chịu trách nhiệm và giới hạn quan sát; nếu chính sách không cho chứng minh toàn bộ, ghi rõ phần còn chưa rõ thay vì đóng toàn bộ. Giữ nguyên sự kiện tải hợp lệ 15:10 và các mốc ghi nhận sau đó.

### Đáp án Bài D

1. **Trước chi hoàn:** Sau điều chỉnh Y về 0, nghĩa vụ còn `600.000 = NB 240.000 + BH 360.000`. Tiền đã nhận lũy kế là `320.000 + 100.000 = 420.000`; phải thu BH `360.000 − 100.000 = 260.000`; phải trả hoàn NB `320.000 − 240.000 = 80.000`. Chưa có chi thành công nên tiền theo sổ vẫn 420.000. Đối chiếu: **600.000 = 420.000 + 260.000 − 80.000**.
2. **Sau chi hoàn có bằng chứng:** Ghi đúng giao dịch hoàn 80.000 một lần; NB thuần 240.000, BH đã nhận 100.000, tiền thuần 340.000, phải thu BH 260.000, phải hoàn còn 0. Đối chiếu: **600.000 = 340.000 + 260.000**. Không cộng hai ảnh chụp trước/sau với nhau và không dùng bằng chứng chi sau để sửa trạng thái trước.
3. **Không hoàn quá số thực nhận:** Trong phí Y 200.000, NB chỉ nộp 80.000 nên không hoàn cả 200.000 cho NB. Phần BH 120.000 của Y là nghĩa vụ bị giảm nhưng chưa thu, không phải tiền hoàn. BH trả 100.000 cho X vẫn được ghi vào X; không bù nghĩa vụ BH bằng khoản phải hoàn của NB.
4. **Biên bản mẫu:** “Gói X/v2 đã nhận nghiệp vụ đúng quyền; tài chính sau điều chỉnh còn phải thu BH 260.000, hoàn NB 80.000 mới được duyệt, chưa có xác nhận chi.” Sau khi chi thành công, lập mốc mới với tiền thuần 340.000 và phải hoàn 0, vẫn chưa tất toán vì còn phải thu BH. Quyền xem tóm tắt tiền không cấp quyền mở ảnh/báo cáo, duyệt hoàn, chi tiền hoặc sửa chứng từ; hai phiên bản gói không tạo phí dịch vụ thứ hai.

</details>

## Câu hỏi tự kiểm tra

1. Một ID gói tham chiếu chứng minh điều gì, và vì sao nó không tự là một quyền truy cập?
2. Nguồn gốc bản ghi và nhật ký sự kiện sử dụng khác nhau ở câu hỏi cần trả lời nào?
3. Vì sao báo cáo “tỷ lệ gói hiện hành đã được nhận” phải nêu cả hạt dữ liệu, tử số, mẫu số và mốc chốt?
4. Cùng mã thông điệp đến hai lần, nhưng nội dung lần sau khác lần đầu: có được coi ngay là truyền lặp vô hại không?
5. Khi `OccurredAt` khác `RecordedAt`, nên giữ mốc nào và tránh kiểu sửa dữ liệu nào?
6. Vì sao quyền xem màn hình điều phối không mặc nhiên bao gồm quyền xem nhật ký chi tiết hoặc tên mọi tài liệu?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. ID giúp xác định gói và phiên bản nếu được quản lý rõ; nó không chứng minh người đang cầm ID có phân công, mục đích, hành động, phạm vi và thời hạn hợp lệ. Phải đối chiếu quyền hiện hành tại lần dùng trong chính sách được duyệt.
2. Nguồn gốc trả lời ai/hoạt động nào tạo hoặc sửa phiên bản, dựa trên nguồn nào; nhật ký sử dụng trả lời ai yêu cầu hành động nào, lúc nào, đối tượng/quyền/kết quả gì. `Provenance` và `AuditEvent` có thể bổ sung nhau, không thay ACK nghiệp vụ hoặc chứng từ thu/hoàn.
3. Nếu một dòng là phiên bản gói thì v1 đã được thay không được vô thức tính như dịch vụ hiện hành còn chờ. Tử số phải là gói hiện hành có ACK nghiệp vụ hợp lệ, mẫu số là tập gói hiện hành thuộc phạm vi yêu cầu ACK, cùng mốc và điều kiện. Thiếu một trong các yếu tố này có thể tạo tỷ lệ sai dù từng sự kiện riêng đúng.
4. Không. Chỉ mã giống nhau chưa đủ: cần so phạm vi và nội dung/phiên bản liên quan với bản đã nhận. Cùng mã nhưng khác nội dung là bất đồng cần chủ nguồn làm rõ, giữ cả hai dữ kiện và tránh ghi đè; nhận lặp đúng nội dung cũng không tự sinh thêm quyền, phí hoặc ACK nghiệp vụ.
5. Giữ cả thời điểm sự kiện lẫn lúc ghi nhận, cùng thời điểm hiệu lực khi liên quan quyền/phiên bản. Nhờ đó tái dựng được điều hệ thống đã biết tại từng mốc; không sửa ngược giờ ghi nhận hay dùng dữ kiện tới muộn làm như đã có từ đầu.
6. Tình trạng/đầu mối có thể đủ cho điều phối; nhật ký và tên tài liệu vẫn có thể tiết lộ dữ liệu nhạy cảm hoặc lịch sử của người khác. Cần quyền riêng, giảm thiểu theo nhiệm vụ và chỉ hiện trường được cấp, không mở rộng vì người dùng cùng cơ sở hoặc vì gói đã nhận xong.

</details>

## Những câu hỏi BA cần chốt với các vai trò có trách nhiệm

Trước khi bàn giao yêu cầu, cần xác nhận với các vai trò có trách nhiệm:

- Đơn vị nào sở hữu từng loại bản ghi, ai xác nhận liên kết đúng người/lượt/chỉ định và ai duyệt việc chia sẻ?
- Gói ghim phiên bản hay tham chiếu động; người nhận biết bản mới bằng bằng chứng nào?
- Những vai trò nào chỉ cần siêu dữ liệu và phần siêu dữ liệu nào thực sự cần?
- Quyền được cấp theo tài khoản, vai trò, phân công hoặc tổ hợp điều kiện nào; điều kiện nào phải được kiểm lại tại lần dùng/lưu?
- ACK kỹ thuật và ACK nghiệp vụ được định nghĩa ra sao; ai có quyền xác nhận đủ bộ tham chiếu?
- Thay người, hết hạn, thu hồi và mất khả năng kiểm quyền có tạo việc theo dõi ở đâu, ai giữ việc và rà lại khi nào?
- Phạm vi nào hệ thống có thể chặn; phần nào cần xác nhận từ bên đã nhận; có được tải/chuyển tiếp hay không?
- Mốc chốt, nguồn và phiên bản nào làm căn cứ cho mỗi báo cáo; dữ kiện đến muộn có được giữ riêng không?
- Quyền xem và thời hạn giữ nhật ký do ai xác nhận; thông báo lỗi có giảm thiểu dữ liệu không?
- Dòng phí, nghĩa vụ từng bên, thu và hoàn được đối chiếu độc lập với bàn giao như thế nào?

## Checklist trước khi xuất bản

- [ ] Danh mục mẫu ghim đúng `HS-901 / LK-901 / CD-901A/v1`, ảnh v1, báo cáo v1/v2 và quan hệ gói thay thế, không trỏ mơ hồ “bản mới nhất”.
- [ ] Ma trận mỗi người nhận có tổ chức/phân công, mục đích, đối tượng/phiên bản, hành động, thời hạn/điều kiện và căn cứ/chủ duyệt.
- [ ] Điều phối B chỉ thấy trạng thái/đầu mối được cấp; không lộ ảnh, nội dung báo cáo hoặc nhật ký chi tiết qua thông báo lỗi.
- [ ] Năm lớp bằng chứng được tách: phát hành, nhận kỹ thuật, kiểm quyền, truy cập và ACK nghiệp vụ; không có phép suy diễn thay nhau.
- [ ] Quyền được kiểm tại hành động/lưu theo chính sách ca; quyền chưa rõ, hết hạn hoặc thu hồi không bị coi là đang được phép.
- [ ] ACK v1 lúc 09:12 giữ nguyên người/phiên bản; ACK v2 lúc 09:45 không bị hồi tố vào mốc 09:28.
- [ ] Ngoại lệ thiếu quyền/thay người/khác nội dung có chủ và hạn rà; không chia sẻ tài khoản hoặc cấp rộng để xóa cảnh báo.
- [ ] Kết luận thu hồi nói rõ quyết định, từng điểm đã thực thi, điểm chưa rõ và giới hạn đối với bản sao; không hứa “thu hồi hoàn toàn” thiếu bằng chứng.
- [ ] Nhật ký mẫu giữ người, tổ chức, đối tượng/phiên bản, hành động, căn cứ quyền, kết quả, giờ sự kiện/ghi nhận/hiệu lực và không chứa nội dung ảnh/báo cáo.
- [ ] Hai mốc tiền kiểm đúng `900.000 = 660.000 + 340.000 − 100.000` và `900.000 = 560.000 + 340.000`, không cộng ảnh chụp hoặc nhân phí theo số gói/người nhận.
- [ ] Bốn bài thực hành độc lập và sáu câu hỏi có đủ đáp án đối ứng, giải thích nằm trong khối đóng/mở, không lộ đáp án dưới dạng gợi ý ngoài khối.
- [ ] Sơ đồ Mermaid có đủ điểm quyết định và nhánh ngoại lệ, không chứa HTML, nhãn có ký tự đặc biệt được bao đúng cú pháp.
- [ ] Toàn bộ mã/tình huống là giả lập; không có URL hồ sơ/ảnh thật, hướng dẫn mở/chia sẻ ảnh, vận hành thiết bị, diễn giải ảnh, chẩn đoán hoặc điều trị.
- [ ] Năm liên kết tài liệu tham khảo là trang HL7 FHIR R4 chính thức đã mở kiểm; mục đích sử dụng rõ, không trình bày mô hình nguồn như chính sách pháp lý hoặc bảo mật tự thực thi.

**Ghi nhớ:** bàn giao đúng phải nối được **đúng bộ tham chiếu, đúng phiên bản, đúng người nhận, đúng quyền tại thời điểm dùng và đúng bằng chứng xác nhận**. Khi một trục chưa đủ căn cứ, giữ nguyên điều đã biết, nêu phần chưa rõ và giao người theo dõi; không làm đẹp trạng thái bằng cách xóa lịch sử, cấp quyền rộng hơn hoặc cộng trừ tiền theo số lần gửi.

## Tài liệu tham khảo

Nguồn dưới đây đã được mở đối chiếu ở phiên bản FHIR R4. Chỉ dùng để hiểu mô hình dữ liệu, tham chiếu và bằng chứng; không coi là hướng dẫn triển khai bảo mật, quy định pháp lý địa phương hoặc quy trình lâm sàng:

1. [HL7 FHIR R4 — ImagingStudy](https://hl7.org/fhir/R4/imagingstudy.html): phân biệt bản ghi thông tin/tham chiếu ảnh với chính nội dung ảnh.
2. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): đối tượng báo cáo và các quan hệ với yêu cầu, chủ thể và bản ghi đầu ra.
3. [HL7 FHIR R4 — Consent](https://hl7.org/fhir/R4/consent.html): tham khảo cách biểu diễn lựa chọn cho phép/hạn chế theo đối tượng nhận, hành động, mục đích và thời gian; không tự thay căn cứ hay thực thi quyền.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): nguồn gốc của bản ghi hoặc phiên bản để truy lại việc tạo, đính chính và quan hệ nguồn.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): sự kiện cần kiểm tra về sử dụng dữ liệu, quyền và kết quả truy cập; quyền xem nhật ký là một phạm vi riêng.
