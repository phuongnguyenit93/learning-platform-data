# Liên kết lượt ngoại trú với đợt nội trú phát sinh tiếp theo

> **Trọng tâm bài học:** Thiết kế liên kết có căn cứ giữa lượt ngoại trú và đợt nội trú phát sinh tiếp theo, không biến chúng thành cùng một đối tượng. **Nguyên tắc cốt lõi:** Xác nhận quan hệ phải dựa trên đúng định danh, phiên bản căn cứ và thẩm quyền; việc nối hai đầu không tự chuyển quyền xem, nguồn kết quả hoặc số tiền đã thu.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt bảy đối tượng vận hành và chỉ ra vì sao cùng người bệnh không đủ để xác nhận liên kết.
2. Thiết kế bản ghi liên kết có hai trục trạng thái, khóa theo phạm vi cấp mã và dấu vết người duyệt.
3. Xử lý cấp mã muộn, gửi lặp, xung đột mã và căn cứ bị rút mà không tạo đợt giả hoặc xóa lịch sử.
4. Kiểm chứng quyền theo nhiệm vụ và truy được nguồn, phiên bản, thông báo đính chính của kết quả bàn giao.
5. Đối chiếu phí, trách nhiệm từng bên, tạm ứng, hoàn và phải thu của hai tài khoản mà không cộng đôi tiền.

## 1. Vấn đề nghiệp vụ và giới hạn bài học

Một lượt ngoại trú có thể được nhắc đến trong hồ sơ tiếp nhận của một đợt nội trú phát sinh sau đó. Hai bên cần biết đang bàn giao việc gì, ai đã xác nhận quan hệ này, dữ liệu nào được phép xem và khoản thu nào vẫn thuộc lượt ban đầu. Việc đó không đồng nghĩa hai lượt trở thành một, cũng không có nghĩa mọi đợt nội trú sau một lượt ngoại trú đều bắt nguồn từ lượt ấy.

Bài học thuộc phạm vi **phân tích vận hành cơ sở y tế**: tiếp nhận căn cứ đã được ban hành, xác minh định danh, ghi liên kết, bàn giao và đối soát. Quyết định của vai trò có thẩm quyền được coi là **đầu vào có mã và phiên bản**. Bài không xác định khi nào một người cần nhập viện, không phân tích chỉ định nhập viện, chẩn đoán hoặc điều trị. Không dùng dữ liệu giả lập dưới đây làm quy tắc chuyên môn hay quy tắc chi trả thực tế.

Trọng tâm không phải học lại kỹ thuật BA cơ bản, mà là trả lời những câu hỏi đặc thù:

- Liên kết chính xác giữa những đối tượng nào, với ý nghĩa nào?
- Nếu mã đợt nội trú chưa được cấp thì giữ dấu vết bàn giao ra sao?
- Nếu quyết định bị rút, dữ liệu bị nhập trùng hoặc chọn sai người thì sửa gì, không sửa gì?
- Quyền xem dữ liệu đi theo nhiệm vụ nào, có tự mở rộng vì xuất hiện liên kết không?
- Tiền của lượt ngoại trú, tiền của đợt nội trú và tiền tạm ứng được kiểm soát thế nào để không cộng đôi?

Toàn bộ mã, tổ chức, thời điểm và số tiền trong bài đều giả lập. Những tên trạng thái và cấu trúc dữ liệu được đề xuất là **mô hình vận hành của tình huống học tập**, không phải yêu cầu áp dụng thống nhất cho mọi bệnh viện.

## 2. Tách đối tượng trước khi nối quy trình

### 2.1. Bảy đối tượng không được đánh đồng

| Đối tượng | Trả lời câu hỏi | Ví dụ giả lập | Không được suy ra từ nó |
|---|---|---|---|
| Hồ sơ người bệnh | Dữ liệu đang nói về ai trong phạm vi hệ thống nào? | `P-DEMO-071` | Một người chỉ có một lượt phục vụ |
| Lịch hẹn | Kế hoạch đến cơ sở khi nào, tại đâu? | `APT-071` | Người đã đến hoặc đợt nội trú đã bắt đầu |
| Lượt ngoại trú | Lần tương tác ngoại trú cụ thể được quản lý như thế nào? | `OUT-071` | Nó tự biến thành đợt nội trú khi có liên kết |
| Căn cứ chuyển tiếp đã ban hành | Vai trò có thẩm quyền đã ghi nhận yêu cầu chuyển tiếp nào? | `DEC-071`, phiên bản 1 | Nhân viên tạo liên kết được quyền sửa nội dung quyết định |
| Yêu cầu bàn giao hành chính | Bên gửi đang yêu cầu bên nhận đối chiếu và tiếp nhận công việc nào? | `HOF-071` | Đã có đợt nội trú thực tế hoặc đã có mã chính thức |
| Đợt nội trú | Đợt tiếp nhận nội trú cụ thể, độc lập với lượt ngoại trú | `IN-071` | Mọi dữ liệu và tiền của lượt trước đã chuyển sang đây |
| Liên kết có kiểm soát | Ai xác nhận quan hệ giữa nguồn và đích, theo căn cứ nào? | `LNK-071` | Có quyền hợp nhất hồ sơ, sao chép kết quả hoặc mở toàn bộ quyền truy cập |

Chỉ định dịch vụ và kết quả là các đối tượng khác nữa. Trong bài, chúng chỉ được xét ở góc độ **mã đối tượng, lượt phát sinh, trạng thái hành chính, phiên bản và quyền tham chiếu**. Không mô tả nội dung chuyên môn. Một kết quả do lượt ngoại trú tạo ra vẫn giữ nguồn gốc ấy dù người được phép có thể tham chiếu nó từ đợt nội trú.

Phân biệt lịch hẹn với lượt thực tế phù hợp với ranh giới của tài nguyên Appointment và Encounter trong FHIR. FHIR cũng nêu rằng cách cơ sở chia và nhóm Encounter có thể khác nhau. Vì vậy phải khảo sát ranh giới tại đơn vị thay vì suy ra một cấu trúc chung chỉ từ tên “lượt” hay “đợt”. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html).

### 2.2. Liên kết không phải quan hệ đồng nhất

Có thể đọc liên kết như sau:

> “Lượt `OUT-071` là nguồn bàn giao hành chính được xác nhận cho đợt `IN-071`, theo căn cứ `DEC-071/v1`, trong phạm vi dữ liệu và trách nhiệm ghi trên `HOF-071`.”

Không đọc nó thành:

> “`OUT-071` chính là `IN-071`, cùng một số dư, một trạng thái và một bộ quyền.”

Hai đối tượng có thể cùng thuộc `P-DEMO-071`, nhưng vẫn có mã, đơn vị chịu trách nhiệm, mốc phục vụ, tài khoản viện phí và lịch sử thay đổi riêng. Việc sửa liên kết không được âm thầm thay đổi những thông tin đó.

### 2.3. Số lượng liên kết không mặc định một-một

| Tình huống | Cách biểu diễn | Điểm kiểm soát |
|---|---|---|
| Một lượt ngoại trú không có đợt nội trú tiếp theo | Không có liên kết được xác nhận | Không tự tạo đợt để “đủ chuỗi” |
| Một lượt ngoại trú liên quan một đợt nội trú | Một liên kết có căn cứ riêng | Xác minh đúng người, đúng hai đầu và đúng phiên bản căn cứ |
| Nhiều lượt ngoại trú được chấp thuận làm nguồn tham chiếu cho một đợt nội trú | Nhiều liên kết phân loại rõ: nguồn bàn giao hoặc tài liệu hỗ trợ | Không đếm một đợt nội trú nhiều lần; không coi mọi nguồn là nguồn khởi phát |
| Một lượt ngoại trú được tham chiếu bởi nhiều đợt nội trú khác nhau trong lịch sử | Từng liên kết có căn cứ và lần phê duyệt riêng | Không tự tái sử dụng căn cứ cũ cho đợt mới |
| Có đợt nội trú nhưng chưa xác định nguồn ngoại trú | Đợt vẫn tồn tại theo quy trình của nó; liên kết ở hàng chờ | Không chọn lượt gần thời gian nhất làm nguồn mặc định |
| Hai mã đợt trông giống nhau nhưng chưa xác định trùng | Ghi nhận xung đột cần đối chiếu | Không gộp hai đợt chỉ để hoàn thành bàn giao |

Đây là các khả năng thiết kế cần được chính sách cơ sở cho phép, không phải cho phép tạo tùy ý quan hệ nhiều-nhiều. Nếu đơn vị chỉ cho phép một nguồn bàn giao chính, quy tắc đó phải được phát biểu và kiểm tra riêng. Các liên kết hỗ trợ không được lách quy tắc nguồn chính.

## 3. Căn cứ, thẩm quyền và điều kiện xác nhận

### 3.1. Đầu vào tối thiểu

Trước khi xác nhận một liên kết, bộ phận xử lý cần có:

