# Hủy chỉ định trước khi thực hiện và xác minh nghĩa vụ tài chính

> **Trọng tâm bài học:** một đề nghị hủy, quyết định phê duyệt hủy, xác nhận của nơi thực hiện và chứng từ hoàn tiền là bốn bằng chứng khác nhau. **Nguyên tắc cốt lõi:** chỉ định đã hủy không tự chứng minh đã hoàn tiền; đã thu tiền cũng không tự chứng minh dịch vụ đã thực hiện.

Bài thuộc **BUSINESS_DOMAIN_HEALTHCARE**, chỉ mô tả vận hành từ lịch, tiếp nhận, lượt khám đến chỉ định, kết quả và viện phí/bảo hiểm. Toàn bộ mã, số tiền, mốc giờ, vai trò và chính sách trong ví dụ đều giả lập. Bài không đánh giá sự cần thiết của dịch vụ, không khuyên hủy chỉ định, không hướng dẫn chẩn đoán hoặc điều trị. Quyết định thuộc chuyên môn, nếu có, phải do người có thẩm quyền phụ trách; bài chỉ theo dõi quyết định và bằng chứng vận hành.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt ít nhất bốn bằng chứng: đề nghị hủy, phê duyệt, xác nhận chưa thực hiện và giao dịch hoàn đã được xác nhận.
2. Vẽ luồng hủy có ba trục độc lập: xử lý yêu cầu hủy, tình trạng thực hiện và giải quyết tài chính.
3. Xác định điều kiện chặn khi chưa rõ trạng thái, phát sinh thực hiện hoặc có thông điệp đến muộn/lặp.
4. Lập bảng nghĩa vụ, tiền đã thu, điều chỉnh và tiền hoàn theo từng bên trả tiền, không gộp khoản chưa thu với khoản phải hoàn.
5. Viết tiêu chí nghiệm thu cho luồng thông thường và ít nhất ba ngoại lệ, có người chịu trách nhiệm và dấu vết kiểm toán.

Kiến thức BA nền như mô hình trạng thái, phân tích bên liên quan, quy tắc nghiệp vụ và tiêu chí nghiệm thu được trình bày trong BUSINESS_ANALYSIS. Bài này áp dụng chúng vào một tình huống vận hành y tế cụ thể, không diễn giải lại toàn bộ nền tảng.

## 1. Vì sao không thể chỉ có nút “Hủy và hoàn”?

Một nhân viên tiếp nhận nhận được đề nghị không tiếp tục dịch vụ. Màn hình đang hiện “chưa có kết quả”. Nếu nhân viên bấm hủy và hệ thống lập tức trả lại toàn bộ số tiền gắn với chỉ định, có thể xuất hiện ba sai lệch:

- Nơi thực hiện đã bắt đầu công việc nhưng trạng thái chưa truyền về. “Chưa có kết quả” không phải bằng chứng “chưa thực hiện”.
- Một phần giá dịch vụ thuộc bên bảo hiểm và chưa hề được thanh toán. Giảm khoản phải thu bảo hiểm không tạo thành tiền mặt để trả cho người bệnh.
- Tiền người bệnh nộp có thể đang được phân bổ cho nhiều chỉ định trong cùng lượt. Hoàn toàn bộ phiếu thu sẽ làm mất phần thanh toán của dịch vụ vẫn giữ nguyên.

Thiết kế đúng cần trả lời riêng: **ai đề nghị, ai quyết định, ai xác nhận thực tế tại nơi thực hiện, ai duyệt điều chỉnh tài chính và ai xác nhận tiền đã chuyển thành công**. Không một trạng thái đơn lẻ nào thay thế được tất cả câu trả lời này.

## 2. Định danh đúng đối tượng bị hủy

| Đối tượng | Vai trò trong luồng | Hủy một chỉ định có làm đối tượng này biến mất không? |
|---|---|---|
| Hồ sơ người bệnh | Định danh chủ thể và liên kết hồ sơ | Không. Không xóa hay hợp nhất hồ sơ vì có yêu cầu hủy |
| Lịch hẹn | Giữ chỗ, thời gian và địa điểm dự kiến | Không tự động. Chỉ giải phóng phần chỗ liên quan theo quy trình riêng |
| Lượt khám/tiếp nhận | Ngữ cảnh làm việc của một lần đến cơ sở | Không. Lượt có thể còn các chỉ định khác |
| Chỉ định dịch vụ | Đối tượng nghiệp vụ được đề nghị hủy | Có thể chuyển trạng thái theo quyết định hợp lệ, giữ mã và lịch sử |
| Nhiệm vụ của nơi thực hiện | Tiếp nhận, xếp hàng, thực hiện, phản hồi | Phải được đối chiếu riêng; rút yêu cầu ở đầu nguồn không bảo đảm đầu nhận đã dừng |
| Kết quả và phiên bản kết quả | Chứng cứ về sản phẩm thực hiện, nếu có | Không xóa để làm cho hồ sơ giống “chưa thực hiện” |
| Dòng tính phí, chứng từ điều chỉnh | Nghĩa vụ tài chính gắn với dịch vụ | Điều chỉnh có căn cứ, không xóa chứng từ gốc |
| Phiếu thu, lệnh hoàn, xác nhận chi | Dòng tiền thực tế và trạng thái xử lý | Không đảo ngược chỉ bằng việc đổi trạng thái chỉ định |

Phải sử dụng khóa liên kết đến **đúng chỉ định và đúng dòng phí**. Tên dịch vụ, tên người bệnh hoặc tổng tiền của lượt không đủ làm khóa nhận diện. Một lượt có hai chỉ định cùng loại vẫn là hai đối tượng, với tình trạng thực hiện và phân bổ tiền có thể khác nhau.

