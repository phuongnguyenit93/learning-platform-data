# Từ chối hủy tự động chỉ định đã có kết quả hoặc đã thực hiện

> **Trọng tâm:** Khi đã có bằng chứng dịch vụ được thực hiện **hoặc** đã có kết quả được ghi nhận hợp lệ, hệ thống phải từ chối nhánh hủy tự động theo chính sách giả lập của bài. Yêu cầu của người dùng vẫn được ghi nhận và có đường chuyển rà soát phù hợp. Từ chối tự động không đồng nghĩa với bác bỏ mọi khiếu nại, cấm sửa sai hay chốt nghĩa vụ thanh toán.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt trạng thái của chỉ định, bằng chứng thực hiện, kết quả, yêu cầu hủy, hồ sơ rà soát và nghĩa vụ thanh toán trong một ca vận hành.
- Lập bảng quyết định dùng điều kiện **HOẶC**, tách từ chối có bằng chứng khỏi chờ xác minh do thiếu dữ liệu.
- Thiết kế điểm kiểm tra quyền, kiểm tra phiên bản và xử lý sự kiện đến muộn mà không ghi đè lịch sử.
- Đặc tả luồng rà soát, bản sửa kết quả có nguồn gốc và điều chỉnh phí độc lập bằng tiêu chí chấp nhận kiểm thử được.
- Tính nghĩa vụ từng bên, thu ròng và công nợ sau một quyết định tài chính giả lập, không suy ra tiền hoàn từ trạng thái chỉ định.

Bài học thuộc nghiệp vụ vận hành y tế, nối lịch tiếp nhận, lượt đến, chỉ định, thực hiện dịch vụ, kết quả và viện phí/bảo hiểm. Các khái niệm BA nền tảng như quy tắc nghiệp vụ, tiền điều kiện, ma trận quyền và tiêu chí chấp nhận được áp dụng vào miền này, không trình bày lại toàn bộ kiến thức BUSINESS_ANALYSIS.

Mọi mã hồ sơ, dịch vụ, người tham gia, thời điểm và số tiền dưới đây đều là **dữ liệu giả lập**. Bài không đánh giá nội dung kết quả, không hướng dẫn chẩn đoán hoặc điều trị, không khuyến nghị giữ hay hủy chỉ định dựa trên kết quả. Quyền hạn, ngưỡng kiểm soát và cách phân bổ phí là chính sách mô phỏng để học phân tích nghiệp vụ, không phải quy định chung cho mọi cơ sở hay mọi hợp đồng bảo hiểm.

## 1. Ba quyết định cần tách riêng

Một nhân viên tiếp nhận nhận được đề nghị: “Hủy chỉ định này giúp tôi”. Câu đề nghị đó chưa cho biết chính xác cần thay đổi đối tượng nào và ai có quyền quyết định. BA cần tách ít nhất ba quyết định:

1. **Có được thực hiện hủy bằng nhánh tự động không?** Hệ thống kiểm tra điều kiện và trả quyết định có mã lý do. Với phạm vi bài này, bằng chứng đã thực hiện hoặc đã có kết quả sẽ chặn nhánh đó.
2. **Có cần tiếp nhận yêu cầu rà soát không?** Người được phép gửi yêu cầu vẫn có thể đề nghị kiểm tra ghi nhận nhầm, tranh chấp thời điểm hoặc phí. Yêu cầu có người phụ trách và kết quả xử lý riêng. Tiếp nhận không có nghĩa đã chấp thuận hủy.
3. **Có cần điều chỉnh kết quả, liên kết dữ liệu hay viện phí không?** Mỗi việc đi qua luồng thẩm quyền tương ứng. Kết quả có bản sửa không tự sinh hoàn tiền; hoàn tiền không xóa bằng chứng thực hiện.

Ví dụ thông báo cho người có quyền xem trạng thái vận hành:

> “Không thể hủy tự động chỉ định ORD-SIM-011 vì đã có kết quả được ghi nhận. Chỉ định và các chứng từ liên quan chưa bị thay đổi. Bạn có thể gửi yêu cầu rà soát; việc điều chỉnh phí, nếu có, được xét riêng.”

Nếu người gọi không có quyền trên hồ sơ, trả thông báo từ chối truy cập phù hợp và không tiết lộ rằng hồ sơ có kết quả. Không đưa nội dung hoặc giá trị kết quả vào thông báo từ chối hủy.

## 2. Đúng đối tượng trước khi xét quy tắc

| Đối tượng | Vai trò trong tình huống | Sai sót cần tránh |
|---|---|---|
| Hồ sơ người bệnh | Định danh người liên quan, ví dụ PAT-SIM-011 | Xóa hoặc sửa hồ sơ để làm biến mất chỉ định |
| Lịch tiếp nhận | Khung hẹn dự kiến, ví dụ APT-SIM-011 | Hủy lịch rồi mặc định mọi dịch vụ trong lượt đều bị hủy |
| Lượt đến | Ngữ cảnh tiếp nhận thực tế, ví dụ ENC-SIM-011 | Đóng lượt rồi xóa toàn bộ dữ liệu phát sinh |
| Chỉ định dịch vụ | Yêu cầu cung cấp một dịch vụ cụ thể, ví dụ ORD-SIM-011 | Nhầm yêu cầu hủy với việc chỉ định đã chuyển sang trạng thái hủy |
| Bản ghi thực hiện | Bằng chứng ai đã ghi nhận công việc, thời điểm và đối tượng được thực hiện | Chỉ nhìn trạng thái tóm tắt của chỉ định |
| Kết quả | Đối tượng đầu ra và các phiên bản liên kết với chỉ định | Xóa bản kết quả để mở lại điều kiện hủy tự động |
| Dòng phí và phân bổ bên trả | Khoản phải thu, phần người bệnh, bảo hiểm và bên khác | Suy ra số tiền hoàn chỉ từ trạng thái chỉ định |
| Yêu cầu hủy/rà soát | Hồ sơ quyết định về đề nghị thay đổi | Đổi chỉ định sang “đã hủy” ngay khi nhận đề nghị |