1. Khóa người bệnh và phạm vi cấp mã; kết quả xác minh định danh theo quy trình cơ sở.
2. Khóa lượt ngoại trú nguồn, đơn vị quản lý và trạng thái được ghi nhận tại thời điểm bàn giao.
3. Mã, phiên bản, đơn vị phát hành và vai trò có thẩm quyền của căn cứ chuyển tiếp.
4. Yêu cầu bàn giao với mã duy nhất, bên gửi, bên nhận và danh mục công việc hành chính.
5. Khóa đợt nội trú đích đã được xác minh; hoặc mã yêu cầu tiếp nhận tạm thời nếu chưa có đợt được giải quyết định danh.
6. Loại liên kết, mục đích sử dụng dữ liệu và phạm vi quyền xem cần thiết.
7. Người xác nhận, thời điểm có hiệu lực và thời điểm ghi nhận trên hệ thống.

Không cần sao chép nội dung nhạy cảm của căn cứ vào mọi màn hình. Có thể lưu tham chiếu tới phiên bản đã ban hành và hiển thị những thuộc tính cần thiết cho người đang xử lý.

### 3.2. Ma trận trách nhiệm giả lập

| Vai trò | Được làm trong bài | Không được làm chỉ vì có vai trò này |
|---|---|---|
| Vai trò có thẩm quyền ban hành căn cứ | Cung cấp, sửa đổi hoặc rút căn cứ theo quy trình riêng | Bài không thiết kế tiêu chí chuyên môn của quyết định |
| Nhân viên bàn giao ngoại trú | Lập yêu cầu từ căn cứ hợp lệ, kiểm tra nguồn, bổ sung dữ liệu hành chính | Tự sửa căn cứ hoặc xác nhận thay bên nhận |
| Nhân viên tiếp nhận nội trú | Đối chiếu yêu cầu, xác nhận đợt đích trong phạm vi được phân công | Xem toàn bộ lịch sử người bệnh hoặc thay đổi viện phí |
| Người quản trị định danh được phân quyền | Xử lý nghi trùng, xác nhận ánh xạ mã, ghi quan hệ thay thế theo phê duyệt | Tự gộp các lượt phục vụ chỉ vì cùng một người |
| Người duyệt liên kết theo phân công | Xác nhận, bác bỏ, thu hồi hoặc thay thế liên kết có lý do | Đổi trạng thái đợt, rút căn cứ hay duyệt hoàn tiền ngoài quyền |
| Nhân viên viện phí | Đối soát dòng phí, tạm ứng, khoản thu, hoàn và trách nhiệm thanh toán | Sửa quyết định hoặc dùng liên kết làm bằng chứng bảo hiểm đã chấp nhận |
| Kiểm soát viên | Xem bằng chứng và lịch sử trong phạm vi kiểm tra | Sửa lại lịch sử để khớp báo cáo |

Cơ sở có thể gộp một số vai trò, nhưng phải ghi rõ quyền được cấp. Trong tình huống có rủi ro cao, người đề nghị sửa liên kết và người duyệt sửa được phân tách theo chính sách nội bộ. Không mặc định cứ là nhân viên tiếp nhận thì được duyệt mọi sửa sai.

### 3.3. Những kiểm tra hệ thống có thể làm

Hệ thống có thể kiểm tra tính hiện diện và phiên bản của căn cứ, quyền thao tác, hai đầu tham chiếu, xung đột mã, yêu cầu trùng và điều kiện trạng thái hành chính. Hệ thống không được biến các kiểm tra ấy thành một quyết định chuyên môn mới.

Các dữ kiện “cùng người”, “cách nhau ít giờ”, “cùng cơ sở” chỉ hỗ trợ tìm ứng viên. Không dữ kiện nào tự đủ để xác nhận quan hệ chuyển tiếp. Nếu định danh còn nghi ngờ, liên kết phải chờ xử lý; nhân viên không được chọn đại một đợt để vượt hàng chờ.

## 4. Mô hình dữ liệu nghiệp vụ có thể truy vết

### 4.1. Liên kết là một bản ghi độc lập

| Nhóm | Thuộc tính gợi ý | Ý nghĩa nghiệp vụ |
|---|---|---|
| Khóa | `linkId`, `version` | Định danh liên kết và phiên bản hiện tại |
| Nguồn | `sourceVisitKey`, `sourceSystem`, `sourceFacility` | Lượt ngoại trú nào, trong hệ thống và cơ sở nào |
| Đích | `targetEpisodeKey`, `targetSystem`, `targetFacility` | Đợt nội trú nào; được phép chưa xác định khi đang chờ |
| Đối chiếu tạm | `handoffRequestId`, `receivingRequestId` | Giữ liên tục bàn giao khi mã đợt chưa sẵn sàng |
| Căn cứ | `decisionId`, `decisionVersion`, `issuerScope` | Tham chiếu chính xác đầu vào đã được ban hành |
| Ý nghĩa | `relationshipType`, `purpose` | Nguồn bàn giao hay tham chiếu hỗ trợ; dùng để làm gì |
| Trạng thái | `linkStatus`, `targetResolution` | Đã được duyệt chưa và đã giải quyết mã đích chưa |
| Thời gian | `effectiveAt`, `recordedAt`, `endedAt` | Khi sự kiện có hiệu lực, khi nhập hệ thống, khi kết thúc hiệu lực |
| Trách nhiệm | `createdBy`, `confirmedBy`, `ownerUnit` | Ai tạo, ai duyệt và đơn vị đang xử lý |
| Sửa sai | `reasonCode`, `replacesLinkId`, `changeReference` | Lý do, bản bị thay và bằng chứng xử lý |

Khóa nghiệp vụ nên bao gồm phạm vi hệ thống/cơ sở cấp mã. Chuỗi `IN-071` tại cơ sở A không mặc nhiên là cùng đợt với `IN-071` tại cơ sở B. Số thứ tự hay số giường cũng không phải khóa định danh đợt.

Không cần đặt số tiền vào liên kết. Liên kết tham chiếu tới công việc đối soát khi cần; các dòng phí, khoản thu và phân bổ vẫn do sổ viện phí quản lý.

### 4.2. Hai trục trạng thái khác nhau

**Trạng thái liên kết:**

- `PENDING`: đề nghị đã ghi nhận nhưng chưa đủ điều kiện xác nhận.
- `CONFIRMED`: người có quyền đã xác nhận các điều kiện theo chính sách.
- `REJECTED`: đề nghị không được chấp nhận, giữ nguyên lý do.
- `REVOKED`: liên kết từng được xác nhận nhưng bị thu hồi hiệu lực, có lý do và mốc hiệu lực.
- `SUPERSEDED`: liên kết bị thay thế bằng bản ghi khác được duyệt; vẫn truy được bản thay thế.

**Tình trạng giải quyết đích:**

- `UNRESOLVED`: chỉ biết mã yêu cầu bàn giao/tiếp nhận, chưa xác định đợt.
- `RESOLVED`: xác định được khóa đợt chính xác và đã kiểm tra định danh.
- `CONFLICT`: có mã không khớp, nhiều ứng viên hoặc nghi trùng cần con người xử lý.

Trong mô hình này, chỉ cho phép `CONFIRMED` khi `targetResolution = RESOLVED`, định danh đã được xác minh, căn cứ đủ điều kiện và người xác nhận có quyền. Không dùng `CONFIRMED` để diễn đạt “bên nhận đã đọc tin nhắn”. Xác nhận đã nhận yêu cầu bàn giao là một sự kiện công việc riêng, có thể xảy ra khi liên kết vẫn `PENDING`.

Trạng thái lượt ngoại trú, đợt nội trú và căn cứ không nằm trên hai trục này. Ví dụ, đợt đích bị hủy không tự động có nghĩa liên kết ban đầu là nhập sai. Giao diện phải hiển thị cả **liên kết từng được xác nhận** và **đích hiện đã hủy**; hành động tiếp theo dựa trên quy trình, không xóa dấu vết lịch sử.

### 4.3. Sơ đồ ranh giới

```mermaid
flowchart LR
    P["Hồ sơ người bệnh"] --> O["Lượt ngoại trú"]
    P --> I["Đợt nội trú"]
    A["Lịch hẹn"] -. kế hoạch riêng .-> O
    D["Căn cứ có mã và phiên bản"] --> H["Yêu cầu bàn giao"]
    O --> H
    H --> L["Liên kết có trạng thái và phiên bản"]
    O --> L
    L --> I
    O --> FO["Sổ viện phí ngoại trú"]
    I --> FI["Sổ viện phí nội trú"]
    R["Kết quả có nguồn và phiên bản"] -. nguồn phát sinh .-> O
    L -. không sao chép hoặc chuyển quyền tự động .-> R
```

Mũi tên biểu diễn tham chiếu hoặc nguồn phát sinh, không biểu diễn hợp nhất dữ liệu. Trường hợp chưa có đợt đích, yêu cầu bàn giao và liên kết chờ vẫn có khóa riêng; không tạo một đợt nội trú giả để làm đầu mút.

## 5. Luồng bàn giao hành chính từ đầu đến cuối

