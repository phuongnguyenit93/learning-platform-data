# Chốt phiên bản giá theo thời điểm tính phí đã được cơ sở quy định

> **Trọng tâm bài học:** chọn phiên bản giá bằng sự kiện nghiệp vụ và mốc thời gian đã được cơ sở phê duyệt, không bằng “giá hiện tại” trên màn hình. **Nguyên tắc cốt lõi:** mỗi dòng phí phải giữ bản chốt cùng nguồn gốc quyết định; thay đổi danh mục hoặc dữ liệu sau đó phải đi qua điều chỉnh có lưu vết, không âm thầm ghi đè lịch sử.

## Mục tiêu học tập

- Tách được thời điểm nghiệp vụ làm căn cứ giá khỏi thời điểm nhập liệu, lập chứng từ và thu tiền.
- Chọn đúng một phiên bản giá tại các mốc trước, đúng và sau ranh giới hiệu lực.
- Mô tả đủ thông tin của một bản chốt giá để giải thích lại số tiền sau khi danh mục thay đổi.
- Xử lý các tình huống đến muộn, hủy đã thu, sửa sự kiện và gộp hồ sơ mà không âm thầm định giá lại lịch sử.
- Phân biệt giá dịch vụ, trách nhiệm từng bên và tiền thực nhận trên sổ mô phỏng.

## 1. Phạm vi bài học

Một lượt khám có thể đi qua thời điểm đổi bảng giá: người bệnh đặt lịch vào tháng trước, cơ sở chấp nhận chỉ định trước nửa đêm, bộ phận viện phí lập dòng phí sau nửa đêm và thu tiền vào sáng hôm sau. Nếu mỗi màn hình tự lấy “giá hiện tại”, cùng một dịch vụ có thể xuất hiện với nhiều số tiền không giải thích được.

Bài này tập trung vào quyết định nghiệp vụ: **sự kiện nào xác định thời điểm chọn giá, phiên bản nào được áp dụng và bằng chứng nào phải được giữ lại trên từng dòng phí**. Những kỹ thuật BA chung như cách tổ chức phỏng vấn hay viết yêu cầu đã thuộc kiến thức nền; ở đây chỉ phân tích vận hành cơ sở y tế.

> Toàn bộ tên cơ sở, mã đối tượng, thời gian, mức giá, tỷ lệ phân bổ và quy tắc trong bài là giả lập để học. Chúng không phải bảng giá đang áp dụng, quy định pháp luật, quyền lợi bảo hiểm hay tư vấn thu tiền. Không có dữ liệu người bệnh thật, dữ liệu lâm sàng, hướng dẫn chẩn đoán hoặc điều trị. Các khoản thu, hoàn chỉ là bản ghi trên sổ mô phỏng, không phải giao dịch thanh toán thật.

## 2. Những đối tượng không được dùng thay cho nhau

Trong chuỗi đặt lịch, tiếp nhận, quản lý lượt khám, chỉ định, trả kết quả và viện phí, mỗi đối tượng có vai trò khác nhau:

| Đối tượng | Ý nghĩa trong bài | Điều không được suy ra tự động |
|---|---|---|
| Hồ sơ người bệnh | Định danh giả lập để liên kết các lần sử dụng dịch vụ | Ngày tạo hồ sơ không mặc nhiên là mốc giá |
| Lịch hẹn | Dự kiến thời gian đến và khả năng tiếp nhận | Giữ chỗ không mặc nhiên giữ giá |
| Lượt khám | Ngữ cảnh vận hành của một lần tiếp nhận | Một lượt khám không nhất thiết chỉ dùng một phiên bản giá |
| Chỉ định dịch vụ | Yêu cầu cung cấp một mã dịch vụ cụ thể, có trạng thái và lịch sử | Bản nháp chưa phải sự kiện được chấp nhận dùng để chốt giá |
| Kết quả | Đối tượng có phiên bản riêng liên kết với việc thực hiện dịch vụ | Điều chỉnh kết quả không mặc nhiên phát sinh phí hoặc đổi giá |
| Dòng phí | Đơn vị ghi nhận số lượng, đơn giá, thành tiền và căn cứ định giá | Không phải bản thân phiếu thu hoặc tiền đã nhận |
| Phân bổ trách nhiệm | Phần phải chịu của người bệnh và bên chi trả theo căn cứ riêng | Không phải chứng cứ đã thu được tiền |
| Khoản thu, hoàn mô phỏng | Biến động ghi nhận tiền của từng bên trên sổ học tập | Không tự thay đổi phiên bản giá đã chốt |

Ví dụ: hai chỉ định trong cùng lượt khám được chấp nhận ở hai phía ranh giới đổi giá có thể có hai đơn giá khác nhau nếu chính sách của cơ sở chọn thời điểm chấp nhận từng chỉ định làm căn cứ. Muốn giữ giá cho cả lượt, cơ sở phải quy định riêng; BA không suy luận điều đó từ mã lượt khám chung.

## 3. Chốt “mốc tính phí” trước khi bàn đến giá

### 3.1. Các thời điểm cần phân biệt

| Thời điểm | Câu hỏi được trả lời |
|---|---|
| Thời điểm đặt lịch | Người bệnh đề nghị giữ chỗ khi nào? |
| Thời điểm tiếp nhận | Cơ sở ghi nhận người bệnh đến khi nào? |
| Thời điểm chấp nhận chỉ định | Khi nào yêu cầu dịch vụ chuyển sang trạng thái được chấp nhận? |
| Thời điểm bắt đầu hoặc hoàn tất thực hiện | Sự kiện vận hành nào đã xảy ra? |
| Thời điểm ghi nhận dòng phí | Khi nào hệ thống viện phí tạo bản ghi? |
| Thời điểm lập chứng từ | Khi nào dòng phí được đưa vào chứng từ? |
| Thời điểm ghi nhận thu tiền | Khi nào khoản thu mô phỏng được ghi nhận? |
| Thời điểm ghi nhận vào hệ thống | Hệ thống nhận được hoặc nhập được thông tin khi nào? |

“Thời điểm tính phí” phải được định nghĩa bằng một sự kiện và nguồn dữ liệu xác định, không chỉ bằng cụm từ “ngày sử dụng”. Những mốc trong bảng là các khả năng để phân tích; không có mốc nào được bài học coi là quy định chung cho mọi cơ sở.

Một quyết định đủ rõ nên trả lời:

1. Áp dụng cho cơ sở, nhóm dịch vụ, đối tượng và kênh nào?
2. Sự kiện nào đủ điều kiện chốt giá? Trạng thái trước và sau sự kiện là gì?
3. Lấy thời điểm do nguồn nào cung cấp? Ai được xác nhận hoặc đề nghị sửa?
4. Dùng múi giờ nào và xử lý dữ liệu chỉ có ngày ra sao?
5. Nếu sự kiện đến muộn, thiếu thời gian hoặc bị sửa thì làm gì?
6. Chỉ chốt giá tạm tính hay đã tạo nghĩa vụ thanh toán theo quy trình?
7. Khi đổi chính sách mốc giá, những đối tượng đang mở được chuyển tiếp thế nào?

