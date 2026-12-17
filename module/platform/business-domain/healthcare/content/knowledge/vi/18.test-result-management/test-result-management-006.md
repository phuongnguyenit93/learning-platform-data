# Nhận kết quả gửi ngoài và xác nhận nguồn cung cấp

> **Trọng tâm:** Nhận được bản tin không đồng nghĩa với xác nhận nguồn; xác nhận nguồn không đồng nghĩa với ghép đúng hồ sơ; ghép đúng hồ sơ không đồng nghĩa với được phát hành cho mọi người xem. Không bước nào trong các bước ấy tự xác nhận nghĩa vụ phí hay việc đã thanh toán.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt ít nhất năm vai trò nguồn và giải thích vì sao đơn vị truyền tin không mặc nhiên là đơn vị phát hành.
2. Lập chuỗi định danh có không gian cấp mã từ yêu cầu dịch vụ đến báo cáo nguồn, phiên bản và bản ghi nhận tại cơ sở.
3. Tách trạng thái vận chuyển, kiểm tra nguồn, đối chiếu hồ sơ, công bố nội bộ và đối soát phí.
4. Xử lý bản tin trùng, thay đổi phiên bản, đến sai thứ tự hoặc có thông tin bất đồng mà không ghi đè lịch sử.
5. Thiết kế hàng đợi có chủ sở hữu, quyền phê duyệt, bằng chứng và điều kiện đóng rõ ràng.
6. Đối chiếu số phải thu, đã thu, phải hoàn và công nợ đơn vị cung cấp độc lập với số bản tin nhận được.

## 1. Phạm vi bài học và bài toán cần giải quyết

Trong vận hành dữ liệu y tế, một cơ sở có thể nhận hồ sơ kết quả do một đơn vị khác phát hành. Bản tin có thể đi qua đơn vị trung gian, được gửi lại nhiều lần, đến không đúng thứ tự hoặc đến khi quyền chia sẻ đã thay đổi. Câu hỏi của hệ thống tiếp nhận không chỉ là “có tệp chưa?” mà là: **đây là bản ghi nào, do ai chịu trách nhiệm, thuộc yêu cầu nào, phiên bản nào và ai được phép tiếp nhận hoặc xem?**

Bài thuộc `BUSINESS_DOMAIN_HEALTHCARE`, tập trung vào luồng từ hồ sơ, lịch, lượt, yêu cầu dịch vụ, hồ sơ kết quả đến đối soát viện phí/bảo hiểm. Các kiến thức BA nền tảng như cách viết yêu cầu, phân tích tác nhân hay lập tiêu chí chấp nhận đã có trong `BUSINESS_ANALYSIS`; ở đây chỉ áp dụng chúng cho đặc thù tiếp nhận dữ liệu gửi ngoài.

**Giới hạn học tập:** Tất cả tổ chức, người, mã, mốc thời gian, số tiền, chính sách và dữ liệu trong bài đều là giả lập. “Kết quả” chỉ được biểu diễn bằng bản ghi quản trị và `PAYLOAD_TRUU_TUONG`, không chứa nội dung chuyên môn. Bài không hướng dẫn kỹ thuật mẫu/xét nghiệm, không cung cấp thông số, trị số hay diễn giải lâm sàng, không hướng dẫn chẩn đoán, điều trị hoặc xâm nhập hệ thống. Những bước “xác nhận” dưới đây là quyết định nghiệp vụ trên dữ liệu học tập, không phải chỉ dẫn liên hệ một đơn vị thật.

## 2. Bản tin đã đến nhưng ai thực sự cung cấp dữ liệu?

### 2.1. Tách các vai trò thay vì dùng chung một cột “nguồn”

Giả sử cơ sở nhận `CS-A` tiếp nhận dữ liệu do tổ chức `DV-B` phát hành, chuyển qua trung gian `TG-C`. Cả ba tên gọi đều là giả. Một người dùng tại `CS-A` lập chỉ mục nội bộ để tìm kiếm hồ sơ. Không thể gán tất cả hoạt động này cho `TG-C` chỉ vì hệ thống thấy bản tin đến từ kênh của trung gian.

| Vai trò | Câu hỏi cần trả lời | Dữ kiện quản trị cần giữ | Không được suy ra |
|---|---|---|---|
| Nguồn tạo | Ai tạo bản ghi hoặc hiện vật gốc? | Định danh tổ chức/tác nhân, vai trò, thời điểm tạo, tham chiếu hiện vật | Người tạo mặc nhiên được quyền phát hành |
| Nguồn phát hành chịu trách nhiệm | Ai xác nhận phát hành bản cụ thể theo thỏa thuận? | Đơn vị, vai trò được ủy nhiệm, bản phát hành, bằng chứng và phạm vi hiệu lực | Mọi bản nháp của đơn vị đều đã được phát hành |
| Bên truyền/trung gian | Ai đóng gói hoặc chuyển bản tin này? | Tuyến được phép, mã bản tin, lần chuyển, quan hệ với bên phát hành | Trung gian là tác giả hoặc được sửa nội dung nguồn |
| Bên tiếp nhận | Đơn vị nào được phép nhận cho mục đích nào? | Đơn vị đích, căn cứ tiếp nhận, phạm vi và thời hạn | Được nhận thì được chia sẻ tiếp không giới hạn |
| Bên lập chỉ mục/bản sao nội bộ | Ai ghi nhận đối tượng trong hệ thống nhận? | Người/hệ thống lập, mã nội bộ, mốc nhập, liên kết tới bản nguồn | Người lập chỉ mục là tác giả của tài liệu gốc |
| Bên lưu giữ | Ai quản lý bản lưu được tham chiếu? | Đơn vị lưu giữ, định danh hiện vật, chính sách truy cập/lưu giữ | Đơn vị lưu giữ luôn là bên phát hành |

Một tổ chức có thể đảm nhận nhiều vai trò, nhưng mô hình vẫn phải ghi từng vai trò riêng. Nếu bên truyền được ủy nhiệm phát hành trong một phạm vi, cần lưu bằng chứng ủy nhiệm và hiệu lực, không thay một giả định bằng giả định khác.