### Bước 1. Nhận căn cứ đã ban hành

Bên gửi nhận tham chiếu căn cứ đúng phiên bản từ nguồn được phép. Ghi người gửi, thời điểm nhận và mã lượt nguồn. Nếu nguồn chỉ là tin nhắn không kiểm chứng được, đánh dấu thiếu bằng chứng và đưa vào hàng chờ; không coi đó là căn cứ chính thức.

### Bước 2. Tạo yêu cầu bàn giao duy nhất

Yêu cầu có mã `HOF`, mã người bệnh theo phạm vi được phép và mã lượt ngoại trú nguồn. Ghi rõ bên nhận cần làm gì: kiểm tra định danh, đối chiếu đợt, xác nhận đã nhận bộ dữ liệu hành chính hoặc trả lại yêu cầu thiếu dữ liệu. Không đưa hướng dẫn chuyên môn vào yêu cầu của bài này.

Mỗi lần gửi lại cùng yêu cầu phải được nhận diện là gửi lại, không phải một yêu cầu mới. Khóa chống lặp có thể dựa trên nguồn gửi, mã yêu cầu và phiên bản sự kiện; chính sách phải phân biệt “gửi lại cùng sự kiện” với “gửi bản sửa đổi”.

### Bước 3. Bên nhận xác nhận công việc đã đến

Bên nhận ghi sự kiện đã nhận, người nhận và mã yêu cầu tiếp nhận. Đây là bằng chứng bàn giao công việc, chưa chứng minh đã có đợt nội trú. Nếu thiếu mã đích, giữ `PENDING/UNRESOLVED`, công khai người chịu trách nhiệm và hạn đối soát do cơ sở quy định.

### Bước 4. Giải quyết định danh đợt đích

Khi có đợt, đối chiếu mã yêu cầu, hồ sơ người bệnh, cơ sở, nguồn cấp mã và căn cứ. Chỉ “mã vừa cấp” là chưa đủ: cần biết mã ấy dành cho yêu cầu nào. Nếu có hai ứng viên hoặc hồ sơ người bệnh không khớp, đổi sang `CONFLICT` và chuyển cho vai trò xử lý phù hợp.

### Bước 5. Xác nhận liên kết

Người có quyền kiểm tra các điều kiện, xác nhận liên kết và ghi thời điểm hiệu lực. Chỉ gắn các tham chiếu hành chính cần thiết, không tự chuyển chủ sở hữu dữ liệu, dịch vụ hoặc khoản thu.

Nếu hai người cùng sửa, bản cập nhật phải dựa trên phiên bản hiện còn hiệu lực. Người xử lý bản cũ phải đọc lại thay đổi trước khi xác nhận, tránh ghi đè lần thu hồi hoặc kết quả xác minh vừa có.

### Bước 6. Bàn giao các việc còn mở

Bảng công việc cần nêu từng việc, bên chịu trách nhiệm, hạn xử lý và bằng chứng hoàn thành. Ví dụ: xác nhận đã nhận hồ sơ hành chính, giải quyết phí chờ đối soát, cập nhật mã đích còn thiếu. Không dùng một ô “đã chuyển xong” thay cho tất cả các việc.

Lượt ngoại trú chỉ đóng theo điều kiện hoàn tất của chính nó. Đợt nội trú chỉ thay đổi trạng thái theo quy trình tiếp nhận của chính nó. Việc tạo liên kết không đóng lượt nguồn hoặc kích hoạt đợt đích.

### Bước 7. Đối soát và lưu vết

Kiểm tra liên kết, sự kiện bàn giao và viện phí theo ba nhóm độc lập. Nếu viện phí chưa xong, vẫn phản ánh đúng tình trạng đã xác nhận liên kết nhưng còn công việc tài chính mở, thay vì xóa liên kết hoặc giả vờ đã hoàn tất toàn bộ.

## 6. Cấp mã muộn, gửi lặp và dữ liệu đến không đúng thứ tự

### 6.1. Phân biệt “chưa có đợt” và “đợt có khóa nội bộ nhưng chưa có mã hiển thị”

Hai tình huống này cần xử lý khác nhau:

- **Chưa xác định được đợt:** chỉ có yêu cầu tiếp nhận. `targetEpisodeKey` chưa có, liên kết chưa được xác nhận.
- **Đã xác định đợt bằng khóa nội bộ ổn định, mã hiển thị cấp sau:** có thể dùng khóa nội bộ làm tham chiếu nếu cơ sở đã công nhận nó là định danh hợp lệ của đợt. Mã hiển thị bổ sung sau không làm phát sinh đợt mới hoặc liên kết mới.

Không lấy một mã tạm không rõ phạm vi rồi giả định nó là khóa đợt chính thức. Hợp đồng trao đổi dữ liệu phải nói rõ loại mã, đơn vị cấp, thời hạn dùng và cách ánh xạ.

### 6.2. Nhật ký sự kiện giả lập

| Thời điểm | Sự kiện | Kết quả cần thấy |
|---|---|---|
| 12/08/2026 09:10 +07:00 | Nhận `DEC-071/v1` đã ban hành | Có căn cứ tham chiếu, chưa suy ra đã có đợt |
| 09:15 | Gửi `HOF-071`, nhận `REQ-IN-071` | Liên kết `PENDING/UNRESOLVED`; có người phụ trách |
| 09:17 | Gửi lại cùng thông điệp do mất phản hồi | Trả lại kết quả đã nhận; không tạo thêm liên kết |
| 09:30 | Nguồn tiếp nhận thông báo `IN-071` gắn `REQ-IN-071` | Bắt đầu kiểm tra mã, người bệnh và phạm vi cấp mã |
| 09:35 | Người có quyền xác nhận `LNK-071/v1` | `CONFIRMED/RESOLVED`; hai đầu vẫn độc lập |
| 09:42 | Một bản tin cũ báo chưa có mã đích đến muộn | Lưu việc nhận muộn, không làm liên kết quay về chưa giải quyết |

Mốc trong bảng là dữ liệu học tập, không phải thời hạn xử lý bắt buộc. Cần phân biệt `effectiveAt` của sự kiện nguồn với `recordedAt` của hệ thống nhận để tra cứu được vì sao cùng một báo cáo có thể thay đổi sau khi nhận dữ liệu muộn.

### 6.3. Những bảo vệ cần có

- Cùng mã sự kiện và cùng phiên bản gửi lại: không tạo thêm hiệu lực nghiệp vụ.
- Cùng mã sự kiện nhưng nội dung xung đột: không coi là gửi lại bình thường; đưa vào đối soát và giữ bằng chứng nguồn.
- Căn cứ bị rút đến trước yêu cầu tạo liên kết: giữ trạng thái đã biết của căn cứ; bản tin tạo đến muộn không được bỏ qua việc rút đã được xác nhận.
- Mã chính thức cấp sau: ghi ánh xạ tới khóa ổn định, giữ mã cũ trong lịch sử tra cứu, không xóa dấu vết bàn giao ban đầu.
- Mất kết nối: bên gửi thấy đang chờ phản hồi; không hiển thị “đã xác nhận liên kết” chỉ vì đã xếp hàng gửi.

## 7. Hủy, sửa sai và nghi trùng: mỗi việc một phạm vi

| Ngoại lệ | Xử lý đúng phạm vi | Không làm tự động |
|---|---|---|
| Căn cứ bị rút trước khi liên kết được xác nhận | Ghi phiên bản rút; ngăn xác nhận từ căn cứ không còn đáp ứng điều kiện; kết thúc đề nghị với lý do thích hợp | Không xóa yêu cầu bàn giao đã gửi |
| Căn cứ bị sửa sau khi liên kết đã xác nhận | Giữ bản căn cứ đã dùng; đánh giá thay đổi theo thẩm quyền, tạo tác vụ rà soát hiệu lực và cập nhật có phiên bản nếu cần | Không ghi đè căn cứ lịch sử bằng bản mới mà mất dấu |
| Đợt đích dự kiến bị hủy | Ghi sự kiện hủy ở đợt; phản ánh trên màn hình liên kết và xử lý công việc còn mở | Không kết luận lượt ngoại trú hoặc tất cả dịch vụ của nó đã bị hủy |
| Đã liên kết nhầm hai đợt của cùng người | Người được phân quyền duyệt thu hồi/thay thế liên kết; lưu đầu mút cũ và bản mới | Không đổi mã đợt cũ tại chỗ để che sai sót |
| Liên kết nhầm sang người khác | Hạn chế tiếp tục phát tán dữ liệu, giao người có quyền xử lý sự cố; sửa liên kết và rà soát truy cập đã xảy ra | Không chỉ đổi đầu mút rồi coi như chưa từng lộ dữ liệu |
| Nghi hai hồ sơ người bệnh là trùng | Chờ quy trình xác minh và phê duyệt định danh, sử dụng kết quả ánh xạ được ban hành làm đầu vào | Không hợp nhất hồ sơ, đợt, hóa đơn hoặc kết quả tại màn hình liên kết |
| Hai liên kết cùng trỏ đúng một cặp và cùng ý nghĩa | Chống tạo lặp; nếu đã tồn tại trùng thì xác định bản có hiệu lực, bản bị thay thế và lý do | Không cộng hai lần vào báo cáo hoặc tự xóa một bản |
| Hai yêu cầu tiếp nhận cho cùng một căn cứ | Làm rõ là gửi lặp hay hai yêu cầu khác nhau có căn cứ riêng | Không tạo hai đợt chỉ để xử lý hết hàng chờ |

