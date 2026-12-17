# Luồng ký, từ chối ký và ký lại tài liệu đã thay đổi

> **Trọng tâm bài học:** Gắn mỗi quyết định ký hoặc từ chối với đúng phiên bản phiếu, danh mục và vòng ký; phân biệt hoàn tất ký với hoàn tất cung cấp hồ sơ. **Nguyên tắc cốt lõi:** Nội dung thuộc phạm vi ký thay đổi thì phải kiểm soát bản thay thế và thu thập lại quyết định theo tuyến đã duyệt, không chuyển chữ ký cũ sang bản mới hoặc bỏ qua điểm giữ.

## Mục tiêu học tập

- Phân biệt bốn lớp trạng thái: tài liệu, vòng ký, nhiệm vụ ký và lần cung cấp hồ sơ.
- Mô tả các nhánh ký, từ chối ký, lỗi kỹ thuật, quá hạn và thay đổi người được phân công bằng trạng thái và sự kiện riêng.
- Xác định thay đổi nào cần phiên bản mới và thu thập lại quyết định A rồi B trong mô hình giả lập.
- Kiểm chứng một lần cung cấp bằng chuỗi phiên bản, quyền truy cập và bằng chứng đối chiếu phí, không dựa vào một cờ `signed=true`.
- Lập tiêu chí nghiệm thu để chặn phản hồi ký cũ, phản hồi lặp và quyền bị thu hồi trước khi quyết định hoặc giao hồ sơ.

## 1. Phạm vi: ký đúng bản, không chỉ đủ người ký

Trong nghiệp vụ cung cấp hồ sơ, câu hỏi không chỉ là “đã ký chưa?” mà là: **ai đã quyết định điều gì, trên phiên bản nào, với vai trò nào, và phiên bản đó có còn đủ điều kiện để giao cho đúng người nhận không?** Một tài liệu có hai dấu ký hiển thị vẫn có thể chưa được phép cung cấp nếu nội dung đã thay đổi, phạm vi cung cấp chưa được duyệt hoặc người nhận không còn thuộc phạm vi được chấp thuận.

Bài học chỉ phân tích luồng ký hành chính trên phiếu bàn giao và danh mục tài liệu cung cấp. Nội dung chuyên môn trong hồ sơ được coi là khối dữ liệu không mở đọc, ký hiệu `PAYLOAD-GIA-LAP`. Người soạn phiếu không tự sửa hay xác nhận tính đúng đắn lâm sàng của kết quả nguồn. Việc ký tài liệu chuyên môn nguồn là quy trình riêng, không được thay bằng chữ ký trên phiếu bàn giao.

Tất cả mã người bệnh, nhân sự, chứng từ, số tiền và chính sách trong bài đều giả lập. Đây là mô hình nghiệp vụ để học và kiểm thử, không phải hướng dẫn chẩn đoán, điều trị, tư vấn pháp luật hay kết luận về giá trị pháp lý của một hình thức ký. Điều kiện áp dụng thực tế phải được cơ sở và các bộ phận có thẩm quyền xác nhận riêng.

## 2. Những đối tượng không được gộp làm một

### 2.1. Từ hồ sơ nguồn đến tài liệu được ký

| Đối tượng | Ý nghĩa trong cung cấp hồ sơ | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Đầu mối định danh, liên kết thông tin và lịch sử xử lý định danh | Một hồ sơ tương đương một lần đến cơ sở |
| Lịch hẹn | Đặt thời gian hoặc nguồn lực dự kiến | Lịch hẹn đã xác nhận chắc chắn đã phát sinh lượt khám |
| Lượt khám | Đơn vị ghi nhận một lần tiếp nhận, phục vụ thực tế theo thiết kế cơ sở | Mọi chỉ định, kết quả trong cùng hồ sơ đều thuộc lượt này |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ cụ thể | Đã có kết quả, đã thu tiền hoặc đã được phép cung cấp |
| Kết quả và phiên bản kết quả | Đầu ra của chỉ định, có thể có bản điều chỉnh được đơn vị nguồn quản lý | Người soạn phiếu bàn giao được sửa nội dung kết quả |
| Yêu cầu cung cấp hồ sơ | Ai đề nghị, đề nghị tài liệu nào, cho ai, mục đích và phạm vi nào | Yêu cầu đã được phê duyệt hoặc đã được giao |
| Tài liệu bàn giao | Bản phiếu và danh mục cố định để các vai trò xem xét, ký | Chữ ký trên phiếu thay thế chữ ký của từng tài liệu nguồn |
| Lần cung cấp | Sự kiện giao đúng gói, đúng người nhận, qua kênh được phép | Đủ chữ ký đồng nghĩa đã giao thành công |

Một danh mục không nên chỉ ghi “kết quả của người bệnh P”. Nó phải trỏ tới các nguồn cụ thể, chẳng hạn `ENC-81 → ORD-81 → RES-81/v2`, và phiên bản bản sao được đưa vào gói. Đường dẫn “lấy bản mới nhất” có thể làm nội dung giao ra khác với nội dung người ký đã xem.

### 2.2. Bốn lớp trạng thái của luồng ký

| Lớp | Khóa nhận diện minh họa | Nội dung cần quản lý |
|---|---|---|
| Tài liệu và phiên bản | `DOC-005/v3` | Tập nội dung bất biến của bản đã trình, quan hệ với bản trước |
| Vòng ký | `ROUND-03` | Phiên bản đích, tuyến ký, phiên bản quy tắc phân công, kết quả tổng hợp |
| Nhiệm vụ ký | `TASK-03-A`, `TASK-03-B` | Người được giao, vai trò, hạn xử lý, quyết định và lý do |
| Lần cung cấp | `REL-005-01` | Phiên bản gói thực giao, người nhận, kênh, thời điểm, bằng chứng giao nhận |

Mỗi quyết định gắn với nhiệm vụ và vòng ký của **một phiên bản đích xác định**. Cùng một người ký ở hai phiên bản tạo hai quyết định khác nhau. Không gộp chúng thành “người này đã ký hồ sơ này một lần”.

Trong mô hình bài học, mỗi tài liệu là một phiếu bàn giao bao phủ toàn bộ danh mục gói. Nếu một thành phần thuộc phạm vi ký thay đổi, bản phiếu mới phải đi lại toàn bộ tuyến ký. Đây là lựa chọn vận hành giả lập, không phải quy tắc mặc định cho mọi cơ sở hay mọi chuẩn trao đổi.

## 3. Chốt rõ ý nghĩa của chữ ký trước khi vẽ luồng

### 3.1. Ký để xác nhận việc gì?

Phiếu giả lập có hai vị trí bắt buộc theo thứ tự:

1. **Người kiểm soát hồ sơ, vai trò A:** xác nhận danh mục đã được kiểm tra về định danh, lượt khám, mã nguồn, phiên bản và chứng từ hành chính cần thiết.
2. **Người phê duyệt cung cấp, vai trò B:** xác nhận phiên bản gói nằm trong phạm vi cung cấp được duyệt, có đúng người nhận và đáp ứng các điều kiện hành chính đã cấu hình.