Điểm cuối đặc biệt quan trọng: đổi bảng giá và đổi sự kiện dùng để chọn giá là hai thay đổi khác nhau.

### 3.2. Chính sách giả lập xuyên suốt bài

Cơ sở giả lập CS-MP có chính sách `MOC-GIA-01/v1`:

- Phạm vi: cơ sở CS-MP, mã dịch vụ mô phỏng DV-MP-01, nhóm giá G-MP.
- Mốc chọn giá là `acceptedAt` của sự kiện chỉ định chuyển từ nháp sang được chấp nhận.
- Nguồn thời gian là sự kiện do hệ thống quản lý chỉ định xác nhận; người thu tiền không tự gõ lại mốc này.
- Múi giờ nghiệp vụ: `Asia/Ho_Chi_Minh`; dữ kiện trong bài có độ chính xác đến giây và ghi rõ `+07:00`.
- Chưa có sự kiện chấp nhận hợp lệ thì chỉ được hiển thị dự toán có nhãn, chưa chốt dòng phí.
- Khi dòng phí được tạo sau đó, hệ thống chọn theo mốc chấp nhận, không theo đồng hồ lúc mở màn hình.
- Một dòng phí hợp lệ của một chỉ định chỉ có một bản chốt đang có hiệu lực. Thay đổi được xử lý bằng lịch sử điều chỉnh, không ghi đè.
- Trong bài, các phiên bản giá đã được duyệt và công bố trước khi các sự kiện liên quan xảy ra. Không có chính sách hồi tố tự động.

Đây là lựa chọn giả lập để kiểm chứng nghiệp vụ. Cơ sở thực tế phải xác nhận chính sách của họ; không được mang nguyên lựa chọn này sang môi trường vận hành thật.

## 4. Phiên bản giá và khoảng hiệu lực

### 4.1. Bảng dữ kiện giả lập

DV-MP-01 chỉ là mã học tập, không đại diện một kỹ thuật hay thuốc cụ thể. Đơn vị tính là một đơn vị dịch vụ mô phỏng; số lượng trong ca chính đều bằng 1. Không có thuế, giảm giá, phụ thu hoặc làm tròn phát sinh trong ca này.

| Phiên bản | Cơ sở / nhóm giá | Từ thời điểm | Đến trước thời điểm | Đơn giá giả lập |
|---|---|---|---|---:|
| BG-MP/v1 | CS-MP / G-MP | 2027-04-01T00:00:00+07:00 | 2027-05-01T00:00:00+07:00 | 240.000 đồng |
| BG-MP/v2 | CS-MP / G-MP | 2027-05-01T00:00:00+07:00 | 2027-06-01T00:00:00+07:00 | 300.000 đồng |

Cả hai phiên bản được duyệt và công bố ngày 25/03/2027 trong tình huống giả lập. Ngày công bố sớm không làm BG-MP/v2 được áp dụng cho tháng 4.

Bài quy ước khoảng hiệu lực dạng **[từ, đến)**: bao gồm đầu khoảng, không bao gồm cuối khoảng.

```text
BG-MP/v1: 2027-04-01 00:00:00 <= mốc giá < 2027-05-01 00:00:00
BG-MP/v2: 2027-05-01 00:00:00 <= mốc giá < 2027-06-01 00:00:00
```

Vì vậy, mốc đúng 00:00:00 ngày 01/05 thuộc v2. Đây là quy ước dữ liệu của bài, không phải tuyên bố về ngữ nghĩa mọi hệ thống hoặc chuẩn trao đổi.

### 4.2. Khóa lựa chọn phải đủ ngữ cảnh

Một mã dịch vụ có thể xuất hiện trong nhiều bảng giá. Cơ sở, nhóm giá, hợp đồng hoặc kênh có thể tạo ra tập giá khác nhau nếu chính sách đã quy định.

Trong bài, khóa lựa chọn là:

```text
(cơ sở CS-MP, mã DV-MP-01, nhóm G-MP, đơn vị dịch vụ mô phỏng, VND)
+ mốc giá từ MOC-GIA-01/v1
```

Số phiên bản lớn nhất, ngày sửa gần nhất hoặc thứ tự sắp xếp tên không thay thế điều kiện áp dụng.

Kết quả chọn phải có đúng một ứng viên:

- **Không có ứng viên:** chuyển dòng phí sang chờ xác minh, không gán giá 0 và không mượn giá cũ.
- **Có một ứng viên:** kiểm tra quyền sử dụng phiên bản và chốt giá cùng căn cứ.
- **Có nhiều ứng viên:** báo xung đột cấu hình; không để thu ngân tự chọn giá thấp hơn hoặc cao hơn.

Nếu đơn vị đổi từ “một đơn vị” thành “một gói”, chỉ trùng mã dịch vụ chưa đủ để so sánh. Cần xác nhận phiên bản định nghĩa dịch vụ và quy đổi được duyệt, tránh dùng giá của đơn vị khác.

### 4.3. Duyệt, công bố, hiệu lực và lưu trữ là các trục khác nhau

Một phiên bản có thể đã duyệt, đã công bố nhưng chưa đến thời gian hiệu lực. Phiên bản đã hết hiệu lực cho sự kiện mới vẫn cần được giữ để giải thích dòng phí cũ hoặc xử lý sự kiện đến muộn trong khoảng của nó.

Với mô hình giả lập:

- Không sửa nội dung giá hoặc khoảng hiệu lực của một bản đã dùng để chốt; tạo phiên bản thay thế có quan hệ rõ.
- Chặn việc dùng một bản bị thu hồi do sai cấu hình cho quyết định mới, kể cả khi mốc nghiệp vụ nằm trong khoảng cũ; đưa vào hàng chờ xử lý theo phương án được duyệt.
- Không coi việc “không còn xuất hiện ở màn hình danh mục hiện tại” là lý do xóa bản lịch sử.
- Khi cần thay đổi hồi tố, phải có quyết định riêng về phạm vi ảnh hưởng, đối tượng và cách xử lý chênh lệch. Bài không giả định được tự động hồi tố.

## 5. Bản chốt giá phải cho phép trả lời “vì sao”

Lưu mỗi `priceVersionId` nhưng tiếp tục đọc đơn giá động từ danh mục sẽ không đủ nếu bản ghi danh mục bị sửa trái phép hoặc điều kiện chọn phụ thuộc dữ liệu đã đổi. Bản chốt cần giữ cả tham chiếu phiên bản và các giá trị đã dùng.