FHIR R4 mô tả `ServiceRequest` là tài nguyên yêu cầu dịch vụ, phân biệt với các tài nguyên ghi nhận đầu ra/thực hiện; một `DiagnosticReport` có thể tham chiếu yêu cầu liên quan. Đây là tham chiếu để tách đối tượng, không phải nguồn quy định chính sách hủy trong bài. [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html), [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

Một phiếu có ba dòng chỉ định phải được đánh giá theo từng dòng và quan hệ phụ thuộc đã xác định. Không dùng kết quả của dòng A để kết luận dòng B đã thực hiện. Ngược lại, không hủy cả phiếu chỉ vì dòng B chưa có kết quả.

## 3. Các chiều trạng thái độc lập

Tên trạng thái sau là **nhãn mô hình nội bộ dùng trong bài**, không phải bộ mã FHIR bắt buộc.

| Chiều trạng thái | Ví dụ giá trị | Câu hỏi trả lời |
|---|---|---|
| Chỉ định | Đang hiệu lực, Hoàn tất, Đã hủy | Yêu cầu dịch vụ đang được quản lý thế nào? |
| Thực hiện | Chưa ghi nhận, Đang xử lý, Đã thực hiện, Cần xác minh | Có bằng chứng công việc đã xảy ra không? |
| Kết quả | Chưa có, Đã ghi nhận, Có bản sửa, Ghi nhận sai đang rà soát | Đầu ra đang có phiên bản và tình trạng gì? |
| Đề nghị hủy | Mới nhận, Đang kiểm tra, Từ chối tự động, Được hủy theo luồng khác | Đề nghị này đã được quyết định thế nào? |
| Rà soát | Chưa mở, Đang xử lý, Chờ bằng chứng, Đã kết luận | Ai đang chịu trách nhiệm xác minh? |
| Tài chính | Chưa lập phí, Đã lập phí, Đã thu một phần, Điều chỉnh đã duyệt | Tiền và nghĩa vụ bên trả đang ở đâu? |

Vì vậy, tổ hợp “chỉ định hoàn tất; đề nghị hủy tự động bị từ chối; rà soát đang mở; tài chính chưa điều chỉnh” là hợp lệ. Không gộp tất cả thành một trường `status` rồi làm mất trạng thái của từng đối tượng.

BA cần thống nhất “đã thực hiện” là mốc nghiệp vụ nào với đơn vị cung cấp dịch vụ. Bài giả định đó là sự kiện xác nhận thực hiện từ nguồn được ủy quyền, gắn đúng dòng chỉ định. Việc chỉ có lịch hẹn, mở màn hình công việc hoặc in phiếu không đủ để kết luận đã thực hiện. Trường hợp đang xử lý nhưng chưa xác định mốc cũng không mặc nhiên được hủy tự động; chuyển nhánh xác minh theo chính sách giả lập này.

## 4. Hợp đồng quy tắc từ chối tự động

### 4.1. Bằng chứng phải có nguồn và đúng liên kết

Hai điều kiện chặn chính:

- `hasPerformedEvidence`: tồn tại bằng chứng thực hiện được nguồn có thẩm quyền xác nhận, liên kết đúng chỉ định và đơn vị thực hiện.
- `hasRecordedResult`: tồn tại bản kết quả đã được nguồn có thẩm quyền ghi nhận gắn với chỉ định. Trong bài, bản kết quả sơ bộ đã được ghi nhận cũng chặn nhánh tự động; không đợi phát hành bản cuối. Một ô nhập nháp chưa gửi không tự được coi là bản kết quả đã ghi nhận.

Nếu một bằng chứng đang bị tranh chấp hoặc đã có ghi nhận sai được xác nhận, hệ thống phải đưa trường hợp đó vào luồng xác minh/sửa sai riêng. Không đơn giản biến bằng chứng thành `false` để lần gửi hủy kế tiếp lọt qua nhánh tự động. Bản gốc và quyết định xác minh vẫn có thể truy vết theo quyền.

Điều kiện từ chối có quan hệ **HOẶC**:

```text
Có bằng chứng đã thực hiện
HOẶC có kết quả đã ghi nhận
=> Từ chối hủy tự động.
```

Không yêu cầu cả hai cùng tồn tại. Dịch vụ có thể đã thực hiện nhưng chưa trả kết quả. Kết quả cũng có thể về trước khi trạng thái thực hiện trên hệ thống tiếp nhận được cập nhật.

### 4.2. Các bất biến cần giữ

- Đề nghị hủy không được xóa lịch sử chỉ định, bản ghi thực hiện, kết quả hoặc chứng từ.
- Từ chối tự động không đổi chỉ định thành “đã hủy”, không tự hoàn tiền, không tự thu thêm và không tự kết luận bảo hiểm phải trả.
- “Chưa nhìn thấy kết quả” không đồng nghĩa “chưa thực hiện”. Phải kiểm tra nguồn thực hiện và tình trạng đồng bộ.
- Khi chưa có bằng chứng hợp lệ đủ chặn mà nguồn dữ liệu chưa sẵn sàng hoặc chưa đồng bộ đủ, trả trạng thái chờ xác minh, không trả “đủ điều kiện hủy”. Nếu đã có một bằng chứng hợp lệ không bị tranh chấp thì vẫn từ chối tự động dù nguồn khác đang gián đoạn; khi tính đúng đắn của bằng chứng bị tranh chấp, đi luồng rà soát.
- Quyền gửi yêu cầu không bao gồm quyền duyệt sửa kết quả, quyền xem mọi dữ liệu hay quyền duyệt tài chính.
- Nội dung, giá trị hoặc diễn giải kết quả không tham gia biểu thức cho phép hủy tự động.
- Một lần từ chối không khóa vĩnh viễn quyền phản ánh. Cần có đường yêu cầu rà soát theo phân quyền, kèm mã theo dõi.

### 4.3. Bảng quyết định

Bảng áp dụng sau khi đã xác minh người gọi có quyền gửi yêu cầu trên đúng hồ sơ. Các dòng “có thực hiện/có kết quả” dùng bằng chứng hợp lệ, đúng liên kết, không bị tranh chấp. Dòng gửi lại mã chống trùng trả kết quả đã lưu cho đúng yêu cầu; khi dữ liệu thay đổi trong lần đánh giá mới, kiểm tra lại trước khi ghi quyết định cuối cùng.

| Dữ kiện lúc kiểm tra | Quyết định nhánh tự động | Tác động được phép ở bước này |
|---|---|---|
| Có thực hiện; chưa có kết quả | Từ chối: `PERFORMED_EVIDENCE` | Ghi quyết định và cung cấp đường rà soát |
| Có kết quả; trạng thái chỉ định còn “đang hiệu lực” | Từ chối: `RESULT_RECORDED` | Ghi bất nhất trạng thái để kiểm tra, không xóa kết quả |
| Có cả hai | Từ chối, lưu cả hai lý do | Một quyết định, không tạo hai lần hoàn tiền hay hai hồ sơ trùng |
| Kết quả có bản sửa | Từ chối nhánh tự động | Giữ liên kết các phiên bản; rà soát lỗi nếu có đề nghị |
| Có bằng chứng bị tranh chấp | Không tự hủy: `REVIEW_REQUIRED` | Tạo hoặc gắn yêu cầu vào hồ sơ xác minh |
| Chưa có bằng chứng; nguồn thực hiện bị gián đoạn | Chưa đủ cơ sở: `EVIDENCE_UNAVAILABLE` | Ghi chờ xác minh và đầu mối phụ trách |
| Có cập nhật phiên bản trong lúc xử lý | Không quyết định theo bản cũ: `STATE_CHANGED` | Đọc lại và kiểm tra từ đầu theo cơ chế kiểm soát xung đột |
| Chưa có bằng chứng; nguồn đầy đủ; quyền hợp lệ | Chỉ vượt qua bộ chặn của bài này | Tiếp tục các điều kiện hủy khác; chưa được báo đã hủy |
| Đã có yêu cầu cùng mã chống trùng | Trả kết quả đã ghi cho lần xử lý đó | Không phát sinh tác động lặp; lần đánh giá mới dùng yêu cầu mới có liên kết |

Không dùng `EVIDENCE_UNAVAILABLE` như một lời khẳng định đã thực hiện. Cần phân biệt “biết chắc bị chặn bởi bằng chứng” và “chưa thể đánh giá”.

## 5. Luồng xử lý và điểm cam kết

```mermaid
flowchart TD
    A["Nhận đề nghị và mã chống trùng"] --> B{"Đúng đối tượng và đủ quyền?"}
    B -- Không --> C["Từ chối truy cập; không lộ thông tin kết quả"]
    B -- Có --> D["Đọc chỉ định, bằng chứng, nguồn và phiên bản"]
    D --> E{"Bằng chứng hoặc liên kết bị tranh chấp?"}
    E -- Có --> F["Chờ xác minh hoặc rà soát; không tự hủy"]
    E -- Không --> G{"Có bằng chứng hợp lệ đã thực hiện hoặc có kết quả?"}
    G -- Có --> H["Từ chối hủy tự động; lưu mã lý do"]
    H --> I["Cho phép gửi yêu cầu rà soát theo quyền"]
    G -- Không --> M{"Nguồn đầy đủ và dữ liệu nhất quán?"}
    M -- Không --> F
    M -- Có --> J["Kiểm tra tiếp các điều kiện hủy khác"]
    J --> K{"Phiên bản và dữ kiện còn hợp lệ lúc cam kết?"}
    K -- Không --> D
    K -- Có --> L["Chuyển sang luồng hủy đủ điều kiện"]
```

Sơ đồ đánh giá bằng chứng hợp lệ đã biết trước khi kết luận thiếu dữ liệu: RES-SIM-011/v1 đã được xác minh là đủ chặn nhánh tự động, không cần chờ thông điệp thực hiện đến. Với yêu cầu gửi lại cùng mã chống trùng, sau kiểm tra quyền, trả quyết định đã lưu cho yêu cầu đó; đánh giá lại sau thay đổi dữ kiện phải có yêu cầu mới liên kết yêu cầu cũ.

Quy trình nghiệp vụ:

1. Xác định mã chỉ định và dòng dịch vụ, hồ sơ, lượt đến, cơ sở, người yêu cầu, lý do và kênh tiếp nhận. Không dùng họ tên đơn thuần để liên kết.
2. Kiểm tra quyền trước khi trả thông tin chi tiết. Ghi lần gửi vào nhật ký với dữ liệu tối thiểu cần thiết.
3. Thu thập trạng thái có phiên bản từ nguồn có thẩm quyền. Lưu mã bằng chứng, nguồn, thời điểm và tình trạng đồng bộ, không sao chép nội dung kết quả vào hồ sơ hủy nếu không cần thiết.
4. Đánh giá bảng quyết định. Ghi rõ phiên bản chính sách, tập lý do và mốc kiểm tra.
5. Nếu từ chối, giữ nguyên chỉ định và chứng từ; cung cấp mã quyết định cùng cách gửi rà soát phù hợp. Nếu người dùng chưa gửi rà soát, chỉ ghi nhận từ chối, không tự tạo hàng loạt việc không có chủ đích.
6. Nếu chưa bị bộ chặn này từ chối, chuyển sang các quy tắc còn lại. Lúc thực sự cam kết hủy phải kiểm tra lại trạng thái và có cơ chế phối hợp với nguồn thực hiện. Không dùng kết quả kiểm tra từ lúc mở màn hình.
7. Ghi nhật ký trước/sau cùng tác nhân và đối tượng. Nếu không ghi bền vững được quyết định/tác động theo thiết kế, không trả thành công giả; lần thử lại phải tra trạng thái đã lưu để tránh tác động kép.

**Điểm cam kết** là lúc hệ thống có thẩm quyền ghi bền vững một thay đổi nghiệp vụ. Nút “Gửi yêu cầu” chỉ là lúc nhận yêu cầu, không phải điểm cam kết hủy.

## 6. Thời điểm, sự kiện đến muộn và tranh chấp đồng thời

### 6.1. Không chỉ có một cột thời gian

| Mốc | Ý nghĩa | Không được suy ra |
|---|---|---|
| `occurredAt` | Thời điểm nghiệp vụ được nguồn khai báo đã xảy ra | Tự động đáng tin hơn mọi bằng chứng khác |
| `recordedAt` | Thời điểm nguồn ghi nhận sự kiện | Bằng thời điểm công việc thực tế xảy ra |
| `receivedAt` | Thời điểm nền tảng nhận thông điệp | Thông điệp đến sau là sự việc xảy ra sau |
| `evaluatedAt` | Thời điểm đánh giá yêu cầu hủy | Đã cam kết đổi trạng thái |
| `committedAt` | Thời điểm quyết định/thay đổi được lưu bền vững | Có quyền viết lại sự kiện trước đó |

Các mốc cần múi giờ hoặc độ lệch UTC, độ chính xác thống nhất, nguồn đồng hồ và mã sự kiện. Thời gian trên trình duyệt người dùng không phải nguồn duy nhất để giải quyết tranh chấp. Thứ tự xử lý còn cần phiên bản, số thứ tự sự kiện từ nguồn nếu có, quan hệ nhân quả và bằng chứng có thể kiểm tra.

### 6.2. Kiểm tra lại khi ghi

Giả sử nhân viên đọc chỉ định phiên bản 7, chưa có bằng chứng. Trước khi yêu cầu hủy được ghi, nguồn thực hiện cập nhật phiên bản 8. Yêu cầu theo phiên bản 7 không được ghi đè phiên bản 8. Hệ thống phải phát hiện thay đổi và đánh giá lại, thay vì cho rằng người bấm trước luôn thắng.

Trong tích hợp FHIR có hỗ trợ cập nhật nhận biết phiên bản, `ETag` và `If-Match` là cơ chế chống ghi đè phiên bản cũ; bản không khớp có thể nhận `412 Precondition Failed`. Cơ chế này không tự bảo đảm tính nhất quán giữa nhiều hệ thống hoặc nhiều tài nguyên. [HL7 FHIR R4: Managing Resource Contention](https://hl7.org/fhir/R4/http.html#concurrency).

Nếu bằng chứng thực hiện nằm ở hệ thống khác, kiểm tra phiên bản riêng chỉ định là chưa đủ. BA phải yêu cầu quy trình xác nhận khả năng hủy với nguồn có thẩm quyền, hoặc hàng chờ tuần tự/điểm điều phối tương đương. Khi chưa thể xác nhận, trạng thái là đang xử lý/chờ xác minh, không báo “đã hủy”. Chi tiết kỹ thuật do thiết kế hệ thống lựa chọn nhưng bất biến nghiệp vụ phải được kiểm chứng ở cả hai phía.

### 6.3. Sự kiện đến muộn sau một quyết định đã lưu

Nếu nguồn gửi muộn bằng chứng cho thấy công việc có thể đã xảy ra trước khi quyết định hủy được cam kết:

- Giữ bản gốc của quyết định hủy và sự kiện mới; không xóa bên nào để hợp thức hóa màn hình.
- Gắn cờ xung đột, mở đầu việc xác minh với đơn vị nguồn và người được ủy quyền giải quyết trạng thái.
- Không tự sửa giờ để tạo thứ tự mong muốn; lưu cả thời điểm khai báo và thời điểm nhận.
- Tạm ngăn các bước tự động chưa cam kết có nguy cơ nhân đôi hoàn/thu theo chính sách xử lý xung đột. Những khoản đã thực sự chi không được giả vờ “chưa chi”.
- Người có thẩm quyền kết luận dữ liệu nào cần sửa và ghi quyết định mới có liên kết quyết định cũ. Nếu tiền đã được xử lý, đưa sang điều chỉnh/đối soát riêng.

Nếu sự kiện thể hiện công việc xảy ra sau khi hủy đã được xác nhận, đó vẫn là ngoại lệ cần điều tra trình tự và quyền, không tự động đảo quyết định cũ chỉ vì thông điệp đến sau. Bài không đưa ra chỉ dẫn tiếp tục hay dừng cung cấp dịch vụ; việc đó nằm ngoài quy tắc hủy hành chính đang phân tích.

## 7. Thẩm quyền rà soát không phải nút bỏ qua kiểm soát

| Vai trò giả lập | Có thể làm | Không được mặc định làm |
|---|---|---|
| Tiếp nhận | Gửi đề nghị, xem lý do vận hành theo quyền, chuyển rà soát | Xóa kết quả hoặc tự chốt hoàn tiền |
| Đơn vị thực hiện được phân công | Xác minh bằng chứng, xác nhận liên kết và mốc ghi nhận | Sửa chứng từ thu hay xóa quyết định hủy |
| Người quản lý dữ liệu kết quả được ủy quyền | Xử lý bản sửa/ghi nhận sai theo luồng phê duyệt | Bỏ lịch sử phiên bản hoặc quyết định phí thay tài chính |
| Người duyệt ngoại lệ nghiệp vụ | Kết luận phạm vi điều chỉnh trạng thái với bằng chứng, lý do và thẩm quyền rõ ràng | Dùng ngoại lệ để làm biến mất việc đã xảy ra |
| Tài chính và đầu mối bảo hiểm | Kiểm tra phân bổ, duyệt điều chỉnh theo hạn mức, đối soát khoản đã thu/đã gửi | Kết luận tính đúng sai của nội dung kết quả |
| Kiểm soát viên | Xem dấu vết được cấp quyền, đối chiếu quyết định | Sửa dữ liệu gốc chỉ vì có quyền xem nhật ký |

Quyền cần giới hạn theo cơ sở, nhiệm vụ, hồ sơ và hành động. Với thay đổi nhạy cảm, chính sách giả lập yêu cầu người đề nghị và người duyệt độc lập. Không cung cấp một quyền chung “admin” cho phép xóa thực hiện, kết quả và phí trong cùng một thao tác không kiểm soát.

Hồ sơ rà soát phải chỉ rõ: đối tượng tranh chấp, điều đang yêu cầu kiểm tra, bằng chứng được tham chiếu, người phụ trách, trạng thái xử lý và kết luận. Nếu thực tế đã cung cấp dịch vụ đúng đối tượng nhưng người yêu cầu tranh chấp phí, kết luận phù hợp có thể chỉ thuộc tài chính; không cần biến lịch sử thành “chưa thực hiện”. Nếu xác nhận liên kết nhầm, việc sửa liên kết phải giữ dấu vết và được phê duyệt; không ghép/xóa hồ sơ người bệnh tự động.

## 8. Sửa kết quả và điều chỉnh phí là hai luồng khác nhau

### 8.1. Bản sửa kết quả

Trong mô hình giả lập, RES-SIM-011/v1 đã phát hành. Sau rà soát, người có thẩm quyền duyệt RES-SIM-011/v2, ghi rõ v2 sửa v1 và lý do nghiệp vụ ở mức cần thiết. Màn hình phân biệt phiên bản hiện hành với bản lịch sử; việc phân phối bản sửa tới bên được phép nhận được theo dõi riêng. Người không có quyền không được truy cập bản cũ chỉ vì biết mã phiên bản.

Không có bước “xóa v1 để coi chưa từng có kết quả” hay “hủy chỉ định để tạo kết quả mới sạch lịch sử”. Ghi nhận sai và sửa liên kết cũng cần đầu mối chịu trách nhiệm, nguồn gốc và dấu vết tương tự. Bản sửa không tự chứng minh dịch vụ chưa được thực hiện.

FHIR R4 `Provenance` mô tả hoạt động, tác nhân và các thực thể liên quan tới việc tạo hoặc sửa một phiên bản tài nguyên. `AuditEvent` phục vụ ghi nhận sự kiện để kiểm toán. Có thể tham khảo hai mô hình để phân biệt nguồn gốc bản sửa với nhật ký ai đã gửi/duyệt/truy cập; không coi một dòng nhật ký là vật thay thế cho phiên bản kết quả. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html), [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

### 8.2. Viện phí, bảo hiểm và tiền thực nhận

Cần tách ba số: **nghĩa vụ sau phê duyệt**, **tiền đã thực thu/hoàn**, **công nợ còn lại**. Không suy ra bảo hiểm đã thanh toán chỉ từ việc có tỷ lệ phân bổ.

Ví dụ chính sách mô phỏng ban đầu của dòng dịch vụ:

| Khoản | Người bệnh | Bảo hiểm | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ ban đầu | 200.000 | 400.000 | 600.000 |
| Đã thu | 200.000 | 150.000 | 350.000 |
| Còn phải thu | 0 | 250.000 | 250.000 |

Đơn vị tiền: VND. Sau một quyết định tài chính độc lập đã phê duyệt, giả sử tổng phí giảm 100.000 VND: giảm phần người bệnh 40.000 VND và phần bảo hiểm 60.000 VND. Dữ kiện này là quyết định giả lập, không suy ra từ kết quả hoặc từ lần hủy bị từ chối.

| Khoản sau điều chỉnh và hoàn tiền thành công | Người bệnh | Bảo hiểm | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ mới | 160.000 | 340.000 | 500.000 |
| Thu ròng: thu trừ hoàn đã thực hiện | 160.000 | 150.000 | 310.000 |
| Công nợ còn lại | 0 | 190.000 | 190.000 |

Đối chiếu: 500.000 = 310.000 + 190.000. Khoản giảm nghĩa vụ bảo hiểm 60.000 VND giảm công nợ từ 250.000 xuống 190.000 VND, không tạo khoản hoàn bảo hiểm vì khoản thực thu 150.000 VND vẫn nhỏ hơn nghĩa vụ mới 340.000 VND. Người bệnh được hoàn 40.000 VND chỉ khi lệnh hoàn đã thực hiện thành công; ở trạng thái chờ hoàn phải ghi khoản phải trả lại, chưa được ghi thu ròng là 160.000 VND.

Nếu hồ sơ đã gửi bên chi trả, cần theo dõi bản điều chỉnh và phản hồi theo quy trình của các bên. Không ghi “bảo hiểm đã chấp thuận” chỉ vì cơ sở đã duyệt nội bộ. Trong ví dụ này không có bên trả thứ ba; tình huống có nhà tài trợ hoặc đơn vị sử dụng lao động phải có dòng phân bổ riêng, không gộp phần đó vào người bệnh.

## 9. Ví dụ hoàn chỉnh: kết quả đã có nhưng trạng thái chưa kịp đồng bộ

### 9.1. Dữ kiện

Tại cơ sở giả lập CS-SIM-A, hồ sơ PAT-SIM-011 có lịch APT-SIM-011 và lượt ENC-SIM-011. Chỉ định ORD-SIM-011 cho dịch vụ mô phỏng DV-SIM-X liên kết đúng lượt. Nội dung và giá trị kết quả không được đưa vào bài.

Tất cả mốc dưới đây cùng ngày giả lập 2030-04-12, múi giờ `+07:00`:

| Thời điểm | Sự kiện |
|---|---|
| 08:50 | Tạo chỉ định; phí/phân bổ ban đầu đúng bảng tại mục 8.2 |
| 09:05 | Đơn vị thực hiện ghi nhận công việc đã thực hiện, mã sự kiện EVT-SIM-501 |
| 09:06 | Nguồn lưu sự kiện, nhưng thông điệp đồng bộ bị chậm |
| 09:10 | Nền tảng nhận kết quả đã ghi nhận RES-SIM-011/v1, liên kết ORD-SIM-011 |
| 09:11 | Tiếp nhận gửi yêu cầu hủy CR-SIM-011 vì muốn kiểm tra một phản ánh hành chính |
| 09:11:02 | Bộ kiểm tra thấy kết quả, từ chối nhánh tự động; chỉ định trên màn hình vẫn có thể đang “đang hiệu lực” |
| 09:13 | Nền tảng nhận EVT-SIM-501; lưu `occurredAt=09:05`, `recordedAt=09:06`, `receivedAt=09:13` |
| 09:15 | Tiếp nhận gửi yêu cầu rà soát RV-SIM-011, liên kết quyết định từ chối |

### 9.2. Diễn giải đúng

Ở 09:11:02, chỉ riêng bằng chứng kết quả đã đủ chặn nhánh tự động. Không chờ EVT-SIM-501 về rồi mới bảo vệ lịch sử. Thông điệp đến 09:13 củng cố dữ kiện thực hiện nhưng không làm phát sinh một lần thu hay hoàn mới.

Người phụ trách rà soát kiểm tra đúng hồ sơ, lượt, chỉ định, nguồn và quyền. Giả sử kết luận ghi nhận một lỗi hành chính trong bản kết quả: người được ủy quyền duyệt v2 sửa v1, giữ liên kết phiên bản. Việc xử lý này không kết luận chất lượng hay ý nghĩa của nội dung kết quả trong bài.

Tài chính chỉ điều chỉnh nếu có quyết định tài chính riêng. Khi giả sử quyết định tại mục 8.2 được duyệt và khoản hoàn 40.000 VND thành công, tổng phí còn 500.000 VND, thu ròng 310.000 VND, công nợ bảo hiểm 190.000 VND. Chỉ định không bị nhánh tự động biến thành “đã hủy” để làm tiền cân.

### 9.3. Sản phẩm đầu ra và tiêu chí chấp nhận

Bộ hồ sơ đầu ra sau khi hoàn thành các nhánh giả lập ở mục 9.2:

| Đối tượng | Đầu ra phải đối chiếu được |
|---|---|
| CR-SIM-011 | Từ chối hủy tự động lúc 09:11:02 với `RESULT_RECORDED`, tham chiếu RES-SIM-011/v1; mẫu bản ghi tại mục 10 |
| ORD-SIM-011 | Không đổi sang “đã hủy” do CR-SIM-011; giữ hồ sơ, lượt và dòng phí liên quan |
| EVT-SIM-501 | Một sự kiện nghiệp vụ với ba mốc 09:05, 09:06, 09:13; ghi riêng dấu vết nhận lại nếu nguồn gửi trùng |
| RV-SIM-011 | Kết luận đã xử lý lỗi hành chính bằng bản sửa được duyệt, liên kết CR-SIM-011 và quyết định sửa; không ghi là đã chấp thuận hủy |
| RES-SIM-011 | v2 là bản hiện hành được duyệt và liên kết v1; v1 vẫn truy vết theo quyền, bên nhận bản sửa được theo dõi |
| Điều chỉnh phí và hoàn | Có quyết định tài chính độc lập, mã giao dịch hoàn thành công 40.000 VND; nghĩa vụ mới 500.000 VND = thu ròng 310.000 VND + công nợ 190.000 VND |

Các tiêu chí sau dùng cấu trúc **Cho trước – Khi – Thì**; không đọc hoặc diễn giải nội dung kết quả để quyết định:

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| AC-01 | Người gọi có quyền trên ORD-SIM-011 | Gửi CR-SIM-011 | Đối chiếu đúng chỉ định, lượt, bằng chứng và dòng phí; không lấy lịch hẹn làm khóa thay thế |
| AC-02 | Chỉ có RES-SIM-011/v1 hợp lệ trên nền tảng | Đánh giá hủy lúc 09:11:02 | Lưu `RESULT_RECORDED`; không đổi trạng thái chỉ định, không tạo thu/hoàn |
| AC-03 | EVT-SIM-501 đến 09:13 | Nguồn gửi lại cùng mã sự kiện | Giữ ba mốc gốc, không thêm một lần thực hiện và không sửa bằng chứng đã dùng tại 09:11:02 |
| AC-04 | CR-SIM-011 đã bị từ chối | Người có quyền mở RV-SIM-011 | Hồ sơ rà soát có người phụ trách và trạng thái riêng; CR-SIM-011 không thành “đã hủy” |
| AC-05 | Quyết định sửa hành chính đã được duyệt | Công bố RES-SIM-011/v2 | Giữ liên kết v1, tác nhân, lý do và quyền xem lịch sử; không tự điều chỉnh phí |
| AC-06 | Điều chỉnh tài chính riêng đã được duyệt | Hoàn 40.000 VND được xác nhận thành công | Chỉ ghi một khoản hoàn; thu ròng 310.000 VND và công nợ bảo hiểm 190.000 VND; phản hồi trễ cần đối soát trước lệnh mới |
| AC-07 | Quyết định, rà soát và bản sửa đã lưu | Kiểm soát viên được cấp quyền đối chiếu | Truy vết được tác nhân, nguồn, phiên bản, mã quyết định và các liên kết; log hủy không chứa nội dung kết quả |

### 9.4. Vì sao chọn thiết kế này?

1. **Tách đề nghị khỏi trạng thái chỉ định:** CR-SIM-011 ghi việc đã từ chối, còn RV-SIM-011 cho phép giải quyết phản ánh. Cách tách này giữ được quyền rà soát mà không biến tiếp nhận phản ánh thành phê duyệt hủy.
2. **Dùng HOẶC và bằng chứng có nguồn:** kết quả có thể đến trước thông điệp thực hiện, nên một bằng chứng hợp lệ đã đủ chặn. Đòi đồng thời cả hai sẽ tạo khoảng trống cho yêu cầu hủy đi qua khi đồng bộ chậm.
3. **Giữ bằng chứng theo thời điểm quyết định:** bản ghi 09:11:02 chỉ tham chiếu v1 đã biết lúc đó. EVT-SIM-501 nhận 09:13 được liên kết bổ sung, không viết lại quá khứ; nhờ vậy có thể giải thích quyết định bằng đúng dữ kiện sẵn có.
4. **Tách bản sửa và dòng tiền:** v2 sửa lỗi hành chính trong chuỗi kết quả, còn khoản giảm và hoàn dựa trên phê duyệt tài chính độc lập. Cách này tránh xóa lịch sử để làm số tiền cân hoặc hoàn phần bảo hiểm chưa từng thu.

### 9.5. Nhánh ngoại lệ cần thử riêng

**Nguồn kết quả mất kết nối, chưa có EVT-SIM-501:** nếu cũng chưa có bản kết quả hợp lệ khả dụng thì trả `EVIDENCE_UNAVAILABLE`, chuyển xác minh, không giả định an toàn để hủy. Nếu RES-SIM-011/v1 hợp lệ đã được lưu như ca chính thì vẫn từ chối với `RESULT_RECORDED`; mất kết nối không xóa bằng chứng đã biết.

**Nhân viên chỉ có quyền xem lịch:** chặn truy cập chỉ định; không tiết lộ tình trạng kết quả hoặc nghĩa vụ tài chính.

**Nguồn kết quả liên kết nhầm ORD-SIM-012:** mở rà soát liên kết với người có thẩm quyền. Không tự chuyển kết quả sang hồ sơ khác, không hợp nhất hồ sơ người bệnh và không tự xét hủy lại sau khi người dùng xóa liên kết trên giao diện.

**Đã có quyết định hủy từ trước rồi sự kiện thực hiện mới đến:** dùng luồng xung đột tại mục 6.3, không áp dụng ngược bảng từ chối để xóa quyết định quá khứ.

**Hoàn tiền không rõ thành công hay chưa:** giữ trạng thái cần đối soát với mã giao dịch, không gửi lại lệnh hoàn bằng mã mới chỉ vì hết thời gian chờ.

## 10. Dữ liệu cần giữ cho một quyết định có thể kiểm tra

Ví dụ dữ liệu tối thiểu ở mức phân tích, không phải hợp đồng API hoặc tài nguyên FHIR hoàn chỉnh:

```json
{
  "cancelRequestId": "CR-SIM-011",
  "orderId": "ORD-SIM-011",
  "encounterId": "ENC-SIM-011",
  "requesterRole": "RECEPTION_ASSIGNED",
  "evaluatedAt": "2030-04-12T09:11:02+07:00",
  "policyVersion": "SIM-CANCEL-1",
  "decision": "AUTO_CANCEL_DENIED",
  "reasonCodes": ["RESULT_RECORDED"],
  "evidenceRefs": ["RES-SIM-011/v1"],
  "orderChanged": false,
  "financialActionCreated": false
}
```

Tùy kiến trúc, dữ liệu bổ sung gồm mã người yêu cầu, cơ sở, phiên bản chỉ định đã đọc, tình trạng đồng bộ, mã chống trùng, mã tương quan, thời điểm cam kết và nhật ký kiểm soát quyền. Tham chiếu bằng chứng vẫn là dữ liệu nhạy cảm, cần giới hạn người đọc; đường dẫn hoặc mã phiên bản không tự cấp quyền truy cập.

Khi có bản sửa hoặc quyết định rà soát mới, thêm bản ghi có liên kết tới quyết định cũ. Không sửa âm thầm `evidenceRefs` của quyết định 09:11:02 để giả vờ lúc đó hệ thống đã biết sự kiện thực hiện đến 09:13. Báo cáo có thể hiển thị hiểu biết hiện tại bên cạnh bằng chứng đã dùng lúc ra quyết định.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa trong đặc tả |
|---|---|---|
| Dùng điều kiện “đã thực hiện VÀ đã có kết quả” | Cho hủy khi chỉ một loại bằng chứng xuất hiện | Dùng HOẶC và có tình huống kiểm thử độc lập |
| Khóa nút hủy nhưng API vẫn cho hủy | Bỏ qua giao diện là vượt kiểm soát | Đặt quy tắc ở điểm xử lý có thẩm quyền, kiểm tra lại khi cam kết |
| Chỉ đọc trạng thái trên màn hình tiếp nhận | Bỏ sót kết quả/sự kiện đến từ nguồn khác | Xác định nguồn, mức đầy đủ và phiên bản bằng chứng |
| Cấm luôn mọi yêu cầu sau lần từ chối | Không còn đường kiểm tra sai sót | Tách hồ sơ rà soát, giao người phụ trách theo quyền |
| Cho quyền xem nhật ký thành quyền sửa dữ liệu | Sửa lịch sử không đúng trách nhiệm | Ma trận quyền theo hành động và phạm vi |
| Xóa kết quả lỗi để cho phép hủy | Mất nguồn gốc, không biết bên nào đã nhận bản cũ | Luồng sửa sai có bản cũ, bản mới và quyết định phê duyệt |
| Sắp xếp theo giờ nhận thông điệp | Diễn giải sai trình tự thực hiện/hủy | Giữ thời gian nghiệp vụ, ghi nhận, nhận và cam kết riêng |
| Hủy hành chính đồng thời tự hoàn toàn bộ tiền | Sai phần bảo hiểm và công nợ | Luồng tài chính độc lập, đối chiếu nghĩa vụ với khoản thực thu |
| Log kèm toàn bộ kết quả để “đủ bằng chứng” | Mở rộng người được thấy dữ liệu nhạy cảm | Dùng mã tham chiếu và kiểm soát truy cập |

## Bài thực hành

Các ca sau độc lập, không cộng phí hay số phiên bản với tình huống xuyên suốt. Dùng đúng chính sách giả lập của bài.

1. ORD-EX-A đã có bằng chứng thực hiện từ nguồn hợp lệ, chưa có kết quả. Người gửi đủ quyền. Hãy nêu quyết định, mã lý do và các đối tượng phải giữ nguyên.
2. ORD-EX-B chưa có bằng chứng trên nền tảng nhưng nguồn thực hiện đang mất kết nối. Hãy phân biệt quyết định “bị chặn vì đã thực hiện” với “chưa đủ dữ kiện”, kèm cách người dùng tiếp tục phản ánh.
3. ORD-EX-C được đọc ở phiên bản 12. Trong lúc kiểm tra, nguồn ghi nhận kết quả và có bản cập nhật 13. Hãy xác định điểm kiểm tra lại và thông tin không được ghi đè.
4. Với ORD-EX-D, nghĩa vụ giả lập ban đầu 800.000 VND gồm người bệnh 300.000 VND và bảo hiểm 500.000 VND; đã thu tương ứng 300.000 và 200.000 VND. Một quyết định tài chính riêng giảm phần người bệnh 50.000 VND, phần bảo hiểm 100.000 VND. Khoản hoàn cho người bệnh đã thành công. Tính nghĩa vụ mới từng bên, thu ròng, công nợ và giải thích vì sao không hoàn 100.000 VND cho bảo hiểm trong dữ kiện này.
5. ORD-EX-E đã hủy được xác nhận lúc 10:04. Lúc 10:08 nhận sự kiện có `occurredAt=10:02`, `recordedAt=10:03` từ nguồn thực hiện. Hãy lập danh sách dữ kiện cần xác minh, vai trò có thẩm quyền và cách giữ lịch sử hai bên, không đưa kết luận dựa riêng vào giờ nhận.

Với mỗi ca, viết: đối tượng chịu tác động, dữ kiện đã biết/chưa biết, điều kiện từ chối hoặc chờ xác minh, quyền cần kiểm tra, đường rà soát, tác động tài chính được phép và bằng chứng cần lưu. Không dùng nội dung kết quả để quyết định.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **ORD-EX-A:** Từ chối tự động với `PERFORMED_EVIDENCE` vì chỉ bằng chứng thực hiện hợp lệ đã đủ điều kiện HOẶC. Giữ chỉ định, hồ sơ, lượt, bản ghi thực hiện và chứng từ; không tạo thu/hoàn. Kiểm tra quyền theo cơ sở và chỉ định, lưu nguồn, mã sự kiện, phiên bản, tác nhân, chính sách và quyết định. Người gửi có thể mở rà soát theo quyền với đầu mối xác minh thực hiện; chưa có kết quả không làm mất bằng chứng thực hiện.
2. **ORD-EX-B:** Ghi chờ xác minh với `EVIDENCE_UNAVAILABLE`, không ghi `PERFORMED_EVIDENCE` khi chưa có bằng chứng đã thực hiện. Xác minh quyền trước khi cung cấp tình trạng, giữ chỉ định và phí không đổi, lưu nguồn gián đoạn và thời điểm kiểm tra. Giao đầu mối phối hợp đơn vị thực hiện; người có quyền có thể gửi phản ánh vào hồ sơ rà soát. Sau khi nguồn phục hồi, đánh giá theo dữ kiện và phiên bản mới, không đổi ý nghĩa bản ghi thiếu dữ liệu thành “đã thực hiện”.
3. **ORD-EX-C:** Kiểm tra lại ngay trước khi cam kết; phát hiện lệch phiên bản 12–13 thì không ghi theo phiên bản 12, trả/ghi nhận `STATE_CHANGED` rồi đọc lại đúng nguồn. Khi xác minh được kết quả hợp lệ ở bản mới, từ chối tự động với `RESULT_RECORDED`. Không ghi đè phiên bản 13, xóa kết quả hoặc đổi phí. Quyền phải còn hiệu lực; lưu phiên bản đã đọc, phiên bản mới, mã yêu cầu và quyết định đánh giá lại để rà soát. Nếu kết quả nằm ở hệ thống khác, cần kiểm tra nguồn đó, không chỉ phiên bản chỉ định.
4. **ORD-EX-D:** Nghĩa vụ mới người bệnh = 300.000 − 50.000 = **250.000 VND**; bảo hiểm = 500.000 − 100.000 = **400.000 VND**, tổng **650.000 VND**. Sau hoàn thành công 50.000 VND, thu ròng người bệnh **250.000**, bảo hiểm **200.000**, tổng **450.000 VND**; công nợ tương ứng **0** và **200.000 VND**. Kiểm tra: 650.000 = 450.000 + 200.000. Giảm phần bảo hiểm chỉ làm công nợ từ 300.000 còn 200.000 VND vì số đã thu chưa vượt nghĩa vụ mới, không phát sinh hoàn 100.000 VND. Đối chiếu quyền duyệt, quyết định giảm, mã hoàn thành công và phản hồi bên chi trả; giữ lịch sử chỉ định/kết quả và liên kết điều chỉnh để rà soát, không coi phê duyệt nội bộ là bảo hiểm đã chấp thuận. Đề không cung cấp bằng chứng thực hiện/kết quả nên chưa đủ dữ kiện kết luận điều kiện hủy tự động; các số tiền chỉ giải quyết nhánh tài chính độc lập.
5. **ORD-EX-E:** Giữ quyết định hủy đã xác nhận 10:04 và sự kiện khai báo xảy ra 10:02, ghi tại nguồn 10:03, nhận 10:08; không dùng giờ nhận để kết luận công việc xảy ra sau hủy. Xác minh đúng dòng chỉ định, cơ sở, hồ sơ/lượt, nguồn, múi giờ, độ tin cậy đồng hồ, phiên bản, mã sự kiện, tác nhân, quyền và mốc cam kết hủy thực sự. Đơn vị thực hiện xác minh bằng chứng; người duyệt ngoại lệ được ủy quyền kết luận trạng thái; tài chính đối soát khoản đã cam kết hoặc thực chi. Mở hồ sơ xung đột có người phụ trách, giữ cả hai lịch sử và liên kết kết luận mới; chỉ tạm ngăn tác động tự động chưa cam kết có nguy cơ lặp, không xóa tiền đã chi hay tự đảo quyết định. Chưa đủ dữ kiện để khẳng định hủy đúng/sai hoặc cần hoàn bao nhiêu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao quan hệ giữa “đã thực hiện” và “đã có kết quả” là HOẶC, không phải VÀ?
2. Đề nghị hủy bị từ chối có đồng nghĩa chỉ định được đổi trạng thái hoặc quyền phản ánh bị đóng không?
3. Phân biệt một ô kết quả đang nhập nháp với bản kết quả sơ bộ đã được nguồn có thẩm quyền ghi nhận trong chính sách bài này.
4. Nếu đã lưu một kết quả hợp lệ không bị tranh chấp nhưng nguồn thực hiện mất kết nối, có phải bỏ quyết định từ chối để chờ nguồn phục hồi không?
5. Vì sao dùng `If-Match` cho chỉ định vẫn chưa đủ bảo đảm quyết định hủy đúng khi bằng chứng nằm ở hệ thống khác?
6. Giữ bản kết quả v1 và nhật ký sửa đã đủ thay cho bản v2 được phê duyệt chưa? Việc có v2 có tự tạo hoàn tiền không?
7. Tại sao tham chiếu kết quả trong hồ sơ hủy vẫn cần kiểm soát truy cập dù không chứa nội dung kết quả?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Mỗi bằng chứng hợp lệ là một điều kiện chặn độc lập. Dịch vụ có thể đã thực hiện trước khi có kết quả, hoặc kết quả đến trước thông điệp thực hiện; dùng VÀ sẽ bỏ lọt các khoảng đồng bộ đó.
2. Không. Quyết định thuộc đề nghị hủy; nó giữ nguyên chỉ định và không tự thu/hoàn. Người có quyền vẫn có thể gửi hồ sơ rà soát riêng để xử lý phản ánh mà không coi việc tiếp nhận là đã duyệt hủy.
3. Ô nháp chưa gửi không tự tạo bằng chứng đã ghi nhận. Bản sơ bộ đã được nguồn có thẩm quyền ghi nhận, đúng liên kết và không bị tranh chấp đã chặn nhánh tự động theo chính sách giả lập, không cần đợi bản cuối hay xét nội dung kết quả.
4. Không. Kết quả hợp lệ đã biết vẫn đủ cho `RESULT_RECORDED`; mất kết nối một nguồn khác không làm bằng chứng đó biến mất. Chờ xác minh do thiếu nguồn áp dụng khi chưa đủ bằng chứng để quyết định; tranh chấp liên kết/nguồn cần rà soát riêng, không tự hủy.
5. `If-Match` chỉ kiểm soát phiên bản tài nguyên mà máy chủ đang cập nhật. Bằng chứng mới ở tài nguyên/hệ thống khác có thể chưa làm đổi phiên bản chỉ định, nên còn cần phối hợp và kiểm tra lại với nguồn có thẩm quyền tại điểm cam kết.
6. Chưa. Bản v2 được duyệt mô tả đầu ra sửa có liên kết v1; nguồn gốc và nhật ký giải thích ai làm gì, không thay cho bản kết quả. Có v2 cũng không tự tạo hoàn tiền vì điều chỉnh phí thuộc quyết định tài chính riêng và phải đối chiếu tiền thực thu.
7. Mã hoặc đường dẫn có thể tiết lộ sự tồn tại và quan hệ của một kết quả với hồ sơ. Mỗi lần truy cập bản hiện hành, lịch sử hoặc tham chiếu phải kiểm tra quyền theo phạm vi; biết mã không đồng nghĩa được phép xem.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu riêng hồ sơ, lịch, lượt, chỉ định, kết quả và dòng phí; không dùng một mã thay cho tất cả.
- [ ] Kiểm thử độc lập ca chỉ có thực hiện, chỉ có kết quả và có cả hai; cả ba đều từ chối tự động theo chính sách HOẶC.
- [ ] Phân biệt `PERFORMED_EVIDENCE`, `RESULT_RECORDED`, `REVIEW_REQUIRED`, `EVIDENCE_UNAVAILABLE` và `STATE_CHANGED` bằng dữ kiện kiểm chứng được.
- [ ] Xác nhận từ chối không đổi chỉ định thành đã hủy, không xóa dữ liệu và không tạo giao dịch tài chính.
- [ ] Kiểm tra quyền theo hành động, cơ sở và hồ sơ trước khi trả lý do; người chỉ có quyền xem lịch không thấy tình trạng kết quả.
- [ ] Kiểm tra lại phiên bản và nguồn thực hiện/kết quả tại điểm cam kết, kể cả khi chỉ định chưa đổi phiên bản.
- [ ] Lưu mốc nghiệp vụ, mốc ghi nhận và mốc nhận có múi giờ; sự kiện trễ không ghi đè bằng chứng đã dùng trong quyết định cũ.
- [ ] Kiểm thử gửi lại mã yêu cầu, mã sự kiện và phản hồi hoàn tiền trễ; không phát sinh tác động nghiệp vụ kép.
- [ ] Hồ sơ rà soát có mã theo dõi, người phụ trách và kết luận liên kết; quyền gửi đề nghị không tự cấp quyền duyệt sửa.
- [ ] Bản sửa có liên kết v1–v2, người duyệt và dấu vết phân phối; cả bản cũ lẫn mới đều kiểm tra quyền truy cập.
- [ ] Đối chiếu riêng nghĩa vụ, thu/hoàn thành công và công nợ từng bên; chưa hoàn thành công thì chưa giảm thu ròng.
- [ ] Chỉ dùng dữ kiện giả lập vận hành; log không chép nội dung kết quả, quyết định hủy không dựa trên ý nghĩa kết quả và không đưa hướng dẫn y khoa.

## Tài liệu tham khảo

- [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): phân biệt yêu cầu dịch vụ với việc thực hiện và đầu ra.
- [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): mô hình báo cáo kết quả và quan hệ tới yêu cầu, quan sát liên quan.
- [HL7 FHIR R4: Managing Resource Contention](https://hl7.org/fhir/R4/http.html#concurrency): cơ chế kiểm soát cập nhật theo phiên bản ở API, không thay thế việc điều phối liên hệ thống.
- [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html): nguồn gốc và hoạt động tạo/sửa phiên bản dữ liệu.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): mô hình ghi nhận sự kiện kiểm toán và kiểm soát truy cập nhật ký.

Các tài liệu trên là đặc tả thông tin/tích hợp được tham chiếu theo phiên bản R4. Chúng không ấn định ma trận quyền của cơ sở, mức phí, tỷ lệ bảo hiểm hay chính sách chặn hủy đã mô phỏng trong bài. Khi áp dụng thực tế, BA cần làm rõ các quyết định đó với đúng chủ sở hữu quy trình và ghi thành quy tắc có phiên bản.