Hai quyết định này không xác nhận chẩn đoán, không thay đổi trách nhiệm chuyên môn và không tự quyết định quyền lợi bảo hiểm. Trong bài, người soạn không đồng thời giữ vai trò A hoặc B; A và B là hai cá nhân khác nhau. Chính sách phân tách nhiệm vụ giả lập này phải được biểu diễn thành điều kiện kiểm tra, không chỉ ghi trong tài liệu hướng dẫn người dùng.

### 3.2. Dữ liệu tối thiểu cho một quyết định

| Nhóm dữ liệu | Ví dụ giả lập | Mục đích |
|---|---|---|
| Đích | `DOC-005/v3`, `ROUND-03`, dấu nhận diện nội dung `FP-V3` | Biết chính xác bản được xem xét |
| Chủ thể thực hiện | `STAFF-A`, vai trò `RECORDS-CHECKER` | Phân biệt danh tính thực hiện với vị trí trên tuyến ký |
| Căn cứ phân công | `ROUTE-POLICY/2`, phạm vi cơ sở, mã phân công | Giải thích vì sao người này được nhận nhiệm vụ |
| Kết quả | `SIGNED` hoặc `DECLINED` | Ghi quyết định chủ động của con người |
| Thời gian | Thời điểm quyết định, thời điểm hệ thống ghi nhận, múi giờ | Đối chiếu sự kiện đến muộn hoặc ghi nhận chậm |
| Lý do | Mã `MISSING-ADMIN-EVIDENCE`, ghi chú ngắn | Chuyển xử lý đúng người, không chép dữ liệu nhạy cảm |
| Bằng chứng | Tham chiếu bản xem trước cố định, mã biên nhận từ thành phần ký | Kiểm tra và truy vết khi có tranh chấp vận hành |

`FP-V3` chỉ là nhãn minh họa cho dấu nhận diện nội dung, không phải chữ ký hay mã băm thật. Một ảnh chữ ký được nhìn thấy, một cờ trong cơ sở dữ liệu hoặc một dấu nhận diện nội dung đơn lẻ không thay thế toàn bộ bằng chứng về người quyết định, quyền hạn và bản đã xem. Nếu sử dụng dịch vụ ký, kết quả kiểm tra kỹ thuật do thành phần được giao trách nhiệm cung cấp; bài không hướng dẫn tạo, sao chép hay vượt kiểm tra chữ ký.