| Nhóm dữ liệu | Thông tin tối thiểu theo mô hình bài |
|---|---|
| Liên kết nghiệp vụ | Mã dòng phí, chỉ định, lượt khám, hồ sơ giả lập; mã dịch vụ và phiên bản định nghĩa |
| Mốc chọn | Loại sự kiện, mã và phiên bản sự kiện nguồn, thời gian nghiệp vụ, múi giờ |
| Dấu thời gian khác | Thời gian hệ thống nhận sự kiện, thời gian chốt |
| Ngữ cảnh | Cơ sở, nhóm giá, đơn vị, tiền tệ và các điều kiện thực sự dùng để chọn |
| Căn cứ chọn | Mã và phiên bản chính sách mốc giá; mã và phiên bản bảng giá; khoảng hiệu lực đã đối chiếu |
| Giá trị tính | Số lượng, đơn giá, thành tiền; các thành phần tăng/giảm và quy tắc làm tròn nếu có |
| Trách nhiệm chi trả | Tham chiếu bản chốt phân bổ riêng, căn cứ phân bổ, số tiền từng bên |
| Kiểm soát | Người hoặc dịch vụ thực hiện, căn cứ phê duyệt, mã liên kết nhật ký, lý do ngoại lệ nếu có |
| Lịch sử | Bản gốc, bản thay thế, bản đảo hoặc bản điều chỉnh liên quan; không xóa liên kết cũ |

Ví dụ biểu diễn nội bộ dưới đây không phải cấu trúc FHIR và không phải bản ghi giao dịch thật:

```json
{
  "chargeId": "PHI-MP-01",
  "patientId": "NB-MP-01",
  "encounterId": "LK-MP-01",
  "orderId": "CD-MP-01",
  "serviceCode": "DV-MP-01",
  "serviceDefinitionVersion": "DVMO/v1",
  "pricingPolicyVersion": "MOC-GIA-01/v1",
  "basisEventId": "EV-ACCEPT-01",
  "basisEventVersion": 1,
  "basisAt": "2027-04-30T23:58:00+07:00",
  "basisTimeZone": "Asia/Ho_Chi_Minh",
  "receivedAt": "2027-05-01T00:10:00+07:00",
  "lockedAt": "2027-05-01T00:11:00+07:00",
  "facilityId": "CS-MP",
  "priceGroup": "G-MP",
  "priceVersion": "BG-MP/v1",
  "priceEffectiveFrom": "2027-04-01T00:00:00+07:00",
  "priceEffectiveBefore": "2027-05-01T00:00:00+07:00",
  "quantity": 1,
  "unit": "don-vi-dich-vu-mo-phong",
  "currency": "VND",
  "unitPrice": 240000,
  "lineAmount": 240000,
  "allocationSnapshotId": "PB-MP-01",
  "status": "LOCKED"
}
```

Mã băm nội dung hoặc chữ ký có thể hỗ trợ phát hiện thay đổi nếu được thiết kế phù hợp, nhưng không thay thế quyết định phê duyệt, kiểm soát quyền và lịch sử nghiệp vụ. Người đối chiếu cần đọc được căn cứ chọn, không chỉ nhìn một chuỗi kỹ thuật.

## 6. Luồng chốt giá tại thời điểm ghi nhận dòng phí

```mermaid
flowchart TD
    A["Nhận sự kiện chỉ định được chấp nhận"] --> B{"Sự kiện đã xử lý?"}
    B -->|Có, dữ kiện giống nhau| C["Trả lại bản chốt hiện có"]
    B -->|Chưa| D["Kiểm tra nguồn và mốc nghiệp vụ"]
    D --> E{"Đủ dữ kiện hợp lệ?"}
    E -->|Không| F["Chờ xác minh, chưa tạo nghĩa vụ thu"]
    E -->|Có| G["Chọn chính sách và phạm vi giá đã duyệt"]
    G --> H["Tìm phiên bản theo mốc và điều kiện"]
    H --> I{"Có đúng một phiên bản hợp lệ?"}
    I -->|Không| F
    I -->|Có| J["Chốt giá và lưu căn cứ trong cùng lần ghi nhận"]
    J --> K["Lập phân bổ trách nhiệm theo căn cứ riêng"]
    K --> L["Sẵn sàng cho bước viện phí được phép"]
```

Trường hợp cùng mã sự kiện nhưng dữ kiện khác với lần đã nhận không đi theo nhánh trả lại kết quả cũ một cách im lặng. Đó là xung đột hoặc yêu cầu sửa có phiên bản, cần xác minh nguồn và xử lý theo mục 9.

Các điểm cần thống nhất giữa bộ phận quản lý chỉ định, quản lý giá và viện phí:

1. Nguồn phát sự kiện chịu trách nhiệm xác nhận mốc, không lấy thời gian máy trạm của thu ngân làm mặc định.
2. Chống xử lý trùng theo định danh nghiệp vụ của sự kiện và vai trò dòng phí; gửi lại cùng một sự kiện không sinh thêm khoản phải thu.
3. Việc xác nhận phiên bản hợp lệ và lưu bản chốt phải nhất quán. Nếu danh mục thay đổi đúng lúc xử lý, không lưu nửa dữ liệu từ v1 và nửa dữ liệu từ v2.
4. Trước khi chốt, màn hình chỉ hiển thị dự toán. Sau khi chốt, các màn hình đọc cùng bản chốt.
5. Không xóa hoặc tạo lại dòng phí chỉ vì chuyển quầy, đổi ca trực hoặc lập chứng từ vào ngày khác.
6. Số tiền không xác định được phải có hàng chờ và người xử lý; không được chặn hoặc chỉ đạo hoạt động chuyên môn bằng một quyết định giá tự động. Bài chỉ quy định trạng thái xử lý tài chính.

## 7. Sản phẩm mẫu: một lượt khám đi qua ranh giới đổi giá

### 7.1. Dữ kiện

Tất cả thời điểm bên dưới thuộc múi giờ +07:00.

- NB-MP-01 có lịch hẹn LH-MP-01 lúc 23:30 ngày 30/04/2027, được tiếp nhận vào lượt LK-MP-01 lúc 23:40.
- CD-MP-01 được chấp nhận lúc **23:58:00 ngày 30/04**. Sự kiện đến viện phí lúc 00:10 ngày 01/05 và PHI-MP-01 được chốt lúc 00:11.
- CD-MP-02 là một chỉ định độc lập, cũng dùng DV-MP-01, được chấp nhận lúc **00:00:00 ngày 01/05**. PHI-MP-02 được chốt lúc 00:12.
- Mỗi dòng có số lượng 1; chỉ dùng các giá ở mục 4 và MOC-GIA-01/v1.
- Chính sách phân bổ giả lập PB-CS/v1 đã được xác nhận cho hai dòng: người bệnh chịu 1/3, bên chi trả mô phỏng CT-MP chịu 2/3. Các kết quả ở đây chia hết đồng, không phát sinh làm tròn.
- Phân bổ này chỉ phục vụ số học. Không được coi là tỷ lệ bảo hiểm hay bằng chứng về quyền lợi thật.