HL7 FHIR R4 cũng phân biệt bản ghi yêu cầu dịch vụ `ServiceRequest` với `Task` theo dõi công việc xử lý. Đây là nguồn tham khảo để giữ ranh giới dữ liệu, không phải quy định về quyền hủy hay hoàn tiền của cơ sở. [ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html), [Task](https://hl7.org/fhir/R4/task.html).

## 3. Phạm vi “trước khi thực hiện” và các giả định cần chốt

### 3.1. Không suy ra từ một màn hình trống

Trước khi thiết kế, BA cần thống nhất **mốc bắt đầu thực hiện theo nghiệp vụ** với bên phụ trách và nơi thực hiện. Mốc đó phải có người/hệ thống chịu trách nhiệm ghi nhận. Việc tạo lịch, nhận hàng đợi, phân công người xử lý và bắt đầu thực hiện có thể là các mốc khác nhau.

Trong ca giả lập của bài, cơ sở dùng mốc “nơi thực hiện nhận bắt đầu công việc cho chỉ định” làm ranh giới. Đây là định nghĩa học tập, không áp dụng mặc định cho mọi dịch vụ. Nếu đã có hoạt động chuẩn bị hoặc chi phí phát sinh, phải kiểm tra bằng chứng và quy tắc tương ứng; không tự suy rằng mọi hoạt động trước mốc đều miễn phí.

| Bằng chứng quan sát được | Kết luận được phép | Kết luận không được phép |
|---|---|---|
| Chưa có báo cáo kết quả | Chưa thấy báo cáo trên nguồn đang xem | Chưa bắt đầu thực hiện |
| Nhiệm vụ đang chờ, dữ liệu đồng bộ chưa xác minh | Đang có thông tin hàng đợi tại một thời điểm | Chắc chắn đủ điều kiện hủy |
| Nơi thực hiện xác nhận chưa bắt đầu, đã ngăn nhận việc mới và kiểm tra nguồn liên quan | Có bằng chứng đủ điều kiện theo phạm vi xác nhận, cần kiểm tra hiệu lực khi chốt | Mọi hệ thống khác chắc chắn không còn sự kiện chậm |
| Có xác nhận đã bắt đầu, dù chưa có kết quả | Luồng “trước khi thực hiện” không còn phù hợp hoặc có xung đột cần rà soát | Có thể xóa sự kiện bắt đầu để hủy theo luồng đơn giản |
| Mất kết nối với nơi thực hiện | Chưa xác minh được | Coi như không thực hiện vì quá thời gian chờ |

### 3.2. Những quy tắc chỉ là giả định của cơ sở mẫu

Bài sử dụng các giả định sau để tính toán, **không trình bày chúng như pháp luật hoặc điều khoản bảo hiểm thực tế**:

- `CS-HUY-01 v1` cho phép xử lý hủy trước thực hiện sau khi có quyết định của vai trò có thẩm quyền và xác nhận của nơi thực hiện.
- Chỉ định A trong ca mẫu không phát sinh phần dịch vụ, vật tư hay phí chuẩn bị phải giữ lại. Sau khi hồ sơ được duyệt, nghĩa vụ của các bên đối với riêng A được đưa về 0.
- Phần bảo hiểm trong bảng là nghĩa vụ đã được xác nhận theo hợp đồng giả lập, không phải dự toán hệ thống vừa tự tính. Tình huống chưa có xác nhận được đưa vào nhánh chờ xác minh.
- Tài chính có người duyệt điều chỉnh và người duyệt hoàn theo phân quyền của cơ sở mẫu. Không tự động chi hoàn từ sự kiện hủy.
- Cơ sở mẫu dùng VND nguyên đồng; không có chiết khấu, thuế hay chênh lệch tỷ giá trong số liệu. Loại chứng từ thực tế phải được bộ phận tài chính/pháp chế xác nhận, không suy ra từ bài.

Khi dùng vào cơ sở thật, cần thu thập phiên bản chính sách, phạm vi dịch vụ, thẩm quyền, hợp đồng người trả tiền và quy định chứng từ đang có hiệu lực. Nếu thiếu căn cứ, hồ sơ chuyển chờ xác minh thay vì gán phí hoặc chuyển phần bảo hiểm sang người bệnh.

## 4. Vai trò và giới hạn quyền

| Vai trò giả lập | Được làm trong phạm vi phân quyền | Không được tự làm |
|---|---|---|
| Người đề nghị/nhân viên tiếp nhận | Ghi nhận đề nghị, lý do, chủ thể, bằng chứng và mã chỉ định | Quyết định chuyên môn, xác nhận thay nơi thực hiện, hứa số tiền hoàn chưa được duyệt |
| Người có thẩm quyền phê duyệt hủy | Chấp thuận hoặc từ chối đề nghị trong phạm vi được giao; lưu lý do và phạm vi quyết định | Dùng phê duyệt làm bằng chứng rằng chưa có hoạt động thực hiện |
| Đại diện nơi thực hiện | Đối chiếu hàng đợi và hồ sơ thực tế; xác nhận chưa bắt đầu hoặc báo xung đột; xác nhận đã nhận quyết định | Sửa phiếu thu, quyết định quyền lợi bảo hiểm hay xóa kết quả |
| Nhân viên tài chính | Đối chiếu nghĩa vụ, tiền thu đã phân bổ và hồ sơ điều chỉnh | Hoàn khoản bảo hiểm chưa nhận cho người bệnh; sửa kết luận thực hiện |
| Người duyệt tài chính/duyệt chi | Duyệt điều chỉnh, số tiền, bên nhận, phương thức theo hồ sơ và hạn mức | Phê duyệt lại thay vai trò có thẩm quyền hủy |
| Thu ngân/đơn vị thanh toán | Thực hiện khoản hoàn đã duyệt và ghi nhận kết quả thực tế | Đánh dấu hoàn thành chỉ vì đã gửi yêu cầu sang ngân hàng/cổng thanh toán |
| Người kiểm soát | Xem hồ sơ liên quan trong phạm vi được cấp; kiểm tra tách quyền và chứng từ | Tự sửa lịch sử để làm khớp số liệu |

Một người có thể kiêm nhiệm ở cơ sở nhỏ nếu chính sách thực tế cho phép, nhưng quyền phải được ghi rõ và kiểm soát xung đột phải được phê duyệt. Không mặc định một tài khoản có thể vừa đề nghị, vừa duyệt, vừa xác nhận chi. Nội dung về quyết định chuyên môn được chuyển đúng người có thẩm quyền, không được phần mềm hành chính tự suy diễn.

## 5. Ba trục trạng thái độc lập

### 5.1. Hồ sơ yêu cầu hủy

`DRAFT → SUBMITTED → UNDER_REVIEW → APPROVED / REJECTED / WITHDRAWN`

- `APPROVED`: đã có quyết định hủy hợp lệ theo phạm vi phê duyệt.
- `CANCEL_EFFECTIVE`: mốc xử lý nội bộ bổ sung, chỉ ghi khi quyết định được áp dụng trên đúng phiên bản chỉ định, nơi thực hiện đã xác nhận và không còn xung đột đã biết.
- `CONFLICT_REVIEW`: có thông tin mâu thuẫn hoặc điều kiện đã thay đổi; giữ quyết định cũ như lịch sử, không âm thầm sửa nó thành một quyết định khác.

`CANCEL_EFFECTIVE` là trạng thái nghiệp vụ nội bộ trong bài, không phải mã FHIR. Phê duyệt có thể xảy ra trước khi nơi thực hiện hoàn tất xác nhận; do đó giao diện phải phân biệt “đã duyệt, chờ xác nhận hiệu lực” với “đã hủy có hiệu lực”.

### 5.2. Tình trạng tại nơi thực hiện

- `NOT_STARTED_UNCONFIRMED`: chưa thấy bằng chứng bắt đầu, chưa đủ để kết luận.
- `NOT_STARTED_CONFIRMED`: người có trách nhiệm đã xác nhận phạm vi nguồn, thời điểm và phiên bản; có kiểm soát không nhận việc mới cho hồ sơ đang xử lý hủy theo quy trình được phép.
- `STARTED_OR_PERFORMED`: có hoạt động bắt đầu hoặc đã thực hiện, chuyển luồng xem xét khác.
- `UNKNOWN_OR_CONFLICT`: không liên lạc được, bằng chứng mâu thuẫn, chỉ định thay đổi hoặc có sự kiện đến muộn.

Việc ngăn tiếp nhận việc mới trong hồ sơ hủy là kiểm soát phối hợp sau khi có căn cứ và thẩm quyền theo quy trình giả lập, không phải hướng dẫn tự ý dừng dịch vụ. Nếu không thể thiết lập kiểm soát đồng bộ đáng tin cậy, phải để hồ sơ chờ xác nhận có trách nhiệm thay vì cam kết hệ thống đã dừng mọi hoạt động.

### 5.3. Tình trạng tài chính

`NOT_ASSESSED → RECONCILING → ADJUSTMENT_APPROVED → ADJUSTED`

Sau điều chỉnh, tùy từng bên và dòng tiền:

- Không có tiền thu vượt: `NO_REFUND_DUE`, kèm bằng chứng đối soát.
- Có tiền thu vượt và đã được xác nhận: `REFUND_REVIEW → REFUND_APPROVED → REFUND_PENDING → REFUND_CONFIRMED → RECONCILED`.
- Số liệu, quyền lợi hoặc giao dịch chưa rõ: `FINANCIAL_EXCEPTION`.

Mỗi khoản hoàn có trạng thái riêng. `REFUND_CONFIRMED` cần bằng chứng giao dịch thành công phù hợp phương thức chi. Gửi lệnh, tiếp nhận lệnh và chi thành công không được dùng chung một nhãn “đã hoàn”. `RECONCILED` còn cần khớp chứng từ điều chỉnh, phân bổ công nợ và sổ tiền thực tế.

FHIR R4 dùng mã `revoked` cho yêu cầu bị kết thúc trước khi hoàn tất toàn bộ hoạt động; mã này không khẳng định rằng chưa từng có phần việc nào xảy ra. `entered-in-error` mang nghĩa khác và không phải cách thay thế cho một lần hủy nghiệp vụ thông thường. Việc ánh xạ trạng thái nội bộ cần được thống nhất theo hồ sơ tích hợp, không gán trực tiếp nhãn “hủy” vào mọi tài nguyên. [FHIR R4 RequestStatus](https://hl7.org/fhir/R4/codesystem-request-status.html).

## 6. Quy trình đầu cuối và các cổng kiểm soát

```mermaid
flowchart TD
    A["Tiếp nhận đề nghị trên đúng chỉ định"] --> B["Kiểm tra định danh, quyền và phiên bản"]
    B --> C{"Có căn cứ và đúng thẩm quyền?"}
    C -- Không --> R["Từ chối hoặc yêu cầu bổ sung, lưu lý do"]
    C -- Có --> D["Thẩm định và ghi quyết định hủy"]
    D --> E{"Được phê duyệt?"}
    E -- Không --> R
    E -- Có --> F["Nơi thực hiện xác minh chưa bắt đầu và xác nhận tiếp nhận quyết định"]
    F --> G{"Bằng chứng còn hiệu lực, không xung đột?"}
    G -- Không hoặc chưa rõ --> X["Hồ sơ ngoại lệ, chưa chốt hủy trước thực hiện"]
    G -- Có --> H["Ghi nhận hủy có hiệu lực, giữ lịch sử"]
    H --> I["Đối soát nghĩa vụ và tiền thu theo từng bên"]
    I --> J{"Điều chỉnh đã được duyệt?"}
    J -- Chưa --> Y["Chờ xác minh tài chính, không chi hoàn"]
    J -- Có --> K["Ghi chứng từ điều chỉnh đúng phạm vi"]
    K --> L{"Có tiền thu vượt cần hoàn?"}
    L -- Không --> M["Khớp công nợ, đóng phần xử lý điều chỉnh với lý do không hoàn"]
    L -- Có --> N["Lập và duyệt hồ sơ hoàn riêng"]
    N --> O["Thực hiện chi và xác minh kết quả giao dịch"]
    O --> Q{"Đã xác nhận giao dịch thành công?"}
    Q -- Chưa hoặc chưa rõ --> Z["Giữ hồ sơ giao dịch gốc, xác minh trước khi gửi lại"]
    Q -- Có --> P["Đối soát chứng từ, công nợ và dòng tiền; tiếp tục theo dõi khoản còn phải thu"]
```

### Bước 1. Nhận đề nghị, chưa đưa ra cam kết hoàn

Ghi người đề nghị, căn cứ đại diện nếu có, thời điểm, lý do nghiệp vụ, mã hồ sơ, lượt, chỉ định, dòng phí và phạm vi đề nghị. Nhân viên chỉ xác nhận đã tiếp nhận. Thông báo mẫu: “Đề nghị đã được ghi nhận, đang chờ người có thẩm quyền xem xét; tình trạng thực hiện và số tiền xử lý sẽ được xác minh riêng.”

### Bước 2. Xác minh định danh và tình trạng hiện tại

Đọc bản ghi có thẩm quyền của chỉ định và nơi thực hiện, không chỉ bộ nhớ màn hình. Kiểm tra có đề nghị hủy đang mở hoặc quyết định trước đó không. Ghi phiên bản dùng để duyệt; nếu chỉ định được sửa sang phiên bản khác, phải kiểm tra lại phạm vi quyết định.

### Bước 3. Có quyết định của đúng người

Lưu người quyết định, vai trò tại thời điểm quyết định, lý do, thời điểm, phạm vi và phiên bản chính sách áp dụng. Nếu quyết định chưa được duyệt, không được đổi chỉ định thành “đã hủy” để làm giảm công nợ trước.

### Bước 4. Xác nhận tại nơi thực hiện

Người/hệ thống chịu trách nhiệm trả lời cho đúng chỉ định: đã kiểm tra nguồn nào, đến thời điểm nào, có nhiệm vụ con hay nơi nhận khác không, đã bắt đầu hay chưa, và đã nhận quyết định hủy hay chưa. Một chỉ định có nhiều đầu nhận phải thu đủ phản hồi cần thiết. Phản hồi “không tìm thấy” cần xác minh định danh, không tự coi là xác nhận chưa làm.

Chính sách phải quy định cách xử lý khoảng trống giữa kiểm tra và chốt: trạng thái phối hợp có thẩm quyền, phiên bản được xác nhận và điều kiện phải kiểm tra lại. Thời hạn xác nhận không thay thế việc kiểm tra sự thay đổi; một xác nhận còn trong thời hạn vẫn mất hiệu lực nếu phát sinh bắt đầu thực hiện.

### Bước 5. Chốt hủy nghiệp vụ

Chỉ chốt khi cả quyết định và bằng chứng nơi thực hiện đều hợp lệ trên cùng phạm vi. Thông báo trạng thái cho các đầu nhận trong phạm vi quyền. Giải phóng phần chỗ hoặc hàng đợi liên quan theo quy trình riêng, giữ lịch sử, không đóng lượt hoặc hủy các chỉ định khác bằng suy luận.

### Bước 6. Xác minh nghĩa vụ tài chính từng bên

Tài chính xác định giá và phiên bản áp dụng; số lượng; khoản đã thực hiện nếu có; người trả tiền; phần đã xác nhận và phần còn chờ; tiền thu đã phân bổ; chứng từ đã phát hành; khoản hoàn đang mở. Kết luận “không giữ lại phí” cũng phải có căn cứ. Nếu thấy hoạt động thực hiện trái với bước 4, mở ngoại lệ và phối hợp rà soát, không dùng bước tài chính để che xung đột.

### Bước 7. Duyệt và ghi điều chỉnh

Một chứng từ điều chỉnh phải liên kết dòng gốc, quyết định hủy, căn cứ, giá trị giảm theo từng bên, người duyệt và phiên bản. Dùng hình thức điều chỉnh phù hợp quy định thực tế được xác minh. Bài không quy định khi nào phải dùng một loại hóa đơn hay chứng từ pháp lý cụ thể.

### Bước 8. Duyệt và thực hiện hoàn nếu có

Xác minh bên thực sự đã nộp tiền, quyền nhận hoàn, phương thức, số tiền được duyệt và giao dịch gốc. Với dữ liệu người nhận chưa khớp, hồ sơ chờ bổ sung, không đổi người nhận theo thông điệp không được xác thực. Khoản hoàn phải có mã riêng và kiểm tra các khoản đã/đang hoàn để tránh hoàn trùng. Không tự bù trừ sang dịch vụ khác hoặc người bệnh khác khi chưa có căn cứ và phê duyệt phù hợp.

### Bước 9. Đối soát và đóng từng trục

Đóng nghiệp vụ hủy và đóng tài chính là hai mốc khác nhau. Hồ sơ có thể hiển thị “đã hủy, chờ hoàn” nếu đó là trạng thái thực tế. Đóng tài chính khi chứng từ, phân bổ tiền, công nợ và kết quả giao dịch khớp; phần còn tranh chấp phải còn người phụ trách và trạng thái chờ rõ ràng. Sự kiện mâu thuẫn đến sau khi đóng mở hồ sơ rà soát mới có liên kết, không xóa hồ sơ đã đóng.

## 7. Mô hình nghĩa vụ và tiền: tính riêng cho từng bên

Với từng bên trả tiền `p`, sử dụng các đại lượng trong cùng phạm vi dòng phí:

```text
Nghĩa vụ mới[p] = Nghĩa vụ đã xác nhận trước[p] + Điều chỉnh được duyệt[p]
Tiền thu ròng[p] = Tiền đã thu, đã phân bổ[p] - Tiền hoàn đã xác nhận[p]
Chênh lệch[p] = Tiền thu ròng[p] - Nghĩa vụ mới[p]
```

- Chênh lệch dương: có khoản thu vượt cần xác minh cách xử lý, chưa đồng nghĩa được tự chi hoàn.
- Chênh lệch âm: còn khoản phải thu theo căn cứ đã xác nhận.
- Chênh lệch bằng 0: cân đối trong phạm vi đó, vẫn phải kiểm tra các lệnh hoàn đang treo và giao dịch chưa đối soát.

Để đề xuất một khoản hoàn mới, còn phải trừ phần đã được giữ cho các hồ sơ hoàn đang mở. Không chỉ lấy “đã thu trừ đã hoàn thành công”, vì một khoản đang xử lý có thể thành công sau đó. Nếu số dư quyền lợi chưa được xác nhận, không đưa nó vào phép tính như nghĩa vụ chắc chắn.

Các công thức là mô hình đối soát trong bài, không phải quyết định về quyền được hoàn. Phân bổ tiền gốc, chính sách và chứng từ quyết định khoản nào thuộc bên nào. Một đồng giảm phải thu chưa từng thu không tạo ra một đồng tiền hoàn.

### Những câu hỏi tài chính phải có câu trả lời

1. Khoản thu đã thực nhận hay chỉ là lệnh thanh toán/ủy quyền thanh toán?
2. Tiền gắn với dòng phí nào và bên nộp nào? Có khoản tạm ứng chưa phân bổ không?
3. Phần bảo hiểm là ước tính, đã có xác nhận nghĩa vụ hay đã thực thanh toán?
4. Phần phải giảm đã được duyệt chưa? Có phí giữ lại nào có căn cứ, được xác nhận và công khai đúng quy trình không?
5. Đã có khoản hoàn đang xử lý, hoàn một phần, giao dịch lỗi hay phản hồi thành công đến chậm không?
6. Nếu có bên thứ ba nộp hộ, ai là bên có quyền nhận lại theo căn cứ áp dụng?

Không trả lời được câu nào thì đặt phần liên quan ở trạng thái chờ xác minh. Không tự chuyển nghĩa vụ chưa rõ của bảo hiểm sang người bệnh hoặc coi cơ sở đương nhiên được giữ khoản thu.

## 8. Sản phẩm mẫu: ca giả lập đầu cuối có hai chỉ định, chỉ hủy một

### 8.1. Dữ kiện và căn cứ

Cơ sở giả lập Minh Hòa có hồ sơ `HS-MH-120`, lịch `LH-MH-55`, lượt `LK-MH-206`. Trong lượt có hai chỉ định `CD-A` và `CD-B`; không dùng tên dịch vụ để suy luận quyết định chuyên môn.

- `CD-A`: đề nghị hủy, chưa bắt đầu theo xác nhận hợp lệ của nơi thực hiện. Người có thẩm quyền đã phê duyệt. Theo giả định `CS-HUY-01 v1`, không giữ lại khoản phí nào của A.
- `CD-B`: giữ nguyên, không thuộc đề nghị hủy.
- Nghĩa vụ dưới đây đã được xác nhận trong tình huống hợp đồng giả lập. Trong các bảng và tiêu chí, **NB** là người bệnh, **BH** là bên bảo hiểm. Không có bên thứ ba khác, không có tạm ứng chưa phân bổ, không có khoản hoàn đang mở.
- Một phiếu thu người bệnh có hai dòng phân bổ. Bảo hiểm đã thanh toán 200.000 VND cho riêng B; chưa trả khoản nào cho A.

| Chỉ định | Tổng nghĩa vụ trước hủy (VND) | Phần người bệnh | Phần bảo hiểm | Người bệnh đã nộp | Bảo hiểm đã trả |
|---|---:|---:|---:|---:|---:|
| CD-A | 600.000 | 180.000 | 420.000 | 180.000 | 0 |
| CD-B | 900.000 | 270.000 | 630.000 | 270.000 | 200.000 |
| **Tổng** | **1.500.000** | **450.000** | **1.050.000** | **450.000** | **200.000** |

### 8.2. Hồ sơ quyết định và diễn tiến

Các mốc giờ sau là dữ liệu mô phỏng cùng một ngày, cùng múi giờ của cơ sở:

| Mốc | Sự kiện | Bằng chứng và điểm kiểm soát |
|---|---|---|
| 09:00 | Ghi đề nghị `H-A-01` cho CD-A phiên bản 3 | Người đề nghị, phạm vi chỉ A, lý do nghiệp vụ |
| 09:02 | Người có thẩm quyền duyệt `PD-A-01` | Quyết định liên kết H-A-01 và CD-A v3, chưa là chứng từ hoàn |
| 09:03 | Nơi thực hiện phản hồi `XN-A-01` | Xác nhận chưa bắt đầu trên nguồn được phân công, đã nhận quyết định và có kiểm soát không nhận việc mới |
| 09:04 | Chốt hủy nghiệp vụ CD-A | Xác nhận còn hiệu lực, phiên bản không đổi, không có xung đột đã biết |
| 09:10 | Tài chính lập và duyệt `DC-A-01` | Giảm người bệnh 180.000; giảm bảo hiểm 420.000; không đụng B |
| 09:12 | Ghi chứng từ điều chỉnh và lập hồ sơ hoàn `HT-A-01` | Đề xuất trả người đã nộp hợp lệ 180.000, chờ duyệt và xác minh phương thức |
| 09:15 | Người duyệt tài chính chấp thuận khoản hoàn | Kiểm tra chưa có khoản hoàn khác cho cùng phần tiền |
| 09:18 | Gửi lệnh hoàn `GD-H-A-01` | Trạng thái đang xử lý, chưa ghi “đã hoàn” |
| 09:20 | Nhận và xác minh giao dịch thành công | Gắn bằng chứng, đối soát sổ tiền và đóng phần hoàn |

### 8.3. Bảng đối soát sau điều chỉnh, trước hoàn

| Bên | Nghĩa vụ trước | Điều chỉnh được duyệt | Nghĩa vụ mới | Tiền đã thu, đã phân bổ | Thu vượt/(còn phải thu) |
|---|---:|---:|---:|---:|---:|
| Người bệnh | 450.000 | -180.000 | 270.000 | 450.000 | +180.000 |
| Bảo hiểm | 1.050.000 | -420.000 | 630.000 | 200.000 | -430.000 |
| **Tổng** | **1.500.000** | **-600.000** | **900.000** | **650.000** | **-250.000** |

Hàng tổng có chênh lệch âm 250.000 nhưng không được dùng để bù trừ tự động. Cơ sở vẫn đang có nghĩa vụ xử lý khoản thu vượt 180.000 của người bệnh và khoản phải thu 430.000 từ bảo hiểm. Không được giữ lại tiền người bệnh chỉ vì bảo hiểm còn nợ, trừ khi có căn cứ hợp lệ riêng đã được xác minh; ca này không có căn cứ như vậy.

### 8.4. Sau khi hoàn thành công

| Bên | Nghĩa vụ mới | Tiền thu ròng | Còn phải thu | Khoản thu vượt chưa xử lý |
|---|---:|---:|---:|---:|
| Người bệnh | 270.000 | 270.000 | 0 | 0 |
| Bảo hiểm | 630.000 | 200.000 | 430.000 | 0 |
| **Tổng** | **900.000** | **470.000** | **430.000** | **0** |

Kiểm tra chéo:

```text
Tiền đã thu ban đầu = 450.000 + 200.000 = 650.000 VND
Tiền hoàn thực tế = 180.000 VND cho bên nộp hợp lệ của phần người bệnh
Tiền thu ròng = 650.000 - 180.000 = 470.000 VND
Nghĩa vụ mới = 900.000 VND
470.000 + 430.000 còn phải thu bảo hiểm = 900.000 VND
```

Đối với cơ sở: giảm quyền phải thu của A tổng cộng 600.000, giảm tiền thực có 180.000 khi chi thành công, còn phải thu bảo hiểm của B là 430.000. Cơ sở không tự tạo khoản “phí hủy” và không ghi một khoản hoàn 420.000 cho bảo hiểm vì A chưa có tiền bảo hiểm thực nhận. Đây là đối chiếu nghĩa vụ và dòng tiền, chưa phải hướng dẫn hạch toán vào tài khoản kế toán hay ghi nhận doanh thu theo một chuẩn mực cụ thể.

**Kết quả nghiệp vụ:** CD-A được hủy có lịch sử; CD-B và lượt vẫn tồn tại. Phần tài chính của A có điều chỉnh và khoản hoàn đã đối soát. Phần công nợ bảo hiểm của B tiếp tục theo dõi, không được báo rằng toàn lượt “hết nghĩa vụ tài chính”.

### 8.5. Vì sao chọn thiết kế này?

1. **Khóa phạm vi bằng CD-A v3 và dòng phí A:** H-A-01, PD-A-01 và XN-A-01 cùng trỏ về một đối tượng, không chỉ cùng tên dịch vụ. Nhờ vậy, quyết định không lan sang CD-B hoặc phiên bản chỉ định đã đổi; nếu khác phiên bản thì chờ xác minh như nhánh 9.3.
2. **Tách quyết định, hiệu lực và chi tiền:** tại 09:02 mới có quyền xử lý theo quyết định; 09:04 mới chốt hiệu lực sau xác nhận nơi thực hiện; 09:18 chỉ là gửi lệnh hoàn. Ba mốc giúp giao diện không báo “đã hủy và hoàn” trước bằng chứng tương ứng.
3. **Đối soát theo bên và phân bổ dòng phí:** người bệnh thu vượt 180.000 trong khi bảo hiểm còn phải trả 430.000. Tổng âm 250.000 không được dùng làm số tiền để tự thu hoặc hoàn, vì hai khoản thuộc hai bên khác nhau.
4. **Giữ chứng từ và quản lý phần tiền đã/đang xử lý:** HT-A-01 liên kết DC-A-01 và giao dịch gốc; lần nhận lặp chỉ thêm dấu vết. Khi giao dịch chưa rõ, phần 180.000 vẫn được giữ trong hồ sơ đang xử lý, không tạo thêm quyền hoàn mới. Nhánh 9.1 và 9.2 chỉ rõ cách mở rà soát khi có thông tin muộn/lặp, kể cả sau khi đã chi.

### 8.6. Bộ kiểm tra bàn giao của sản phẩm mẫu

Sản phẩm bàn giao gồm bảng liên kết đối tượng ở mục 2, ba trục trạng thái ở mục 5, hồ sơ diễn tiến H-A-01 → PD-A-01 → XN-A-01 → DC-A-01 → HT-A-01 → GD-H-A-01 và hai bảng đối soát trước/sau hoàn. Hai tiêu chí dưới đây nối luồng nghiệp vụ với đầu ra có thể kiểm chứng, không chỉ kiểm tra một nhãn màn hình.

| Mã | Given – When – Then | Bằng chứng cần đối chiếu |
|---|---|---|
| SP-01 | **Given** CD-A v3 và CD-B cùng thuộc LK-MH-206, chỉ A có quyết định và xác nhận hợp lệ; **When** chốt hủy A; **Then** A có lịch sử hủy, CD-B giữ nguyên trạng thái, HS-MH-120/LK-MH-206 không bị xóa hoặc đóng bởi riêng thao tác này; LH-MH-55 chỉ xử lý phần chỗ có căn cứ riêng | Bản ghi có thẩm quyền của hồ sơ/lượt/lịch, hai chỉ định và dấu vết thay đổi |
| SP-02 | **Given** DC-A-01 được duyệt và GD-H-A-01 đã chi thành công, đối soát xong; **When** nghiệm thu tài chính A; **Then** giảm nghĩa vụ NB 180.000/BH 420.000, chỉ hoàn NB 180.000; B còn nghĩa vụ 900.000 và còn phải thu BH 430.000, tiền thu ròng toàn ca 470.000 | Dòng phí, phân bổ phiếu thu, chứng từ điều chỉnh, bằng chứng giao dịch và bảng đối soát theo từng bên |

SP-01 bảo vệ phạm vi chỉ định; SP-02 bảo vệ phần tiền thực thu. Khi bản tin bắt đầu thực hiện đến muộn hoặc tiền chưa rõ trạng thái, không đánh dấu các tiêu chí này đạt cho phần đang tranh chấp, mà dùng hồ sơ ngoại lệ liên kết ở mục 9.

## 9. Ngoại lệ bắt buộc: thông tin đến muộn, lặp và mâu thuẫn

Các nhánh dưới đây độc lập với ca chuẩn, không cộng số liệu của chúng vào bảng trên.

### 9.1. Sự kiện bắt đầu thực hiện đến sau xác nhận chưa bắt đầu

Giả sử hệ thống nhận lúc 09:06 một sự kiện có thời điểm phát sinh 09:01, thể hiện CD-A đã bắt đầu. Nhận sự kiện muộn không làm sự kiện trở thành hoạt động phát sinh sau khi hủy.

Cách xử lý nghiệp vụ:

1. Giữ cả thời điểm phát sinh tại nguồn và thời điểm hệ thống nhận; kiểm tra nguồn, định danh, phiên bản và độ tin cậy của mốc giờ.
2. Đặt hồ sơ vào `CONFLICT_REVIEW`, gắn người phụ trách nơi thực hiện và người có thẩm quyền. Không chọn bản tin đến cuối cùng làm sự thật duy nhất.
3. Nếu hoàn chưa được chi, chặn phê duyệt/chi mới cho phần đang tranh chấp. Nếu đã gửi lệnh, xác minh trạng thái thực tế và khả năng ngừng theo quy trình thanh toán, không giả định đã chặn được tiền.
4. Không tự xóa chỉ định, hoạt động thực hiện, kết quả hay quyết định hủy cũ. Chuyển sang quy trình rà soát phù hợp; bài không quyết định dừng/tiếp tục dịch vụ hoặc tính khoản phí nào.
5. Nếu đã hoàn thành công, mở hồ sơ sai lệch và điều chỉnh có phê duyệt sau khi xác minh. Không tự thu lại tiền từ tài khoản người bệnh, không tự ghi nợ mới hoặc tự chuyển phần bảo hiểm cho họ.

Mâu thuẫn có thể cho thấy xác nhận tại nơi thực hiện chưa bao phủ một nguồn phụ. Hành động khắc phục là làm rõ trách nhiệm và phạm vi xác nhận, không sửa giờ để các trạng thái có vẻ khớp.

### 9.2. Sự kiện lặp hoặc người dùng bấm lại

- Bản tin “hủy có hiệu lực” gửi lại với cùng mã sự kiện không tạo thêm chứng từ giảm phí.
- Yêu cầu hoàn được gửi lại vì mất phản hồi phải truy vấn hồ sơ/giao dịch cũ trước khi tạo mới. Không dùng mã lệnh mới để vượt qua một khoản hoàn đang ở trạng thái chưa rõ.
- Hai mã sự kiện khác nhau có thể cùng mô tả một lần hủy. Vì vậy phải đối chiếu thêm mã hồ sơ hủy, chỉ định, dòng phí, phiên bản điều chỉnh và phần tiền được xử lý, không chỉ kiểm tra trùng mã bản tin.
- Ghi nhận lần nhận lặp và kết quả “không phát sinh tác động tài chính mới” để truy vết; không xóa toàn bộ dấu vết tiếp nhận lặp.

Điều kiện nghiệm thu nằm ở tác động nghiệp vụ: **một quyết định được áp dụng đúng một lần cho một phạm vi nghĩa vụ; một phần tiền không được chi vượt số được duyệt**. Kiến trúc truyền tin không được coi là lời bảo đảm rằng bản tin không bao giờ lặp.

### 9.3. Phê duyệt xong nhưng chỉ định đã thay đổi

Nếu quyết định dựa trên CD-A v3 nhưng nơi thực hiện đang nhận v4, chưa được áp dụng quyết định cho v4 theo suy luận. Phải xác định thay đổi có làm khác dịch vụ, số lượng, nơi nhận, nghĩa vụ hoặc phạm vi hủy không; người có thẩm quyền xác nhận lại theo quy trình. Giữ quan hệ giữa quyết định cũ và quyết định thay thế.

### 9.4. Bảo hiểm chưa xác nhận hoặc đã có tiền trả về

- Nếu phần bảo hiểm chỉ là dự toán, ghi “chờ xác minh nghĩa vụ”, không trình bày 420.000 như công nợ chắc chắn để giảm hoặc như khoản được hoàn.
- Nếu một giao dịch bảo hiểm đến muộn cho A sau khi đã hủy, đối chiếu dòng phân bổ và căn cứ điều chỉnh; đưa vào hồ sơ tiền nhận sai/thừa hoặc chờ phân loại theo quy trình. Không hoàn khoản này cho người bệnh và không tự lấy bù công nợ B.
- Nếu đã có tiền bảo hiểm phân bổ cho A từ trước, phải có hồ sơ điều chỉnh/hoàn với đúng bên trả tiền theo căn cứ đã được xác minh. Quyết định hoàn phần người bệnh không tự duyệt phần bảo hiểm.

### 9.5. Hủy bị từ chối hoặc đề nghị bị rút

Lưu lý do và thông báo trong phạm vi quyền. Không đánh dấu dịch vụ đã thực hiện chỉ vì đề nghị hủy bị từ chối. Nếu đã có trạng thái phối hợp tạm thời, việc đưa lại vào hàng đợi phải do đúng người thực hiện sau khi xác minh quyền và trạng thái hiện hành, không tự khôi phục hoạt động chuyên môn bằng một sự kiện hành chính.

## 10. Dữ liệu và dấu vết tối thiểu để tra lại một hồ sơ

| Nhóm | Trường cần có | Dùng để chứng minh |
|---|---|---|
| Định danh | Mã cơ sở, hồ sơ, lượt, lịch nếu liên quan, chỉ định, nhiệm vụ nơi thực hiện, dòng phí | Đang xử lý đúng người và đúng phạm vi |
| Đề nghị | Mã đề nghị, chủ thể, vai trò/đại diện, lý do, thời điểm, tài liệu liên quan | Ai yêu cầu và yêu cầu điều gì |
| Quyết định | Mã quyết định, người duyệt, phạm vi, thời điểm, phiên bản chỉ định và chính sách | Hành động được ai cho phép, theo căn cứ nào |
| Xác nhận thực hiện | Đơn vị/người xác nhận, nguồn đã đối chiếu, thời điểm kiểm tra, phiên bản, phản hồi, hiệu lực | Đã xác minh điều kiện “chưa bắt đầu” trong phạm vi nào |
| Điều chỉnh nghĩa vụ | Dòng gốc, giá/số lượng/đơn vị tiền, từng bên trả tiền, giá trị trước/sau, chứng từ và người duyệt | Vì sao mỗi bên còn phải trả từng khoản |
| Khoản thu và hoàn | Mã giao dịch gốc, phân bổ, bên nộp/nhận hợp lệ, mã hồ sơ hoàn, số tiền duyệt, đang xử lý, thành công/thất bại | Tiền thuộc ai, đã thực sự đi/đến chưa |
| Sự kiện và ngoại lệ | Mã sự kiện, nguồn, thời điểm phát sinh/nhận, khóa nghiệp vụ, kết quả kiểm tra lặp, hồ sơ xung đột và người phụ trách | Vì sao có thông tin đến muộn và hệ thống đã xử lý ra sao |

Chỉ thu thập thông tin cần cho nhiệm vụ. Người làm ở nơi thực hiện không mặc nhiên được xem đầy đủ tài khoản nhận hoàn; nhân viên thu ngân không cần nội dung chuyên môn chi tiết để xử lý phần tiền đã được duyệt. Tách quyền xem hồ sơ nghiệp vụ với quyền xem nhật ký bảo mật.

Nhật ký lưu hành động và kết quả; hồ sơ nguồn gốc dữ liệu lưu việc phiên bản mới được tạo từ đâu, bởi ai và theo quyết định nào. HL7 FHIR có `AuditEvent` cho dấu vết sự kiện kiểm toán và `Provenance` cho nguồn gốc/hoạt động tạo hoặc thay đổi tài nguyên. Chúng hỗ trợ truy vết, không thay thế chứng từ quyết định hoặc chứng từ chi. [AuditEvent](https://hl7.org/fhir/R4/auditevent.html), [Provenance](https://hl7.org/fhir/R4/provenance.html).

## 11. Tiêu chí nghiệm thu mẫu cho BA

| Mã | Tình huống đầu vào | Kết quả có thể kiểm tra |
|---|---|---|
| AC-01 | Đề nghị hợp lệ nhưng chưa có quyết định | Có hồ sơ tiếp nhận; chỉ định chưa hiển thị hủy có hiệu lực; không tạo điều chỉnh/hoàn |
| AC-02 | Có quyết định nhưng nơi thực hiện mất kết nối | Hiển thị “chờ xác nhận”; có người xử lý và mốc theo dõi; không suy diễn chưa làm |
| AC-03 | Có phê duyệt và xác nhận hợp lệ cùng phiên bản, không xung đột | Ghi mốc hủy có hiệu lực và liên kết bằng chứng; không xóa dữ liệu gốc |
| AC-04 | CD-A trong ca chuẩn được chốt hủy | Giảm nghĩa vụ NB 180.000 và BH 420.000 sau duyệt; B không đổi |
| AC-05 | Khoản hoàn 180.000 mới gửi lệnh | Hiển thị đang xử lý, chưa giảm tiền thu ròng theo khoản chi chưa được xác nhận |
| AC-06 | Khoản hoàn 180.000 thành công và được đối soát | Tiền thu ròng toàn ca 470.000; còn phải thu BH 430.000; không có hoàn 420.000 cho NB |
| AC-07 | Nhận lại cùng sự kiện hoặc yêu cầu xử lý lại cùng phạm vi | Có dấu vết nhận lặp, không phát sinh giảm phí hay khoản hoàn thứ hai |
| AC-08 | Sự kiện bắt đầu phát sinh trước xác nhận nhưng đến muộn | Mở xung đột, giữ hai mốc giờ và lịch sử; chặn chi mới chưa thực hiện cho phần đang tranh chấp |
| AC-09 | CD-A hủy nhưng CD-B còn hiệu lực | Không hủy lịch/lượt hay đóng công nợ của B bằng tác động dây chuyền không được phép |
| AC-10 | Nhân viên tiếp nhận cố duyệt chi hoặc sửa bằng chứng nơi thực hiện | Từ chối theo quyền, ghi nhận hành động và kết quả kiểm soát |
| AC-11 | Cổng thanh toán hết thời gian phản hồi, giao dịch chưa rõ | Giữ trạng thái chờ xác minh; tìm giao dịch gốc trước mọi thao tác gửi lại |
| AC-12 | Xung đột phát hiện sau khi đã hoàn và đóng hồ sơ | Mở hồ sơ rà soát liên kết, không tự xóa chứng từ hoặc tự thu lại tiền |

Với mỗi tiêu chí, BA phải nêu rõ nguồn kiểm tra: màn hình nghiệp vụ, phản hồi nơi thực hiện, chứng từ điều chỉnh, giao dịch thanh toán hoặc nhật ký theo quyền. Kiểm tra một màn hình hiển thị “thành công” không đủ chứng minh cả chuỗi đã hoàn tất.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa trong yêu cầu nghiệp vụ |
|---|---|---|
| Gộp đề nghị với phê duyệt | Bất kỳ người tiếp nhận nào cũng làm thay đổi quyền thực hiện | Tách H-A-01 khỏi PD-A-01; kiểm tra người duyệt, quyền, chỉ định và phiên bản trước khi cho phép áp dụng quyết định |
| Dùng “chưa trả kết quả” làm “chưa làm” | Hủy nhầm hoạt động đang thực hiện | Thay màn hình kết quả trống bằng xác nhận XN-A-01 từ nơi thực hiện, có nguồn, thời điểm, phiên bản và kiểm tra xung đột trước chốt |
| Xem `Task` đã nhận là đã thực hiện | Từ chối/hủy sai vì hiểu nhầm mốc vận hành | Tách mốc nhận hàng đợi với mốc bắt đầu đã thống nhất; yêu cầu nguồn chịu trách nhiệm xác nhận mốc thứ hai, không kết luận từ nhãn “đã nhận” |
| Hủy rồi xóa bản ghi | Mất căn cứ đối chiếu, không giải thích được chứng từ gốc | Giữ CD-A v3, quyết định và lịch sử; tạo liên kết DC-A-01 đến dòng phí gốc thay vì xóa chỉ định hoặc sửa số tiền gốc cho khớp |
| Hủy A rồi hoàn cả phiếu thu | Hoàn cả phần của B | Đối chiếu phân bổ: chỉ đề xuất phần A 180.000 sau xác minh, không lấy tổng phiếu NB 450.000; giữ 270.000 đã nộp cho B |
| Hoàn toàn bộ giá dịch vụ cho NB | Hoàn cả khoản BH chưa trả | Thay đề xuất hoàn giá A 600.000 bằng đối soát NB thực nộp 180.000; giảm phải thu BH 420.000 bằng điều chỉnh được duyệt, không chi khoản này cho NB |
| Trừ số phải thu BH vào tiền phải trả lại NB | Che khoản thu vượt, chuyển rủi ro sai bên | Mở riêng NB thu vượt 180.000 và BH còn phải thu 430.000; không dùng tổng âm 250.000 để từ chối hoàn hoặc thu thêm từ NB khi ca không có căn cứ bù trừ |
| Bản tin lặp tạo lại điều chỉnh | Giảm phí hoặc chi hai lần | Tra hồ sơ hủy, CD-A, dòng phí và phiên bản DC-A-01; trả lại kết quả xử lý cũ kèm dấu vết nhận lặp, kể cả khi mã bản tin mới |
| Cổng thanh toán chưa phản hồi thì tạo lệnh mới | Giao dịch cũ thành công muộn, phát sinh hoàn trùng | Giữ HT-A-01/GD-H-A-01 ở trạng thái chưa rõ, tra cứu giao dịch gốc và phần tiền đang giữ cho hồ sơ đó trước khi xem xét thao tác tiếp theo |
| Xem FHIR là chính sách hoàn phí | Gán cho chuẩn trao đổi dữ liệu một quyết định không thuộc phạm vi | Dùng FHIR để tra tài nguyên/trạng thái; ghi riêng căn cứ CS-HUY-01 v1 giả lập. Khi làm thật, xác minh chính sách và hợp đồng có hiệu lực, không dùng mã `revoked` làm chứng từ duyệt hoàn |

## Bài thực hành

Bốn bài dưới đây là bốn tình huống độc lập, không cộng số tiền hoặc suy diễn trạng thái từ ca sản phẩm mẫu sang bài tập. Giải từ phân loại bằng chứng, tính nghĩa vụ đến xử lý xung đột và thiết kế nghiệm thu.

### Bài tập 1. Phân loại bằng chứng

Một đề nghị hủy có đầy đủ lý do; màn hình chưa có kết quả; thu ngân thấy đã thu tiền; người phê duyệt chưa ký và nơi thực hiện chưa phản hồi.

1. Có đủ điều kiện hiển thị “đã hủy” không?
2. Hai loại bằng chứng quan trọng còn thiếu là gì?
3. Có được lập lệnh hoàn ngay không? Nêu trạng thái nên hiển thị.

### Bài tập 2. Tính theo từng bên

Ca độc lập `CD-X` có tổng nghĩa vụ 1.200.000 VND: người bệnh 360.000, bảo hiểm 840.000, đều đã xác nhận theo hợp đồng giả lập. Người bệnh đã nộp 200.000; bảo hiểm chưa trả. Không có khoản thu/hoàn nào khác. Hủy trước thực hiện được xác minh và phê duyệt; giả định riêng của bài tập là không giữ lại phí, điều chỉnh đã được duyệt.

1. Nghĩa vụ sau điều chỉnh của từng bên là bao nhiêu?
2. Khoản người bệnh có thể được đề xuất hoàn sau đối soát là bao nhiêu, và vì sao không phải 360.000?
3. Cơ sở giảm bao nhiêu khoản phải thu chưa thu của người bệnh và của bảo hiểm?
4. Còn cần những bước nào trước khi báo “đã hoàn”?

### Bài tập 3. Sự kiện đến muộn và yêu cầu gửi lại

Ca độc lập có khoản hoàn 150.000 VND được duyệt. Lệnh `GD-Z` đã gửi nhưng chưa có kết quả. Sau đó nhận sự kiện bắt đầu thực hiện có thời điểm phát sinh trước xác nhận chưa bắt đầu; cùng lúc nhân viên bấm gửi lại khoản hoàn.

Nêu cách xử lý ba việc: hồ sơ hủy, giao dịch GD-Z và thao tác gửi lại. Không quyết định chuyên môn và không giả định rằng có thể ngăn một giao dịch đã gửi.

### Bài tập 4. Thiết kế nghiệm thu cho hai chỉ định và bản tin lặp

Ca độc lập có hồ sơ `HS-TN-18`, lịch `LH-TN-10`, lượt `LK-TN-44` và hai chỉ định `CD-U v1`, `CD-V v1`. Nghĩa vụ đã được xác nhận theo hợp đồng giả lập:

| Chỉ định | Tổng nghĩa vụ (VND) | Phần người bệnh | Phần bảo hiểm | NB đã nộp | BH đã trả |
|---|---:|---:|---:|---:|---:|
| CD-U | 1.000.000 | 300.000 | 700.000 | 300.000 | 0 |
| CD-V | 500.000 | 100.000 | 400.000 | 100.000 | 100.000 |

Chỉ U có đề nghị, phê duyệt và xác nhận chưa bắt đầu hợp lệ cùng phiên bản; không có phí giữ lại, không có bên nộp khác hoặc khoản hoàn đang mở. Nghĩa vụ U được duyệt điều chỉnh về 0. Khoản hoàn NB cho U được duyệt, chi thành công và đối soát xong; sau đó hệ thống nhận lại bản tin hủy với mã bản tin mới nhưng cùng hồ sơ hủy/phạm vi nghĩa vụ. V không thay đổi.

Đầu ra: viết ba tiêu chí **Given–When–Then** cho (1) liên kết đối tượng và phạm vi hủy, (2) nghĩa vụ/tiền/công nợ từng bên sau hoàn, (3) bản tin lặp không tạo tác động tài chính mới. Nêu nguồn bằng chứng kiểm tra cho mỗi tiêu chí và tính số tiền cụ thể để nghiệm thu.

### Đáp án gợi ý bài thực hành

<details>
<summary>Bài tập 1: bằng chứng và trạng thái</summary>

1. Chưa đủ. Mới có đề nghị; chưa có quyết định và chưa có xác nhận điều kiện thực hiện.
2. Còn thiếu quyết định của người có thẩm quyền và xác nhận chưa bắt đầu/tiếp nhận quyết định từ nơi thực hiện, trên đúng chỉ định, phạm vi và phiên bản. Việc kiểm tra định danh/quyền vẫn cần có.
3. Không lập lệnh chi hoàn. Hiển thị “đã tiếp nhận, chờ phê duyệt/xác minh”. Trạng thái tiền là chưa đánh giá hoặc đang đối soát, không phải đã hoàn. Đã thu tiền không thay thế hai bằng chứng trên.

</details>

<details>
<summary>Bài tập 2: kiểm tra nghĩa vụ và dòng tiền</summary>

1. Nghĩa vụ mới: người bệnh 0, bảo hiểm 0 do điều chỉnh đã được duyệt theo giả định ca này.
2. Tiền thực nhận từ người bệnh là 200.000 nên khoản thu vượt có thể đề xuất xử lý hoàn là 200.000 VND, không phải 360.000. Cơ sở chưa nhận 160.000 còn lại từ người bệnh.
3. Trước điều chỉnh, người bệnh còn phải thu 160.000 và bảo hiểm còn phải thu 840.000. Sau điều chỉnh, hai khoản này về 0. Tổng giảm nghĩa vụ 1.200.000 gồm 1.000.000 giảm phải thu chưa thu và 200.000 khoản đã thu cần xử lý, không phải chi hoàn 1.200.000.
4. Cần xác minh người nhận/phương thức, kiểm tra không có hồ sơ hoàn đang mở, duyệt khoản hoàn, thực hiện chi, xác nhận giao dịch thành công và đối soát. Trong thời gian chờ, không ghi “đã hoàn”.

</details>

<details>
<summary>Bài tập 3: giữ sự thật và tránh tác động trùng</summary>

- Hồ sơ hủy: mở trạng thái xung đột, giữ thời điểm phát sinh và nhận; giao người có trách nhiệm xác minh. Không tiếp tục coi điều kiện chưa bắt đầu là chắc chắn, không xóa quyết định cũ.
- GD-Z: truy vấn trạng thái giao dịch gốc và phối hợp xử lý theo quy trình. Nếu còn khả năng ngừng thì yêu cầu xử lý trong phạm vi được phép; chỉ ghi ngừng khi đã có xác nhận. Nếu đã thành công, giữ chứng từ và mở rà soát, không tự thu lại.
- Gửi lại: không tạo khoản hoàn mới cho cùng phần tiền. Gắn lần thao tác với hồ sơ cũ và báo đang xác minh, tránh phát sinh hai khoản 150.000. Một phản hồi hết thời gian chờ không chứng minh tiền chưa đi.

</details>

<details>
<summary>Bài tập 4: ba tiêu chí nghiệm thu và phép đối soát</summary>

1. **Given** HS-TN-18/LK-TN-44 có U v1 và V v1, chỉ U đủ phê duyệt/xác nhận; **When** chốt hủy U; **Then** U giữ lịch sử cùng bằng chứng, V giữ nguyên; hồ sơ/lượt không bị xóa hoặc đóng chỉ vì hủy U, lịch LH-TN-10 không bị hủy toàn bộ theo suy luận. Kiểm tra bản ghi nguồn của hai chỉ định, hồ sơ/lượt/lịch và nhật ký thay đổi, vì phạm vi quyết định chỉ bao phủ U.
2. **Given** điều chỉnh U và hoàn NB đã được duyệt, chi thành công, đối soát; **When** nghiệm thu tiền; **Then** nghĩa vụ NB còn 100.000 và BH còn 400.000; hoàn NB đúng 300.000; thu ròng NB = 400.000 − 300.000 = 100.000, BH = 100.000; còn phải thu BH 300.000. Kiểm tra 200.000 thu ròng toàn ca + 300.000 công nợ = 500.000 nghĩa vụ còn lại của V. Giảm phần BH chưa thu của U 700.000 không tạo khoản hoàn. Nguồn kiểm tra: dòng phí, phân bổ thu, chứng từ điều chỉnh, giao dịch hoàn thành công và đối soát theo bên.
3. **Given** hồ sơ hủy U đã xử lý và phần 300.000 đã hoàn; **When** nhận bản tin mã mới nhưng cùng hồ sơ/phạm vi; **Then** ghi nhận lần nhận lặp, liên kết kết quả cũ, không thêm điều chỉnh hoặc khoản hoàn và không đổi V. Đối chiếu khóa hồ sơ hủy/chỉ định/dòng phí/phiên bản cùng danh sách chứng từ và giao dịch. Chỉ kiểm tra mã bản tin sẽ bỏ sót trùng tác động nghiệp vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người có quyền tiếp nhận đề nghị chưa chắc có quyền hủy hoặc duyệt chi?
2. Một xác nhận “chưa có kết quả” thiếu điều gì để dùng làm bằng chứng chưa thực hiện?
3. Vì sao phê duyệt hủy và mốc hủy có hiệu lực nên tách nhau khi có nhiều hệ thống?
4. Bảo hiểm chưa trả 420.000 cho A, vậy khoản 420.000 giảm đi nằm ở đâu trong ca chuẩn?
5. Vì sao giao dịch đang xử lý phải được tính đến khi tiếp nhận đề nghị hoàn mới?
6. Dữ liệu nào cần giữ khi sự kiện bắt đầu thực hiện đến sau hồ sơ hủy?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Mỗi thao tác có trách nhiệm và rủi ro khác nhau. Quyền phải căn cứ phân công, hạn mức và kiểm soát xung đột, không suy từ quyền xem hồ sơ.
2. Thiếu xác nhận hoạt động thực tế từ nơi thực hiện, phạm vi nguồn, thời điểm, phiên bản và kiểm soát thay đổi. Kết quả có thể xuất hiện sau khi công việc đã bắt đầu.
3. Quyết định cho phép xử lý không chứng minh đầu nhận đã tiếp nhận, chưa bắt đầu và không còn xung đột. Tách mốc giúp không báo thành công sớm.
4. Giảm khoản phải thu chưa thu bảo hiểm của A. Không có dòng tiền 420.000 để trả cho người bệnh; phần BH của B còn phải thu 430.000.
5. Giao dịch cũ có thể thành công sau đó. Bỏ qua phần đang xử lý khiến cùng một khoản tiền được đề xuất/chi hai lần.
6. Mã nguồn/sự kiện, đúng chỉ định và phiên bản, thời điểm phát sinh, thời điểm nhận, bằng chứng xác nhận trước đó, quyết định, tác động tiền đã xảy ra và hồ sơ rà soát có người phụ trách.

</details>

## Checklist nghiệm thu

- [ ] Đề nghị, quyết định, xác nhận nơi thực hiện và chứng từ hoàn được tách rõ.
- [ ] Định nghĩa “bắt đầu thực hiện” được thống nhất theo dịch vụ, không suy từ việc có kết quả.
- [ ] Quyền hủy, quyền xác nhận, quyền điều chỉnh và quyền chi có căn cứ riêng.
- [ ] Xác nhận gắn đúng chỉ định, phiên bản, đầu nhận và phạm vi nguồn; có xử lý khi xác nhận mất hiệu lực.
- [ ] Mất kết nối, đã bắt đầu hoặc trạng thái mâu thuẫn không đi thẳng qua luồng hủy trước thực hiện.
- [ ] Hủy một chỉ định không tự hủy lịch, lượt hoặc chỉ định còn lại.
- [ ] Phân biệt nghĩa vụ đã xác nhận, dự toán quyền lợi, tiền đã thu và tiền hoàn thực tế.
- [ ] Tính được điều chỉnh, công nợ, khoản thu vượt và tiền hoàn cho từng bên, không tự bù trừ chéo.
- [ ] Không có hành động chi hoàn tự động chỉ vì nhận sự kiện hủy.
- [ ] Giao dịch đang xử lý và phản hồi muộn không tạo khoản hoàn trùng.
- [ ] Có nhánh xung đột trước/sau chi, không xóa chứng từ hoặc tự thu lại tiền.
- [ ] Căn cứ giả lập được ghi là giả lập; không gán chính sách hoàn tiền cho FHIR hoặc quy định chưa kiểm chứng.
- [ ] Nhật ký, phiên bản và hồ sơ tài chính đủ liên kết nhưng chỉ mở cho người có quyền.

## Tài liệu tham khảo

Các nguồn dưới đây là trang chính thức HL7 FHIR **R4, phiên bản 4.0.1**, được mở để đối chiếu nghĩa tài nguyên/trạng thái. Bài cố định phiên bản tham khảo, không khẳng định đây là phiên bản mới nhất. Các quy tắc tiền và phân quyền trong ca mẫu là mô hình thiết kế giả lập, không được HL7 chứng nhận hay quy định.

- [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): ranh giới bản ghi yêu cầu dịch vụ và quan hệ với công việc/kết quả.
- [HL7 FHIR R4 — RequestStatus](https://hl7.org/fhir/R4/codesystem-request-status.html): ý nghĩa các trạng thái, đặc biệt `revoked`, `completed` và `entered-in-error`.
- [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): theo dõi một công việc xử lý; cần đọc trạng thái trong đúng ngữ cảnh nhiệm vụ, không suy một trạng thái tác vụ thành kết luận tài chính.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra dấu vết sự kiện kiểm toán, đặc biệt kiểm soát quyền truy cập nhật ký và tính toàn vẹn của bản ghi.
- [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra nguồn gốc, tác nhân và hoạt động tạo/thay đổi phiên bản tài nguyên; phân biệt với sự kiện kiểm toán.

Khi triển khai, cần xác minh quy trình đã phê duyệt của cơ sở, điều kiện hợp đồng từng bên trả tiền và quy định chứng từ có hiệu lực. Nếu chưa có căn cứ, yêu cầu nghiệp vụ phải nêu rõ phần chờ xác minh thay vì tự đặt một nghĩa vụ thanh toán hay một quyền được hoàn.