Một đợt thực tế đã phát sinh không được biến thành “chưa từng tồn tại” chỉ bằng thao tác hủy liên kết. Ngược lại, thu hồi liên kết sai không phải thu hồi mọi dịch vụ đã phát sinh đúng tại hai đầu. Sửa tiền, sửa dữ liệu và sửa quyền có thể là các tác vụ liên quan, nhưng phải có chủ trách nhiệm và bằng chứng hoàn thành riêng.

## 8. Giữ nguyên nguồn chỉ định và phiên bản kết quả

Một danh mục bàn giao có thể tham chiếu các đối tượng đã có, nhưng phải phân biệt:

1. **Đã có đối tượng tại lượt nguồn:** giữ mã, nguồn tạo và phiên bản; bên nhận chỉ được tra cứu theo quyền.
2. **Đang chờ hoàn tất công việc tại nguồn:** ghi bên đang chịu trách nhiệm và trạng thái công việc, không tạo bản sao để giả vờ đã xong.
3. **Đối tượng phát sinh độc lập tại đợt đích:** có mã và nguồn phát sinh của đích; quan hệ với đối tượng cũ chỉ được khai báo khi có quy tắc và thẩm quyền tương ứng.

Ví dụ giả lập: `RES-071/v1` thuộc đối tượng dịch vụ `SVC-OUT-03` của `OUT-071`. Bên nhận được phép tham chiếu nó. Khi đơn vị nguồn phát hành bản đính chính `RES-071/v2`, hệ thống giữ quan hệ phiên bản, thông báo có bản mới cho đúng vai trò được phép và lưu người đã tiếp nhận thông báo. Không sao chép `v2` thành một kết quả mới của `IN-071`; không sửa âm thầm một bản chụp đã bàn giao mà mất thông tin bản ban đầu.

Việc bên nhận có sử dụng nội dung chuyên môn hay không nằm ngoài bài. Ở đây chỉ xác định **được thấy phiên bản nào, nguồn nào phát hành và công việc thông báo đã hoàn tất chưa**.

## 9. Quyền truy cập không được “đi theo đường nối” một cách vô hạn

Liên kết tạo thêm khả năng tìm được dữ liệu liên quan, do đó cũng tạo rủi ro lộ dữ liệu nếu hệ thống coi mọi quan hệ là quyền truy cập.

Quyền cần được xét tại thời điểm thao tác, dựa trên vai trò, nhiệm vụ, cơ sở, mục đích và chính sách đang có hiệu lực. Quyền tạo liên kết khác quyền xem hồ sơ, tải tài liệu, sửa định danh, điều chỉnh phí và duyệt hoàn tiền.

Ví dụ trong tình huống học tập:

- Nhân viên tiếp nhận thấy mã lượt, thông tin định danh tối thiểu, tình trạng hồ sơ và công việc cần xử lý; không mặc nhiên thấy toàn bộ nội dung kết quả.
- Nhân viên viện phí thấy dòng phí, bên chịu trách nhiệm, phân bổ thu và chứng từ; liên kết không mở cho họ mọi tài liệu chuyên môn.
- Bên nhận chỉ thấy những mục được phép bàn giao. Một mục bị hạn chế hiển thị “cần người có quyền xử lý”, không tiết lộ nội dung trong thông báo lỗi.
- Khi nhiệm vụ kết thúc, quyền theo nhiệm vụ được rà soát theo chính sách; liên kết lịch sử vẫn còn nhưng không duy trì quyền xem vô thời hạn.
- Người bệnh hoặc người đại diện chỉ xem trong phạm vi được xác lập cho họ; quan hệ thanh toán không tự chứng minh quyền đại diện truy cập.