### 7.2. Quyết định và số liệu

| Dòng phí | Mốc dùng để chọn | Phiên bản | Thành tiền | NB-MP-01 chịu | CT-MP chịu |
|---|---|---|---:|---:|---:|
| PHI-MP-01 | 30/04 lúc 23:58:00 | BG-MP/v1 | 240.000 | 80.000 | 160.000 |
| PHI-MP-02 | 01/05 lúc 00:00:00 | BG-MP/v2 | 300.000 | 100.000 | 200.000 |
| Tổng | Hai mốc riêng | Hai phiên bản | 540.000 | 180.000 | 360.000 |

Vì sao PHI-MP-01 không lấy 300.000 đồng? Chính sách dùng thời điểm chấp nhận, không dùng thời gian nhận thông điệp hoặc lập dòng phí. Vì sao PHI-MP-02 không theo v1 của lượt khám? Mỗi chỉ định có mốc chấp nhận riêng, không có quy tắc giữ giá cả lượt.

Các tổng kiểm chứng được:

```text
240.000 + 300.000 = 540.000
80.000 + 100.000 = 180.000
160.000 + 200.000 = 360.000
180.000 + 360.000 = 540.000
```

### 7.3. Thu mô phỏng và hủy một dòng sau thu

Giả định sổ học tập đã ghi nhận thu đủ 180.000 từ người bệnh và 360.000 từ CT-MP cho hai dòng. Sau đó, CD-MP-01 được bộ phận có thẩm quyền chấp thuận hủy; tình huống này không có tranh chấp, không có phần dịch vụ giữ lại và chính sách giả lập cho phép đảo toàn bộ PHI-MP-01.

Luồng cần thể hiện:

1. Lưu yêu cầu hủy, lý do, đối tượng và người duyệt.
2. Tạo dòng đảo liên kết PHI-MP-01 với giá trị -240.000, giữ tham chiếu BG-MP/v1 và căn cứ bản gốc.
3. Đảo phân bổ -80.000 của người bệnh và -160.000 của CT-MP.
4. Vì giả định đã thu đủ từng bên, tạo nghĩa vụ hoàn 80.000 cho người bệnh và 160.000 cho CT-MP; chỉ ghi nhận “đã hoàn” sau bước xác nhận hoàn mô phỏng.
5. Giữ cả bản gốc, bản đảo, bản phân bổ và dấu vết hoàn. Không sửa PHI-MP-01 thành 0 hoặc lấy v2 để tính số tiền hoàn.

| Chỉ tiêu trên sổ mô phỏng | Sau đảo và xác nhận hoàn đầy đủ |
|---|---:|
| Phí ròng | 540.000 - 240.000 = 300.000 |
| Người bệnh chịu ròng | 180.000 - 80.000 = 100.000 |
| CT-MP chịu ròng | 360.000 - 160.000 = 200.000 |
| Thu ròng của người bệnh | 180.000 - 80.000 = 100.000 |
| Thu ròng của CT-MP | 360.000 - 160.000 = 200.000 |
| Tổng thu ròng | 300.000 |

Nếu CT-MP mới có khoản phải thu mà chưa chuyển tiền mô phỏng, phần 160.000 sẽ làm giảm khoản phải thu liên quan, không tạo khoản hoàn đã chi. Cần tách trạng thái giảm nghĩa vụ, chờ hoàn và đã hoàn.

Không dùng tổng tiền người bệnh để suy ra rằng đã thu đủ của CT-MP. Cũng không hoàn toàn bộ 240.000 cho người bệnh chỉ vì người bệnh là người đứng tên lượt khám.

### 7.4. Những bằng chứng để nghiệm thu ca

- PHI-MP-01 giải thích được v1 dù thời điểm chốt là tháng 5.
- PHI-MP-02 giải thích được v2 dù cùng lượt khám với dòng thứ nhất.
- Gửi lại EV-ACCEPT-01 không sinh thêm PHI-MP-01 hoặc khoản thu.
- Tạo v3 trong danh mục sau đó không làm hai bản chốt đổi số tiền.
- Dòng đảo sử dụng đúng giá trị và phân bổ của PHI-MP-01, không tra giá hiện tại.
- Sau khi hủy, PHI-MP-02 vẫn giữ nguyên và tổng các bên khớp phí ròng.
- Mỗi hành động hủy, duyệt, đảo và xác nhận hoàn đều truy về người hoặc dịch vụ thực hiện.

### 7.5. Bộ tiêu chí nghiệm thu và lý do thiết kế

Bản chốt JSON ở mục 5, bảng quyết định ở mục 7.2 và các bản ghi đảo ở mục 7.3 tạo thành đầu ra của ca. Dùng thêm bộ tiêu chí sau để kiểm chứng đầu-cuối; các nhánh ngoại lệ là phép thử độc lập, không cộng tiền vào ca chính.

| Mã | Cho trước (Given) | Khi (When) | Kết quả cần đạt (Then) |
|---|---|---|---|
| AC-01 | CD-MP-01 được chấp nhận lúc 30/04/2027 23:58:00+07:00; sự kiện hợp lệ đến lúc 01/05 00:10 | Chốt PHI-MP-01 lúc 00:11 | Lưu BG-MP/v1, 240.000, cả mốc nguồn và mốc nhận; phân bổ 80.000/160.000 theo PB-CS/v1 |
| AC-02 | CD-MP-02 cùng lượt khám, được chấp nhận đúng 01/05/2027 00:00:00+07:00 | Chốt PHI-MP-02 | Lưu BG-MP/v2 và 300.000; phân bổ 100.000/200.000; không kế thừa v1 từ dòng trước |
| AC-03 | EV-ACCEPT-01 đã tạo PHI-MP-01; dữ kiện không đổi | Nhận lại cùng sự kiện | Trả bản chốt cũ; số dòng và tổng phí vẫn là 2 dòng, 540.000 trước nhánh hủy |
| AC-04 | Phép thử độc lập: một bản giá khác ở trạng thái được phép sử dụng nhưng bị cấu hình chồng khoảng với v2 cho cùng khóa và mốc | Thử chốt dòng mới tại 01/05 00:00:00+07:00 | Chuyển chờ xác minh, lưu danh sách ứng viên và vai trò xử lý; chưa tạo dòng phí chốt hoặc phân bổ từ lựa chọn tùy tiện |
| AC-05 | Ca chính đã ghi thu mô phỏng đủ từng bên và được duyệt hủy CD-MP-01 | Ghi đảo rồi xác nhận hoàn mô phỏng đầy đủ | Giữ bản gốc; đảo -240.000 và phân bổ -80.000/-160.000; thu ròng 100.000/200.000, phí ròng 300.000; PHI-MP-02 không đổi |

Ba quyết định thiết kế cần giải thích được:

1. **Chốt theo từng chỉ định:** hai mốc nguồn khác nhau trong một lượt có thể thuộc hai khoảng giá. Cách này thực hiện đúng MOC-GIA-01/v1 và tránh ép mọi dòng về ngày tiếp nhận.
2. **Giữ cả tham chiếu và giá trị tại lúc chốt:** mã phiên bản, mốc nguồn, chính sách, đơn giá và thành tiền cho phép tái hiện quyết định mà không đọc giá hiện tại. Việc dùng lại bản chốt còn ngăn các màn hình hiển thị số khác nhau.
3. **Tách phí, phân bổ và thu/hoàn mô phỏng:** đảo phí không chứng minh đã hoàn tiền; đối chiếu theo từng bên mới phân biệt được giảm khoản phải thu với nghĩa vụ hoàn. Nhật ký và phê duyệt bảo vệ quan hệ bản gốc–bản điều chỉnh.

## 8. Các lỗi thời gian dễ bị bỏ sót

### 8.1. Nhận sự kiện chậm

Sự kiện chấp nhận lúc 23:58 nhưng được truyền đến lúc 00:10 phải giữ cả hai thời điểm. Với dữ kiện hợp lệ và bản giá lịch sử được phép dùng theo chính sách giả lập, chọn v1.

Không tự chấp nhận mọi thời gian do phía gửi cung cấp. Nếu thời gian nguồn bị thiếu, lệch bất thường hoặc mâu thuẫn với chuỗi trạng thái, đưa vào xác minh. Trong bài không đặt ngưỡng lệch chung; cơ sở cần duyệt ngưỡng và nguồn tin cậy.

### 8.2. Chỉ biết ngày, không biết giờ

Nếu biết “01/05” nhưng không biết giờ, trong ca này toàn bộ ngày 01/05 nằm trong v2. Tuy nhiên, hệ thống vẫn phải biết chính sách có chấp nhận dữ liệu chỉ có ngày hay không; không được tự làm đầy bằng 00:00 rồi lưu như thời gian gốc đã biết.

Nếu việc đổi giá nằm giữa ngày và chỉ có ngày thì không đủ căn cứ chọn duy nhất. Cần bổ sung bằng chứng, không chọn giá theo lợi ích của bất kỳ bên nào.

### 8.3. Thời gian khác múi giờ

Hai biểu diễn `2027-04-30T17:00:00Z` và `2027-05-01T00:00:00+07:00` là cùng một thời điểm. Theo bảng giả lập, chúng đều nằm đúng đầu khoảng v2.

Màn hình có thể trình bày giờ địa phương, nhưng phép so sánh phải dùng các thời điểm đã được chuẩn hóa cùng cách. Không cắt phần ngày từ chuỗi UTC để quyết định giá theo ngày của cơ sở.

### 8.4. Dự toán được xem trước khi đổi giá

Lịch hẹn được tạo tháng 4 có thể đã hiển thị dự toán v1. Theo MOC-GIA-01/v1, nếu chỉ định được chấp nhận tháng 5 thì giá chốt là v2, trừ khi tồn tại một cơ chế giữ giá riêng được duyệt.

Màn hình nên thể hiện rõ “dự toán”, thời điểm và giả định của dự toán; nếu khác khi chốt thì giải thích bằng mốc áp dụng. Không âm thầm biến báo giá tham khảo thành cam kết giữ giá, cũng không phủ nhận một cam kết giữ giá thực sự nếu cơ sở có ban hành.

## 9. Sửa sự kiện hoặc thay đổi ngữ cảnh sau chốt

### 9.1. Thời điểm chấp nhận bị nhập sai

Giả sử một yêu cầu sửa đề nghị đổi mốc của CD-MP-01 từ 30/04 lúc 23:58 sang 01/05 lúc 00:02. Theo bảng giả lập, số tiền nếu được chấp thuận sẽ từ 240.000 thành 300.000.

Không cho phép người dùng sửa trực tiếp `basisAt` và lưu đè. Cần:

- Đăng ký yêu cầu, chứng cứ nguồn, người đề nghị và giá trị trước/sau.
- Xác minh đó là sửa dữ kiện thật, không phải chỉnh giờ để hưởng mức giá.
- Người có thẩm quyền duyệt hoặc từ chối theo chính sách của cơ sở.
- Nếu duyệt, tạo phiên bản sự kiện mới và quy trình điều chỉnh phí liên kết bản cũ.
- Thể hiện chênh lệch +60.000; theo PB-CS/v1 của ví dụ là +20.000 cho người bệnh và +40.000 cho CT-MP, nếu căn cứ phân bổ này vẫn được xác nhận.
- Kiểm tra trạng thái chứng từ, khoản thu và các xử lý liên quan trước khi ghi nhận bước tiếp theo.

Đây là nhánh độc lập để phân tích, không cộng vào ca hủy ở mục 7. Bài không quy định cách sửa chứng từ pháp lý hoặc tự động truy thu trong môi trường thật.

### 9.2. Đổi nhóm chi trả

Nhóm giá tại thời điểm chốt và căn cứ phân bổ phải được lưu. Việc bổ sung thông tin bên chi trả sau đó không đồng nghĩa được tra lại toàn bộ danh mục và thay giá lịch sử.

BA cần làm rõ thay đổi đó:

- Chỉ đổi bên chịu tiền với nguyên tổng phí;
- Đủ điều kiện cho một nhóm giá khác theo chính sách có phê duyệt;
- Hay chỉ sửa thông tin hành chính mà không có tác động tài chính.

Mỗi loại cần quyết định và dấu vết riêng. Không suy ra quyền lợi chi trả từ việc hồ sơ có một mã bảo hiểm, cũng không suy ra “bên chi trả chịu toàn bộ” từ việc đã gửi một hồ sơ yêu cầu.

### 9.3. Lịch hẹn trùng hoặc hồ sơ trùng

Hai lịch hẹn trùng nhau không tự tạo hai nghĩa vụ thanh toán. Trong chính sách giả lập, cần có chỉ định được chấp nhận hợp lệ và sự kiện tính phí tương ứng.

Nếu hai hồ sơ NB-MP-A và NB-MP-B được xác minh thuộc cùng người giả lập:

- Chỉ gộp sau khi người có quyền kiểm tra và phê duyệt.
- Giữ mã cũ, liên kết chuyển hướng và nhật ký gộp.
- Không gộp các chỉ định hoặc dòng phí chỉ vì trùng người, mã dịch vụ và ngày.
- Không chốt lại giá các dòng đã có chỉ vì đổi liên kết hồ sơ chính.
- Nếu phát hiện thu trùng thật, mở ca đối chiếu từng chỉ định, dòng phí và khoản thu; điều chỉnh đối tượng sai sau duyệt.

Định danh người bệnh và định danh một sự kiện tính phí giải quyết hai vấn đề khác nhau.

### 9.4. Kết quả được điều chỉnh