Ở tầng tham khảo chuẩn, [HL7 FHIR R4 DocumentReference](https://hl7.org/fhir/R4/documentreference.html) phân biệt thông tin về tài liệu với thông tin về bản tham chiếu tài liệu. Tài liệu này cũng có các khái niệm tác giả, bên xác thực tài liệu và tổ chức lưu giữ. Điều đó hỗ trợ nhận diện việc tạo chỉ mục nội bộ không làm thay đổi tác giả của hiện vật nguồn. Mô hình vai trò của bài là thiết kế nghiệp vụ giả lập, không phải phép ánh xạ một-một bắt buộc sang các trường FHIR.

### 2.2. “Nguồn có khai báo” khác “nguồn đã được xác nhận”

Một trường `issuing_org = DV-B` trong payload mới là **lời khai về nguồn**. Cần đối chiếu với hồ sơ quan hệ được phép và bằng chứng phù hợp theo hợp đồng trao đổi đã được duyệt trong hệ thống học tập. Tên hiển thị, biểu trưng trên tệp hoặc tên thư mục không đủ để kết luận bên nào có trách nhiệm.

Hồ sơ nguồn đã được quản trị nên có:

- Định danh tổ chức ổn định và các tên gọi được công nhận, không dùng tên hiển thị làm khóa duy nhất.
- Vai trò được phép: tạo, phát hành, truyền, nhận hoặc lưu giữ; có thể khác nhau theo loại bản ghi.
- Quan hệ ủy nhiệm và trung gian, đơn vị đích, mục đích được phép, thời gian bắt đầu/kết thúc hiệu lực.
- Phiên bản thỏa thuận trao đổi và quy tắc xử lý thay đổi nguồn, mã, trạng thái, phản hồi.
- Tham chiếu bằng chứng đã được người có thẩm quyền duyệt; không chép bí mật xác thực hoặc nội dung nhạy cảm vào hàng đợi.
- Chủ sở hữu hồ sơ quan hệ và người được quyền phê duyệt thay đổi.

Thay đổi tên thương mại không mặc nhiên là đổi tổ chức; đổi pháp nhân không mặc nhiên được thừa kế toàn bộ quyền của tổ chức cũ. Khi bằng chứng không đủ hoặc mâu thuẫn, ghi rõ “chưa xác nhận” thay vì chọn tổ chức gần giống nhất để luồng chạy tiếp.

## 3. Hợp đồng tiếp nhận phải xác định điều gì?

“Hợp đồng” trong bài là bộ quy tắc nghiệp vụ đã được các vai trò có thẩm quyền phê duyệt trong môi trường giả lập. Không cần trình bày một giao thức kỹ thuật mới, nhưng BA phải làm rõ những điều quyết định dữ liệu được xử lý ra sao.

| Nhóm quy tắc | Cần xác định trước | Hậu quả khi bỏ trống |
|---|---|---|
| Phạm vi nguồn | Bên tạo, bên phát hành, trung gian và quan hệ ủy nhiệm nào hợp lệ? | Nhầm đơn vị truyền với bên chịu trách nhiệm |
| Phạm vi đích | Cơ sở/bộ phận nào được nhận, phục vụ mục đích nào? | Dữ liệu đến nhầm cơ sở vẫn được mở |
| Định danh | Bên nào cấp mã cho từng loại đối tượng? Quy tắc tham chiếu chéo? | Trùng mã giữa hai đơn vị bị coi là một |
| Phiên bản | Cách nhận biết thay thế, bổ sung, thu hồi và bản đến muộn? | Bản cũ ghi đè bản mới |
| Thông báo | Mã bản tin nghiệp vụ, mã lần chuyển, mã tương quan phản hồi có nghĩa gì? | Gửi lại gây tác động lặp hoặc mất dấu phản hồi |
| Thời gian | Mốc tạo, phát hành, nhận, xác nhận và hiệu lực dùng múi giờ nào? | Thời gian nhận bị hiểu là thời gian phát hành |
| Quyền | Ai nhận vùng chờ, ai xem, ai phê duyệt, ai xuất/chia sẻ tiếp? | Một quyền quản trị bị mở rộng sang quyền nội dung |
| Bất đồng | Ai xử lý từng loại lỗi, khi nào chuyển cấp, bằng chứng đóng? | Có lỗi nhưng không ai chịu trách nhiệm |
| Phí | Căn cứ tính phí, chia trách nhiệm, điều chỉnh, đối soát với nhà cung cấp? | Thu phí theo số lần gửi tệp |
| Phản hồi | Phản hồi nào chỉ báo nhận, phản hồi nào báo quyết định nghiệp vụ? | Bên gửi hiểu nhầm đã được chấp nhận hoàn toàn |

Theo [HL7 FHIR R4 Messaging](https://hl7.org/fhir/R4/messaging.html), trao đổi thông điệp cần thỏa thuận về nội dung và hành vi giữa các ứng dụng; xử lý bất đồng bộ có thể tách phản hồi nhận khỏi phản hồi xử lý. Bài vận dụng ý tưởng ấy để yêu cầu hợp đồng phân biệt ba kết luận: đã nhận bao tin, đã ghi nhận quyết định nghiệp vụ và đã cho phép công bố. Đây không phải ba trạng thái bắt buộc do FHIR quy định.

Nếu thỏa thuận chưa cho phép một loại dữ liệu hoặc một vai trò trung gian, không tự mở rộng bằng một lựa chọn trên giao diện. Tạo yêu cầu xem xét phạm vi ở đúng hàng đợi và giữ bản ghi ngoài vùng công bố thường quy.

## 4. Chuỗi đối tượng và định danh xuyên tổ chức

### 4.1. Những đối tượng không được gộp làm một

| Đối tượng quản trị | Mã giả | Ý nghĩa |
|---|---|---|
| Hồ sơ cá nhân nội bộ | `CS-A:P-024` | Hồ sơ tại cơ sở nhận, không phải mã người dùng toàn ngành |
| Hồ sơ cá nhân tại nguồn | `DV-B:SUB-816` | Định danh do đơn vị nguồn cấp, cần ánh xạ có bằng chứng |
| Lịch hẹn | `CS-A:AP-041` | Sắp xếp thời gian; đổi/hủy lịch không tự hủy yêu cầu gửi ngoài |
| Lượt | `CS-A:ENC-052` | Bối cảnh tiếp nhận dịch vụ; không đồng nhất với một bản tin |
| Yêu cầu dịch vụ tại cơ sở | `CS-A:REQ-064` | Căn cứ công việc do cơ sở yêu cầu |
| Yêu cầu đối tác đã ghi nhận | `DV-B:ORD-910` | Tham chiếu phía nguồn, nối với yêu cầu nội bộ theo quan hệ đã duyệt |
| Lần cung cấp dịch vụ | `CS-A:OCC-064-1` | Đơn vị thực hiện nghiệp vụ phục vụ đối soát, không tăng khi gửi lại |
| Báo cáo nguồn | `DV-B:REP-205` | Đối tượng báo cáo ổn định qua các phiên bản |
| Phiên bản báo cáo nguồn | `DV-B:REP-205:v1` | Một bản có nguồn gốc và quan hệ phiên bản cụ thể |
| Hiện vật/tài liệu nguồn | `DV-B:ART-205-A` | Hiện vật trừu tượng của một bản; không phải bản tin truyền |
| Bản ghi/chỉ mục tại nơi nhận | `CS-A:IDX-208` | Tham chiếu cục bộ đến phiên bản nguồn đã nhận |
| Bản tin nghiệp vụ | `TG-C:MSG-301` | Sự kiện trao đổi cần đối chiếu và chống tác động lặp |
| Lần chuyển | `TG-C:TX-301-01` | Một lần giao nhận bản tin; có thể nhiều lần cho một bản tin |
| Vụ việc bất đồng | `CS-A:CASE-071` | Công việc có chủ sở hữu để giải quyết vấn đề |
| Khoản phí | `CS-A:CHG-064` | Nghĩa vụ phí theo chính sách, không phải số lượng bản tin |

Các mã có dấu hai chấm chỉ là ký hiệu học tập. Không dùng chúng như bộ mã chuẩn hoặc cấu trúc định danh sản xuất.

### 4.2. Quy tắc khóa định danh

Khóa so khớp phải bao gồm **loại đối tượng + không gian cấp mã + giá trị mã**. Khi cần phân biệt bản, bổ sung **định danh phiên bản do nguồn quy định**. `DV-B:REP-205` và `DV-D:REP-205` là hai đối tượng khác nhau, dù phần số trùng nhau.

Không ghép hồ sơ chỉ bằng họ tên, tên tệp hoặc ngày nhận. Cũng không lấy mã báo cáo để suy ra mã yêu cầu bằng cách cắt chuỗi. Mọi bảng ánh xạ cần giữ nguồn cấp mã, đối tượng hai đầu, bằng chứng, người phê duyệt và phiên bản ánh xạ.

Nếu cá nhân có hai hồ sơ nội bộ nghi trùng, vụ việc tiếp nhận phải tham chiếu quy trình rà soát hồ sơ có thẩm quyền. Không dùng “nhận kết quả” làm lối tắt hợp nhất người, chuyển toàn bộ lịch sử hoặc đổi chủ thể của bản nguồn. Trong khi chờ, không công bố dữ liệu cho một hồ sơ chưa chắc chắn.

```mermaid
flowchart LR
    P[Hồ sơ nội bộ] --> E[Lượt]
    AP[Lịch hẹn] -. bối cảnh riêng .-> E
    E --> R[Yêu cầu nội bộ]
    R --> X[Ánh xạ yêu cầu nguồn]
    X --> O[Yêu cầu tại DV-B]
    O --> S[Báo cáo nguồn REP-205]
    S --> V1[Phiên bản v1]
    S --> V2[Phiên bản v2]
    V2 -. thay thế có bằng chứng .-> V1
    V1 --> I1[Chỉ mục nội bộ của v1]
    V2 --> I2[Chỉ mục nội bộ của v2]
    R --> C[Khoản phí độc lập]
    V1 -. được mang trong .-> M[Bản tin nghiệp vụ]
    M --> T1[Lần chuyển 1]
    M --> T2[Lần chuyển lại]
```

Sơ đồ biểu diễn quan hệ quản trị trong ca giả. Nó không xác nhận dịch vụ đã được cung cấp, nội dung đã được đánh giá hay khoản phí đã đủ điều kiện ghi nhận.

## 5. Bộ dữ liệu tiếp nhận tối thiểu ở mức nghiệp vụ

Không nên chỉ lưu tệp và trạng thái “đã nhận”. Cần một bản ghi tiếp nhận để giải thích từng quyết định mà không phát tán lại nội dung nhạy cảm.

| Nhóm | Thuộc tính gợi ý | Lưu ý |
|---|---|---|
| Nguồn và đích | Bên tạo, phát hành, truyền, nhận; vai trò và tham chiếu thỏa thuận | Giữ cả giá trị khai báo và kết quả đối chiếu, không sửa bản nguồn cho khớp |
| Định danh công việc | Yêu cầu hai phía, lượt và lần cung cấp dịch vụ | Không dùng lịch hẹn thay cho yêu cầu |
| Định danh chủ thể | Mã phía nguồn, mã phía nhận, tham chiếu ánh xạ | Ánh xạ nghi vấn phải có vụ việc riêng |
| Báo cáo/hiện vật | Mã báo cáo, phiên bản, mã hiện vật, quan hệ thay thế/bổ sung | Không dùng tên tệp làm khóa |
| Bản tin | Mã nghiệp vụ, không gian cấp mã, loại sự kiện, mã tương quan | Phân biệt với mã lần chuyển và mã báo cáo |
| Thời gian | Tạo, phát hành, gửi, nhận, kiểm tra và quyết định công bố | Lưu múi giờ/độ chính xác đã biết; không bịa mốc bị thiếu |
| Nguồn gốc | Tác nhân, hành động tạo/sửa/phát hành, đối tượng phiên bản, bằng chứng | Một nhãn “tin cậy” không thay thế được chuỗi bằng chứng |
| Quyền | Mục đích, đơn vị nhận, căn cứ quyền, phiên bản chính sách, quyết định | Xem lại quyền khi thực hiện hành động, không chỉ lúc nhập dữ liệu |
| Xử lý | Trạng thái từng trục, mã bất đồng, chủ sở hữu, hạn và quyết định | “Tạm dừng” phải có lý do và người chịu trách nhiệm |
| Phản hồi | Lớp phản hồi, mã phản hồi, thời điểm, liên kết bản tin gốc | Không tiết lộ hồ sơ ngoài phạm vi bên được nhận phản hồi |
| Đối soát phí | Mã khoản phí, hợp đồng áp dụng, liên kết sự kiện tài chính | Không đưa số tiền vào trạng thái công bố kết quả |

Ví dụ **payload khái niệm độc lập với ca xuyên suốt ở mục 14**, không phải JSON FHIR hợp lệ hay giao diện để kết nối hệ thống thật:

```json
{
  "exampleOnly": true,
  "exchangeAgreement": "AG-FAKE-03:v2",
  "businessMessage": {"namespace": "TG-C", "id": "MSG-MINH-HOA-01"},
  "transferAttempt": "TX-MINH-HOA-01",
  "roles": {
    "creator": "DV-B",
    "issuer": "DV-B",
    "transmitter": "TG-C",
    "receiver": "CS-A"
  },
  "sourceSubject": "DV-B:SUB-816",
  "localRequest": "CS-A:REQ-064",
  "sourceRequest": "DV-B:ORD-910",
  "report": {
    "namespace": "DV-B",
    "id": "REP-205",
    "version": "v1",
    "artifact": "ART-205-A",
    "payload": "PAYLOAD_TRUU_TUONG"
  },
  "evidenceRef": "EV-MINH-HOA-01",
  "purpose": "TIEP_NHAN_THEO_YEU_CAU",
  "localPublicationDecision": "CHUA_QUYET_DINH"
}
```

Payload khai báo không tự làm bằng chứng trở nên hợp lệ. Một `evidenceRef` chỉ có ý nghĩa khi tham chiếu được tới hồ sơ bằng chứng có quyền và đúng phiên bản; không phải chuỗi ký tự tùy ý dùng để bỏ qua kiểm tra.

## 6. Năm trục trạng thái phải được quản lý độc lập

Các nhãn dưới đây do bài học đặt để diễn đạt yêu cầu nội bộ. Chúng **không phải** danh sách mã FHIR và không thay thế trạng thái do đơn vị phát hành khai báo.

| Trục | Trạng thái khái niệm | Điều kiện chuyển quan trọng |
|---|---|---|
| Vận chuyển | `DA_NHAN`, `KHONG_TIEP_NHAN_DUOC`, `BAN_GUI_LAI` | Có biên nhận và liên kết lần chuyển; chưa kết luận nội dung hợp lệ |
| Xác nhận nguồn | `CHO_DOI_CHIEU`, `DA_XAC_NHAN`, `BAT_DONG_NGUON` | Nguồn, vai trò, ủy nhiệm và thỏa thuận khớp bằng chứng |
| Liên kết nghiệp vụ | `CHO_LIEN_KET`, `DA_LIEN_KET`, `BAT_DONG_DINH_DANH` | Chủ thể/yêu cầu/lượt được ghép theo quy tắc đã duyệt |
| Quản lý phiên bản và công bố | `VUNG_CHO`, `CHO_PHE_DUYET`, `DA_CONG_BO_NOI_BO`, `LICH_SU`, `HAN_CHE_THEO_QUYET_DINH` | Quyền, phiên bản và quyết định công bố hợp lệ |
| Tài chính | `CHO_DOI_SOAT`, `DA_XAC_DINH_NGHIA_VU`, `THU_MOT_PHAN`, `DA_TAT_TOAN`, `CHO_DIEU_CHINH` | Chứng từ và quy tắc phí được bộ phận có quyền xác nhận |

Ví dụ: một hồ sơ có thể `DA_NHAN` + `DA_XAC_NHAN` nguồn nhưng `BAT_DONG_DINH_DANH`, nên vẫn ở `VUNG_CHO`. Ngược lại, khoản phí có thể đã thu trước theo chính sách giả lập nhưng hồ sơ chưa đến. Không sửa trục thứ hai để hợp thức hóa trục thứ nhất.

Trạng thái “đã phát hành” của bên nguồn là một dữ kiện có nguồn gốc riêng. Trạng thái `DA_CONG_BO_NOI_BO` là quyết định của nơi nhận. BA cần hiển thị hai trạng thái với chủ thể chịu trách nhiệm khác nhau; không chuyển nhãn nguồn thành nhãn địa phương rồi làm mất ý nghĩa ban đầu.

**Bất biến nghiệp vụ đề xuất:**

- Chưa rõ chủ thể hoặc yêu cầu thì không công bố cho một hồ sơ cá nhân cụ thể.
- Không công bố chỉ vì đã có biên nhận vận chuyển.
- Không lấy bản đến cuối cùng theo thời gian nhận làm bản hiện hành mặc định.
- Không ghi đè hiện vật/bản nguồn đã dùng trong một quyết định trước đó.
- Không tạo phí mới do gửi lại, nhận thêm bản sao hoặc nhận phiên bản đính chính.
- Mọi quyết định mở lại, thay bản hiện hành hoặc hạn chế truy cập đều có tác nhân, lý do và bằng chứng.

## 7. Luồng tiếp nhận bình thường và các điểm bàn giao

```mermaid
flowchart TD
    A[Nhận bao tin và ghi biên nhận] --> B[Đối chiếu mã bản tin và lần chuyển]
    B --> C{Gửi lại hay sự kiện mới?}
    C -->|Gửi lại đã biết| D[Liên kết lần chuyển và phản hồi theo thỏa thuận]
    C -->|Mới hoặc cần xem xét| E[Kiểm tra nguồn và phạm vi được nhận]
    E --> F{Đủ bằng chứng?}
    F -->|Không| Q[Hàng đợi bất đồng có chủ sở hữu]
    F -->|Có| G[Đối chiếu chủ thể và yêu cầu]
    G --> H{Liên kết chắc chắn?}
    H -->|Không| Q
    H -->|Có| I[Đối chiếu phiên bản và quyền công bố]
    I --> J{Đủ điều kiện và có phê duyệt?}
    J -->|Không| Q
    J -->|Có| K[Công bố nội bộ đúng phạm vi]
    K --> L[Ghi quyết định và phản hồi nghiệp vụ]
    Q --> M[Giữ bằng chứng và giải quyết theo thẩm quyền]
    M --> N{Đủ điều kiện đánh giá lại?}
    N -->|Có| E
    N -->|Không| O[Kết thúc hoặc tiếp tục chờ có lý do]
    G -. dữ kiện đối soát không thay quyết định .-> P[Luồng phí độc lập]
```

### 7.1. Bàn giao từ nhận tin sang đối chiếu nguồn

Bộ phận nhận tin ghi đúng những gì đã đến: bao tin, mã bản tin, lần chuyển, thời điểm nhận, người/hệ thống nhận và tham chiếu bản gốc trong vùng được bảo vệ. Nếu không lưu được bản ghi nhận một cách toàn vẹn, không trả kết luận “đã chấp nhận nghiệp vụ”.

Bàn giao phải chỉ ra đối tượng cần xử lý và trạng thái hiện tại, không gửi toàn bộ nội dung sang các kênh trao đổi ngoài quyền. Danh sách công việc thông thường chỉ cần mã giả, loại bất đồng và chủ sở hữu.

### 7.2. Bàn giao từ đối chiếu nguồn sang liên kết hồ sơ

Người xác nhận nguồn kiểm tra bộ vai trò, phạm vi và bằng chứng. Kết quả bàn giao là một quyết định có tham chiếu bằng chứng, không phải thay tên bên gửi thành tên đơn vị nguồn trong payload.

Người liên kết hồ sơ kiểm tra mã chủ thể và yêu cầu hai phía, bối cảnh lượt và ánh xạ đang có hiệu lực. Nếu dữ kiện nguồn xung đột với hồ sơ nội bộ, giữ cả hai giá trị và mở bất đồng; không “sửa cho giống nhau” để đạt một dấu kiểm xanh.

### 7.3. Bàn giao sang công bố nội bộ

Vai trò được phép công bố kiểm tra bản nguồn, quan hệ phiên bản, quyền nhận/xem ở thời điểm quyết định và phạm vi người được xem. Việc này là phê duyệt hành chính về lưu chuyển hồ sơ trong bài, không phải xác nhận hoặc diễn giải chuyên môn của kết quả.

Sau quyết định, hệ thống ghi mã bản đã công bố, người được phép xem, thời điểm và phiên bản chính sách. Nếu cần phản hồi ra bên trao đổi theo hợp đồng, phản hồi phải diễn đạt đúng mức đã đạt. Trong bài chỉ lập bản ghi phản hồi giả, không gửi ra hệ thống thật.

## 8. Bất đồng bộ, bản tin trùng và tác động lặp

### 8.1. Ba định danh có ba nhiệm vụ

- **Mã bản tin nghiệp vụ** nhận diện một sự kiện trao đổi trong một luồng/không gian đã thỏa thuận.
- **Mã lần chuyển** nhận diện từng lần vận chuyển bản tin, giúp biết một lần gửi lại đã diễn ra.
- **Mã báo cáo + phiên bản** nhận diện nội dung quản trị nguồn đang được nói tới.

Không dùng một mã để làm cả ba việc. Hai lần chuyển có thể mang cùng bản tin. Hai bản tin khác nhau có thể nói về cùng một phiên bản báo cáo. Một báo cáo có thể có nhiều phiên bản hợp lệ.

“Không gây tác động lặp” nghĩa là nhận lại cùng sự kiện đã xử lý không tạo thêm hồ sơ kết quả hiện hành, không đổi người nhận, không sinh khoản phí hoặc quyết định công bố trùng. Nó không có nghĩa là xóa mọi dấu vết nhận lặp; lịch sử lần chuyển vẫn cần để đối chiếu.

### 8.2. Ma trận quyết định ở mức nghiệp vụ

| Tình huống | Nhận định ban đầu | Hành vi an toàn trong mô hình giả lập |
|---|---|---|
| Cùng mã bản tin, cùng nội dung đã nhận, cùng đích | Có thể là lần gửi lại | Liên kết lần chuyển; dùng quyết định/phản hồi đã có theo thỏa thuận; không lặp tác động |
| Cùng mã bản tin nhưng khai báo phiên bản hoặc chủ thể khác | Xung đột định danh bản tin | Chặn đường tự động, giữ cả bằng chứng nhận và mở bất đồng |
| Mã bản tin mới, cùng báo cáo và cùng phiên bản, nội dung tương đương theo quy tắc hợp đồng | Có thể là thông báo mới về cùng bản | Ghi sự kiện mới nhưng dùng cùng đối tượng phiên bản; không tự tạo lần dịch vụ |
| Mã bản tin mới, báo cáo cũ, phiên bản mới có liên kết thay thế hợp lệ | Ứng viên cập nhật | Chạy lại kiểm tra nguồn, liên kết, quyền và quy tắc phiên bản |
| Cùng chuỗi số báo cáo nhưng không gian cấp mã khác | Hai đối tượng khác nhau | Không khử trùng dựa trên chuỗi số |
| Mã bản tin mới nhưng cùng mã phiên bản, nội dung khác | Xung đột phiên bản | Không âm thầm lấy bản đến sau; cần quyết định có bằng chứng |
| Mã bản tin đã xử lý nhưng quyền người xem đã thay đổi | Gửi lại không khôi phục quyền cũ | Không công bố lại theo ảnh chụp quyền cũ; đánh giá hành động hiện tại |
| Phản hồi trước đó bị thất lạc trong mô phỏng | Bên gửi chưa biết quyết định | Duy trì liên kết phản hồi và bản tin gốc, không coi đó là dịch vụ mới |

So sánh “cùng nội dung” phải có quy tắc được duyệt, không chỉ nhìn tên tệp hoặc kích thước. Một dấu đối chiếu tính toàn vẹn giúp nhận biết hiện vật có thay đổi, nhưng không tự chứng minh nguồn phát hành, quyền nhận hay liên kết chủ thể là đúng.

Các định danh ở đây là mô hình khái niệm. Khi một dự án chọn FHIR messaging, phải thống nhất ý nghĩa các mã theo phiên bản chuẩn và hồ sơ triển khai cụ thể, không tùy tiện gán `MSG-301` đồng thời cho mọi trường `id`. Bài không đưa công thức kỹ thuật khử trùng dùng chung cho mọi hệ thống.

### 8.3. Không dùng một phản hồi để hứa quá mức

| Phản hồi nội bộ giả lập | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| `ACK_RECEIVED` | Đã ghi nhận bao tin tại bên nhận | Nguồn đã được xác nhận hoặc báo cáo đã được công bố |
| `BUSINESS_PENDING` | Đã tạo công việc xử lý, nêu mã vụ việc trong phạm vi cho phép | Công việc chắc chắn được chấp nhận |
| `BUSINESS_ACCEPTED` | Đã chấp nhận theo đúng phạm vi nghiệp vụ được nêu | Người xem bất kỳ đã đọc; tiền đã thu; chuyên môn đã được đánh giá |
| `BUSINESS_REJECTED` | Có quyết định từ chối trong phạm vi hợp đồng và lý do được phép chia sẻ | Được phép xóa lịch sử nhận hoặc bỏ nghĩa vụ phí đã phát sinh |

Quy tắc gửi lại, thời hạn chờ, thời hạn giữ bảng đối chiếu bản tin và chuyển cấp do thỏa thuận giả lập quy định. Không lấy một khoảng thời gian minh họa làm cam kết dịch vụ thật. Khi hệ thống phục hồi sau gián đoạn, cần đối chiếu các quyết định đã ghi trước khi thực hiện lại, không chỉ đưa mọi bao tin về trạng thái “mới”.

## 9. Phiên bản, bản đến muộn, bổ sung và thu hồi

### 9.1. Ba loại phiên bản thường bị nhầm

1. **Phiên bản báo cáo tại nguồn:** bên phát hành quản trị, có quan hệ giữa các bản theo thỏa thuận.
2. **Phiên bản dữ liệu cục bộ:** phát sinh khi cơ sở sửa ánh xạ, chỉ mục hoặc quyết định công bố; không tạo ra một phiên bản nguồn mới.
3. **Phiên bản chính sách/quyền:** cho biết quyết định tiếp nhận/công bố dựa trên điều kiện nào; không phải phiên bản nội dung.

Giá trị `v1`, `v2` trong ca giả có thứ tự được thỏa thuận. Trong thực tế dự án, mã phiên bản có thể không phải số đếm; không suy thứ tự bằng sắp xếp chuỗi hoặc bằng thời gian nhận. Nếu không xác định được quan hệ giữa hai bản, để hàng đợi quyết định thay vì tự suy luận.

### 9.2. Quy tắc quản lý bản hiện hành

| Sự kiện nguồn | Cách xử lý quản trị | Điều phải bảo toàn |
|---|---|---|
| Bản mới chưa có tiền nhiệm | Kiểm tra đầy đủ rồi mới xét công bố | Bằng chứng nguồn, yêu cầu, quyền và quyết định |
| Bản thay thế có tham chiếu rõ | Xác nhận quan hệ, thẩm quyền và phạm vi ảnh hưởng | Bản trước, lý do và lịch sử ai đã được cấp quyền với bản trước |
| Bản bổ sung | Giữ liên kết bổ sung; không mặc nhiên thay toàn bộ bản chính | Cấu trúc quan hệ do nguồn khai báo và được chấp nhận |
| Bản cũ đến sau | Lưu như lịch sử hoặc chờ đối chiếu theo hợp đồng | Bản hiện hành không bị lùi chỉ vì dữ liệu đến muộn |
| Thông báo thu hồi | Kiểm tra thẩm quyền, đúng đối tượng/phiên bản và quyền; áp dụng hạn chế theo quyết định | Dấu vết bản đã nhận và các hành động đã diễn ra |
| Tài liệu tham chiếu tạm thời không truy xuất được | Mở công việc về khả năng tiếp cận hiện vật, không tự đánh dấu đã đọc | Metadata nhận được và quyết định chờ |
| Có bản khác nội dung nhưng vẫn cùng phiên bản | Bất đồng phiên bản, không thay âm thầm | Hai lần nhận và liên kết vụ việc |

Mốc “phát hành tại nguồn” và “nhận tại CS-A” trả lời hai câu hỏi khác nhau. Nếu v2 phát hành trước v1 được nhận, thứ tự mạng không làm v1 mới hơn. Nếu thời gian nguồn thiếu hoặc không nhất quán, ghi sự không chắc chắn; không lấy giờ nhận chèn vào trường phát hành để bảng trông đầy đủ.

Khi sửa sai liên kết cục bộ, cần quyết định được phép, tạm hạn chế bản hiển thị sai nếu chính sách yêu cầu, ghi liên kết trước/sau, rà soát phạm vi đã công bố và lưu chứng cứ xử lý. Không sửa bản gốc của `DV-B` để biến một lỗi liên kết tại `CS-A` thành lỗi nguồn.

[HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) mô tả nguồn gốc gắn với hoạt động tạo, sửa hoặc ký một phiên bản, tác nhân tham gia và thực thể liên quan. Bài dùng nguyên tắc lưu dấu nguồn gốc theo bản để tách sự thay đổi tài liệu nguồn khỏi sự thay đổi chỉ mục nội bộ; nguồn gốc là bằng chứng cần đánh giá, không phải bảo đảm tuyệt đối rằng mọi khai báo đều đúng.

## 10. Hàng đợi bất đồng: công việc có người chịu trách nhiệm

### 10.1. Phân loại theo quyết định cần đưa ra

| Mã bất đồng giả lập | Ví dụ quản trị | Chủ sở hữu chính | Không được làm để “giải quyết nhanh” |
|---|---|---|---|
| `SOURCE_ROLE` | Bên phát hành khai báo khác hồ sơ quan hệ | Quản trị quan hệ nguồn | Đổi tên bên phát hành trong bản nguồn |
| `SOURCE_SCOPE` | Trung gian không có phạm vi chuyển loại hồ sơ này | Quản trị dữ liệu/quyền | Mặc định mọi trung gian cùng quyền |
| `SUBJECT_MATCH` | Mã chủ thể không khớp ánh xạ có bằng chứng | Quản trị định danh | Ghép bằng tên giống nhau |
| `REQUEST_MATCH` | Không tìm thấy yêu cầu nguồn trong ánh xạ yêu cầu | Điều phối công việc | Tạo yêu cầu lùi ngày chỉ để hợp thức hóa |
| `VERSION_CONFLICT` | Cùng mã bản nhưng hai hiện vật khác nhau | Quản trị hồ sơ kết quả | Ghi đè bằng tệp nhận sau |
| `PERMISSION_CHANGED` | Quyền công bố hết hiệu lực lúc ra quyết định | Quản trị quyền | Dùng quyền còn hiệu lực lúc gửi để bỏ qua thay đổi |
| `MESSAGE_CONFLICT` | Cùng mã bản tin nhưng hai chủ thể | Điều phối trao đổi | Khử trùng rồi bỏ một bản không có dấu vết |
| `FINANCIAL_DISPUTE` | Nhà cung cấp tính phí cho lần gửi lại | Đối soát tài chính | Nhân số lượng dịch vụ theo số bao tin |

Một vụ việc có thể có nhiều người hỗ trợ nhưng chỉ một chủ sở hữu chịu trách nhiệm điều phối tại một thời điểm. Chuyển chủ sở hữu phải có bên nhận xác nhận và mốc bàn giao; không để công việc biến mất giữa hai bộ phận.

### 10.2. Dữ liệu tối thiểu của công việc

- Mã vụ việc, mã lần nhận/bản tin, đối tượng và phiên bản liên quan.
- Loại bất đồng, mô tả sự khác biệt bằng metadata tối thiểu, mức ưu tiên quản trị và lý do.
- Giá trị nguồn khai báo, dữ kiện đối chiếu và các tham chiếu bằng chứng có quyền.
- Chủ sở hữu, người hỗ trợ, người được phép phê duyệt, hạn xử lý theo chính sách giả lập.
- Trạng thái `MOI`, `DANG_XU_LY`, `CHO_BANG_CHUNG`, `CHO_PHE_DUYET`, `DA_GIAI_QUYET`, `DONG` hoặc `MO_LAI` do bài tự đặt.
- Hành động được đề xuất, phạm vi tác động, quyết định, người duyệt và thời điểm.
- Kết quả đọc lại sau thay đổi: liên kết hiện hành, bản công bố, phạm vi quyền, phản hồi và tác động tài chính nếu có.

Việc có câu trả lời trong một ghi chú chưa đủ để đóng vụ việc. Phải kiểm tra hành động đã được ghi nhận đúng, đúng quyền, đúng đối tượng và không tạo tác động phụ ngoài quyết định. Đóng vụ việc không đồng nghĩa xóa dấu vết hay biến trạng thái nguồn thành đã xác thực nếu bằng chứng vẫn thiếu.

[HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html) là tham khảo cho việc biểu diễn hoạt động cần làm, tiến độ và hàng đợi công việc. Các mã, phân công, điều kiện bàn giao và đóng vụ việc ở trên là quy tắc giả lập của bài, không phải bộ trạng thái chuẩn được sao chép từ Task.

## 11. Quyền nhận, quyền xem và quyền phê duyệt không giống nhau

### 11.1. Ma trận quyền theo hành động

| Vai trò giả lập | Xem danh sách công việc | Xem hiện vật nguồn | Đề xuất sửa liên kết | Phê duyệt công bố | Điều chỉnh phí |
|---|---|---|---|---|---|
| Nhân sự nhận tin | Metadata tối thiểu trong phạm vi nhận | Không mặc định | Không | Không | Không |
| Quản trị định danh | Vụ việc được giao | Chỉ khi đủ mục đích/quyền | Có, trong phạm vi được giao | Không mặc định | Không |
| Quản trị nguồn | Metadata nguồn và bằng chứng được phép | Chỉ phần cần thiết theo quyền | Đề xuất quyết định về nguồn | Không mặc định | Không |
| Người phê duyệt công bố hành chính | Hồ sơ trong phạm vi được phân công | Theo quyền cụ thể | Không tự sửa bản nguồn | Có, khi đủ điều kiện | Không |
| Nhân sự thu phí/đối soát | Mã công việc, khoản phí và trạng thái cần thiết | Không mặc định | Không | Không | Đề xuất theo thẩm quyền |
| Người duyệt điều chỉnh tài chính | Phần chứng từ cần thiết | Không mặc định | Không | Không | Có trong hạn mức/ủy nhiệm |
| Kiểm tra/audit được ủy quyền | Dữ kiện đúng phạm vi kiểm tra | Không mặc định toàn bộ | Không | Không | Không |

“Không mặc định” không có nghĩa mọi tổ chức phải cấm tuyệt đối. Nó nghĩa là quyền phải được cấp rõ theo vai trò, mục đích, đối tượng, phạm vi tổ chức và thời điểm; không tự suy từ chức danh hoặc từ quyền của tài khoản nhập dữ liệu.

### 11.2. Quyền phải được xét lại tại điểm hành động

Một hồ sơ đã được nhận hợp lệ hôm trước vẫn có thể bị hạn chế công bố hôm nay theo quyết định mới. Khi quyền thay đổi trong lúc chờ, giữ dấu vết tiếp nhận theo chính sách nhưng kiểm tra lại trước khi mở hiện vật, phê duyệt, công bố, xuất hoặc chia sẻ tiếp. Việc được nhận vào vùng chờ có thể có căn cứ khác với quyền xem nội dung trong tác nghiệp thường quy.

Nếu phát hiện không đủ căn cứ ngay ở cửa nhận, không tự nhập dữ liệu vào hồ sơ người dùng. Áp dụng chính sách từ chối hoặc vùng xử lý hạn chế đã được phê duyệt; việc giữ hay loại bỏ bản nhận phải theo chính sách lưu giữ và thẩm quyền, không tùy ý xóa để che sự kiện.

Không dùng một URL hay tham chiếu hiện vật như bằng chứng người đang giữ nó có quyền xem. Màn hình tìm kiếm, bản xuất và phản hồi lỗi cũng phải tránh làm lộ metadata ngoài quyền. Không gửi hiện vật thật vào ghi chú hỗ trợ hoặc kênh trao đổi công khai.

[HL7 FHIR R4 Security](https://hl7.org/fhir/R4/security.html) nêu FHIR không phải giao thức bảo mật và việc trao đổi cần cơ chế xác thực, phân quyền cùng chính sách phù hợp. Vì vậy một bản ghi đúng cấu trúc FHIR không tự mang theo quyền truy cập. Bài chỉ đặc tả quyết định quyền ở mức nghiệp vụ, không hướng dẫn cấu hình hay thử xâm nhập.

## 12. Audit và nguồn gốc: hai góc nhìn bổ trợ

**Nguồn gốc** trả lời “bản này hình thành, thay đổi, được phát hành bởi ai và dựa trên cái gì?”. **Audit hành động** trả lời “ai đã làm gì với đối tượng nào, lúc nào, trong bối cảnh quyền nào và kết quả ra sao?”. Không dùng một nhật ký “đã tải lên” thay cho cả hai.

| Nhóm sự kiện cần lưu | Đối tượng được tham chiếu | Dữ kiện quản trị tối thiểu |
|---|---|---|
| Nhận bản tin/lần gửi lại | Bản tin, lần chuyển, bản nguồn | Bên nhận, thời điểm, loại tiếp nhận và kết quả |
| Kiểm tra nguồn | Hồ sơ nguồn, bằng chứng, phiên bản thỏa thuận | Người quyết định, vai trò, dữ kiện đối chiếu, lý do |
| Tạo/thay ánh xạ | Hai định danh, phiên bản ánh xạ | Trước/sau, căn cứ, người đề xuất và người duyệt |
| Thay bản hiện hành | Hai bản nguồn và chỉ mục nội bộ | Quan hệ bản, quyết định, phạm vi ảnh hưởng |
| Công bố/hạn chế/thu hồi quyền hiển thị | Phiên bản được tác động, nhóm người nhận | Chính sách/quyền áp dụng, người quyết định và kết quả |
| Xem/xuất/chia sẻ được phép hoặc bị từ chối | Đối tượng cần truy cập | Tác nhân, mục đích, hành động, kết quả; không chép nội dung vào log |
| Điều chỉnh, thu hoặc hoàn tiền | Khoản phí, chứng từ, sự kiện tài chính | Số tiền, bên chịu trách nhiệm, người duyệt và trạng thái chứng từ |
| Đóng/mở lại bất đồng | Vụ việc, bằng chứng, quyết định | Chủ sở hữu, điều kiện đóng, kết quả đọc lại |

Audit cũng là dữ liệu cần được kiểm soát quyền. Không mở toàn bộ log cho mọi người chỉ vì log không chứa payload kết quả. Một chuỗi mã cá nhân, yêu cầu, tổ chức và thời điểm vẫn có thể tiết lộ thông tin nhạy cảm.

[HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) cung cấp mô hình ghi nhận sự kiện phục vụ audit; nhiều thành phần có thể ghi các góc nhìn của cùng một hoạt động. Điều đó không đồng nghĩa mọi bản ghi tương tự là lỗi trùng cần xóa. Bài yêu cầu liên kết chúng theo đối tượng/sự kiện và phân quyền truy cập log để có thể đối chiếu hành động giữa các bên.

Một cuộc rà soát nghiệp vụ nên dựng lại được chuỗi: bản nguồn nào → bản tin/lần chuyển nào → quyết định nguồn nào → ánh xạ nào → ai công bố cho phạm vi nào → nếu có đính chính thì quyết định nào thay đổi trạng thái. Không cần sao chép payload vào mọi dòng nhật ký mới chứng minh được chuỗi ấy.

## 13. Phí, công nợ và tiền thực thu phải đi bằng luồng riêng

### 13.1. Bốn câu hỏi tài chính khác nhau

1. Cơ sở nhận có **nghĩa vụ trả cho nhà cung cấp** bao nhiêu theo hợp đồng?
2. **Phí phải thu** cho lần cung cấp dịch vụ tại cơ sở là bao nhiêu theo chính sách đã áp dụng?
3. Người sử dụng, bên bảo hiểm hoặc bên chi trả khác **chịu trách nhiệm bao nhiêu** theo phân bổ đã duyệt?
4. Mỗi bên đã **thực trả hoặc được thực hoàn** bao nhiêu theo chứng từ?

Một báo cáo đã đến không trả lời đủ cả bốn câu. Một khoản đã thu cũng không chứng minh nguồn dữ liệu hợp lệ. Hai luồng có thể trao đổi mã tham chiếu và sự kiện được phép, nhưng không lấy trạng thái của luồng này thay quyết định ở luồng kia.

[HL7 FHIR R4 ChargeItem](https://hl7.org/fhir/R4/chargeitem.html) phân biệt dữ liệu hành chính làm căn cứ tính phí với giao dịch tài chính thực tế. Bài áp dụng sự phân biệt ấy để không coi việc nhận tệp, lập chỉ mục hoặc ghi nhận một khoản phí là bằng chứng dòng tiền đã xảy ra. Cách phân bổ và số tiền dưới đây là chính sách giả lập, không phải quy định của FHIR hay quy tắc bảo hiểm thật.

### 13.2. Các bất biến cần có

- Một lần cung cấp dịch vụ có thể gắn nhiều bản tin và bản nguồn nhưng không vì thế nhân số lượng tính phí.
- Nhận bản sửa hoặc bổ sung không tự phát sinh phí mới; nếu hợp đồng có dịch vụ khác thực sự, cần căn cứ và quyết định riêng.
- Hủy lịch hẹn không tự chứng minh yêu cầu gửi ngoài hay nghĩa vụ với nhà cung cấp đã bị hủy.
- Không đánh dấu nhà cung cấp đã được thanh toán vì cơ sở đã thu tiền từ người sử dụng.
- Không cộng “bảo hiểm chịu trách nhiệm” vào “tiền đã thu” nếu chưa có chứng từ nhận tiền.
- Hoàn tiền phải dựa trên điều chỉnh được duyệt, số thực thu liên quan và chứng từ hoàn; không hoàn số tiền chưa từng nhận.
- Tranh chấp phí không phải căn cứ tự động công bố hoặc che giấu bản ghi. Quyết định quyền hiển thị phải theo chính sách dữ liệu và thẩm quyền tương ứng.

### 13.3. Công thức quản trị đơn giản trong phạm vi ca giả

```text
Phí phải thu sau điều chỉnh = Phí gốc - Điều chỉnh giảm đã duyệt
Phân bổ NB + Phân bổ BH = Phí phải thu sau điều chỉnh
Tiền thu ròng từng bên = Tiền thực thu - Tiền thực hoàn của chính bên đó
Số dư từng bên = Phân bổ trách nhiệm của bên đó - Tiền thu ròng bên đó
Công nợ nhà cung cấp = Nghĩa vụ được duyệt với nhà cung cấp - Đã trả - Giảm trừ được duyệt riêng
```

Trong ca này chỉ có khoản giảm phí và hoàn tiền đơn giản. Nếu số dư âm, cần phân loại là khoản đang giữ thừa/chờ xử lý theo chính sách, không gọi là công nợ phải thu âm để bỏ qua nghĩa vụ xử lý. Các trường hợp thuế, tạm ứng phức tạp, phân bổ nhiều dịch vụ hoặc nhiều loại tiền nằm ngoài mô hình số của bài.

## 14. Ví dụ hoàn chỉnh: một yêu cầu, nhiều lần nhận

### 14.1. Dữ kiện cố định

Ngày `D` là ngày giả lập; mọi thời điểm dưới đây thuộc cùng múi giờ `UTC+07:00` và chỉ biểu diễn thứ tự vận hành. Cơ sở `CS-A`, đơn vị phát hành `DV-B` và trung gian `TG-C` đã có hồ sơ quan hệ giả lập `AG-FAKE-03:v2`. Phạm vi cho phép `TG-C` chuyển dữ liệu do `DV-B` phát hành đến `CS-A` cho yêu cầu được ánh xạ; `TG-C` không có quyền tự đổi bên phát hành.

- Hồ sơ nội bộ `CS-A:P-024` ánh xạ đã duyệt với `DV-B:SUB-816` bằng `MAP-P-011:v1`.
- Lượt `CS-A:ENC-052`, yêu cầu `CS-A:REQ-064` ánh xạ với `DV-B:ORD-910` bằng `MAP-R-018:v1`.
- Lần cung cấp dịch vụ quản trị `CS-A:OCC-064-1`, không tăng theo số lần truyền bản tin.
- Báo cáo `DV-B:REP-205`; phiên bản v1 và v2 dùng hiện vật trừu tượng, không chứa thông tin chuyên môn trong bài.
- Nhóm người xem được phép là `NHOM-NHAN-01`, quyền `AUTH-014:v3` còn hiệu lực tại các quyết định của **nhánh chính**.
- Nhân sự nhận tin `NV-NHAN-01`, quản trị nguồn `NV-NGUON-02`, quản trị định danh `NV-ID-03`, người duyệt công bố `NV-DUYET-04`. Đây là các vai trò giả lập, không phải người thật.

Tài chính ban đầu đã được duyệt cho đúng một lần cung cấp dịch vụ:

| Dữ kiện | Giá trị giả lập |
|---|---:|
| Phí phải thu gốc | 1.200.000 đồng |
| Trách nhiệm người sử dụng, ký hiệu NB | 400.000 đồng |
| Trách nhiệm bên bảo hiểm giả, ký hiệu BH | 800.000 đồng |
| Đã thực thu từ NB | 400.000 đồng |
| Đã thực thu từ BH | 300.000 đồng |
| Đã hoàn | 0 đồng |
| Nghĩa vụ với DV-B theo hợp đồng riêng | 900.000 đồng |
| Đã thực trả cho DV-B | 300.000 đồng |

Không lấy nghĩa vụ 900.000 đồng với DV-B cộng vào phí phải thu 1.200.000 đồng. Đó là hai quan hệ đối soát khác nhau của cùng ca giả.

### 14.2. Diễn tiến nhánh chính

| Mốc ngày D | Sự kiện giả lập | Xử lý mong đợi |
|---|---|---|
| 09:00 | Nhận `MSG-301`, lần chuyển `TX-301-01`, nói tới `REP-205:v1`, bên phát hành khai báo `DV-D` | Ghi `DA_NHAN`, mở `CASE-071` loại `SOURCE_ROLE`; chưa xác nhận nguồn và chưa công bố |
| 09:05 | Nhận lại cùng bản tin và nội dung, lần chuyển `TX-301-02` | Liên kết gửi lại vào lần nhận đầu và vụ việc; không tạo báo cáo hay phí mới |
| 09:20 | Trong bộ bằng chứng mô phỏng có văn bản xử lý bất đồng `EV-FAKE-021` và bản tin thay thế `MSG-302`; bản này khai báo đúng `DV-B`, tham chiếu sửa sai phần khai báo của bản tin trước | Người có thẩm quyền đối chiếu; giữ nguyên bản tin cũ. Không tự sửa `MSG-301` thành đã khai báo đúng |
| 09:30 | Quyết định nguồn của `MSG-302` được duyệt; ánh xạ chủ thể và yêu cầu khớp | Ghi nguồn được xác nhận trên bản nhận mới, liên kết cùng phiên bản nguồn v1 nếu bằng chứng chứng minh đó là cùng bản; giữ lịch sử sai khai báo |
| 09:40 | Đủ quyền và duyệt công bố hành chính cho `NHOM-NHAN-01` | Công bố đúng v1 qua chỉ mục nội bộ; ghi quyết định `PUB-081`; phản hồi nghiệp vụ giả chỉ nói trong phạm vi đã chấp nhận |
| 10:10 | Nhận `MSG-303` về `REP-205:v2`, có quan hệ thay thế v1 và bằng chứng nguồn phù hợp | Đánh giá v2 độc lập về nguồn, liên kết, quan hệ bản và quyền; chưa đổi bản hiện hành chỉ vì đã nhận |
| 10:25 | Người có thẩm quyền duyệt v2 và quyền vẫn hợp lệ | Ghi quyết định `PUB-082`, v2 là bản hiện hành theo phạm vi đã duyệt, v1 được lưu lịch sử và liên kết thay thế |
| 10:40 | Nhận `MSG-304` mới nhưng mang v1 đến muộn | Ghi sự kiện nhận, liên kết v1 lịch sử; không hạ v2 xuống v1, không thu phí lần nữa |

`MSG-302` trong dữ kiện là một bản tin thay thế phần khai báo trao đổi theo hợp đồng giả lập, không mặc nhiên là phiên bản v2 của báo cáo nguồn. Việc cùng là v1 chỉ được kết luận sau đối chiếu hiện vật và bằng chứng. Nếu dữ liệu không chứng minh điều ấy, giữ `VERSION_CONFLICT` và chưa công bố; không dùng tình huống mẫu để hợp thức hóa mọi trường hợp thực tế.

### 14.3. Điều kiện đóng CASE-071

Chủ sở hữu phải kiểm tra đủ:

1. Bản tin khai báo sai và bằng chứng liên quan vẫn còn tham chiếu, không bị sửa mất dấu.
2. Quyết định được duyệt chỉ rõ bên phát hành, vai trò trung gian và bản nhận được chấp nhận.
3. Cặp chủ thể và cặp yêu cầu đúng không gian cấp mã, đúng phiên bản ánh xạ.
4. Chỉ mục nội bộ trỏ đúng bản nguồn; quyết định công bố ghi đúng quyền và nhóm được xem.
5. Phản hồi giả lập được liên kết đúng bản tin; không có phản hồi ngầm nói v1 của `MSG-301` đã được chấp nhận trước khi giải quyết.
6. Không phát sinh yêu cầu, lần cung cấp dịch vụ, khoản phí hay giao dịch tiền trùng do các lần nhận.
7. Kết quả đọc lại sau thay đổi khớp quyết định đã duyệt; có người chịu trách nhiệm và thời điểm đóng.

Nếu một điều kiện không đạt, giữ vụ việc mở hoặc chuyển đúng loại công việc. Không đóng `SOURCE_ROLE` rồi bỏ quên `SUBJECT_MATCH` vừa phát hiện.

### 14.4. Đối soát nhánh chính sau khi nhận v2

| Đại lượng | Cách tính | Kết quả |
|---|---|---:|
| Phí phải thu | Không có điều chỉnh thương mại | 1.200.000 đồng |
| Tổng thực thu | 400.000 + 300.000 | 700.000 đồng |
| NB còn phải thu | 400.000 - 400.000 | 0 đồng |
| BH còn phải thu | 800.000 - 300.000 | 500.000 đồng |
| Phải trả DV-B còn lại | 900.000 - 300.000 | 600.000 đồng |
| Phí phát sinh vì gửi lại/đến muộn/v2 | Không có căn cứ dịch vụ mới | 0 đồng |

Không trừ công nợ DV-B vào công nợ BH để tạo một con số “đã xong”. Thu từ BH và trả DV-B có bên đối tác, chứng từ và nghĩa vụ riêng.

### 14.5. Ba nhánh ngoại lệ độc lập

**Nhánh A: Quyền công bố hết hiệu lực lúc 10:15.** Xuất phát từ nhánh chính ngay trước quyết định 10:25, quyền `AUTH-014:v3` đã hết hiệu lực, chưa có căn cứ thay thế. V2 vẫn có thể có nguồn hợp lệ nhưng không được công bố cho nhóm cũ chỉ nhờ quyền lúc nhận. Mở `PERMISSION_CHANGED`, hạn chế các hành động không còn quyền theo chính sách và giữ lịch sử tiếp nhận. Quyền truy cập v1 cũng phải được đánh giá theo chính sách hiện hành, không được hiểu rằng “v1 đã công bố nên luôn xem được”. Không tự sửa nguồn của v2 hoặc tạo phí mới.

**Nhánh B: Điều chỉnh thương mại độc lập.** Xuất phát từ bảng tài chính ban đầu, giả sử có quyết định giảm 200.000 đồng được duyệt vì lý do thương mại giả lập, không liên quan đến nội dung kết quả. Quyết định phân bổ giảm cho NB 80.000 đồng và BH 120.000 đồng; chưa có giảm trừ nghĩa vụ với DV-B. Sau đó có chứng từ hoàn thực tế cho NB 80.000 đồng. Các số phải là:

- Phí phải thu sau điều chỉnh: `1.200.000 - 200.000 = 1.000.000` đồng.
- Trách nhiệm NB: `400.000 - 80.000 = 320.000` đồng; thu ròng NB: `400.000 - 80.000 = 320.000` đồng; số dư NB bằng 0.
- Trách nhiệm BH: `800.000 - 120.000 = 680.000` đồng; BH đã trả 300.000 đồng, còn phải thu `680.000 - 300.000 = 380.000` đồng.
- Tổng tiền thu ròng: `320.000 + 300.000 = 620.000` đồng; cộng số còn phải thu 380.000 đồng bằng 1.000.000 đồng.
- Nghĩa vụ với DV-B vẫn là 900.000 đồng, đã trả 300.000 đồng, còn 600.000 đồng. Không tự giảm 200.000 đồng của DV-B.
- Không hoàn 120.000 đồng cho BH chỉ vì trách nhiệm BH giảm: sau giảm, số đã nhận từ BH vẫn thấp hơn số BH chịu trách nhiệm. Nếu chỉ có quyết định hoàn NB mà chưa có chứng từ hoàn, phải ghi “chờ hoàn 80.000”, chưa được tính là đã hoàn.

Nhánh B không cộng thêm vào nhánh A và không có ý nghĩa thay đổi quyền công bố. Mỗi nhánh là một kịch bản độc lập để đối chiếu.

**Nhánh C: Trùng lịch hẹn, không trùng yêu cầu.** Xuất phát từ nhánh chính, điều phối phát hiện `AP-041` và một lịch khác cùng liên quan đến lượt, rồi hủy lịch bị trùng. Chưa có quyết định hủy `REQ-064` hoặc nghĩa vụ với DV-B. Không từ chối bản kết quả chỉ vì nhìn thấy một lịch đã hủy; mở công việc đối chiếu yêu cầu nếu có bất đồng. Không hoàn tiền tự động từ sự kiện hủy lịch. Nếu sau đó có quyết định hủy dịch vụ hoặc điều chỉnh tài chính hợp lệ, xử lý qua luồng riêng với chứng từ và quyền tương ứng.

### 14.6. Sản phẩm đầu ra và lý do thiết kế

Sau mốc 10:40 của **nhánh chính**, bộ bản ghi nghiệm thu phải cho phép đọc lại trạng thái sau, không chỉ một nhãn “thành công”:

| Thành phần đầu ra | Giá trị/kết luận cần đọc lại | Bằng chứng đi kèm |
|---|---|---|
| Trách nhiệm nguồn của bản được chấp nhận | DV-B phát hành; TG-C truyền theo AG-FAKE-03:v2 | Quyết định nguồn cho MSG-302 và MSG-303; EV-FAKE-021 liên kết bất đồng ban đầu |
| Liên kết nghiệp vụ | P-024 ↔ SUB-816; REQ-064 ↔ ORD-910, đúng không gian cấp mã | MAP-P-011:v1 và MAP-R-018:v1, người duyệt và bối cảnh ENC-052 |
| Bản hiện hành | REP-205:v2 tại nguồn DV-B, đúng phạm vi NHOM-NHAN-01 | PUB-082, AUTH-014:v3 và quan hệ v2 thay thế v1 |
| Bản lịch sử và lần nhận | V1 còn tham chiếu PUB-081; MSG-301 sai khai báo và lần gửi lại vẫn có dấu vết; MSG-304 là bản v1 đến muộn | Liên kết bản tin/lần chuyển, bằng chứng giải quyết CASE-071, audit công bố và nhận muộn |
| Kết luận tài chính | Phí 1.200.000; thực thu 700.000; NB còn 0; BH còn 500.000; phải trả DV-B còn 600.000 đồng | Một OCC-064-1, khoản phí/chứng từ tương ứng; không tạo giao dịch mới do v2 hay gửi lại |

**Bốn điểm phân tích thiết kế và lý do chọn:**

1. **Giữ bản nhận và quyết định xác nhận nguồn thành hai bằng chứng riêng.** Nhờ đó có thể giải thích vì sao 09:00 đã nhận nhưng chưa công bố; người kiểm tra vẫn thấy khai báo DV-D ban đầu thay vì một lịch sử đã bị sửa cho đẹp.
2. **Tách bản tin sửa khai báo MSG-302 khỏi phiên bản báo cáo nguồn.** Đây vẫn có thể là v1 sau khi đối chiếu, nên không tạo v2 giả chỉ để khắc phục lỗi của bao tin. Nếu bằng chứng không đủ, quyết định phải chuyển sang bất đồng phiên bản thay vì khẳng định cùng bản.
3. **Dùng quan hệ thay thế đã duyệt làm căn cứ chọn bản hiện hành.** V2 không bị lùi khi MSG-304 mang v1 đến sau; phạm vi người xem còn được kiểm tra tại thời điểm hành động, nên quan hệ phiên bản không biến thành quyền vĩnh viễn.
4. **Liên kết tài chính qua một lần cung cấp dịch vụ, không qua số bản tin.** Các lần nhận có thể tăng mà nghĩa vụ thu/trả không tự tăng. Điều chỉnh thương mại ở nhánh B vẫn cần quyết định và chứng từ riêng, không bị lẫn vào việc công bố v2.

Bộ tiêu chí Given–When–Then sau là phần đầu ra đặc tả cho chính ca này; các AC tổng quát ở mục 17 bổ sung độ phủ:

| Mã | Given — điều kiện | When — sự kiện | Then — kết quả có thể kiểm chứng |
|---|---|---|---|
| CASE-AC-1 | AG-FAKE-03:v2 chỉ cho TG-C truyền bản DV-B phát hành; chưa có bằng chứng bổ sung | Nhận MSG-301 khai báo DV-D | Chỉ ghi nhận đã nhận, mở CASE-071 có chủ sở hữu; chưa công bố, không sửa bản nguồn và không tăng phí |
| CASE-AC-2 | MSG-301 đã được ghi nhận; nội dung và đích không đổi | Nhận TX-301-02 | Thêm dấu vết lần chuyển vào công việc đã có; không thêm lần dịch vụ, bản hiện hành hoặc khoản phí |
| CASE-AC-3 | V2 có quan hệ thay thế được xác nhận, liên kết đúng và quyền AUTH-014:v3 vẫn hợp lệ | NV-DUYET-04 duyệt ở 10:25 | PUB-082 trỏ đúng v2 trong phạm vi duyệt; v1 và PUB-081 vẫn truy vết được, số dư tài chính giữ theo bảng 14.4 |
| CASE-AC-4 | Ở nhánh A, v2 đã đủ bằng chứng nguồn/quan hệ bản nhưng quyền nhóm cũ hết hiệu lực từ 10:15 và không có căn cứ mới | Có yêu cầu công bố v2 hoặc mở lại v1 cho nhóm cũ | Không dùng quyền lịch sử để cho phép; mở/giữ PERMISSION_CHANGED và ghi kết quả quyền hiện hành, không sửa thứ tự phiên bản hay tự hoàn tiền |

Các hàng của nhánh A không được trộn vào kết quả tài chính hoặc kết quả quyền của nhánh chính. Nghiệm thu hoàn tất khi bản đọc lại, quyết định có thẩm quyền và các liên kết bằng chứng khớp nhau.

## 15. Các quyết định thiết kế BA cần ghi trong đặc tả

### 15.1. Đừng để giao diện che mất sự khác biệt quan trọng

Một màn hình danh sách nên giúp người được phép nhìn thấy: mã hồ sơ nhận, bên phát hành, bên truyền, báo cáo/phiên bản, trạng thái nguồn, liên kết, công bố, loại bất đồng và chủ sở hữu. Chỉ hiển thị phần cần thiết theo quyền. Không để một biểu tượng màu xanh duy nhất đại diện đồng thời cho nguồn đúng, hồ sơ đúng, quyền đủ và tiền đã thu.

Trong màn hình chi tiết, cần phân biệt:

- Giá trị nguồn khai báo với giá trị nội bộ đã đối chiếu.
- Bản hiện hành với bản lịch sử, bản đến muộn và bản còn bất đồng.
- Người tạo tài liệu với người tạo chỉ mục, người phê duyệt nguồn và người công bố.
- Quyền tại lúc nhận với quyền dùng cho hành động đang yêu cầu.
- Phí phải thu, trách nhiệm từng bên, số thực thu, số chờ hoàn và số đã hoàn.

Hành động có hậu quả như thay bản hiện hành, đổi liên kết hoặc mở lại công bố cần cho người có quyền thấy đúng đối tượng, phạm vi tác động và bằng chứng trước khi quyết định. Không cung cấp nút “bỏ qua tất cả lỗi” rồi không lưu lý do.

### 15.2. Hợp đồng dữ liệu và hợp đồng vận hành phải gặp nhau

Đặc tả trường có `issuer`, `version` nhưng không quy định ai giải quyết xung đột vẫn là đặc tả thiếu. Ngược lại, quy trình yêu cầu xác nhận nguồn nhưng không lưu bản nguồn và bằng chứng cũng không thể kiểm tra lại.

Với mỗi quyết định, BA nên trả lời: đầu vào nào → quy tắc nào → ai có quyền → đầu ra trạng thái nào → audit nào → phản hồi nào → hành vi khi thiếu dữ kiện. Phần tài chính cần thêm khoản phí/chứng từ nào bị ảnh hưởng và ai duyệt; không ngầm gắn vào thay đổi trạng thái kết quả.

### 15.3. Chỉ số vận hành không được đánh tráo ý nghĩa

| Chỉ số | Cách hiểu đúng | Cảnh báo |
|---|---|---|
| Số lần chuyển đã nhận | Đếm sự kiện vận chuyển | Không gọi là số báo cáo hoặc số dịch vụ |
| Số báo cáo nguồn duy nhất | Đếm theo không gian cấp mã + mã báo cáo | Không nhân theo số phiên bản |
| Số phiên bản đã nhận | Đếm bản nguồn riêng biệt đã xác định | Không đồng nghĩa số bản được công bố |
| Số vụ việc đang mở | Đếm công việc chưa đạt điều kiện đóng | Cần tách nguyên nhân và chủ sở hữu |
| Thời gian chờ theo công đoạn | Từ mốc quản trị rõ ràng đến mốc quyết định | Phân biệt thời gian chờ bằng chứng với thời gian tác nghiệp |
| Phí phải thu/tiền thực thu | Theo khoản phí và chứng từ riêng | Không dùng lượt tải hay số tệp làm doanh thu |

Chỉ số tốc độ không phải lý do bỏ qua quyền, liên kết hay bằng chứng nguồn. Các ngưỡng mục tiêu vận hành phải được đặt theo chính sách của dự án, không do bài học áp một mốc cho mọi tổ chức.

## 16. Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả nghiệp vụ | Cách sửa yêu cầu |
|---|---|---|
| Điền đơn vị gửi mạng vào cột “đơn vị phát hành” | Trộn vai trò vận chuyển với trách nhiệm nguồn, quy trách nhiệm phát hành sai bên | Tách vai trò, hồ sơ quan hệ và bằng chứng ủy nhiệm |
| Tin mọi thông tin có trong payload | Thông tin tự khai chưa được đối chiếu nên nguồn ngoài phạm vi có thể được chấp nhận | Giữ trạng thái chờ và quyết định xác nhận độc lập |
| Ghép bằng mã số không kèm nơi cấp | Hai nguồn có thể cấp cùng giá trị, gây ghép nhầm báo cáo hoặc hồ sơ | Dùng không gian cấp mã, loại đối tượng và ánh xạ có quyền |
| Dùng lịch hẹn để xác nhận yêu cầu | Lịch có thể trùng, hủy hoặc thay đổi độc lập, làm từ chối nhầm yêu cầu còn hiệu lực | Liên kết đúng yêu cầu hai phía và lần dịch vụ |
| Nhận bao tin là công bố luôn | Chưa kiểm tra nguồn, chủ thể, bản và quyền nên có thể công bố nhầm hồ sơ hoặc ngoài quyền | Tách trạng thái và điểm phê duyệt |
| Mỗi lần gửi lại tạo thêm bản hiện hành | Trộn sự kiện vận chuyển với đối tượng dữ liệu, làm nhân bản hiện hành và tác động xử lý | Giữ lần chuyển, đối chiếu bản tin và phiên bản, không lặp tác động |
| Bản đến sau được coi là bản mới nhất | Thứ tự giao nhận không phải thứ tự phiên bản, có thể đẩy bản cũ lên thay bản đang hiện hành | Dựa quan hệ nguồn và bằng chứng theo hợp đồng |
| Sửa chỉ mục rồi tăng phiên bản báo cáo nguồn | Cơ sở nhận không phải chủ sở hữu phiên bản nguồn, việc tăng bản giả làm sai chuỗi nguồn gốc | Quản lý phiên bản cục bộ riêng và lưu quan hệ |
| Xóa bản sai để không ai nhìn thấy lỗi | Mất dấu và không dựng lại được quyết định | Hạn chế sử dụng theo quyền, giữ lịch sử và bằng chứng |
| Một người tự sửa ánh xạ rồi tự duyệt mọi bước | Thiếu kiểm soát thay đổi có hậu quả, dễ công bố theo một ánh xạ sai chưa được duyệt độc lập | Tách đề xuất/phê duyệt theo thẩm quyền và mức rủi ro |
| Đóng bất đồng khi đã có ghi chú trả lời | Chưa chứng minh thay đổi đúng đối tượng, có thể để chỉ mục/quyền sai sau khi vụ việc đã đóng | Đọc lại trạng thái/liên kết/quyền sau thay đổi trước khi đóng |
| Nhân phí theo số tệp/bản tin | Không phản ánh dịch vụ thực sự và hợp đồng, dẫn đến phí trùng không có căn cứ | Tính phí theo căn cứ riêng, liên kết để đối soát |
| Giảm trách nhiệm BH là hoàn tiền BH | Có thể chưa từng nhận đủ tiền từ BH, hoàn máy móc sẽ tạo dòng tiền ra không đúng số dư | Tính số dư từ trách nhiệm sau điều chỉnh và tiền thực nhận |
| Nhận v2 là tự gửi lại cho mọi người từng thấy v1 | Quyền và phạm vi người nhận có thể đã đổi, tự gửi lại sẽ chia sẻ ngoài quyền hiện tại | Đánh giá lại quyền, ghi quyết định và hành động được phép |

## 17. Bộ tình huống kiểm tra chấp nhận nghiệp vụ

Các tình huống dùng bản ghi và quyền giả lập, không chạy trên hệ thống thật. Mỗi kết quả cần đối chiếu được cả trạng thái, liên kết, quyền, dấu vết và số lượng đối tượng; không chỉ nhìn thông báo trên giao diện.

| Mã | Đầu vào/điều kiện | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Nguồn/đích/ủy nhiệm/định danh/phiên bản/quyền đều khớp | Có quyết định nguồn và liên kết rõ; chỉ công bố khi đủ quyền/phê duyệt; lưu đúng bản |
| AC-02 | Cùng `MSG-301` gửi lại với cùng nội dung và lần chuyển mới | Có thêm dấu vết lần chuyển, không thêm lần dịch vụ, bản nguồn hay khoản phí |
| AC-03 | Cùng mã bản tin nhưng chủ thể khác | `MESSAGE_CONFLICT`, không ghép hồ sơ và không công bố tự động |
| AC-04 | Trung gian đúng nhưng bên phát hành không đúng thỏa thuận | `SOURCE_ROLE`/`SOURCE_SCOPE`, có chủ sở hữu; biên nhận không biến thành chấp nhận nghiệp vụ |
| AC-05 | Chỉ có tên giống nhau, không có ánh xạ chủ thể đủ bằng chứng | `SUBJECT_MATCH`, giữ vùng chờ; không tự tạo hợp nhất hồ sơ |
| AC-06 | Yêu cầu phía nguồn chưa được đối chiếu | `REQUEST_MATCH`, không tạo yêu cầu hồi tố để lấp chỗ trống |
| AC-07 | V2 thay v1 hợp lệ và được duyệt | Bản hiện hành đúng phạm vi chuyển sang v2; v1 còn lịch sử, quan hệ và quyết định cũ |
| AC-08 | V1 đến sau v2 đã công bố | Ghi bản đến muộn, không hạ bản hiện hành về v1 |
| AC-09 | Cùng mã phiên bản nhưng hiện vật khác | `VERSION_CONFLICT`, giữ tham chiếu hai lần nhận; không ghi đè |
| AC-10 | Quyền hết hiệu lực giữa lúc nhận và công bố | Không dùng quyền cũ để công bố; có công việc và quyết định theo chính sách quyền hiện hành |
| AC-11 | Nhân sự chỉ có quyền tài chính yêu cầu xem hiện vật | Quyết định từ chối theo quyền; chỉ cung cấp metadata tài chính cần thiết và có audit phù hợp |
| AC-12 | Phản hồi nhận bị gửi lại trong mô phỏng | Liên kết đúng bản tin, không thực hiện lại quyết định công bố hay thu tiền |
| AC-13 | Hủy một lịch trùng nhưng yêu cầu chưa hủy | Không tự hủy yêu cầu/hoàn tiền/từ chối nguồn; đối chiếu theo đối tượng đúng |
| AC-14 | Nhánh B đã duyệt giảm phí nhưng chưa có chứng từ hoàn NB | Trách nhiệm đã đổi; hoàn ở trạng thái chờ, chưa ghi giảm tiền thực thu |
| AC-15 | Nhánh B đã có chứng từ hoàn 80.000 đồng cho NB | Phí 1.000.000; thu ròng 620.000; BH còn 380.000; phải trả DV-B còn 600.000 |
| AC-16 | Người xử lý muốn đóng bất đồng nhưng chỉ mục vẫn trỏ nhầm bản | Không đóng; ghi kết quả đọc lại không đạt và tiếp tục xử lý đúng quyền |

Khi đánh giá một AC, cần xem tài khoản giả lập có đúng vai trò, hồ sơ chính sách có đúng bản, dữ kiện có được đặt lại giữa các nhánh độc lập và phép đếm có đúng loại đối tượng hay không. Một tình huống không đạt không cho phép sửa dữ kiện ngoài quyền để biến kết quả thành đạt.

## 18. Bài thực hành

### Bài tập 1: Vai trò nguồn và trạng thái

Một bản tin mới được ghi nhận qua `TG-C`. Payload nói tác giả là `DV-B`, bên phát hành là `DV-D`, đích là `CS-A`. Thỏa thuận giả lập chỉ cho `TG-C` chuyển bản do `DV-B` phát hành. Ánh xạ chủ thể và yêu cầu đều khớp. Chưa có bằng chứng bổ sung.

Yêu cầu: xác định điều gì đã biết/chưa biết; trục trạng thái nào có thể được ghi nhận; chọn loại bất đồng, chủ sở hữu và điều kiện được phép chuyển sang xem xét công bố. Giải thích vì sao không sửa bên phát hành thành `DV-B` ngay trong payload.

### Bài tập 2: Đếm đúng đối tượng

Dùng dữ kiện độc lập: `MSG-X1` mang `DV-B:REP-X:v1`, nhận hai lần chuyển; `MSG-X2` mang cùng bản v1, nhận một lần; `MSG-X3` mang v2 có quan hệ thay thế v1, nhận một lần. Mọi thông tin nguồn/định danh đều đã được đối chiếu, các bản được xác định không xung đột. Tất cả cùng thuộc đúng một yêu cầu và một lần cung cấp dịch vụ.

Yêu cầu: đếm số lần chuyển, bản tin nghiệp vụ, báo cáo nguồn, phiên bản nguồn và lần cung cấp dịch vụ. Xác định số nào có thể dùng làm số lượng tính phí theo chính sách ca giả. Nêu bước còn thiếu để v2 thành bản hiện hành.

### Bài tập 3: Phân biệt điều chỉnh với dòng tiền

Dữ kiện độc lập, đơn vị đồng: phí gốc 1.200.000; trách nhiệm NB 400.000, BH 800.000; đã thực thu NB 400.000 và BH 300.000; chưa hoàn khoản nào. Nghĩa vụ đã duyệt với DV-B là 900.000, đã trả 300.000 và chưa có giảm trừ riêng. Có quyết định giảm phí 200.000, chia giảm NB 80.000 và BH 120.000. Ban đầu **chưa hoàn tiền**; sau đó có chứng từ hoàn NB 80.000. Nghĩa vụ với DV-B không đổi. Đây là một ca tính riêng, không cộng số dư từ bài tập khác.

Yêu cầu: tính trách nhiệm từng bên sau giảm, khoản NB đang trả thừa/chờ hoàn trước chứng từ, thu ròng sau chứng từ, công nợ BH và công nợ DV-B. Chỉ ra vì sao không hoàn BH 120.000 đồng trong dữ kiện này. Không cộng nhánh ngoại lệ quyền hoặc hủy lịch vào bài toán.

### Bài tập 4: Tổng hợp quyết định khi bản đến muộn và quyền thay đổi

Dữ kiện độc lập: trong cùng một báo cáo nguồn đã xác định đúng định danh, v2 thay v1 theo quan hệ đã duyệt và đã được công bố có quyền. Sau đó quyền của nhóm xem hết hiệu lực theo chính sách giả lập, chưa có căn cứ thay thế. Một bản tin v1 đến muộn được nhận qua tuyến được phép; nguồn và liên kết đã khớp. Có đề nghị “đưa v1 lên lại vì đó là bản nhận gần nhất, quyền cũ cũng từng cho xem v1”. Không có quyết định dịch vụ mới hay thay đổi phí.

Yêu cầu: nêu hai lỗi suy luận độc lập; lập bảng ít nhất ba dòng tách quyết định phiên bản, quyền và phí, kèm đầu ra, vai trò xử lý và bằng chứng cần giữ. Viết một AC Given–When–Then cho yêu cầu mở v1 của nhóm đã hết quyền, nêu dữ kiện audit cần có. Không tự đặt lý do chuyên môn hoặc căn cứ pháp lý ngoài đề.

### Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi đã tự làm các bài tập</summary>

**Bài 1:** Đã biết có sự kiện nhận qua trung gian và các ánh xạ khớp theo dữ kiện, nhưng bên phát hành khai báo ngoài phạm vi thỏa thuận. Có thể ghi `DA_NHAN`; nguồn vẫn bất đồng và hồ sơ chưa được công bố. Mở `SOURCE_ROLE` hoặc loại phù hợp được đặc tả, giao chủ sở hữu quản trị nguồn. Cần bằng chứng và quyết định có thẩm quyền về đúng bản nhận, sau đó kiểm tra lại các điều kiện công bố. Sửa payload làm mất khai báo ban đầu và giả tạo chứng cứ; nếu có bản tin sửa khai báo hợp lệ thì giữ cả bản cũ, bản mới và quan hệ giữa chúng.

**Bài 2:** Có 4 lần chuyển, 3 bản tin nghiệp vụ, 1 báo cáo nguồn, 2 phiên bản và 1 lần cung cấp dịch vụ. Theo chính sách ca giả, không tính phí theo 4, 3 hoặc 2; phí gắn đúng một lần cung cấp dịch vụ đã có căn cứ. V2 còn cần đủ quyết định về quan hệ bản, quyền và phê duyệt công bố; việc đã đối chiếu nguồn/định danh chưa tự hoàn thành bước đó.

**Bài 3:** Phí sau giảm 1.000.000 đồng, NB chịu 320.000, BH chịu 680.000. Trước chứng từ hoàn, NB đã trả 400.000 nên đang giữ thừa/chờ hoàn 80.000, chưa được báo đã hoàn; tổng tiền thực nhận vẫn 700.000. Sau hoàn, thu ròng NB 320.000, BH 300.000, tổng 620.000; BH còn 380.000. DV-B còn phải trả 600.000. BH không có khoản đã trả vượt trách nhiệm sau giảm nên không có căn cứ hoàn 120.000 từ dữ kiện này.

**Bài 4:** Nhầm thứ tự nhận với thứ tự bản; nhầm quyền lịch sử với quyền cho hành động hiện tại. V1 đến muộn không tự thay v2, quyền cũ không tự cho phép xem lại. Giữ lịch sử quyết định v2 và lần nhận v1; áp dụng quyền hiện hành, ghi quyết định cho phép/từ chối/hạn chế đúng đối tượng, mục đích và bản chính sách. Không tự mở lại công bố chỉ để hàng đợi bớt việc.

| Quyết định | Đầu ra mong đợi | Vai trò xử lý và bằng chứng |
|---|---|---|
| Phiên bản | Giữ v2 là bản hiện hành theo quan hệ đã duyệt; v1 nhận muộn là lịch sử | Quản trị hồ sơ giữ quan hệ thay thế, mã lần nhận và quyết định công bố cũ |
| Quyền | Không cấp lại quyền xem v1 cho nhóm đã hết quyền; giữ hoặc mở công việc quyền theo chính sách | Quản trị quyền/người duyệt đúng thẩm quyền giữ bản chính sách, căn cứ hết hiệu lực và kết quả quyết định hiện tại |
| Phí | Không tạo khoản phí/hoàn tiền từ lần nhận muộn hoặc thay đổi quyền | Đối soát tài chính giữ tham chiếu lần dịch vụ và chứng từ hiện có; không tạo sự kiện tiền giả |

AC mẫu: **Given** nhóm đã hết quyền và không có căn cứ mới, v1 chỉ là bản đến muộn của báo cáo mà v2 đang hiện hành; **When** nhóm yêu cầu mở v1; **Then** hệ thống không cấp quyền bằng quyết định lịch sử, không đổi v2 thành v1 và không tạo phí mới. Audit ghi tác nhân, hành động yêu cầu, bản v1, nhóm/mục đích, thời điểm, chính sách áp dụng, kết quả từ chối/hạn chế và công việc liên quan; không chép payload vào log. Có thể phân công tên vai trò khác nếu thẩm quyền và các đầu ra không đổi.

</details>

## 19. Câu hỏi tự kiểm tra

1. Bên truyền và bên phát hành có thể là cùng tổ chức không? Nếu có, vì sao vẫn cần hai vai trò trong mô hình?
2. Vì sao hai báo cáo có cùng chuỗi mã nhưng do hai không gian cấp mã khác nhau không được tự khử trùng?
3. Dấu đối chiếu cho thấy hiện vật nhận lại không đổi có tự chứng minh nguồn phát hành đúng và người yêu cầu được xem không?
4. Sửa ánh xạ hoặc chỉ mục tại CS-A có làm tăng phiên bản báo cáo do DV-B quản trị không? Cần giữ lịch sử gì?
5. Vì sao nhiều bản ghi audit về một hành động từ các bên khác nhau không mặc nhiên là lỗi dữ liệu trùng cần xóa?
6. Vụ việc bất đồng nguồn đã đủ điều kiện đóng nhưng vẫn có tranh chấp phí: có thể coi cả hồ sơ đã tất toán hoặc ngừng xét quyền hiển thị không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Có thể kiêm vai trò, nhưng không được nhập nhằng trách nhiệm.** Mỗi vai trò có phạm vi và căn cứ ủy nhiệm khác nhau; ghi riêng giúp chứng minh tổ chức đang chịu trách nhiệm phát hành hay chỉ chuyển một bản cụ thể.
2. **Khóa phải gồm loại đối tượng, không gian cấp mã và giá trị.** Hai nơi có quyền cấp cùng chuỗi mã cho hai đối tượng khác nhau; bỏ nơi cấp sẽ liên kết sai chủ thể/yêu cầu và có thể công bố nhầm dữ liệu.
3. **Không.** Tính không đổi của hiện vật chỉ là một bằng chứng về tính toàn vẹn theo quy tắc đối chiếu; còn cần xác nhận nguồn, liên kết đúng đối tượng và quyết định quyền tại hành động đang yêu cầu. Các kiểm tra này không thay thế nhau.
4. **Không tự làm tăng phiên bản nguồn.** CS-A quản trị thay đổi cục bộ nên giữ ánh xạ/chỉ mục trước và sau, căn cứ, người đề xuất/người duyệt, thời điểm và liên kết đến đúng phiên bản DV-B; không sửa mất hiện vật nguồn để che lỗi cục bộ.
5. **Các bên có thể ghi các góc nhìn bổ trợ của cùng hoạt động.** Cần liên kết theo sự kiện/đối tượng rồi đối chiếu tác nhân, hành động và kết quả; xóa vì giống nhau có thể làm mất bằng chứng bàn giao hoặc quyết định quyền. Quyền đọc audit vẫn phải hạn chế.
6. **Không.** Đóng bất đồng nguồn chỉ xác nhận đạt các điều kiện của quyết định nguồn; tranh chấp phí có chủ sở hữu, căn cứ và trạng thái riêng. Quyền hiển thị vẫn phải được đánh giá theo chính sách dữ liệu hiện hành, còn tất toán cần chứng từ tiền và nghĩa vụ đúng, không suy từ trạng thái nguồn.

</details>

## 20. Checklist nghiệm thu và rà soát đặc tả

- [ ] Bên tạo, phát hành, truyền, nhận và lập chỉ mục được tách rõ; việc kiêm vai trò có bằng chứng.
- [ ] Có hồ sơ nguồn/ủy nhiệm, phạm vi, thời gian hiệu lực và người quản trị quan hệ.
- [ ] Khóa định danh có loại đối tượng, không gian cấp mã và giá trị; không ghép bằng tên tệp/họ tên.
- [ ] Hồ sơ, lịch, lượt, yêu cầu, lần dịch vụ, báo cáo, phiên bản, hiện vật và bản tin là các đối tượng riêng.
- [ ] Có ánh xạ chủ thể/yêu cầu hai phía, bằng chứng, người duyệt và phiên bản.
- [ ] Trạng thái vận chuyển, nguồn, liên kết, công bố và tài chính không bị gộp thành một dấu xác nhận.
- [ ] Phản hồi nhận khác phản hồi quyết định nghiệp vụ; phản hồi không tiết lộ dữ kiện ngoài quyền.
- [ ] Gửi lại, thông báo mới về cùng bản, bản mới và xung đột cùng mã có quy tắc khác nhau.
- [ ] Bản đến muộn không ghi đè bản hiện hành; thay thế/bổ sung/thu hồi giữ đủ quan hệ và lịch sử.
- [ ] Quyền được đánh giá ở thời điểm hành động; quyền nhận không tự là quyền xem/xuất/chia sẻ.
- [ ] Bất đồng có chủ sở hữu, điều kiện bàn giao, hạn theo chính sách và bằng chứng đóng.
- [ ] Đóng vụ việc có đọc lại trạng thái, liên kết, bản công bố và quyền sau thay đổi.
- [ ] Audit và nguồn gốc theo phiên bản đủ dựng lại quyết định, không chép payload nhạy cảm khắp nơi.
- [ ] Phí, phân bổ trách nhiệm, tiền thu/hoàn và công nợ nhà cung cấp có căn cứ riêng.
- [ ] Ca gửi lại/đính chính không sinh phí mới; giảm trách nhiệm không tự đồng nghĩa hoàn tiền.
- [ ] Tình huống luyện tập chỉ dùng bản ghi giả và payload trừu tượng, không có nội dung chuyên môn hay liên hệ thật.

## 21. Tài liệu tham khảo

Các nguồn chính thức dưới đây đã được mở đối chiếu khi soạn bài. Bài cố định tham chiếu **FHIR R4, phiên bản 4.0.1** để tránh trộn ý nghĩa trường giữa các phiên bản; không khẳng định đây là phiên bản mới nhất. Dùng chúng để hiểu ranh giới mô hình, không coi bài là một hồ sơ triển khai đã đạt chuẩn hay thay thế chính sách của tổ chức.

1. [HL7 FHIR R4 DocumentReference](https://hl7.org/fhir/R4/documentreference.html): phân biệt tài liệu với bản tham chiếu và các vai trò quản lý tài liệu; liên quan mục 2 và 4.
2. [HL7 FHIR R4 Messaging](https://hl7.org/fhir/R4/messaging.html): thỏa thuận trao đổi, phản hồi, định danh và bất đồng bộ; liên quan mục 3 và 8. Phải theo hồ sơ triển khai được duyệt nếu triển khai thực tế.
3. [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html): nguồn gốc gắn hoạt động, tác nhân và phiên bản; liên quan mục 9 và 12.
4. [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html): hoạt động cần thực hiện và theo dõi công việc; liên quan mục 10.
5. [HL7 FHIR R4 Security](https://hl7.org/fhir/R4/security.html): ranh giới giữa mô hình trao đổi với xác thực, quyền và chính sách; liên quan mục 11.
6. [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): mô hình sự kiện phục vụ audit; liên quan mục 12.
7. [HL7 FHIR R4 ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): ranh giới dữ liệu làm căn cứ phí với giao dịch tiền; liên quan mục 13.

Toàn bộ mã trạng thái nội bộ, số tiền, phân công vai trò, điều kiện phê duyệt và thỏa thuận trong bài là thiết kế học tập giả lập. Khi phân tích một dự án, cần đối chiếu quy định áp dụng và chính sách được tổ chức phê duyệt với vai trò chuyên trách. Không suy ra quy tắc quyền hoặc thanh toán từ nội dung một báo cáo, và không dùng bài này để đưa ra quyết định chuyên môn y tế.