HL7 FHIR R4 có kiểu dữ liệu `Signature` biểu diễn chữ ký cùng bối cảnh hỗ trợ, bao gồm mục đích ký, thời điểm và chủ thể ký. Đó là điểm tham chiếu để không thiết kế một trường “ảnh chữ ký” thành toàn bộ mô hình bằng chứng. Cách triển khai và điều kiện chấp nhận vẫn phải được xác định riêng. [HL7 FHIR R4: Signature](https://hl7.org/fhir/R4/datatypes.html#Signature).

## 4. Quyền truy cập và trách nhiệm theo từng vai trò

| Vai trò giả lập | Được làm trong phạm vi đã cấp | Không tự được làm |
|---|---|---|
| Người soạn | Lập bản nháp, chọn tài liệu trong phạm vi yêu cầu, bổ sung tham chiếu chứng từ hành chính | Sửa kết quả nguồn, ký thay A/B, mở rộng phạm vi yêu cầu |
| Người kiểm soát A | Xem bản trình cố định và bằng chứng cần cho nhiệm vụ; ký hoặc từ chối | Chỉnh trực tiếp bản đang chờ ký; mặc nhiên phê duyệt cung cấp |
| Người phê duyệt B | Xem phạm vi, người nhận, tuyến ký, chứng cứ cần thiết; ký hoặc từ chối | Dùng quyền ký để truy cập mọi hồ sơ của cơ sở |
| Nhân viên bàn giao | Kiểm tra cổng cung cấp, giao đúng gói và ghi bằng chứng | Thay tệp sau ký, bỏ qua trạng thái giữ, tự ghi nhận đã giao khi chưa có bằng chứng |
| Thu ngân/đối chiếu | Xem chứng từ và phần viện phí cần thiết cho nhiệm vụ | Xem toàn bộ nội dung chuyên môn chỉ vì có giao dịch thu tiền |
| Quản trị phân công | Quản lý tuyến và phân công theo quyền, ghi lịch sử thay đổi | Ký thay người đang vắng hoặc sử dụng tài khoản của họ |
| Kiểm tra nội bộ | Xem lịch sử và phiên bản trong phạm vi được giao | Sửa lịch sử quyết định hoặc phát hành lại gói tùy ý |
| Người yêu cầu/người nhận | Theo dõi trạng thái và nhận đúng phần được duyệt cho mình | Xem ghi chú nội bộ hoặc tài liệu ngoài phạm vi |

Hệ thống cần kiểm tra quyền khi mở tài liệu và khi ghi nhận quyết định, không chỉ khi giao nhiệm vụ. Nếu quyền bị thu hồi sau lúc xem nhưng trước lúc quyết định, nhiệm vụ phải được giữ để phân công lại hoặc giải quyết theo chính sách đã duyệt. Không dùng phiên làm việc cũ làm căn cứ duy nhất.

Nếu người được giao vắng mặt, người có thẩm quyền có thể phân công lại theo quy trình đã được cơ sở chấp thuận. Phải lưu nhiệm vụ cũ, lý do thay đổi, chủ thể phê duyệt phân công và danh tính người thực sự ký ở nhiệm vụ mới. Không đổi tên người ký trên quyết định cũ. Bài không giả định việc ủy quyền hay thay thế luôn được phép.

Thông báo nhắc việc chỉ cần mã nhiệm vụ và đường dẫn có kiểm soát truy cập. Không đưa nội dung kết quả, dữ liệu định danh đầy đủ hoặc tệp hồ sơ vào thông báo rộng rãi.

## 5. Chuẩn bị bản trình ký có thể đối chiếu lại

### 5.1. Bản trình phải cố định những gì?

Trước khi mở vòng ký, người soạn và hệ thống chốt một bản chụp nghiệp vụ, gồm:

- Mã yêu cầu, chủ thể hồ sơ, phạm vi lượt khám và các quan hệ định danh đã được xác nhận.
- Danh mục từng tài liệu nguồn, phiên bản nguồn, phiên bản bản sao được cung cấp và thứ tự trong gói.
- Người nhận, mục đích, kênh cung cấp và bản tham chiếu phạm vi đã được phê duyệt.
- Nội dung phiếu bàn giao, tệp hiển thị cho người ký và các phụ lục thuộc phạm vi ký.
- Tham chiếu trạng thái đối chiếu phí, bằng chứng thu/hoàn và phiên bản số liệu nếu các thông tin này xuất hiện trên phiếu.
- Tuyến ký và căn cứ quy tắc để xác định những vị trí bắt buộc.

Khi bản đã trình, không sửa đè nội dung thuộc phạm vi này. Các tác vụ theo dõi bên ngoài, như nhãn ưu tiên của hàng đợi, được lưu riêng để không làm thay đổi tài liệu đã trình.

Một dấu “bản nháp” hoặc thay đổi cách kết xuất trên chính tệp được giao cũng cần được xem xét theo phạm vi ký đã thiết kế. Không mặc định rằng “chỉ đổi hình thức” thì không liên quan: nếu hệ thống đã cố định tệp hiển thị cụ thể để ký, thay tệp đó là thay đối tượng được kiểm soát.

### 5.2. Không nhầm phiên bản chỉ mục với phiên bản tài liệu

Nếu chỉ mục tài liệu có phiên bản kỹ thuật mới do cập nhật nhãn tra cứu, điều đó chưa đủ để kết luận tài liệu đã ký thay đổi. Ngược lại, nếu tệp bên dưới bị thay mà chỉ mục giữ nguyên mã, vẫn là thay nội dung cần kiểm soát. BA phải xác định đâu là định danh tài liệu, đâu là phiên bản nội dung và đâu là phiên bản bản ghi chỉ mục.

FHIR R4 phân biệt tài liệu với `DocumentReference`, là thông tin mô tả, lập chỉ mục cho tài liệu. Tài nguyên này có các quan hệ như thay thế hoặc bổ sung tài liệu khác. Có thể tham khảo để thiết kế truy vết bản trước/bản sau, nhưng không lấy trạng thái của chỉ mục làm trạng thái hoàn thành toàn bộ quy trình cung cấp. [HL7 FHIR R4: DocumentReference](https://hl7.org/fhir/R4/documentreference.html).

## 6. Luồng ký bình thường và các điểm chặn

```mermaid
flowchart TD
    A["Nháp phiếu và danh mục"] --> B["Kiểm tra định danh - phạm vi - phiên bản nguồn"]
    B --> C{"Đủ điều kiện trình?"}
    C -->|Chưa| A
    C -->|Đủ| D["Cố định phiên bản và mở vòng ký"]
    D --> E["Phân công A xem đúng bản"]
    E --> F{"Quyết định của A"}
    F -->|Từ chối| X["Đóng vòng với lý do - trả người soạn"]
    F -->|Ký được ghi nhận| G["Phân công B"]
    G --> H{"Quyết định của B"}
    H -->|Từ chối| X
    H -->|Ký được ghi nhận| I["Đủ quyết định bắt buộc trên cùng phiên bản"]
    I --> J{"Cổng cung cấp còn đạt?"}
    J -->|Không| K["Giữ - xử lý nguyên nhân"]
    J -->|Có| L["Giao đúng gói và ghi biên nhận"]
    X --> M["Chỉnh thành bản mới nếu cần"]
    M --> B
    D -. Nội dung thay đổi .-> N["Đóng vòng cũ do bị thay thế"]
    G -. Nội dung thay đổi .-> N
    I -. Nội dung thay đổi .-> N
    N --> M
```

Các bước quan trọng:

1. **Kiểm tra trước trình:** yêu cầu đã có phạm vi được duyệt; định danh và liên kết nguồn không còn xung đột chưa xử lý; bằng chứng hành chính cần thiết đã đủ. Thu tiền không thay thế việc phê duyệt phạm vi.
2. **Cố định bản:** tạo mã phiên bản, danh mục, bản hiển thị và liên kết nguồn cụ thể. Phân công không trỏ vào một bản nháp còn có thể sửa.
3. **A xem và quyết định:** trước khi ghi nhận, kiểm tra lại quyền, nhiệm vụ còn mở, phiên bản đích không bị thay thế và không có điểm giữ mới.
4. **B xem và quyết định:** ngoài các kiểm tra tương tự, xác nhận quyết định A đã được chấp nhận cho cùng phiên bản, không phải bản trước.
5. **Tổng hợp vòng ký:** chỉ hoàn tất khi đủ vị trí bắt buộc và bằng chứng cần thiết đã được ghi nhận. Hệ thống không tự biến sự im lặng thành đồng ý.
6. **Kiểm tra ngay trước giao:** đối chiếu bản được ký với bản chuẩn bị giao; kiểm tra quyền người nhận, phạm vi, điểm giữ, tình trạng nguồn và điều kiện hành chính đã thỏa thuận.
7. **Ghi kết quả giao:** hoàn tất ký và giao nhận là hai mốc khác nhau. Giao lỗi giữ nguyên lịch sử ký; chỉ ghi đã cung cấp khi có bằng chứng tương ứng.

Cổng cung cấp có thể tóm tắt bằng quy tắc nghiệp vụ, không phải lệnh triển khai:

```text
ĐƯỢC_CUNG_CẤP khi đồng thời:
  phiên bản chuẩn bị giao = phiên bản của vòng ký hoàn tất đang được chọn
  đủ vị trí ký bắt buộc và bằng chứng ký được chấp nhận theo chính sách
  không có quyết định từ chối hoặc nhiệm vụ bắt buộc chưa giải quyết trong vòng đó
  không có điểm giữ đang mở đối với phiên bản hoặc yêu cầu
  người nhận + phạm vi + kênh vẫn được phép tại thời điểm giao
  nguồn và chứng từ liên quan đã được kiểm tra theo quy trình
```

“Vòng ký đang được chọn” không nhất thiết là phiên bản có số lớn nhất: một bản nháp mới chưa được duyệt không được tự động trở thành bản giao. Tuy nhiên, khi phát hiện thay đổi cần thay thế bản hiện hành, phải đặt điểm giữ phù hợp để nhân viên không tiếp tục giao bản cũ chỉ vì bản mới chưa ký xong.

## 7. Từ chối ký, lỗi và chưa quyết định là các kết quả khác nhau

| Sự kiện | Ghi nhận nghiệp vụ | Cách xử lý đúng trong bài |
|---|---|---|
| Người có quyền chủ động từ chối | Quyết định `DECLINED`, mã lý do, người và phiên bản | Đóng vòng theo chính sách giả lập; chuyển người soạn xử lý |
| Người ký yêu cầu bổ sung | Trong bài được ghi là từ chối với mã thiếu bằng chứng | Không để đồng thời “từ chối” và “đang chờ người khác ký” trong cùng vòng |
| Không mở được dịch vụ ký | Lỗi kỹ thuật của lần thử | Không gán quyết định từ chối cho con người |
| Chờ phản hồi nhưng chưa rõ kết quả | `PENDING-RECONCILIATION` của lần thử | Giữ cung cấp; đối chiếu kết quả thay vì gửi lại mù quáng |
| Quá hạn chưa phản hồi | Nhiệm vụ quá hạn nhưng chưa có quyết định | Nhắc việc, chuyển cấp xử lý theo quyền; không tự ký hoặc tự từ chối |
| Nhiệm vụ được phân công lại | Nhiệm vụ cũ kết thúc vì thay phân công | Lưu lịch sử; tạo nhiệm vụ mới theo quyền và kiểm tra lại tuyến |
| Người đề nghị hủy yêu cầu | Yêu cầu hủy được xét theo quy trình riêng | Không ghi thành “người ký từ chối” nếu người đó chưa quyết định |
| Bản tài liệu đã bị thay thế | Vòng cũ `SUPERSEDED` | Không dùng phản hồi của vòng cũ để hoàn tất vòng mới |

Mã lý do nên hỗ trợ điều phối, chẳng hạn `WRONG-ADMIN-SCOPE`, `MISSING-ADMIN-EVIDENCE`, `SOURCE-VERSION-REVIEW` hoặc `OUTSIDE-ASSIGNMENT`. Ghi chú chỉ giải thích đủ để sửa lỗi hành chính. Không yêu cầu người phê duyệt hành chính ghi nhận xét y khoa để hoàn tất biểu mẫu.

Nếu A đã ký rồi B từ chối, quyết định A vẫn là sự kiện đã xảy ra trên bản đó. Theo chính sách bài học, vòng bị từ chối không đủ điều kiện cung cấp; bản sửa tiếp theo phải có vòng mới và A ký lại cùng B. Không xóa quyết định A để làm lịch sử trông như chưa ai từng xử lý.

## 8. Khi nào ký lại, khi nào không?

### 8.1. Ma trận thay đổi

| Thời điểm và thay đổi | Ảnh hưởng trong mô hình giả lập | Hành động |
|---|---|---|
| Bản nháp chưa trình được sửa | Chưa có vòng ký để kế thừa | Tiếp tục soạn; trình khi đã sẵn sàng |
| Đã trình, chưa ai ký; sửa danh mục | Bản trình không còn là đối tượng mới | Đóng vòng cũ do thay thế; tạo bản và vòng mới |
| A đã ký; sửa người nhận hoặc thêm tài liệu | A chưa quyết định trên phạm vi mới | Giữ, tạo bản mới, đi lại A rồi B |
| Đã đủ chữ ký, chưa giao; nguồn được điều chỉnh | Cần rà soát gói đang chuẩn bị giao | Giữ bản liên quan; xác minh phạm vi ảnh hưởng, tạo bản mới nếu thay gói |
| Chỉ đổi nhãn ưu tiên của hàng đợi ngoài tài liệu | Không đổi bản, danh mục hoặc căn cứ cung cấp | Lưu sự kiện quản lý; không tạo chữ ký giả cho một “bản mới” không tồn tại |
| Chỉ đổi người phụ trách nhiệm vụ chưa xử lý | Không nhất thiết đổi nội dung tài liệu | Lưu phân công cũ/mới, kiểm tra quyền và thứ tự; không đổi người đã ký |
| Đổi định dạng hoặc kết xuất chính tệp đã cố định | Có thể đổi đối tượng trong phạm vi ký | Theo phạm vi ký đã thiết kế; không mặc nhiên chuyển chữ ký sang tệp mới |
| Gói đã giao, sau đó có bản điều chỉnh nguồn | Bản đã giao vẫn tồn tại trong lịch sử | Mở xử lý sau cung cấp; lập gói điều chỉnh, ký và giao lại theo quyền |

### 8.2. Chữ ký cũ không “chuyển nhà” sang bản mới

Với mỗi bản mới, giữ quan hệ `replaces` hoặc quan hệ thay thế tương đương theo mô hình nội bộ. Màn hình lịch sử phải thể hiện:

- Bản trước được ai quyết định, khi nào, kết quả gì.
- Vì sao có bản sau và phạm vi thay đổi hành chính nào được ghi nhận.
- Vòng nào bị thay thế, nhiệm vụ nào chưa xử lý đã đóng, bằng chứng nào chỉ thuộc bản cũ.
- Bản nào đã được giao thực tế và bản nào chỉ được soạn hoặc ký nhưng chưa giao.

Một chữ ký trên `v2` không được coi là chữ ký trên `v3`. Việc `v2` bị thay thế về vận hành cũng không đồng nghĩa bằng chứng ký cũ tự nhiên bị hỏng về kỹ thuật. Cần tách **chữ ký đã xảy ra trên bản cũ** với **khả năng dùng bản cũ để chuyển bước hiện tại**.

FHIR R4 `Provenance` là tham chiếu hữu ích cho thông tin ai, hoạt động nào và đối tượng nào tham gia việc tạo, sửa hoặc ký một phiên bản. Tài liệu cũng phân biệt nguồn gốc thay đổi với nhật ký sự kiện sử dụng. Theo đó, mô hình bài học giữ cả quan hệ phiên bản và lịch sử mở, xem, quyết định, giao, thay vì dùng một loại nhật ký cho mọi câu hỏi. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).

### 8.3. Điều chỉnh sau khi đã giao

Không sửa âm thầm gói đã giao rồi giữ nguyên mã biên nhận cũ. Hồ sơ xử lý sau cung cấp cần có:

1. Sự kiện phát hiện thay đổi và người phụ trách xử lý ảnh hưởng.
2. Danh sách các lần cung cấp liên quan đến bản nguồn bị thay đổi, trong phạm vi truy cập được phép.
3. Quyết định về phạm vi gói điều chỉnh và người nhận, do vai trò có thẩm quyền thực hiện.
4. Bản mới, vòng ký mới và lần cung cấp mới có liên kết với lần trước.
5. Kết quả thông báo hoặc giao lại qua quy trình đã được chấp thuận; trạng thái chưa liên hệ được không bị ghi thành đã thông báo.

Trạng thái nội bộ “ngừng dùng” hoặc “đã thay thế” không chứng minh người nhận bên ngoài đã xóa hay trả lại bản đã nhận. Nếu không xác nhận được kết quả xử lý, phải giữ vấn đề ở trạng thái đang xử lý và chuyển đúng đầu mối. Không tự đặt quy tắc liên lạc hay thu hồi ngoài phạm vi cơ sở đã phê duyệt.

## 9. Chống lệch phiên bản khi nhiều việc diễn ra đồng thời

### 9.1. Người ký đang xem bản cũ

A mở `v2`. Trong lúc đó, nguồn báo có `RES-81/v2` thay cho `RES-81/v1`; bộ phận hồ sơ đặt điểm giữ và chuẩn bị `DOC-005/v3`. Khi A bấm ký, hệ thống phải kiểm tra lại đích nhiệm vụ và trạng thái giữ. Không chỉ dựa vào màn hình đã mở trước đó.

Nếu kết quả ký cũ được ghi nhận sau khi vòng đã đóng, hệ thống đối chiếu với đúng vòng và phiên bản, giữ bằng chứng đến muộn để xử lý, nhưng không dùng nó làm điều kiện hoàn tất `v3`. Màn hình người dùng phải phân biệt “thành phần ký báo có kết quả trên v2” với “quyết định được chấp nhận để tiếp tục vòng hiện hành”.

### 9.2. Phản hồi lặp hoặc chưa chắc chắn

Một lần thử có mã theo dõi riêng. Nhận lặp cùng phản hồi không tạo thêm quyết định, không tăng số vị trí đã ký và không tự mở lần cung cấp thứ hai. Phản hồi khác kết quả cho cùng lần thử phải vào đối chiếu, không áp dụng quy tắc “phản hồi cuối cùng thắng”.

Khi mất kết nối sau thao tác ký, hệ thống không nên ghi “từ chối”, cũng không cho rằng ký thành công. Nhiệm vụ có thể hiển thị “đang đối chiếu kết quả”, kèm đầu mối xử lý. Nhân viên không được chọn nút “bỏ qua” để giao gói trong trạng thái chưa rõ đó.

### 9.3. Sự kiện và thứ tự cần giữ

Các sự kiện nên có mã riêng, đích phiên bản, người thực hiện, thời điểm nghiệp vụ và thời điểm ghi nhận: trình ký, mở bản, ký, từ chối, thay phân công, thay phiên bản, đặt/gỡ điểm giữ, kết quả đối chiếu và giao nhận. Không chỉ lưu một trường “ngày ký cuối” rồi ghi đè khi ký lại.

Người được quyền đọc lịch sử không mặc nhiên được quyền đọc toàn bộ tệp nguồn. Nhật ký mô tả sự kiện và tham chiếu, tránh sao chép `PAYLOAD-GIA-LAP` hoặc nội dung hồ sơ thật vào ghi chú, thông báo lỗi hay công cụ báo cáo rộng quyền.

## 10. Sản phẩm mẫu: từ chối, sửa bản và ký lại từ đầu đến cuối

### 10.1. Dữ kiện cố định

Đây là một ca giả lập duy nhất. Các sự kiện nền đã được giải quyết bởi quy trình chuyên trách, không phải hành động người ký tự thực hiện.

| Nhóm | Dữ kiện |
|---|---|
| Định danh | `PAT-81` là hồ sơ chính; `PAT-81-DUP` được xác nhận là trùng và gộp sau phê duyệt của con người tại `MERGE-81`; còn lưu mã cũ và lịch sử liên kết |
| Lịch hẹn | `APT-81-A` được giữ; `APT-81-B` là lịch đặt trùng đã hủy; không tạo lượt khám thứ hai chỉ từ lịch trùng |
| Lượt khám | Chỉ có `ENC-81` trong phạm vi yêu cầu này |
| Dịch vụ giữ lại | `ORD-81`, mức phí giả lập 700.000 đồng; người bệnh chịu 200.000, bên bảo hiểm giả lập chịu 500.000 theo dữ kiện đã duyệt |
| Dịch vụ bị hủy | `ORD-82`, 300.000 đồng do người bệnh chịu; đã thu trước, sau đó hủy và có quyết định hoàn đủ tại `REF-82` |
| Kết quả | `RES-81/v1` ban đầu; sau đó đơn vị nguồn phát hành `RES-81/v2` thay thế; cả hai chỉ có nhãn nội dung `PAYLOAD-GIA-LAP`, không mở đọc hoặc diễn giải |
| Yêu cầu cung cấp | `REQ-005`, phạm vi một gói thuộc `ENC-81`, người nhận giả lập `RECIPIENT-81`, kênh cổng nhận có kiểm soát; tham chiếu phê duyệt `SCOPE-005/1` |
| Tài liệu và tuyến | `DOC-005`, A là `STAFF-A`, B là `STAFF-B`; tuyến tuần tự A rồi B, bao phủ toàn bộ phiếu và danh mục |

Đối chiếu tiền để đưa lên phiếu hành chính giả lập:

| Khoản | Trước hủy ORD-82 | Sau hủy và hoàn đã được xác nhận |
|---|---:|---:|
| Tổng phí | 1.000.000 | 700.000 |
| Phần người bệnh chịu | 500.000 | 200.000 |
| Phần bảo hiểm chịu | 500.000 | 500.000 |
| Tiền đã thu từ người bệnh | 500.000 | 500.000, giữ lịch sử thu |
| Tiền đã hoàn cho người bệnh | 0 | 300.000 |
| Tiền người bệnh còn được giữ lại tại cơ sở sau hoàn | 500.000 | 200.000 |
| Tiền bảo hiểm đã nhận | 0 | 0 |
| Khoản bảo hiểm còn phải thu theo dữ kiện giả lập | 500.000 | 500.000 |

Sau xử lý: `700.000 = 200.000 + 500.000`; tiền thu ròng từ người bệnh `500.000 − 300.000 = 200.000`. Phần bảo hiểm chịu không đồng nghĩa đã thu tiền. Không ghi bảo hiểm chịu thêm 300.000 chỉ vì dịch vụ người bệnh trả đã bị hủy. Bài không đặt điều kiện “phải thu hết bảo hiểm mới cung cấp”; cơ sở phải xác nhận điều kiện hành chính riêng nếu có.

### 10.2. Diễn biến cần mô hình hóa

| Mốc giả lập | Sự kiện | Kết quả mong đợi |
|---|---|---|
| T0 | Người soạn tạo `DOC-005/v1`, danh mục trỏ `RES-81/v1`, nhưng thiếu tham chiếu bằng chứng hoàn `REF-82` | Trình `ROUND-01`; bản đã trình được cố định |
| T1 | A phát hiện thiếu bằng chứng hoàn trong phần phiếu phải xác nhận và từ chối với mã `MISSING-ADMIN-EVIDENCE` | `ROUND-01` kết thúc `DECLINED`; không giao; không chuyển B ký |
| T2 | Người soạn bổ sung tham chiếu `REF-82` và số liệu sau hoàn vào `DOC-005/v2` | `v2` liên kết thay thế `v1`; mở `ROUND-02`, không sửa đè `v1` |
| T3 | A ký `v2`; nhiệm vụ B của `ROUND-02` được mở | Có một quyết định ký trên `v2`, chưa đủ tuyến |
| T4 | Đơn vị nguồn thông báo `RES-81/v2` thay thế `RES-81/v1` | Đặt điểm giữ, xác minh tác động hành chính; `ROUND-02` đóng do thay thế; nhiệm vụ B cũ không còn được tiếp tục |
| T5 | Người soạn lập `DOC-005/v3`, danh mục chọn `RES-81/v2`, giữ tham chiếu đối chiếu sau hoàn đã xác nhận | Mở `ROUND-03`; A phải xem và ký lại, rồi B ký trên chính `v3` |
| T6 | A rồi B ký xong `v3`, bằng chứng được kiểm tra và chấp nhận; điểm giữ đã được giải quyết có lưu vết | `ROUND-03` hoàn tất; cổng cung cấp kiểm tra lại phạm vi và người nhận |
| T7 | Nhân viên giao đúng gói `v3` cho `RECIPIENT-81` qua kênh được duyệt và có bằng chứng | Tạo `REL-005-01` trỏ chính xác `v3`, không phải “bản mới nhất” |

Việc A từ chối ở T1 không thực hiện hủy dịch vụ hay hoàn tiền. Các hành động tài chính đã có căn cứ riêng; T1 chỉ phát hiện phiếu chưa đủ tham chiếu để A xác nhận. Tương tự, người soạn ở T5 chỉ cập nhật danh mục theo nguồn được chấp nhận, không tự điều chỉnh nội dung kết quả.

Nếu phản hồi ký của nhiệm vụ B thuộc `ROUND-02` đến sau T5, giữ nó để đối chiếu với `v2`. Nó không làm `ROUND-03` hoàn tất, không gỡ điểm giữ và không tạo thêm một lần cung cấp.

### 10.3. Bản ghi đích giản lược

Ví dụ sau chỉ minh họa dữ liệu nghiệp vụ, không phải thông điệp FHIR hoặc giao diện ký thật:

```json
{
  "requestId": "REQ-005",
  "documentVersion": "DOC-005/v3",
  "replaces": "DOC-005/v2",
  "signedScope": "PHIEU-VA-TOAN-BO-DANH-MUC",
  "sourceRefs": ["ENC-81", "ORD-81", "RES-81/v2"],
  "administrativeEvidenceRefs": ["MERGE-81", "REF-82", "SCOPE-005/1"],
  "recipientId": "RECIPIENT-81",
  "roundId": "ROUND-03",
  "routePolicyVersion": "ROUTE-POLICY/2",
  "requiredRoles": ["RECORDS-CHECKER", "RELEASE-APPROVER"],
  "activeHoldCount": 0,
  "releaseReceiptId": "REL-005-01"
}
```

Bản ghi này không chứa bằng chứng ký; các quyết định và biên nhận ký được liên kết bằng `roundId` và đích phiên bản. `activeHoldCount: 0` hay `releaseReceiptId` cũng không đủ để chứng minh hoàn tất nếu không đối chiếu được các bản ghi gốc liên quan.

### 10.4. Tiêu chí nghiệm thu tình huống

- Tra từ `REL-005-01` phải xác định được đúng gói `v3`, nguồn `RES-81/v2`, phạm vi, người nhận và hai quyết định ký của `ROUND-03`.
- `v1` vẫn đọc được trong lịch sử đúng quyền, có một quyết định từ chối và lý do; không có lần cung cấp gắn `v1`.
- `v2` còn bằng chứng A đã ký, nhưng vòng bị thay thế và không đủ điều kiện cung cấp; không chuyển chữ ký A sang `v3`.
- Trước phản hồi đến muộn, lịch sử có ba quyết định ký được chấp nhận trong các vòng tương ứng: một trên `v2`, hai trên `v3`; chỉ hai quyết định của `v3` được tính cho lần cung cấp hiện tại.
- Phản hồi lặp không tăng số quyết định hoặc số lần cung cấp; phản hồi đến muộn của vòng cũ không thay kết quả vòng mới.
- Không có lượt khám thứ hai do lịch hẹn trùng, không mất lịch sử gộp định danh và không ghép sai nguồn của hồ sơ khác vào gói.
- Phí thuần vẫn là 700.000 đồng; phần người bệnh 200.000, bảo hiểm 500.000; tiền thu ròng từ người bệnh 200.000, khoản bảo hiểm chưa thu 500.000.
- Từ chối ký, ký lại và giao lại không tự tạo thêm phí, hoàn tiền hoặc điều chỉnh phần chịu của bất kỳ bên nào.

### 10.5. Lý do chọn thiết kế và kiểm thử đầu ra

1. **Cố định cả phiếu và danh mục:** A xác nhận các tham chiếu cùng số liệu trên phiếu, B xác nhận phạm vi cung cấp. Vì cùng một phạm vi ký bao phủ cả hai phần, thay nguồn từ `RES-81/v1` sang `RES-81/v2` buộc cả A và B xem lại `v3`, dù số tiền không đổi.
2. **Tách vòng ký khỏi lần giao:** `ROUND-03` chứng minh các quyết định trên `v3`; `REL-005-01` chứng minh gói thực giao. Thiết kế này cho phép giao lỗi mà không giả định chữ ký mất đi hoặc người nhận đã nhận hồ sơ.
3. **Giữ quyết định cũ và kiểm tra lại đích:** bằng chứng A trên `v2` được bảo toàn để giải thích lịch sử, nhưng không được tính cho `v3`. Phản hồi B đến muộn chỉ được đối chiếu ở vòng cũ, tránh hoàn tất sai vòng do xử lý đồng thời.
4. **Tách đối chiếu tiền khỏi ý chí ký:** tham chiếu `REF-82` là bằng chứng hành chính có sẵn; từ chối ký không phát sinh hoàn tiền. Nhờ vậy phần người bệnh, phần bảo hiểm, tiền thực nhận và khoản còn phải thu không bị nhập thành một số dư sai.

Bộ kiểm thử nghiệm thu bổ sung cho bản ghi đích ở mục 10.3:

| Mã | Given — Điều kiện | When — Sự kiện | Then — Kết quả kiểm chứng |
|---|---|---|---|
| AC-01 | `ROUND-01` đang chờ A, phiếu thiếu tham chiếu `REF-82` cần xác nhận | A từ chối có lý do tại T1 | Vòng kết thúc `DECLINED`, chưa mở nhiệm vụ B, không tạo lần giao hoặc giao dịch hoàn mới |
| AC-02 | A đã ký `v2`, nguồn thông báo bản thay thế tại T4 | Người soạn lập `v3` theo phạm vi đã rà soát | `ROUND-02` bị thay thế; A rồi B phải có quyết định riêng trên `ROUND-03/v3` |
| AC-03 | `ROUND-03` chưa đủ quyết định, có phản hồi B cho `ROUND-02/v2` | Nhận phản hồi đó hai lần | Không cộng vị trí ký cho `v3`, không nhân đôi quyết định của cùng lần thử, không gỡ giữ hoặc giao gói |
| AC-04 | A và B đã hoàn tất trên `v3`, hết điểm giữ, người nhận/phạm vi/kênh còn hợp lệ | Giao đúng gói và nhận được bằng chứng giao | Chỉ một `REL-005-01` trỏ `v3`; thu ròng người bệnh vẫn 200.000, bảo hiểm chưa thu vẫn 500.000 đồng |

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa yêu cầu nghiệp vụ |
|---|---|---|
| Chỉ có `signed=true` trên hồ sơ | Không biết ký bản nào, ai chịu trách nhiệm phần nào | Tách tài liệu, phiên bản, vòng, nhiệm vụ, quyết định và lần giao |
| Sửa trực tiếp PDF đã ký rồi giữ nguyên trạng thái | Người xem lịch sử không tái dựng được bản đã quyết định | Bất biến bản đã trình; thay đổi thuộc phạm vi ký tạo bản mới |
| Lấy quyết định A ở v2 cộng với B ở v3 | Một gói chưa từng được đủ người xem xét | Tổng hợp theo cùng phiên bản và cùng vòng hiện hành |
| Mọi lỗi kết nối đều thành từ chối | Gán ý chí cho người không hề từ chối | Tách quyết định người dùng với kết quả lần thử kỹ thuật |
| “Đã ký” tự chuyển thành “đã giao” | Báo cung cấp thành công khi kênh nhận lỗi | Cần sự kiện và bằng chứng giao riêng |
| Gộp hồ sơ trùng rồi viết lại mọi nguồn dưới mã mới | Mất căn cứ đối chiếu, có thể đính sai tài liệu | Giữ lịch sử định danh, nguồn gốc và điểm kiểm tra trước lập gói |
| Giữ bản cũ là bản mặc định khi đang xử lý điều chỉnh | Người vận hành có thể giao sai bản đã biết cần rà soát | Điểm giữ hiển thị rõ và được kiểm tra ở cổng giao |
| Từ chối là lý do tự hoàn tiền | Trộn quyết định hồ sơ với giao dịch tài chính | Thu/hoàn có quy trình, quyền và bằng chứng riêng |
| Nhắc việc kèm tệp hồ sơ đầy đủ | Mở rộng người có thể thấy dữ liệu | Gửi mã nhiệm vụ, kiểm soát quyền khi mở |

## Bài thực hành

Các bài dưới đây độc lập với nhau, không cộng dồn số lượng quyết định hoặc lần cung cấp giữa các bài.

### Bài 1. Từ chối sau một chữ ký

`DOC-X/v1` có tuyến A rồi B. A đã ký; B từ chối vì danh mục gồm một tài liệu ngoài `SCOPE-X/1`. Người soạn bỏ tài liệu đó và lập `v2`. Chính sách bao phủ toàn bộ phiếu và danh mục giống mô hình bài học.

Đầu ra: lập một bảng hai dòng cho vòng cũ và vòng mới, ghi trạng thái, số vị trí cần ký, dữ liệu phải giữ và lý do không chỉ yêu cầu B ký lại.

### Bài 2. Bản đã giao bị thay thế

`DOC-Y/v1` đã đủ chữ ký và được giao một lần với biên nhận `REL-Y-01`. Sau đó nguồn phát hành phiên bản thay thế của một tài liệu trong gói. Chưa có quyết định về người nhận bản điều chỉnh.

Đầu ra: lập danh sách theo thứ tự các việc hành chính phải làm trước khi giao bản mới; kết luận có được sửa `REL-Y-01` để trỏ vào `v2` hoặc ghi rằng người nhận đã xóa bản cũ không, kèm lý do.

### Bài 3. Kết quả đến muộn và phần viện phí

Một phiếu cố định số liệu giả lập: người bệnh chịu 120.000 đồng, bảo hiểm chịu 480.000 đồng, phí thuần 600.000 đồng. Người bệnh đã nộp 220.000 và đã được hoàn 100.000; chưa nhận tiền bảo hiểm. A đã ký `v1`; sau thay đổi danh mục, `v2` đang chờ A. Hệ thống nhận phản hồi ký thành công cũ của B cho vòng `v1`, rồi nhận lặp lại chính phản hồi đó.

Đầu ra: lập bảng xử lý phản hồi cũ/lặp đối với vòng `v2`, tính tiền thu ròng từ người bệnh và khoản bảo hiểm chưa thu, liệt kê những gì không được tự động thay đổi vì sự kiện ký.

### Bài 4. Thiết kế kiểm soát khi quyền thay đổi

`DOC-Z/v1` có tuyến tuần tự A rồi B, bao phủ toàn bộ phiếu và danh mục; người soạn, A, B là ba cá nhân riêng. A đã ký; B mở bản xem nhưng bị thu hồi quyền trước khi bấm quyết định. Người có thẩm quyền đã chấp thuận phân công B2 có quyền phù hợp thay B; B2 khác người soạn và A. Chính sách giả lập cho phép thay người ở vị trí chưa hoàn tất trong cùng vòng nếu nội dung, phạm vi và quyết định A không thay đổi. Một tác vụ khác chỉ đổi nhãn ưu tiên hàng đợi nằm ngoài tài liệu. Cổng giao vẫn phải kiểm tra lại người nhận và điểm giữ.

Đầu ra: thiết kế bảng quyết định cho ba sự kiện: B gửi quyết định sau thu hồi, phân công B2, đổi nhãn hàng đợi; nêu có cần bản tài liệu mới không. Chỉ rõ tối thiểu sáu trường sự kiện phải lưu và viết hai tiêu chí Given–When–Then cho trường hợp quyền bị thu hồi và trường hợp B2 hoàn tất hợp lệ. Không tạo chữ ký hoặc cấu hình bỏ qua kiểm tra.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

- **Bài 1:** vòng cũ bị từ chối; giữ quyết định A và từ chối B trên `v1`. Vòng mới cần A rồi B trên `v2`, vì bỏ tài liệu làm thay đổi phạm vi đã xem. Không sửa quyết định cũ hoặc đổi đích của nó.
- **Bài 2:** ghi nhận thay đổi, rà soát ảnh hưởng và phạm vi, quyết định người nhận theo quyền, tạo bản/vòng ký mới và lần giao mới có liên kết. `REL-Y-01` tiếp tục chứng minh lần đã giao `v1`; chưa có bằng chứng thì không ghi người nhận đã xóa hay đã nhận điều chỉnh.
- **Bài 3:** phản hồi của `v1` không hoàn tất vị trí nào ở `v2`; nhận lặp không tạo quyết định mới. Thu ròng người bệnh là `220.000 − 100.000 = 120.000`; bảo hiểm còn phải thu 480.000 theo dữ kiện. Không tự điều chỉnh phí, ghi nhận bảo hiểm đã trả hoặc tạo lần cung cấp chỉ từ phản hồi ký.
- **Bài 4:**
  - B gửi quyết định sau thu hồi: không chấp nhận để chuyển bước, ghi sự kiện kiểm tra quyền không đạt và giữ cung cấp cho tới khi xử lý; không gán thành từ chối chủ động của B. Bản tài liệu không tự đổi chỉ do quyền thay đổi.
  - Phân công B2: kết thúc nhiệm vụ B với lý do thay phân công, tạo nhiệm vụ B2 theo phê duyệt, giữ liên kết cùng `DOC-Z/v1` và vòng hiện hành nếu chính sách cho phép như dữ kiện đề bài. A không phải ký lại chỉ vì thay người ở vị trí B chưa hoàn tất; B2 phải tự xem và quyết định, không đổi tên trên quyết định người khác.
  - Đổi nhãn ưu tiên bên ngoài: chỉ lưu sự kiện quản lý hàng đợi, không tạo bản tài liệu mới vì phiếu, danh mục và phạm vi ký không đổi.
  - Trường sự kiện tối thiểu có thể gồm: mã sự kiện, loại sự kiện, phiên bản tài liệu, mã vòng, mã nhiệm vụ cũ/mới, chủ thể thực hiện, căn cứ phê duyệt phân công, kết quả kiểm tra quyền, thời điểm nghiệp vụ và thời điểm ghi nhận. Các trường này giải thích được ai đổi việc gì mà không cần chép nội dung nguồn.
  - Given B đã bị thu hồi quyền, When B gửi quyết định từ màn hình cũ, Then quyết định không được tính hoàn tất vị trí B và không được giao gói.
  - Given B2 được phân công hợp lệ, A đã ký cùng `v1`, mọi điểm giữ được giải quyết và quyền/phạm vi/người nhận/kênh còn đạt, When B2 quyết định hợp lệ và bằng chứng được chấp nhận, Then vòng có thể hoàn tất nhưng chỉ ghi đã cung cấp sau sự kiện giao có bằng chứng. Nhờ tách hai mốc, một lần giao lỗi không bị báo thành công.

</details>

## Câu hỏi tự kiểm tra

1. Một ảnh chữ ký hiển thị trên phiếu đã đủ để kết luận gói được phép giao chưa? Cần đối chiếu thêm những gì?
2. Vì sao một lần cập nhật bản ghi `DocumentReference` chưa đủ chứng minh nội dung tài liệu được ký đã thay đổi?
3. Khi vòng `v2` bị thay thế, có phải xóa bằng chứng A đã ký `v2` không? Phân biệt giá trị lịch sử với điều kiện chuyển bước.
4. Quá hạn nhiệm vụ và lỗi kết nối khác quyết định `DECLINED` ở điểm nào?
5. Điều gì xảy ra nếu gói đủ quyết định ký nhưng quyền người nhận không còn đáp ứng ngay trước giao?
6. Vì sao phần bảo hiểm chịu 500.000 đồng trong sản phẩm mẫu không được ghi là tiền đã nhận, và ký lại có tự tạo khoản phải thu mới không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Chưa đủ.** Cần xác định người quyết định, vai trò/quyền, phiên bản và vòng đích, bằng chứng được chấp nhận, phạm vi/người nhận/kênh hiện tại và điểm giữ. Ảnh chỉ là biểu hiện hiển thị, không chứng minh toàn bộ chuỗi nghiệp vụ.
2. **Chỉ mục và tài liệu là hai đối tượng khác nhau.** Đổi nhãn tra cứu có thể chỉ đổi chỉ mục; phải đối chiếu nội dung/tệp cố định và phạm vi ký trước khi quyết định cần bản mới. Ngược lại, thay tệp dù chỉ mục giữ mã vẫn phải được kiểm soát.
3. **Không xóa.** Bằng chứng A thuộc lịch sử `v2`, nhưng không được dùng cho vị trí A ở `v3`. Bản cũ không còn được dùng để chuyển bước không đồng nghĩa sự kiện cũ chưa từng xảy ra hoặc chữ ký cũ tự hỏng kỹ thuật.
4. **Khác chủ thể và ý nghĩa.** `DECLINED` là quyết định chủ động có người và lý do; quá hạn là chưa quyết định, lỗi kết nối là tình trạng lần thử. Phân biệt chúng để nhắc việc hoặc đối chiếu đúng cách mà không gán ý chí sai cho người ký.
5. **Giữ cung cấp và chuyển xử lý theo quyền.** Hoàn tất ký không cấp lại quyền cho người nhận. Phải xác minh phạm vi/đối tượng; nếu thay đổi phần nằm trong phạm vi ký, tạo bản và vòng mới theo chính sách mô hình, không giao gói cũ cho người khác.
6. **Trách nhiệm chịu phí khác dòng tiền.** Dữ kiện chưa nhận tiền bảo hiểm nên còn phải thu 500.000 đồng; ký lại chỉ xử lý phiên bản và quyết định, không tự sinh phí hay giao dịch thu mới. Mọi thay đổi tài chính phải có quy trình và chứng từ riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định rõ phạm vi ký là phiếu và toàn bộ danh mục, không phải xác nhận nội dung chuyên môn nguồn.
- [ ] Mỗi quyết định truy được đúng tài liệu/phiên bản, vòng, nhiệm vụ, người thực hiện, vai trò và căn cứ phân công.
- [ ] Tái dựng được bản trình cố định, danh mục phiên bản nguồn và người nhận mà không dùng liên kết “bản mới nhất”.
- [ ] Kiểm thử tuyến A rồi B và phân tách người soạn, A, B theo chính sách giả lập; kiểm tra lại quyền khi xem và khi quyết định.
- [ ] Kiểm thử từ chối có lý do làm đóng vòng và không mở bước ký tiếp; lỗi kỹ thuật/quá hạn không bị biến thành từ chối.
- [ ] Thay phần thuộc phạm vi ký tạo bản và vòng mới; không sửa đè hay chuyển quyết định cũ sang đích mới.
- [ ] Phản hồi đến muộn, lặp hoặc mâu thuẫn được đối chiếu đúng lần thử và không hoàn tất nhầm vòng hoặc tạo thêm lần giao.
- [ ] Thay phân công lưu nhiệm vụ cũ/mới và phê duyệt; không ký thay, sửa danh tính người đã quyết định hoặc bỏ qua kiểm tra.
- [ ] Cổng giao kiểm tra phiên bản, đủ quyết định, điểm giữ, nguồn, phạm vi, người nhận, kênh và chứng từ ngay trước giao.
- [ ] Biên nhận giao chỉ được lập hoàn tất khi có bằng chứng; điều chỉnh sau giao tạo chuỗi mới có liên kết, không viết lại biên nhận cũ.
- [ ] Đối chiếu đúng 700.000 = 200.000 + 500.000 đồng; thu ròng người bệnh 200.000, bảo hiểm chưa thu 500.000; ký không tự tạo thu/hoàn.
- [ ] Chỉ dùng dữ liệu giả lập và tham chiếu cần thiết; không có chữ ký thật, chỉ dẫn giả mạo/vượt quyền, diễn giải lâm sàng hoặc kết luận pháp lý.

## 11. Tóm tắt để đem vào buổi chốt nghiệp vụ

Trước khi chốt thiết kế, cần có câu trả lời cụ thể cho năm câu hỏi:

1. Mỗi vị trí ký xác nhận điều gì và trên đúng phần nội dung nào?
2. Bản đã trình có thể được tái dựng nguyên trạng cùng danh mục nguồn và người nhận hay không?
3. Từ chối, lỗi kỹ thuật, quá hạn, thay phân công và thay phiên bản được ghi khác nhau thế nào?
4. Sự kiện nào đặt điểm giữ, ai được giải quyết điểm giữ, khi nào phải ký lại?
5. Từ một biên nhận giao có lần ngược được đúng bản, đủ quyết định, phạm vi truy cập và chứng từ hành chính liên quan không?

Luồng tốt không cố làm mọi tài liệu có màu xanh nhanh nhất. Nó bảo đảm rằng khi tài liệu được cung cấp, cơ sở giải thích được **đúng bản đã được đúng vai trò quyết định, theo đúng phạm vi, rồi giao cho đúng người nhận**, đồng thời vẫn giữ lịch sử của những bản bị từ chối, bị thay thế hoặc đã giao trước đó.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu mô hình dữ liệu FHIR R4; tuyến A/B, điểm giữ, quy tắc ký lại và số tiền là thiết kế vận hành giả lập của bài, không phải yêu cầu pháp lý hay quy trình bắt buộc của HL7.

1. [HL7 FHIR R4 — Signature, Data Types §2.24.0.17](https://hl7.org/fhir/R4/datatypes.html#Signature) — Tra cứu bối cảnh chữ ký, mục đích ký, thời điểm và chủ thể; không dùng một ảnh hiển thị làm toàn bộ mô hình bằng chứng.
2. [HL7 FHIR R4 — DocumentReference](https://hl7.org/fhir/R4/documentreference.html) — Tra cứu siêu dữ liệu tài liệu, phân biệt nguồn gốc của tài liệu với chỉ mục và các quan hệ `replaces`, `transforms`, `signs`, `appends`.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html) — Tra cứu đối tượng đích, hoạt động tạo/sửa/ký phiên bản và tác nhân tham gia; đối chiếu sự khác nhau giữa nguồn gốc tạo lập và nhật ký sự kiện sử dụng.