Giả sử KQ-MP-01/v1 được thay bởi KQ-MP-01/v2 vì sửa thông tin hành chính giả lập. Cả hai phiên bản phải còn quan hệ nguồn gốc và liên kết đúng chỉ định. Bản chốt giá không đổi nếu không có một căn cứ nghiệp vụ tài chính riêng được duyệt.

Không dùng sự kiện “có kết quả phiên bản mới” như một chỉ định mới, một lần cung cấp mới hoặc một cớ thu thêm. Việc xem, sửa hoặc phát hành kết quả vẫn theo quyền được cấp; bài không sử dụng nội dung kết quả chuyên môn.

## 10. Phân quyền và nhật ký phục vụ giải trình

| Vai trò giả lập | Được làm trong phạm vi được cấp | Không được làm |
|---|---|---|
| Quản trị danh mục giá | Soạn phiên bản mới, xem tác động dự kiến | Tự duyệt bản mình soạn hoặc sửa âm thầm bản đã sử dụng |
| Người duyệt giá | Duyệt phạm vi, mốc hiệu lực, quy tắc chuyển tiếp | Dùng quyền duyệt giá để sửa mốc của từng chỉ định |
| Nhân sự tiếp nhận | Xem dự toán và liên kết lịch hẹn/lượt khám cần thiết | Đổi mốc giá để khớp dự toán |
| Nhân sự quản lý chỉ định | Ghi nhận sự kiện đúng quy trình; đề nghị sửa có căn cứ | Sửa trực tiếp bản chốt phí hoặc bỏ qua phê duyệt |
| Nhân sự viện phí | Xem căn cứ chốt; lập chứng từ và khoản thu/hoàn mô phỏng theo quyền | Tự chọn v1/v2 hoặc tự đổi bên chịu tiền |
| Người duyệt điều chỉnh | Duyệt ngoại lệ, hủy, phân bổ hoặc sửa phí trong hạn mức phân công | Xóa bản gốc để che điều chỉnh |
| Người đối chiếu | Đọc dấu vết giá, trách nhiệm và thu/hoàn cần thiết | Đọc toàn bộ hồ sơ hoặc kết quả khi không phục vụ nhiệm vụ |

Tách người soạn và người duyệt là một kiểm soát đề xuất trong mô hình này. Quyền thực tế cần được cơ sở xác nhận.

Nhật ký nên đủ trả lời: ai làm, làm trên đối tượng nào, lúc nào, trước/sau ra sao, theo quyết định nào và liên kết đến sự kiện nguồn nào. Giới hạn dữ liệu theo nhiệm vụ; người đối chiếu giá thường không cần nội dung kết quả hoặc thông tin nhạy cảm không liên quan. Nhật ký cũng cần được bảo vệ khỏi sửa, xóa tùy ý.

Nếu người dùng không có quyền xem bản giá lịch sử, màn hình cần báo thiếu quyền và hướng tới vai trò được phân công; không thay thế bằng giá hiện tại để tránh lỗi giao diện.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy giá khi thu tiền | Hai người cùng mốc chỉ định trả khác giá vì đến quầy khác giờ | Chọn theo sự kiện đã duyệt và dùng bản chốt chung |
| Dùng ngày tiếp nhận cho mọi dòng | Sai với chỉ định phát sinh sau ranh giới | Chốt theo đơn vị nghiệp vụ mà chính sách quy định |
| Chỉ lưu số tiền | Không giải thích được vì sao dùng mức đó | Lưu chính sách, phiên bản, mốc, ngữ cảnh và số liệu |
| Chỉ lưu mã bảng giá động | Giá cũ đổi khi danh mục bị cập nhật | Giữ phiên bản bất biến và giá trị đã tính |
| Bỏ qua khoảng chồng lấn | Kết quả phụ thuộc thứ tự truy vấn | Chặn công bố cấu hình xung đột và xử lý ngoại lệ khi phát hiện |
| Thiếu giá thì chọn bản gần nhất | Tạo nghĩa vụ không có căn cứ | Đưa chờ xác minh, không tự mặc định |
| Nhận lại thông điệp thì tạo lại phí | Thu trùng | Chống xử lý trùng theo sự kiện và kiểm tra xung đột dữ kiện |
| Hủy bằng giá hiện tại | Hoàn thừa hoặc thiếu | Đảo đúng bản gốc và từng phần trách nhiệm |
| Đồng nhất phần phải trả với đã thu | Báo cáo công nợ và hoàn sai | Tách giá, phân bổ, thu, hoàn và khoản còn phải thu |
| Gộp hồ sơ rồi chạy định giá lại | Mất lịch sử, đổi phí ngoài ý muốn | Gộp định danh có duyệt, giữ bản chốt và quan hệ nguồn gốc |

Với bảng giá sắp đổi, bộ phận vận hành cũng cần nhìn thấy những bản dự toán còn mở và các sự kiện đến muộn đang chờ xử lý. Mục đích là chủ động giải thích, không phải chạy lại mọi dòng cũ theo giá mới.

## 12. Bài thực hành

Dùng đúng BG-MP/v1, BG-MP/v2 và MOC-GIA-01/v1 trong bài. Mỗi tình huống bên dưới độc lập với ca chính, không cộng vào số liệu mục 7.

### Bài 1: Phân biệt các thời điểm

Một lịch hẹn được tạo ngày 29/04, lượt khám được tiếp nhận ngày 30/04 lúc 23:50, chỉ định được chấp nhận lúc 01/05 00:00:01, dòng phí lập lúc 00:20 và ghi thu lúc 08:00. Số lượng 1.

Hãy xác định mốc chọn, phiên bản, thành tiền và hai thời điểm không được dùng thay thế. Nếu người bệnh chỉ ra dự toán 240.000 từ ngày 29/04, cần xem thêm điều kiện nào trước khi trả lời về giữ giá?

### Bài 2: Xung đột phiên bản

Có thêm BG-MP-X cùng cơ sở, mã, nhóm, đơn vị và tiền tệ, được ghi hiệu lực từ 30/04 12:00 đến trước 02/05 00:00. Bản này đã duyệt và đang cho phép dùng nhưng khoảng hiệu lực bị cấu hình sai gây chồng lấn với bảng gốc. Một chỉ định được chấp nhận ngày 01/05 lúc 09:00.

Xác định số ứng viên và trạng thái xử lý. Nhân viên có được tự chọn v2 vì tên phiên bản lớn hơn hay không? Cần giao vấn đề cho vai trò nào?

### Bài 3: Phí và tiền đã thu

Một dòng có giá chốt 240.000 theo v1, phân bổ người bệnh 80.000 và CT-MP 160.000. Người bệnh đã nộp đủ 80.000, CT-MP chưa nộp. Dòng được duyệt hủy toàn bộ theo chính sách mô phỏng.

Lập các số giảm trách nhiệm, khoản hoàn cho từng bên và khoản phải thu còn lại. Giải thích tại sao không ghi hoàn 240.000 cho người bệnh và không ghi đã hoàn 160.000 cho CT-MP.