Ghi nhật ký việc tạo, xác nhận, xem, xuất, từ chối truy cập và thay thế liên kết. Không đặt toàn bộ nội dung nhạy cảm vào nhật ký thông báo chung. Cần truy được người thao tác, phạm vi, mục đích, đối tượng và kết quả thao tác theo quyền kiểm tra. FHIR phân biệt dấu vết nguồn gốc và sửa đổi tài nguyên qua Provenance với nhật ký sự kiện kiểm tra an ninh qua AuditEvent; hai góc nhìn này bổ sung nhau, không thay thế việc thiết kế quyền. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html), [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 10. Viện phí: liên kết không tạo thêm doanh thu hoặc tiền đã thu

### 10.1. Bốn lớp phải tách

| Lớp | Đối tượng quản lý | Sai lầm cần tránh |
|---|---|---|
| Phí phát sinh | Dòng phí gắn với dịch vụ và lượt/đợt phát sinh | Nhân bản phí ngoại trú sang nội trú chỉ vì có liên kết |
| Trách nhiệm thanh toán | Phần người bệnh, bên bảo hiểm hoặc bên bảo lãnh theo căn cứ được chấp nhận | Coi số dự kiến bảo hiểm là khoản đã được chấp nhận hoặc đã thu |
| Dòng tiền | Biên nhận thu, tiền tạm ứng, hoàn tiền | Cộng tạm ứng lần nữa khi phân bổ nó vào viện phí |
| Phân bổ và điều chỉnh | Khoản thu đã bù cho khoản nào, bút toán điều chỉnh nào được duyệt | “Chuyển tiền sang đợt khác” bằng cách sao chép chứng từ thu |

FHIR Account là mô hình tham khảo về đầu mối tài chính có liên quan tới phí, thanh toán, điều chỉnh và các bên chịu trách nhiệm. Nó không quyết định công thức chi trả của tình huống này; cách tính và phân bổ vẫn phải dựa trên chính sách, hợp đồng và quy trình viện phí đã được xác nhận. [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html).

### 10.2. Các nguyên tắc bảo toàn

- Một dòng phí có mã duy nhất và nơi phát sinh; hiển thị từ hai màn hình không tạo ra hai dòng phí.
- Một khoản tiền thực nhận chỉ có một sự kiện thu gốc. Phân bổ lại không phải thu thêm tiền.
- Liên kết hai lượt không tự gộp tài khoản viện phí, hóa đơn hoặc hồ sơ yêu cầu chi trả.
- Nếu được phép phân bổ lại tiền giữa hai tài khoản, cần chứng từ điều chuyển có hai vế, lý do, người duyệt và tham chiếu tới khoản thu gốc; tổng số tiền phân bổ không vượt số tiền khả dụng.
- Hủy dịch vụ sau thu phải xử lý trạng thái dịch vụ, điều chỉnh phí và quyết định hoàn theo quy trình có thẩm quyền. Hủy liên kết không thay cho các bước này.
- Chứng từ đã phát hành không bị xóa để khớp liên kết mới; điều chỉnh theo quy trình chứng từ được áp dụng tại cơ sở.
- Cùng một dòng phí không được đưa vào hai yêu cầu chi trả đang có hiệu lực chỉ do được nhìn thấy ở cả ngoại trú và nội trú.

### 10.3. Tình huống số liệu gốc

Giả định riêng của bài: hai tài khoản viện phí độc lập, mọi trách nhiệm bên trả tiền trong bảng đã được xác nhận bằng căn cứ giả lập; không có phí, thuế hoặc khoản khấu trừ khác. Đơn vị là đồng Việt Nam (VND). Chưa xét nhánh hủy ở mục tiếp theo.

| Nơi phát sinh | Phí thuần | Người bệnh chịu | Bảo hiểm chịu |
|---|---:|---:|---:|
| `OUT-071` | 500.000 | 200.000 | 300.000 |
| `IN-071` | 2.000.000 | 700.000 | 1.300.000 |
| Tổng duy nhất của hai nơi | 2.500.000 | 900.000 | 1.600.000 |

Tiền đã nhận:

- Người bệnh đã nộp 200.000 cho ngoại trú và 1.000.000 tạm ứng nội trú: tổng thực thu từ người bệnh 1.200.000.
- Bảo hiểm đã thanh toán 300.000 cho ngoại trú và 800.000 cho nội trú: tổng thực thu bảo hiểm 1.100.000.
- Tổng tiền thực nhận trước hoàn: 2.300.000.

Nếu chốt đúng dữ kiện này và khoản hoàn đã được duyệt, người bệnh được hoàn 300.000 do tạm ứng thừa; bảo hiểm còn phải thu 500.000. Sau hoàn, tiền thuần là 2.000.000 và khoản phải thu còn lại là 500.000. Tổng đối chiếu: **2.000.000 + 500.000 = 2.500.000**. Không coi 1.000.000 tạm ứng là doanh thu bổ sung ngoài phí 2.000.000 của đợt nội trú.

### 10.4. Nhánh thay thế: hủy dịch vụ sau thu

Đây là **nhánh thay thế của cùng tình huống**, xuất phát từ thời điểm chưa thực hiện khoản hoàn 300.000 ở trên. Không cộng dồn hai phương án hoàn.

Giả định một dịch vụ hành chính đủ điều kiện hủy theo quy trình đã được phê duyệt, chưa thực hiện và có dòng phí 200.000 thuộc `IN-071`. Trong số đó, người bệnh chịu 100.000 và bảo hiểm chịu 100.000. Người có thẩm quyền duyệt hủy/điều chỉnh; bài không tự xác định điều kiện chuyên môn hay điều kiện pháp lý của việc hủy.

Sau điều chỉnh:

| Nơi phát sinh | Phí thuần sau điều chỉnh | Người bệnh chịu | Bảo hiểm chịu |
|---|---:|---:|---:|
| `OUT-071` không đổi | 500.000 | 200.000 | 300.000 |
| `IN-071` sau giảm 200.000 | 1.800.000 | 600.000 | 1.200.000 |
| Tổng | 2.300.000 | 800.000 | 1.500.000 |

Với số tiền đã nhận vẫn là người bệnh 1.200.000 và bảo hiểm 1.100.000, tổng hoàn người bệnh được duyệt của nhánh này là **400.000**, bảo hiểm còn phải thu **400.000**. Sau hoàn, tiền thuần là **1.900.000**; đối chiếu **1.900.000 + 400.000 = 2.300.000**.

Nhánh hủy không phát sinh dòng phí ngoại trú mới, không làm biến mất căn cứ chuyển tiếp và không tự thu hồi liên kết. Nếu nhánh gốc đã hoàn 300.000 trước khi phát sinh điều chỉnh sau đó, phải đối soát số đã hoàn và chỉ xử lý phần chênh còn được duyệt; không hoàn lại toàn bộ 400.000 lần nữa.

## 11. Sản phẩm mẫu: từ mã tạm đến liên kết được xác nhận

### 11.1. Bối cảnh và dữ kiện

Cơ sở giả lập `CS-A` quản lý `P-DEMO-071`, lịch hẹn `APT-071` và lượt ngoại trú `OUT-071`. Vai trò có thẩm quyền đã ban hành `DEC-071/v1`. Nhân viên bàn giao được phép lập `HOF-071`; bộ phận tiếp nhận trả về `REQ-IN-071` nhưng chưa trả khóa đợt.

Tài liệu bàn giao tham chiếu `RES-071/v1` của lượt ngoại trú, có giới hạn quyền xem. Hai tài khoản viện phí độc lập như số liệu gốc ở mục 10.3. Một lần gửi lại thông điệp và một mã đợt nghi trùng sẽ được dùng để thử khả năng xử lý ngoại lệ. Đây là dữ kiện vận hành, không chứa lý do chuyên môn của quyết định.

### 11.2. Đường đi mong đợi

1. Ghi `LNK-071` ở `PENDING/UNRESOLVED`, gắn `HOF-071`, `REQ-IN-071` và căn cứ đúng phiên bản.
2. Bên nhận xác nhận đã nhận công việc, không tuyên bố liên kết đã hoàn tất.
3. Khi bản tin lặp tới, trả lại xác nhận cũ, không tạo `LNK-072` trùng.
4. Khi nguồn cấp mã gửi `IN-071`, kiểm tra mã này thuộc `REQ-IN-071` và cùng người bệnh đã xác minh.
5. Nếu đồng thời xuất hiện `IN-071-DUP` chưa có kết luận, ghi `CONFLICT` và chuyển đối soát; không chọn mã được nhận đầu tiên chỉ vì đến sớm.
6. Sau khi vai trò quản trị định danh/tiếp nhận có thẩm quyền cung cấp kết luận được duyệt rằng `IN-071` là đợt đích đúng, người được phân quyền xác nhận liên kết. Giữ dấu vết mã ứng viên bị loại; không suy ra hồ sơ khác đã được gộp.
7. Bên nhận truy cập danh mục bàn giao theo quyền. Khi `RES-071/v2` được phát hành, người được phép nhận thông báo phiên bản mới; nguồn phát sinh vẫn là `OUT-071`.
8. Viện phí đối soát hai tài khoản theo dòng phí duy nhất. Báo cáo tổng hợp hiển thị 2.500.000 ở nhánh gốc, không tăng tiền chỉ vì một lượt được tham chiếu từ nhiều màn hình.
9. Đóng từng tác vụ theo bằng chứng của nó. Các trạng thái lượt/đợt và việc hoàn tiền đi theo quy trình riêng, không bị thay đổi bởi nút xác nhận liên kết.

### 11.3. Tiêu chí để nghiệm thu nghiệp vụ ca này

| Mã | Điều cần chứng minh | Bằng chứng quan sát được |
|---|---|---|
| AC-01 | Chưa có đích thì không xác nhận liên kết | `PENDING/UNRESOLVED`, có người phụ trách và mã yêu cầu |
| AC-02 | Gửi lại không nhân bản | Một hiệu lực liên kết cho cùng yêu cầu/ý nghĩa, có nhật ký các lần nhận |
| AC-03 | Đích phải đúng người và đúng phạm vi mã | Kết quả đối chiếu và người xác nhận, không chỉ tên người bệnh |
| AC-04 | Xung đột không bị che bằng ghi đè | Lịch sử `CONFLICT`, kết luận xử lý và mã bị loại được truy vết |
| AC-05 | Căn cứ được tham chiếu theo phiên bản | Truy được `DEC-071/v1` đã dùng và thay đổi về sau nếu có |
| AC-06 | Hai lượt không bị hợp nhất | Giữ hai khóa, hai trạng thái và nguồn phát sinh độc lập |
| AC-07 | Quyền được xét cho từng thao tác | Người không có quyền không đọc được kết quả dù nhìn thấy liên kết |
| AC-08 | Không cộng đôi viện phí hoặc tiền thu | Dòng phí duy nhất, khoản thu gốc duy nhất và bảng đối chiếu đúng |
| AC-09 | Đính chính kết quả giữ nguồn và phiên bản | Truy được `RES-071/v1`, `v2`, bên phát hành và việc thông báo |
| AC-10 | Sửa liên kết không xóa lịch sử | Có bản cũ, lý do, người duyệt, mốc hiệu lực và bản thay thế nếu có |

### 11.4. Bộ hồ sơ đầu ra đã chốt của nhánh gốc

Bảng dưới là sản phẩm nghiệp vụ hoàn chỉnh để đối chiếu với AC-01 đến AC-10, không phải tài nguyên FHIR hay mẫu bắt buộc của cơ sở. Giả định kết luận định danh đã được duyệt, người duyệt liên kết có quyền và khoản hoàn nhánh gốc đã thực hiện bằng chứng từ hợp lệ. Nhánh hủy tại mục 10.4 không được cộng vào bản chốt này.

| Thành phần đầu ra | Giá trị giả lập được nghiệm thu | Bằng chứng hoặc việc còn mở |
|---|---|---|
| Hai đầu độc lập | Nguồn: hệ thống của `CS-A`, `OUT-071`; đích: hệ thống của `CS-A`, `IN-071`; cùng `P-DEMO-071` đã xác minh | Giữ khóa, trạng thái phục vụ và chủ trách nhiệm riêng của mỗi đầu |
| Căn cứ và bàn giao | `DEC-071/v1`, `HOF-071`, `REQ-IN-071`; loại quan hệ: nguồn bàn giao hành chính | Truy được bên phát hành, bên gửi, bên nhận và sự kiện bên nhận đã nhận công việc |
| Liên kết được xác nhận | `LNK-071/v1`: `CONFIRMED/RESOLVED`; người duyệt và mốc hiệu lực được ghi vào lịch sử | Kết luận đối chiếu được duyệt loại ứng viên `IN-071-DUP`; nhật ký còn giai đoạn chờ và xung đột trước đó |
| Gửi lại | Bản tin cùng sự kiện/phiên bản của `HOF-071` trả lại xác nhận đã có | Một hiệu lực liên kết, nhiều sự kiện nhận thông điệp được ghi nhận riêng |
| Dữ liệu tham chiếu | `RES-071/v1` và bản đính chính `RES-071/v2` cùng thuộc `SVC-OUT-03` tại `OUT-071` | Có bên phát hành, quan hệ phiên bản và bằng chứng người có quyền đã nhận thông báo bản mới |
| Quyền | Tiếp nhận chỉ xem nhóm hành chính cần cho nhiệm vụ; viện phí chỉ xem nhóm tài chính theo quyền | Thử xem nội dung kết quả ngoài phạm vi bị từ chối và có nhật ký, không tiết lộ nội dung trong thông báo |
| Viện phí nhánh gốc | Phí 2.500.000; người bệnh chịu 900.000; bảo hiểm chịu 1.600.000 | Hai sổ riêng đối chiếu theo mã dòng phí duy nhất, không sao chép phí sang đích |
| Dòng tiền và việc còn mở | Đã thu 2.300.000; đã hoàn người bệnh 300.000; tiền thuần 2.000.000; còn phải thu bảo hiểm 500.000 | Hoàn có người duyệt và chứng từ liên quan thu gốc; viện phí tiếp tục theo dõi 500.000, không ghi toàn bộ công nợ đã tất toán |
| Báo cáo sau đối soát | Một yêu cầu bàn giao, một liên kết được xác nhận đang hiệu lực, một đợt đích được xác định | Bản tin lặp và ứng viên bị loại không làm tăng ba chỉ số này |

### 11.5. Vì sao chọn thiết kế này và xử lý biên tiếp theo

- **Liên kết độc lập thay vì đổi loại lượt:** giữ nơi phát sinh và trách nhiệm từng bên; khi gắn nhầm đích, chỉ sửa quan hệ được duyệt, không viết lại lịch sử hai lượt.
- **Hai trục trạng thái thay vì một ô “đã chuyển”:** bên nhận có thể đã nhận việc nhưng chưa giải quyết mã. Hàng chờ không bị biến thành đợt nội trú đã xác định trong báo cáo.
- **Tham chiếu phiên bản thay vì sao chép kết quả:** đối chiếu được đúng bản đã bàn giao và bản đính chính. Quyền được xét lại tại lần truy cập chứ không được suy ra từ sự tồn tại của liên kết.
- **Sổ tài chính độc lập thay vì số dư trên liên kết:** khoản thu chỉ có một nguồn gốc; tạm ứng, phân bổ và hoàn được đối soát mà không tạo doanh thu mới khi đổi màn hình.

**Nhánh biên sau xác nhận:** nếu `IN-071` được thông báo đã hủy theo quy trình của đợt, màn hình giữ lịch sử `LNK-071/v1` từng được xác nhận và hiển thị trạng thái hủy của đích. Người phụ trách tạo tác vụ rà soát hiệu lực liên kết, việc đã bàn giao, quyền và viện phí; mỗi việc có kết luận/phê duyệt riêng. Không tự hủy `OUT-071`, xóa `RES-071`, hoàn toàn bộ tiền hoặc coi lần bàn giao trước chưa từng xảy ra.

## 12. Báo cáo vận hành và những sai lệch dễ gặp

### 12.1. Đếm đúng đối tượng

Báo cáo cần đặt tên rõ mẫu số và trạng thái:

- “Số yêu cầu bàn giao” đếm `handoffRequestId`, không phải số lần gửi thông điệp.
- “Số liên kết được xác nhận đang có hiệu lực” đếm liên kết theo phiên bản hiệu lực tại mốc chốt.
- “Số đợt nội trú có nguồn ngoại trú đã xác nhận” đếm khóa đợt đích duy nhất, không phải số liên kết.
- “Yêu cầu chờ mã đích” đếm công việc chưa giải quyết, không cộng vào số đợt nội trú đã xác định.
- “Số liên kết lịch sử có đích đã hủy” là một nhóm riêng nếu báo cáo cần phân tích; không trộn với số đợt đang hoạt động.

Nếu một đợt có ba liên kết nguồn hợp lệ, có thể có ba liên kết nhưng chỉ một đợt nội trú. Với báo cáo theo nguồn chính, phải áp dụng quy tắc nguồn chính được cơ sở phê duyệt, không chia đều tiền hoặc nhân doanh thu theo số liên kết.

Báo cáo theo thời điểm cần nói rõ dùng mốc hiệu lực nghiệp vụ hay mốc đã biết dữ liệu tại thời điểm lập báo cáo. Bản tin cấp mã muộn không được bị diễn giải thành một đợt mới phát sinh đúng lúc dữ liệu vừa tới.

## 13. Những quyết định BA cần chốt với đơn vị

Trước khi chuyển yêu cầu thành cấu hình hoặc tiêu chí nghiệm thu, cần có câu trả lời được phê duyệt cho các vấn đề sau:

- Đơn vị định nghĩa ranh giới lượt ngoại trú và đợt nội trú thế nào? Có đợt con hay chỉ có một mức quản lý?
- Loại căn cứ nào được chấp nhận làm đầu vào, ai ban hành, ai được xác nhận liên kết và ai duyệt sửa sai?
- Có một nguồn bàn giao chính hay nhiều nguồn? Các tham chiếu hỗ trợ được phân loại và báo cáo thế nào?
- Khóa nội bộ nào ổn định khi mã hiển thị cấp muộn? Khi có xung đột, ai chịu trách nhiệm giải quyết và trong thời hạn nội bộ nào?
- Bên nào hoàn thành công việc còn mở tại nguồn? Bên nào xác nhận đã nhận và xử lý các thông báo bổ sung?
- Ai được xem từng nhóm dữ liệu, trong thời gian nào và với mục đích nào? Thu hồi nhiệm vụ ảnh hưởng quyền ra sao?
- Có được điều chuyển tiền giữa tài khoản không, bằng loại chứng từ nào, ai duyệt? Dòng phí và khoản thu được chống ghi lặp ở đâu?
- Khi hủy hoặc thay thế liên kết, những tác vụ liên quan nào phải được đánh giá riêng: dữ liệu đã chia sẻ, thông báo đã gửi, viện phí, phiên bản kết quả, báo cáo?
- Báo cáo chốt theo thời điểm hiệu lực hay theo thời điểm hệ thống đã nhận dữ liệu? Có thể tái lập số liệu trước và sau khi nhận mã muộn không?

Một thiết kế tốt giữ được ba sự thật cùng lúc: **hai đối tượng phục vụ vẫn độc lập; mối liên hệ giữa chúng có căn cứ và người chịu trách nhiệm; dữ liệu và tiền không bị nhân bản bởi việc nối hai đối tượng**.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể (Sai → Đúng) |
|---|---|---|
| Nối lượt gần nhất cùng người | Nhầm dữ kiện gợi ý với căn cứ; dễ gắn nhầm đợt không có quan hệ được duyệt | “Gần nhất nên nối” → chỉ dùng để tìm ứng viên, đối chiếu căn cứ và đúng hai đầu trước khi xác nhận |
| Đổi loại lượt ngoại trú thành nội trú | Đồng nhất quan hệ với đối tượng; mất nguồn phát sinh và khả năng đối soát | “Đổi `OUT` thành `IN`” → giữ hai đối tượng độc lập cộng một liên kết có phiên bản |
| Bắt buộc có mã đích mới cho gửi bàn giao | Gộp bàn giao công việc với xác nhận liên kết; công việc biến mất khi mã cấp muộn | “Chưa có mã thì không ghi gì” → ghi mã yêu cầu ổn định, hàng chờ, người chịu trách nhiệm và tình trạng chưa giải quyết |
| Tạo đợt giả để lấp mã thiếu | Ưu tiên lấp trường bắt buộc hơn tính đúng dữ liệu; thống kê và công nợ sai | “Tạo `IN-TEMP` giả làm đợt” → chỉ tạo liên kết chờ; đợt do quy trình tiếp nhận xác lập, khóa nội bộ hợp lệ phải được công nhận rõ |
| Hủy liên kết kéo theo hủy mọi phí | Gộp phạm vi quan hệ với dịch vụ và chứng từ; sai số dư và mất chứng từ hợp lệ | “Thu hồi liên kết là hoàn tất hoàn tiền” → tách liên kết, dịch vụ, điều chỉnh và hoàn, mỗi bước đúng thẩm quyền |
| Sao chép khoản thu sang đích | Nhầm phân bổ với thu mới; ghi nhận hai lần cùng một khoản tiền | “Nhân đôi biên nhận” → tham chiếu thu gốc, dùng chứng từ điều chuyển được duyệt nếu có và kiểm tra tiền khả dụng |
| Sao chép kết quả rồi mất phiên bản | Nhầm tham chiếu với bản kết quả mới tại đích; bên nhận không biết có đính chính | “Chép `RES/v1` thành kết quả nội trú” → giữ nguồn, quan hệ `v1–v2`, thông báo và xác nhận tiếp nhận theo quyền |
| Cho xem mọi dữ liệu vì có liên kết | Nhầm quan hệ nghiệp vụ với quyền truy cập; lộ dữ liệu ngoài nhiệm vụ | “Có đường nối nên cho xem” → xét quyền từng đối tượng, thao tác và mục đích; từ chối không lộ nội dung |
| Xóa bản liên kết sai | Coi sửa sai là xóa lịch sử; không biết dữ liệu đã gửi cho ai | “Đổi đầu mút tại chỗ, xóa bản cũ” → thu hồi/thay thế có lý do, người duyệt, mốc hiệu lực và rà soát ảnh hưởng riêng |

## Bài thực hành

Bốn bài độc lập, tăng dần từ phân biệt đối tượng đến thiết kế tổng hợp. Mọi dữ kiện là giả lập; không cộng tiền hoặc gộp sự kiện giữa các bài.

### Bài 1. Phân loại trước khi nối

**Đầu vào:** Cơ sở `CS-B` có `P-DEMO-090`, `APT-090`, `OUT-090`, căn cứ đã ban hành `DEC-090/v1`, `HOF-090`, `IN-090` đã được xác minh và đề nghị `LNK-090`. Cả hai lượt cùng người bệnh. Nhân viên lập đề nghị không có quyền duyệt liên kết; chưa có ai duyệt.

**Đầu ra:** Lập bảng bảy mã với loại đối tượng; chọn hai trục trạng thái của `LNK-090`; viết hai điều không được tự thay đổi dù đã xác định đúng đợt. Giải thích vì sao cùng người không thay thế việc duyệt.

### Bài 2. Rút căn cứ đến trước bản tin tạo

**Đầu vào:** `HOF-091` gắn `DEC-091/v1`, chưa có đợt đích. Bên nhận đã xác nhận nhận công việc. Hệ thống đã xác minh sự kiện phiên bản mới rút căn cứ có hiệu lực trước lần xin xác nhận liên kết; sau đó bản tin tạo từ `v1` mới đến. Một lần gửi lại sự kiện rút có cùng mã sự kiện, phiên bản và nội dung. Theo chính sách giả lập của bài, đề nghị chưa từng xác nhận sẽ kết thúc ở `REJECTED` khi căn cứ đã bị rút.

**Đầu ra:** Lập bảng xử lý ba lần nhận (rút, tạo đến muộn, rút gửi lại), ghi trạng thái liên kết/đích cuối cùng, ít nhất ba thuộc tính lưu vết và bên được quyền xác nhận việc rút. Nêu vì sao không tạo đợt và không xóa `HOF-091`.

### Bài 3. Kết quả đính chính sau khi nhiệm vụ kết thúc

**Đầu vào:** `LNK-092` đã xác nhận `OUT-092` với `IN-092`; danh mục bàn giao ghi `RES-092/v1` phát sinh tại `OUT-092`. Nguồn phát hành `v2`. Nhân viên tiếp nhận A chỉ có quyền xem nhóm hành chính và nhiệm vụ đã kết thúc; nhân viên B có nhiệm vụ xử lý thông báo phiên bản mới và quyền tra cứu kết quả đang hiệu lực; nhân viên viện phí C chỉ có quyền tài chính. Người dùng A thử tải nội dung qua liên kết cũ. Quyền theo nhiệm vụ của A không còn hiệu lực.

**Đầu ra:** Lập ma trận A/B/C cho quyền xem nội dung và xử lý thông báo; mô tả bộ tham chiếu phiên bản cần giữ cùng nhật ký yêu cầu tải bị từ chối. Viết hai tiêu chí Given–When–Then cho cập nhật nguồn và từ chối truy cập, không mô tả cách sử dụng chuyên môn kết quả.

### Bài 4. Thiết kế và đối soát ca tổng hợp 082

Dùng dữ kiện sau như một ca độc lập, không cộng tiền với ca `071`:

- `P-DEMO-082` có hai lượt ngoại trú `OUT-082-A`, `OUT-082-B`.
- Căn cứ đã ban hành `DEC-082/v1` chỉ tham chiếu `OUT-082-A` làm nguồn bàn giao cho yêu cầu `HOF-082`.
- `OUT-082-B` gần thời điểm tiếp nhận hơn, nhưng chưa có căn cứ xác lập nó là nguồn bàn giao hay tham chiếu hỗ trợ.
- Bên nhận trả `REQ-IN-082`, mã đợt cấp muộn. Hai bản tin `IN-082-X` và `IN-082-Y` cùng nói mình thuộc yêu cầu này; chưa có kết luận xử lý.
- Một bản tin gửi lại `HOF-082` có cùng mã sự kiện và phiên bản như lần đầu.
- Phí ngoại trú của `OUT-082-A` là 400.000, người bệnh chịu 150.000, bảo hiểm chịu 250.000. Phí nội trú dự kiến trong bài là 1.600.000, người bệnh chịu 450.000, bảo hiểm chịu 1.150.000; chỉ dùng để tính khi đề cho rằng đã xác định đúng đợt và các trách nhiệm này đã được xác nhận.
- Người bệnh đã nộp ngoại trú 150.000 và tạm ứng nội trú 700.000; bảo hiểm mới thanh toán ngoại trú 250.000. Chưa thực hiện hoàn, chưa có điều chỉnh phí.

Yêu cầu:

1. Chọn nguồn bàn giao hợp lệ và giải thích vì sao không tự chọn lượt gần nhất.
2. Nêu trạng thái liên kết và tình trạng giải quyết đích trước khi có kết luận giữa hai mã nội trú.
3. Xác định bằng chứng cần có trước khi xác nhận liên kết; ai không được tự làm bước nào?
4. Nêu cách xử lý thông điệp lặp, bản tin mã đích đến muộn và trường hợp căn cứ bị rút trong lúc chờ.
5. Khi đã xác định đúng đợt và được chốt theo giả định đề, tính tổng phí, trách nhiệm mỗi bên, tiền người bệnh thừa cần được duyệt hoàn và khoản bảo hiểm còn phải thu. Không cộng tạm ứng vào phí.
6. Mô tả một dòng báo cáo đếm liên kết và một dòng báo cáo đếm đợt, bao gồm cách loại bản lặp.
7. Nêu cách giữ nguồn và phiên bản nếu một kết quả ngoại trú được đính chính sau bàn giao; không bàn về cách sử dụng chuyên môn kết quả đó.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Mã | Loại đối tượng |
|---|---|
| `P-DEMO-090` | Hồ sơ người bệnh |
| `APT-090` | Lịch hẹn |
| `OUT-090` | Lượt ngoại trú |
| `DEC-090/v1` | Căn cứ đã ban hành, tham chiếu đúng phiên bản |
| `HOF-090` | Yêu cầu bàn giao hành chính |
| `IN-090` | Đợt nội trú |
| `LNK-090` | Đề nghị liên kết độc lập |

Liên kết ở `PENDING/RESOLVED`: đã xác minh đích nhưng chưa được duyệt. Không đổi trạng thái/loại lượt và không chuyển khoản thu hay mở quyền xem vì việc biết đúng hai đầu không cấp thêm thẩm quyền. Cùng người chỉ xác nhận một thuộc tính; chưa chứng minh quan hệ có căn cứ và được người có quyền chấp thuận.

**Bài 2.**

| Lần nhận | Xử lý | Kết quả |
|---|---|---|
| Sự kiện rút đã xác minh | Giữ phiên bản rút, nguồn phát hành và mốc hiệu lực; chặn dùng căn cứ cũ | Đánh dấu căn cứ không đủ điều kiện, chờ đối soát đề nghị liên quan |
| Bản tin tạo từ `v1` đến muộn | Ghi nhận đã nhận bản tin, đối chiếu trạng thái mới đã biết; người có quyền kết thúc đề nghị theo chính sách đề | `REJECTED/UNRESOLVED`, có lý do căn cứ bị rút, không xác nhận liên kết |
| Sự kiện rút gửi lại | Nhận diện cùng mã/phiên bản/nội dung, trả lại kết quả xử lý cũ | Không phát sinh hiệu lực rút hay đề nghị thứ hai; vẫn ghi nhận lần nhận |

Cần giữ mã sự kiện, phiên bản căn cứ, nguồn phát hành, `effectiveAt`, `recordedAt`, người thao tác và lý do. Việc rút phải đến từ vai trò có thẩm quyền ban hành/rút và nguồn được xác minh; tiếp nhận không tự rút căn cứ. Chưa có đích nên không tạo đợt giả; `HOF-091` và xác nhận nhận việc vẫn là bằng chứng lịch sử, không phải bằng chứng đã có đợt.

**Bài 3.**

| Người | Xem nội dung kết quả | Xử lý thông báo bản mới |
|---|---|---|
| A | Không, cả phạm vi lẫn nhiệm vụ đều không cho phép | Không tự giao thông báo nhạy cảm cho A; chuyển đúng vai trò còn nhiệm vụ |
| B | Có trong phạm vi quyền và nhiệm vụ đang hiệu lực | Có; ghi tiếp nhận thông báo theo nhiệm vụ được giao |
| C | Không chỉ vì đang làm viện phí | Không tự giao xử lý nội dung kết quả; C tiếp tục nghiệp vụ tài chính theo quyền |

Giữ `RES-092/v1` là bản đã bàn giao, `v2` là bản đính chính cùng nguồn `OUT-092`, quan hệ phiên bản, bên phát hành và dấu vết thông báo. Nhật ký tải của A ghi chủ thể, đối tượng/phiên bản, thao tác, thời điểm, phạm vi nhiệm vụ và kết quả từ chối; không chép nội dung kết quả vào lỗi.

- **Given** danh mục tham chiếu `v1` và nguồn có bản đính chính hợp lệ `v2`, **When** xử lý sự kiện mới, **Then** giữ `v1`, bổ sung tham chiếu `v2` tại nguồn và giao thông báo cho B, không tạo kết quả mới thuộc `IN-092`.
- **Given** quyền theo nhiệm vụ của A đã hết, **When** A tải qua liên kết cũ, **Then** từ chối, không lộ nội dung và ghi nhật ký; liên kết lịch sử không bị xóa để thay cho kiểm tra quyền.

**Bài 4.**

1. Nguồn hợp lệ theo đầu vào là `OUT-082-A`. `OUT-082-B` chỉ gần thời điểm hơn, không có căn cứ nên không tự trở thành nguồn hay tham chiếu hỗ trợ.
2. Trước kết luận đối chiếu, giữ `PENDING/CONFLICT`, không xác nhận từ một trong hai mã `IN-082-X`, `IN-082-Y`. Xung đột là dữ kiện cần xử lý, không phải hai đợt đã được xác lập để đếm vào báo cáo của ca này.
3. Cần căn cứ đúng phiên bản/hiệu lực và bên phát hành, hai đầu theo phạm vi cấp mã, kết quả xác minh cùng người, ánh xạ với `REQ-IN-082`, kết luận xử lý xung đột được duyệt, nhiệm vụ và quyền người xác nhận. Bàn giao không sửa quyết định; tiếp nhận không tự hợp nhất hồ sơ hay duyệt hoàn; người duyệt liên kết không thay quyền tài chính.
4. Bản tin lặp cùng sự kiện trả kết quả đã có, không tạo hiệu lực mới. Mã đến muộn phải đối chiếu yêu cầu và kết luận xử lý; không chọn mã đến trước. Căn cứ bị rút lúc chờ phải chặn xác nhận theo bản cũ, lưu phiên bản và giao kết thúc/đánh giá đề nghị theo chính sách, không xóa yêu cầu đã gửi.
5. Khi đợt đúng và trách nhiệm đã được xác nhận theo giả định đề: phí = 400.000 + 1.600.000 = **2.000.000**; người bệnh chịu 150.000 + 450.000 = **600.000**; bảo hiểm chịu 250.000 + 1.150.000 = **1.400.000**. Người bệnh đã nộp 850.000 nên thừa **250.000** cần được duyệt hoàn; bảo hiểm đã trả 250.000 nên còn phải thu **1.150.000**. Tổng thu trước hoàn 1.100.000, tiền thuần sau hoàn 850.000; **850.000 + 1.150.000 = 2.000.000**. Khoản tạm ứng 700.000 đã nằm trong tiền nhận, không phải phí cộng thêm. Chưa được duyệt/thực hiện hoàn thì chỉ ghi khoản dự kiến xử lý, chưa ghi tiền đã ra.
6. Sau khi đúng một đích được xác minh và liên kết được duyệt: báo cáo liên kết ghi 1 liên kết hiệu lực duy nhất cho `HOF-082`; báo cáo đợt ghi 1 khóa đích duy nhất được kết luận hợp lệ. Bản gửi lại không tăng số đếm. Trong lúc xung đột: 0 liên kết đã xác nhận, 0 đợt có nguồn ngoại trú đã xác nhận **trong phạm vi yêu cầu này**, 1 yêu cầu cần đối soát; không suy ra tổng đợt của cả cơ sở bằng 0.
7. Giữ mã kết quả, nguồn `OUT-082-A`, bản đã bàn giao và bản đính chính, bên phát hành, quan hệ phiên bản, danh sách người có quyền nhận thông báo và bằng chứng tiếp nhận. Không chép bản mới thành kết quả nội trú vì làm vậy mất nguồn phát sinh và đường truy phiên bản.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bên nhận đã xác nhận nhận công việc chưa có nghĩa liên kết ở trạng thái `CONFIRMED`?
2. Một đợt có ba liên kết nguồn được chính sách cho phép thì báo cáo liên kết và báo cáo đợt khác nhau thế nào?
3. Khi nào thiếu mã hiển thị không đồng nghĩa `UNRESOLVED`? Vì sao số giường không dùng thay khóa đợt?
4. `effectiveAt` và `recordedAt` trả lời hai câu hỏi gì khi mã được gửi muộn?
5. Nhật ký truy cập và dấu vết nguồn gốc phiên bản bổ sung nhau ra sao? Có thể dùng một trong hai làm quyền truy cập không?
6. Vì sao thu hồi một liên kết sai không đủ để kết luận đã xử lý xong dữ liệu đã chia sẻ và tiền đã thu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Xác nhận nhận việc là sự kiện bàn giao. Liên kết còn cần đúng đích đã giải quyết, căn cứ đủ điều kiện và người duyệt có quyền; có thể đã nhận việc nhưng vẫn `PENDING/UNRESOLVED`.
2. Có thể có 3 liên kết nhưng chỉ 1 đợt duy nhất. Mẫu số khác nhau; phải đếm khóa/phiên bản hiệu lực của liên kết và khóa đợt riêng, không nhân phí theo số đường nối.
3. Nếu đã có khóa nội bộ ổn định được cơ sở công nhận và đợt đã được xác minh, mã hiển thị có thể bổ sung sau mà vẫn `RESOLVED`. Số giường có thể đổi hoặc được dùng lại, không định danh duy nhất đợt theo phạm vi cấp mã.
4. `effectiveAt` cho biết sự kiện có hiệu lực nghiệp vụ khi nào; `recordedAt` cho biết hệ thống biết/ghi nó khi nào. Tách hai mốc giúp tái lập báo cáo trước và sau khi nhận mã muộn, không coi thời điểm nhận là lúc đợt mới phát sinh.
5. Dấu vết nguồn gốc giải thích bản dữ liệu do ai, từ nguồn nào và qua thay đổi nào; nhật ký truy cập giải thích ai đã thao tác, lúc nào và kết quả ra sao. Cả hai là bằng chứng kiểm tra, không phải cấp quyền; chính sách quyền vẫn phải được kiểm tra tại thao tác.
6. Thu hồi sửa hiệu lực quan hệ, không đảo ngược việc người khác đã xem dữ liệu hoặc tự lập chứng từ hoàn. Cần rà soát sự cố chia sẻ, điều chỉnh quyền và đối soát tài chính theo thẩm quyền, mỗi việc có người chịu trách nhiệm và bằng chứng riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt rõ hồ sơ, lịch hẹn, lượt ngoại trú, đợt nội trú, căn cứ, bàn giao và liên kết; không đổi loại lượt để thay cho nối.
- [ ] Mỗi đầu có khóa kèm phạm vi hệ thống/cơ sở cấp mã; định danh người bệnh đã được xác minh theo quy trình.
- [ ] Căn cứ có mã, phiên bản, nguồn phát hành, hiệu lực và vai trò có thẩm quyền; bản bị rút không được dùng để xác nhận mới.
- [ ] Chỉ xác nhận khi đích đã giải quyết và người duyệt có quyền; nhận việc không bị gắn nhãn là xác nhận liên kết.
- [ ] Thử đủ thiếu mã, mã hiển thị cấp sau, bản tin lặp, cùng mã nhưng nội dung xung đột và bản tin cũ đến muộn; không tạo đợt giả.
- [ ] Hủy đích, nghi trùng, liên kết sai và căn cứ bị rút có tác vụ đúng phạm vi; giữ lịch sử và bằng chứng duyệt sửa/thay thế.
- [ ] Kết quả đính chính giữ nguồn, bản đã bàn giao, phiên bản mới và dấu vết thông báo; không tạo bản sao mất nguồn ở đích.
- [ ] Thử quyền xem/tải cho vai trò không được phép và nhiệm vụ hết hiệu lực; lỗi không làm lộ nội dung bị hạn chế.
- [ ] Đối chiếu phí với trách nhiệm từng bên, thu gốc, tạm ứng, phân bổ, hoàn và phải thu; không cộng đôi hai nhánh hoàn thay thế.
- [ ] Báo cáo dùng đúng khóa đếm, trạng thái và mốc thời gian; một đợt nhiều liên kết không bị đếm thành nhiều đợt hay nhiều lần doanh thu.
- [ ] Mọi tình huống dùng dữ liệu giả lập, không đề xuất tiêu chí nhập viện, chẩn đoán hoặc điều trị; chính sách cục bộ không được trình bày thành chuẩn bắt buộc.

## Tài liệu tham khảo

Các nguồn chính thức sau được dùng để đối chiếu khái niệm, không thay thế quy trình vận hành, chính sách phân quyền hoặc quy định chi trả tại cơ sở:

- [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): ranh giới lượt tương tác, lịch hẹn và tính khác nhau của cách chia/nhóm lượt giữa các đơn vị. Không suy diễn rằng `partOf` là quan hệ chuyển tiếp bắt buộc cho mọi cặp ngoại trú–nội trú.
- [HL7 FHIR R4 — Account](https://hl7.org/fhir/R4/account.html): đầu mối tài chính và các bên có trách nhiệm thanh toán; mô hình tham khảo để giữ lớp tài chính riêng với lớp liên kết.
- [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): dấu vết tạo, sửa và nguồn gốc của một phiên bản dữ liệu.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): nhật ký sự kiện phục vụ kiểm tra an ninh và truy cập.