### Bài 4: Chuẩn hóa thời điểm và nhận lại sự kiện

Hai thông điệp đều mang EV-B4/v1, CD-B4 và cùng các dữ kiện nghiệp vụ còn lại. Thông điệp thứ nhất ghi `acceptedAt = 2027-04-30T17:00:00Z`; thông điệp thứ hai ghi `acceptedAt = 2027-05-01T00:00:00+07:00`. Nguồn hợp lệ, đúng khóa CS-MP/DV-MP-01/G-MP, số lượng 1; không có bản giá chồng lấn.

Viết bảng đầu ra gồm: thời điểm nghiệp vụ sau chuẩn hóa, phiên bản giá, thành tiền và số dòng phí sau khi nhận cả hai thông điệp. Nêu phép kiểm tra cần thực hiện trước khi coi khác biệt cách biểu diễn là xung đột dữ liệu; không so sánh bằng cách cắt phần ngày của chuỗi.

### Bài 5: Thiết kế hồ sơ điều chỉnh mốc đã chốt

CD-B5 thuộc lượt LK-B5 đã được chốt PHI-B5 theo EV-B5/v1, mốc `2027-04-30T23:59:00+07:00`, BG-MP/v1, số lượng 1 và PB-CS/v1: người bệnh 80.000, CT-MP 160.000. Một yêu cầu có chứng cứ đề nghị sửa mốc thành `2027-05-01T00:01:00+07:00`. Giả định người được phân công đã duyệt sửa sự kiện và điều chỉnh phí; PB-CS/v1 vẫn được xác nhận. Không có dữ kiện về khoản thu hay chứng từ.

Thiết kế một bảng hồ sơ điều chỉnh gồm: tham chiếu gốc và sự kiện mới, mốc trước/sau, phiên bản giá đích, chênh lệch tổng và từng bên, căn cứ phê duyệt, lịch sử cần giữ. Viết ba tiêu chí nghiệm thu: giữ được bản gốc, gửi lại cùng quyết định không điều chỉnh hai lần, người đối chiếu chỉ đọc dữ liệu cần thiết. Nêu rõ điều gì chưa thể kết luận về thu/hoàn từ đầu vào này.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

- Bài 1: mốc là 01/05 00:00:01; chọn v2, thành tiền 300.000. Ngày đặt lịch, tiếp nhận, lập phí và thu đều không thay thế mốc chấp nhận theo chính sách đã cho. Cần kiểm tra có cam kết giữ giá riêng được duyệt hay chỉ có dự toán.
- Bài 2: có hai ứng viên cho cùng ngữ cảnh và mốc. Chuyển chờ xác minh, không chọn theo tên. Vai trò quản lý và duyệt giá cần giải quyết cấu hình; chưa tạo nghĩa vụ thu từ một lựa chọn tùy tiện.
- Bài 3: giảm 80.000 trách nhiệm người bệnh và 160.000 trách nhiệm CT-MP. Nghĩa vụ hoàn người bệnh là 80.000; khoản phải thu CT-MP giảm 160.000 về 0, không phát sinh hoàn tiền cho bên chưa nộp. Trạng thái “đã hoàn” người bệnh chỉ có sau xác nhận hoàn mô phỏng.
- Bài 4: hai chuỗi cùng chỉ `2027-05-01T00:00:00+07:00`; chọn BG-MP/v2, thành tiền 300.000 và chỉ một dòng phí. Cần chuẩn hóa cả hai về cùng thời điểm tuyệt đối rồi đối chiếu định danh/phiên bản sự kiện và các trường nghiệp vụ. Chênh biểu diễn múi giờ ở đây không phải sửa sự kiện; cắt ngày UTC sẽ chọn sai v1.
- Bài 5: một đầu ra hợp lệ như bảng dưới; các mã bổ sung là nhãn hồ sơ nội bộ của lời giải, không phải bản ghi thật.

| Thành phần | Giá trị gợi ý |
|---|---|
| Gốc giữ nguyên | PHI-B5, EV-B5/v1, BG-MP/v1, 240.000; phân bổ 80.000/160.000 |
| Sự kiện sửa | EV-B5/v2 liên kết EV-B5/v1; lưu yêu cầu, chứng cứ và quyết định duyệt QD-B5 |
| Mốc trước → sau | 30/04/2027 23:59:00+07:00 → 01/05/2027 00:01:00+07:00 |
| Căn cứ đích | MOC-GIA-01/v1, BG-MP/v2, số lượng 1; tổng phí sau điều chỉnh 300.000, phân bổ 100.000/200.000 theo PB-CS/v1 |
| Chênh lệch có liên kết gốc | DC-B5: +60.000; người bệnh +20.000, CT-MP +40.000 theo PB-CS/v1 |
| Dấu vết | Người đề nghị, người duyệt, thời điểm, lý do, chứng cứ và liên kết PHI-B5–DC-B5; không ghi đè mốc gốc |

Ba tiêu chí nghiệm thu của Bài 5:

1. **Cho trước** QD-B5 hợp lệ, **khi** ghi điều chỉnh, **thì** đọc lại được PHI-B5 với mốc cũ và DC-B5 với chênh lệch +60.000; hai phần phân bổ cộng đúng +60.000. Cách này giải thích được lịch sử trước/sau.
2. **Cho trước** DC-B5 đã ghi thành công, **khi** gửi lại cùng QD-B5 cho PHI-B5, **thì** trả kết quả đã có, không cộng thêm +60.000. Nếu dữ kiện khác, chuyển xác minh thay vì nhận là bản gửi lại giống nhau.
3. **Cho trước** người đối chiếu chỉ được xem dữ liệu giá, **khi** mở hồ sơ điều chỉnh, **thì** đọc được mốc, giá, phân bổ và phê duyệt cần thiết nhưng không được đọc nội dung kết quả hoặc sửa căn cứ. Quyền xem phục vụ đối chiếu không bao gồm quyền điều chỉnh.

Không thể suy ra đã thu, đã hoàn, phải thực hiện một giao dịch hay cách sửa chứng từ từ Bài 5, vì đầu vào chưa cung cấp trạng thái liên quan. Chỉ xác định chênh lệch phí và trách nhiệm trên mô hình giả lập.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao ngày công bố bảng giá và thời điểm bắt đầu hiệu lực phải là hai dữ kiện riêng?
2. Một mã phiên bản đủ để thay cho mọi giá trị trong bản chốt không? Vì sao?
3. Khoảng hiệu lực dạng `[từ, đến)` giải quyết điểm giáp ranh thế nào? Nó có tự loại trừ mọi cấu hình chồng lấn không?
4. Đã thấy mã bên chi trả trong hồ sơ có đủ để kết luận bên đó chịu tiền và đã nộp tiền không?
5. Nếu tài khoản không có quyền xem giá lịch sử, có được dùng giá hiện tại để hiển thị thay không? Cách xử lý đúng là gì?
6. Gộp hai hồ sơ trùng hoặc phát hành phiên bản kết quả mới có mặc nhiên cho phép chốt lại giá không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Ngày công bố mô tả việc đưa phiên bản ra sử dụng; khoảng hiệu lực xác định khi nào nội dung được áp dụng theo ngữ cảnh. BG-MP/v2 công bố ngày 25/03/2027 nhưng chỉ bắt đầu hiệu lực ngày 01/05; trộn hai mốc sẽ dùng giá mới quá sớm.
2. Không. Mã phiên bản không tự giữ mốc nguồn, chính sách, ngữ cảnh lựa chọn hay số tiền đã tính; đọc danh mục động còn có nguy cơ làm lịch sử thay đổi. Bản chốt phải giữ tham chiếu cùng các giá trị quyết định và liên kết nguồn gốc.
3. Tại điểm cuối v1 đồng thời là điểm đầu v2, mốc thuộc v2 và không thuộc v1 nên không bị tính hai lần do cách đóng khoảng. Quy ước này không ngăn hai khoảng khác được cấu hình chồng lên nhau; vẫn cần kiểm tra đúng một ứng viên hợp lệ.
4. Không. Định danh bên chi trả, căn cứ phân bổ trách nhiệm và bản ghi thu là ba bằng chứng khác nhau. Phải xác nhận phân bổ rồi đối chiếu khoản thu của đúng bên; không suy ra quyền lợi thật từ mã hồ sơ.
5. Không được thay, vì sẽ hiển thị sai căn cứ và có thể làm lộ hoặc biến đổi thông tin trái quyền. Báo thiếu quyền, giữ nguyên bản chốt và chuyển vai trò được phép kiểm tra; không cấp quyền rộng hơn chỉ để bỏ qua lỗi.
6. Không. Gộp hồ sơ xử lý định danh; phiên bản kết quả xử lý lịch sử của kết quả. Cả hai không tự chứng minh có dịch vụ hoặc căn cứ phí mới; chỉ thay đổi tài chính khi có quyết định riêng được phê duyệt và lưu vết.

</details>

## 14. Checklist trước khi xuất bản

- [ ] Ghi rõ MOC-GIA-01/v1 chọn `acceptedAt` từ nguồn được xác nhận, không dùng giờ lập phí hoặc giờ thu mô phỏng thay thế.
- [ ] Kiểm tra đủ khóa cơ sở, mã dịch vụ, nhóm, đơn vị và tiền tệ trước khi chọn giá.
- [ ] Giữ đúng hai mức giả lập 240.000/300.000 và ranh giới 01/05/2027 00:00:00+07:00; kiểm chứng mốc trước, đúng và sau ranh giới.
- [ ] Tách ngày duyệt/công bố 25/03/2027 khỏi khoảng hiệu lực; không áp dụng hồi tố khi chưa có chính sách riêng.
- [ ] Kiểm thử không có ứng viên, nhiều ứng viên hoặc bản giá bị thu hồi đều vào hàng chờ xác minh, không tự chọn giá 0 hoặc bản gần nhất.
- [ ] Đối chiếu mốc nguồn, mốc nhận, mốc chốt và múi giờ; thời gian thiếu giờ không được tự điền rồi coi là dữ kiện gốc.
- [ ] Đọc lại bản chốt thấy đủ chính sách, sự kiện/phiên bản nguồn, bảng giá/phiên bản, số lượng, đơn giá, thành tiền và tham chiếu phân bổ.
- [ ] Gửi lại cùng sự kiện không tạo dòng mới; cùng mã nhưng dữ kiện xung đột được chuyển xác minh, không ghi đè.
- [ ] Tái hiện ca chính được 540.000 = 180.000 + 360.000 và sau hủy/hoàn mô phỏng đủ được 300.000 = 100.000 + 200.000.
- [ ] Nhánh chưa nhận tiền CT-MP chỉ giảm khoản phải thu 160.000 về 0, không ghi một khoản hoàn đã chi cho CT-MP.
- [ ] Mọi sửa mốc, hủy, gộp hồ sơ hoặc điều chỉnh kết quả giữ liên kết nguồn gốc; thay đổi phí cần căn cứ/phê duyệt riêng và bản gốc còn đọc được.
- [ ] Kiểm thử người đối chiếu không xem nội dung kết quả ngoài phạm vi và không sửa giá; toàn bộ dữ liệu, khoản thu/hoàn chỉ là giả lập, không có chỉ dẫn lâm sàng hoặc giao dịch thật.

## 15. Ghi nhớ

Mọi dòng phí phải giải thích được đã chọn giá nào, tại mốc nào, theo chính sách nào, cho đối tượng nào. Khi danh mục hoặc thông tin liên quan thay đổi, lịch sử đó vẫn phải đọc lại được mà không tính lại bằng giá hiện tại.

## 16. Tài liệu tham khảo

- [HL7 FHIR R4: ChargeItemDefinition, mô tả chi tiết](https://hl7.org/fhir/R4/chargeitemdefinition-definitions.html): mô tả định danh phiên bản nghiệp vụ, trạng thái và khoảng áp dụng của định nghĩa tính phí. Đây là căn cứ tham khảo khi phân biệt phiên bản và hiệu lực, không phải quy định chọn mốc giá của cơ sở.
- [HL7 FHIR R4: ChargeItem, mô tả chi tiết](https://hl7.org/fhir/R4/chargeitem-definitions.html): phân biệt nguồn định nghĩa tính phí, bối cảnh lượt, thời điểm áp dụng dịch vụ và thời điểm nhập dòng. Các trường này giúp đặt câu hỏi về nguồn gốc dữ liệu; không tự xác định phải dùng sự kiện nào để chọn giá.
- [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html): tra cứu quan hệ giữa phiên bản tài nguyên, hoạt động tạo/sửa và tác nhân chịu trách nhiệm để thiết kế liên kết bản chốt–bản điều chỉnh có nguồn gốc rõ ràng; không thay thế phân quyền hay quyết định duyệt.
- [RFC 3339: Date and Time on the Internet — Timestamps](https://www.rfc-editor.org/rfc/rfc3339.html): tra cứu biểu diễn dấu thời gian, `Z` và độ lệch UTC ở mục 5.6–5.8 để đối chiếu mốc giá từ nhiều nguồn. Tài liệu không quy định chính sách chọn giá hay khoảng nửa mở của bài.

Bài chủ động tham khảo bản R4 đã nêu, không trộn trường dữ liệu của các bản FHIR khác. Cấu trúc bản chốt nội bộ, quy ước khoảng nửa mở, mốc chấp nhận chỉ định, cơ chế điều chỉnh và tỷ lệ phân bổ là thiết kế giả lập của bài, không phải yêu cầu mặc định của FHIR.

