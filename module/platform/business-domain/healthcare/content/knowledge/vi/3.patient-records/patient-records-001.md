# Tạo mã người bệnh và tách mã hồ sơ khỏi giấy tờ định danh

> **Trọng tâm bài học:** Thiết kế mã người bệnh và quan hệ hồ sơ đủ ổn định để một người đổi giấy tờ hoặc có bản ghi trùng mà không mất lịch sử giao dịch. **Nguyên tắc cốt lõi:** Tách mã liên kết nội bộ khỏi bằng chứng xác minh; mọi quyết định gộp hoặc sửa danh tính phải có căn cứ, quyền thực hiện và dấu vết, không tự làm đổi quyền xem hay số tiền mỗi bên chịu.

## Mục tiêu học tập

- Phân biệt mã người bệnh, mã hồ sơ và giấy tờ định danh với các mã của lịch hẹn, lượt khám, chỉ định, kết quả.
- Mô tả điều kiện tạo mã mới và xử lý trường hợp chưa đủ căn cứ xác minh.
- Đặt quy tắc tìm trùng mà không tự động kết luận hai hồ sơ là một người.
- Phân tích tác động của sửa giấy tờ hoặc gộp hồ sơ tới quyền truy cập, viện phí và quyền lợi bảo hiểm.
- Kiểm chứng thiết kế bằng dữ liệu giả lập và các ngoại lệ có lưu vết.

## Bối cảnh và phạm vi

Trong vận hành cơ sở y tế, một người có thể đến nhiều lần, đổi giấy tờ, dùng nhiều nguồn chi trả hoặc chưa xuất trình được giấy tờ khi tiếp nhận. Hệ thống vẫn cần nhận biết đúng người, nối đúng dữ liệu và giữ được lịch sử. Nếu lấy số giấy tờ làm mã hồ sơ, mỗi lần giấy tờ thay đổi có thể biến thành một người bệnh mới; nếu chỉ dựa vào tên hoặc số điện thoại, hai người khác nhau có thể bị gộp nhầm.

Bài học tập trung vào việc thiết kế định danh nghiệp vụ cho người bệnh: cấp mã, kiểm tra trùng, sửa thông tin và duy trì liên kết tới các giao dịch y tế. Không bàn về phương pháp chẩn đoán, điều trị hay thay thế quy trình xác minh danh tính của một cơ sở cụ thể. Các quy tắc dưới đây là mô hình nghiệp vụ minh họa để phân tích yêu cầu, không phải khẳng định về một quy định pháp lý hoặc một chuẩn triển khai bắt buộc.

**Quy ước dữ liệu:** toàn bộ cơ sở, đối tượng, mã, giấy tờ, số tiền và tình huống trong bài đều là giả lập. Những chuỗi như `GT-GIA-A-CU` không phải số giấy tờ có thật và không mô phỏng định dạng của giấy tờ thật. Không đưa dữ liệu người bệnh thật vào môi trường học tập hoặc kiểm thử.

## 1. Một người không đồng nghĩa với một tờ giấy hoặc một lần đến khám

### 1.1. Các đối tượng cần tách riêng

| Đối tượng | Câu hỏi nghiệp vụ mà đối tượng trả lời | Mã minh họa | Quan hệ cần giữ |
|---|---|---|---|
| Bản ghi người bệnh chủ | Cơ sở đang quản lý thông tin của ai? | `NB-GIA-001` | Một người có thể có nhiều giấy tờ và nhiều giao dịch qua thời gian |
| Hồ sơ người bệnh | Tập hợp thông tin, tài liệu thuộc phạm vi quản lý nào? | `HS-GIA-001` | Gắn với người bệnh, có phạm vi và lịch sử riêng |
| Giấy tờ định danh | Căn cứ nào được dùng để xác minh hoặc bổ sung thông tin? | `GT-GIA-A-CU` | Có loại, nơi cấp, trạng thái và thời hạn nếu áp dụng |
| Lịch hẹn | Ai dự kiến đến vào khung nào, dùng nguồn lực nào? | `LH-GIA-101` | Chưa mặc nhiên là đã tiếp nhận hoặc đã phát sinh lượt khám |
| Lượt khám | Lần phục vụ nào đã được mở tại cơ sở? | `LK-GIA-201` | Thuộc người bệnh; có thể xuất phát từ lịch hẹn hoặc tiếp nhận không hẹn |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ nào trong lượt phục vụ? | `CD-GIA-301` | Thuộc lượt khám và người bệnh xác định |
| Kết quả dịch vụ | Kết quả của chỉ định nào, ở phiên bản nào? | `KQ-GIA-401-v1` | Không chỉ gắn với một tên hoặc một số giấy tờ nhập tay |
| Giao dịch viện phí | Khoản phải thu, đã thu, điều chỉnh hoặc hoàn nào? | `PT-GIA-501` | Gắn với dịch vụ, lượt và bên thanh toán tương ứng |
| Thông tin quyền lợi bảo hiểm | Quyền lợi của ai, theo nguồn nào, tại thời điểm nào? | `BH-GIA-601` | Không phải bằng chứng tự thân rằng hai hồ sơ là cùng một người |

Ở mô hình minh họa, `NB-GIA-001` là mã người bệnh ổn định trong cơ sở giả lập. `HS-GIA-001` là mã của tập hồ sơ được quản lý cho người đó. Cơ sở minh họa dùng một tập hồ sơ dọc chính cho mỗi người bệnh; tài liệu của từng lượt nằm dưới tập hồ sơ này. Không suy ra rằng mọi cơ sở đều tổ chức hồ sơ theo cách đó.

Trong thực tế khảo sát nghiệp vụ, “mã hồ sơ”, “mã bệnh nhân” và “mã bệnh án” có thể được dùng khác nhau. BA phải chốt bảng thuật ngữ và phạm vi sử dụng trước khi đặc tả. Nếu hệ thống hiện hữu dùng chung một giá trị hiển thị cho mã người bệnh và mã tập hồ sơ, vẫn cần phân biệt ý nghĩa và quan hệ của hai đối tượng. Không tự thêm một loại mã mới chỉ để đổi tên thuật ngữ, cũng không coi mỗi lần hẹn là một hồ sơ người bệnh mới.

### 1.2. Sơ đồ liên kết tối thiểu

```mermaid
flowchart TD
    NB["Người bệnh NB-GIA-001"] --> HS["Hồ sơ chính HS-GIA-001"]
    NB --> GTCU["Giấy tờ cũ: giữ lịch sử"]
    NB --> GTMOI["Giấy tờ mới: trạng thái xác minh riêng"]
    GTCU -->|Quan hệ thay thế| GTMOI
    NB --> LH["Lịch hẹn LH-GIA-101"]
    LH -->|Đã tiếp nhận và mở lượt| LK["Lượt khám LK-GIA-201"]
    NB --> KHAC["Lượt khác có hẹn hoặc không hẹn"]
    LK --> CD["Chỉ định CD-GIA-301"]
    CD --> KQ["Kết quả KQ-GIA-401 và các phiên bản"]
    CD --> VP["Khoản phải thu, đã thu và đã hoàn"]
    VP --> PB["Phân bổ người bệnh, bảo hiểm, bên khác"]
```

Thay giấy tờ không phải lý do tự động đổi các mã ở sơ đồ. Sửa thông tin cá nhân cũng không được làm một kết quả đang thuộc chỉ định này chuyển sang chỉ định khác.

## 2. Mã người bệnh là khóa nghiệp vụ ổn định, không phải giấy tờ định danh

### 2.1. Tách ba lớp thông tin

**Lớp định danh nội bộ:** mã người bệnh do cơ sở hoặc hệ thống quản lý cấp. Mục đích là liên kết ổn định các đối tượng trong phạm vi đã xác định. Mã cần duy nhất trong phạm vi đó, không tái sử dụng cho người khác và không bị thay chỉ vì đổi tên, đổi liên hệ hoặc thay giấy tờ.

**Lớp thông tin mô tả:** nhãn tên, ngày sinh hoặc mức độ xác định ngày sinh, thông tin liên hệ và các thuộc tính cần cho tiếp nhận. Đây là thông tin có thể được bổ sung, sửa sai hoặc chưa đầy đủ. Không ghép những thuộc tính này thành một “mã chắc chắn duy nhất”.

**Lớp bằng chứng xác minh:** giấy tờ, nguồn cung cấp và kết quả kiểm tra theo quy trình của cơ sở. Một người có thể có nhiều giấy tờ; một giấy tờ có thể được nhập sai hoặc chưa được xác minh. Hệ thống phải biểu diễn được những trạng thái đó thay vì chỉ có một trường số giấy tờ bắt buộc.

Ví dụ, người giả lập A được cấp `NB-GIA-001` khi chưa có giấy tờ. Sau đó cung cấp `GT-GIA-A-CU`, rồi thay bằng `GT-GIA-A-MOI`. Bản ghi người bệnh vẫn là `NB-GIA-001`; hai giấy tờ là hai bản ghi có quan hệ thay thế, không phải hai người bệnh.

### 2.2. Những thứ không được dùng thay mã người bệnh

| Giá trị dễ bị dùng nhầm | Vì sao không phù hợp làm khóa liên kết ổn định |
|---|---|
| Số giấy tờ định danh | Có thể thiếu, bị nhập sai, được thay thế hoặc khác nhau theo loại giấy tờ |
| Số điện thoại hoặc địa chỉ thư điện tử | Có thể thay đổi hoặc được dùng chung bởi gia đình, người đại diện |
| Họ tên kết hợp ngày sinh | Có thể trùng; có trường hợp chưa xác định đầy đủ hoặc phải sửa thông tin |
| Mã thẻ hay mã quyền lợi bảo hiểm | Thể hiện quan hệ quyền lợi với bên chi trả, không thay thế quản lý danh tính của cơ sở |
| Mã lịch hẹn | Một người có thể có nhiều hẹn; một hẹn bị hủy không có nghĩa người đó không còn hồ sơ |
| Mã lượt khám hoặc số phiếu dịch vụ | Chỉ định danh một lần phục vụ hoặc một giao dịch cụ thể |

Không yêu cầu nhân viên nhập một số giấy tờ “tạm cho đủ” để vượt qua trường bắt buộc. Giá trị giả chung như một dãy ký tự lặp lại sẽ làm phát sinh trùng giả và tạo cảm giác đã xác minh dù thực tế chưa có căn cứ.

### 2.3. Nguyên tắc cấp và hiển thị mã

- Xác định phạm vi duy nhất: một cơ sở, một chuỗi cơ sở hoặc một hệ thống dùng chung. Khi trao đổi ngoài phạm vi đó, cần kèm đơn vị phát hành mã.
- Không mã hóa thông tin nhạy cảm hoặc dễ đổi vào mã, chẳng hạn ngày sinh, nhóm quyền lợi hay phân loại sức khỏe. Tiền tố `NB-GIA` trong bài chỉ giúp đọc ví dụ, không phải đề xuất định dạng sản xuất.
- Phân biệt giá trị dùng liên kết với hình thức trình bày trên thẻ, phiếu hoặc mã vạch. Quét mã là bước tìm bản ghi, không tự nó chứng minh người đang cầm phiếu là đúng chủ hồ sơ.
- Không tái cấp mã đã ngừng dùng cho một người khác, kể cả khi hồ sơ chưa có giao dịch.
- Yêu cầu tạo mã phải xử lý được việc gửi lại sau lỗi kết nối: cùng một yêu cầu được gửi lại không được tạo thêm người bệnh chỉ vì người dùng bấm lần nữa.
- Nếu tiếp nhận đồng thời hoặc có điểm tiếp nhận ngoại tuyến, phải thống nhất cơ chế tránh cấp trùng mã và cách đối soát. Đây là yêu cầu nghiệp vụ cần được đội triển khai chứng minh, không phải lời đảm bảo chỉ nhờ một quy tắc đặt tên.

Một mã nội bộ không chứa tên vẫn là dữ liệu có khả năng liên kết tới người bệnh. Không coi việc thay tên bằng mã là đã ẩn danh hoàn toàn hoặc đủ để chia sẻ tự do.

Khi trao đổi bằng FHIR, cần phân biệt thêm mã nghiệp vụ trong `Patient.identifier` với `Patient.id`, tức mã của tài nguyên trên máy chủ. [HL7 FHIR R4 Patient, mục Patient ids and Patient resource ids](https://hl7.org/fhir/R4/patient.html) trình bày sự phân biệt này. Quy tắc “ổn định” trong bài là không đổi mã vì sửa thông tin mô tả hoặc thay giấy tờ; khi xử lý trùng, mã cũ có thể ngừng dùng để tạo giao dịch nhưng vẫn được giữ quan hệ tra cứu. Không suy ra rằng một mã nghiệp vụ không bao giờ được thay thế hoặc rằng `Patient.id` chính là mã trên phiếu của cơ sở.

## 3. Dữ liệu tối thiểu và trạng thái phải có ý nghĩa

### 3.1. Mô hình dữ liệu ở mức nghiệp vụ

| Nhóm bản ghi | Thông tin cần làm rõ trong yêu cầu | Quy tắc nổi bật |
|---|---|---|
| Người bệnh chủ | Mã nội bộ; trạng thái bản ghi; mức độ xác minh; thông tin mô tả cần thiết; nguồn tạo; thời điểm tạo | Mã ổn định; trạng thái bản ghi và mức độ xác minh là hai khái niệm khác nhau |
| Giấy tờ | Mã bản ghi giấy tờ; người bệnh liên quan; loại; đơn vị hoặc phạm vi phát hành; giá trị giấy tờ; hiệu lực nếu có; trạng thái xác minh; nguồn và dấu vết kiểm tra | Không dùng riêng chuỗi số để so trùng mọi loại giấy tờ |
| Hồ sơ | Mã hồ sơ; mã người bệnh; phạm vi quản lý; trạng thái | Không được tự đổi chủ vì sửa thông tin mô tả |
| Quan hệ mã cũ, mã ngoài | Mã nguồn; đơn vị phát hành; mã đích; loại quan hệ; quyết định và thời điểm hiệu lực | Giữ tra cứu mã cũ sau gộp nhưng kiểm soát truy cập và chia sẻ |
| Người liên hệ, người đại diện | Mã quan hệ; người bệnh liên quan; loại quan hệ; phạm vi được phép; căn cứ và hiệu lực nếu cần | Cùng người liên hệ không có nghĩa cùng người bệnh hoặc cùng quyền nhận kết quả |
| Quyết định điều chỉnh danh tính | Đối tượng bị tác động; trước và sau; lý do; người đề nghị, xác nhận; thời điểm; tham chiếu chứng cứ | Phân biệt sửa lỗi thông tin, xác minh giấy tờ, gộp trùng và sửa gán sai người |

Không thu thập mọi trường chỉ vì “có thể cần sau này”. Với từng trường nhạy cảm, cần biết mục đích sử dụng, vai trò được xem và quy trình bảo quản của cơ sở. Phạm vi bài học không xác định thời hạn lưu giữ pháp lý.

### 3.2. Không dùng một cờ cho mọi tình trạng

Có thể tách trạng thái bản ghi người bệnh thành `Đang sử dụng`, `Đã liên kết do gộp` và `Ngừng sử dụng có kiểm soát`. Trong khi đó, mức độ xác minh có thể là `Chưa xác minh`, `Đang đối chiếu` hoặc `Đã xác minh theo quy trình`. Các tên này là quy ước giả lập, cần được cơ sở thống nhất khi áp dụng.

Người chưa xuất trình giấy tờ vẫn có thể có một mã nội bộ hợp lệ. Điều đó không đồng nghĩa thông tin đã được xác minh, và cũng không tự động xác nhận quyền lợi bảo hiểm. Khi bổ sung đủ thông tin, cập nhật mức xác minh trên cùng mã nếu xác định đúng người; không mặc nhiên tạo mã mới.

Cần tách riêng trường hợp chưa biết danh tính, trẻ chưa có giấy tờ riêng hoặc người dùng giấy tờ do một phạm vi khác phát hành. Quy trình tạm thời phải có nhãn rõ, người chịu trách nhiệm đối soát và điều kiện kết thúc, không dựa vào việc bịa thông tin cho khớp biểu mẫu. Việc xử lý tiếp nhận theo chính sách của cơ sở cần được quy định riêng, không để một trường dữ liệu bắt buộc tự quyết định toàn bộ luồng phục vụ.

## 4. Luồng tạo mới: tìm trước, xác nhận sau, cấp mã có kiểm soát

### 4.1. Luồng thông thường

1. **Ghi nhận yêu cầu tiếp nhận:** xác định cơ sở và nguồn yêu cầu. Chỉ thu thập các dữ liệu cần cho bước tìm kiếm, đối chiếu.
2. **Tìm ứng viên đã tồn tại:** tra mã nội bộ nếu có; tra giấy tờ theo loại và đơn vị phát hành; dùng thông tin mô tả hoặc liên hệ để hỗ trợ tìm kiếm khi được phép.
3. **Đối chiếu ứng viên:** nhân viên xem mức dữ liệu phù hợp với quyền của mình. Danh sách tương đồng chỉ là gợi ý, không phải kết luận danh tính.
4. **Ra quyết định:** dùng hồ sơ đã có khi đủ căn cứ theo quy trình; tạo hồ sơ mới khi đã hoàn tất kiểm tra; hoặc chuyển luồng đối soát khi còn nghi ngờ.
5. **Cấp mã và tạo liên kết:** hệ thống cấp mã nội bộ; tạo tập hồ sơ theo mô hình của cơ sở; ghi mức xác minh và nguồn thông tin.
6. **Kiểm tra trước khi mở giao dịch:** xác nhận lại đối tượng đang được thao tác trước khi tạo lịch hẹn, mở lượt hoặc in phiếu. Kiểm tra lại xung đột có thể phát sinh giữa bước tìm kiếm và bước ghi nhận chính thức.
7. **Ghi dấu vết:** lưu ai tạo, nguồn nào, kết quả tìm trùng và lý do xử lý ngoại lệ. Không chép toàn bộ giấy tờ vào ghi chú tự do.

Nếu quy trình cho phép tạo một bản ghi tạm dù còn nghi trùng để không làm đình trệ tiếp nhận, yêu cầu phải nói rõ quyền phê duyệt, cảnh báo, hàng đợi đối soát và hạn chế chia sẻ tự động. Đây là ngoại lệ có chủ sở hữu, không phải nút “bỏ qua” vô điều kiện.

### 4.2. Tìm trùng không phải tìm một trường giống nhau

| Tín hiệu | Ý nghĩa sử dụng | Điều không được suy ra |
|---|---|---|
| Cùng mã nội bộ đã quét | Tìm đúng bản ghi trong hệ thống | Người cầm mã đã được xác minh là chủ hồ sơ |
| Cùng loại, nơi phát hành và giá trị giấy tờ | Xung đột mạnh cần đối chiếu, nhất là khi đã xác minh | Tự gộp ngay mà bỏ qua khả năng nhập hoặc gán sai |
| Cùng nhãn tên và thông tin ngày sinh | Tạo ứng viên cần kiểm tra bổ sung | Hai người chắc chắn là một |
| Cùng thông tin liên hệ | Có thể giúp tìm hồ sơ hoặc quan hệ đại diện | Mọi hồ sơ dùng liên hệ này phải được gộp |
| Khác giấy tờ | Có thể là hai người hoặc một người thay giấy tờ | Chắc chắn phải tạo người bệnh mới |
| Thông tin mô tả mâu thuẫn | Cần xác minh nguồn và phiên bản | Tự chọn bản ghi mới hơn làm thông tin đúng |

Chuẩn hóa dữ liệu phải có quy tắc theo từng loại giấy tờ và nguồn. Không tùy tiện bỏ số đầu, bỏ ký tự hoặc đổi cách viết khiến hai giá trị khác nhau thành một. Nên giữ giá trị nhận được và giá trị phục vụ tra cứu theo quyền truy cập thích hợp, cùng nguồn sửa đổi. Nếu dùng điểm tương đồng, đó chỉ là cơ chế sắp xếp ứng viên; ngưỡng quyết định phải được kiểm chứng trong phạm vi cơ sở, không có một tỷ lệ chung bảo đảm đúng người.

## 5. Sửa giấy tờ, sửa sai người và gộp trùng là ba nghiệp vụ khác nhau

### 5.1. Thay giấy tờ của cùng một người

Với `NB-GIA-001`, thêm `GT-GIA-A-MOI` sau khi đối chiếu theo quy trình. Ghi rõ quan hệ với giấy tờ cũ và trạng thái phù hợp. Không ghi đè không dấu vết lên giá trị cũ, không cấp một `NB` mới và không tái gán các giao dịch đã phát sinh.

Nếu chỉ sửa lỗi nhập giấy tờ, dấu vết phải phân biệt “sửa dữ liệu nhập sai” với “người bệnh đã có giấy tờ mới”. Hai hành động này có ý nghĩa khác nhau khi giải thích tại sao một phiếu cũ hiển thị thông tin khác hiện tại.

### 5.2. Gộp hai bản ghi được xác nhận là cùng một người

Giả sử `NB-GIA-009` được tạo trùng với `NB-GIA-001`. Gộp hồ sơ không nên được mô tả đơn giản là “xóa bản ghi 009”. Yêu cầu nghiệp vụ cần nêu:

1. Căn cứ kết luận trùng, các điểm mâu thuẫn còn lại và người có quyền xác nhận.
2. Quy tắc chọn mã đang tiếp tục sử dụng. Không mặc nhiên chọn bản ghi mới nhất hoặc bản ghi có nhiều thông tin hơn.
3. Cách giải quyết từng thuộc tính mâu thuẫn. Việc chọn mã chính không làm mọi trường của mã đó trở thành đúng.
4. Danh sách hồ sơ, hẹn, lượt, chỉ định, kết quả, khoản thu, khoản hoàn và dữ liệu quyền lợi bị ảnh hưởng.
5. Quan hệ mã cũ tới mã tiếp tục sử dụng và trạng thái khóa tạo giao dịch mới trên mã cũ.
6. Cách giữ nguồn gốc: lịch sử vẫn cho biết giao dịch được tạo dưới mã nào và quyết định gộp nào làm thay đổi cách tra cứu hiện tại.
7. Cách xử lý luồng đang chạy, hệ thống liên quan và thông báo nghiệp vụ cần thiết. Không coi việc cập nhật màn hình chính là mọi phân hệ đã đồng bộ.
8. Điều kiện đóng quyết định gộp, kiểm tra sau gộp và phương án xử lý nếu phát hiện gộp sai.

Về biểu diễn dữ liệu, hệ thống có thể duy trì liên kết logic hoặc thực hiện cập nhật tham chiếu có kiểm soát. BA cần đặc tả kết quả nghiệp vụ và khả năng truy vết, không ép một cách triển khai duy nhất. Bất kể cách nào, không được tạo bản sao của lượt khám, chỉ định hoặc phiếu thu chỉ để chúng xuất hiện dưới mã chính.

### 5.3. Giao dịch bị gán nhầm sang một người khác

Nếu một kết quả của người giả lập B bị gắn vào hồ sơ của người giả lập A, đây không phải “hai hồ sơ trùng”. Không dùng chức năng gộp để hợp thức hóa lỗi. Cần quy trình sửa gán sai riêng: xác định phạm vi, kiểm soát truy cập và chia sẻ trong lúc điều tra, phê duyệt sửa liên kết, lưu lịch sử và xử lý các bản đã phát hành theo quy trình của cơ sở.

Nếu gộp sai, không hứa rằng nút “hoàn tác” sẽ phục hồi đầy đủ. Có thể đã có giao dịch mới, kết quả được xem hoặc thông tin được gửi ra ngoài. Hồ sơ xử lý phải chỉ ra giao dịch thuộc ai, đối tượng nào cần điều chỉnh và bước đối soát nào chưa hoàn thành. Không xóa nhật ký để làm dữ liệu trông như chưa từng sai.

## 6. Quyền truy cập đi theo nhiệm vụ, không đi theo việc biết một mã

| Vai trò giả lập | Quyền cần cho nghiệp vụ | Giới hạn cần nêu rõ |
|---|---|---|
| Tiếp nhận | Tìm hồ sơ, xem dữ liệu đối chiếu được phép, tạo mới hoặc bổ sung theo phân quyền | Không mặc nhiên xem toàn bộ kết quả; không tự phê duyệt mọi ca gộp |
| Người quản trị định danh được giao trách nhiệm | Đối soát trùng, xem bằng chứng cần thiết, thực hiện quyết định đã được duyệt | Chức năng gộp và sửa gán sai cần quyền riêng, có ghi lý do và dấu vết |
| Nhân sự chuyên môn phụ trách lượt | Xem thông tin và kết quả cần thiết cho lượt được giao | Mã người bệnh không mở quyền xem tất cả người bệnh hoặc mọi cơ sở |
| Bộ phận thực hiện dịch vụ | Nhận đúng người, đúng chỉ định; trả kết quả theo phân công | Không tự thay đổi người bệnh trên kết quả đã phát hành bằng sửa tên hiển thị |
| Thu ngân, viện phí | Xem thông tin cần đối chiếu khoản thu và nguồn chi trả | Không cần toàn bộ nội dung hồ sơ chuyên môn để hoàn một khoản thu |
| Bộ phận đối chiếu bảo hiểm | Xem dữ liệu cần cho quyền lợi và hồ sơ thanh toán được giao | Không mặc nhiên có quyền đọc toàn bộ tập hồ sơ qua các lần đến |
| Người bệnh hoặc người đại diện | Tra cứu đúng phạm vi đã được xác nhận và cho phép | Cùng liên hệ, cùng giấy tờ gia đình hoặc cùng người thanh toán không tự sinh quyền nhận mọi kết quả |
| Quản trị kỹ thuật | Vận hành hệ thống theo quyền được cấp | Không đồng nghĩa được đọc dữ liệu nghiệp vụ không hạn chế |

Sau gộp, **không cộng hợp quyền truy cập của hai hồ sơ một cách mù quáng**. Ví dụ, một tài khoản cổng tra cứu từng gắn với `NB-GIA-009` cần được xác minh lại quan hệ trước khi nhận toàn bộ dữ liệu của `NB-GIA-001`. Mã cũ trên phiếu có thể tiếp tục giúp nhân viên tra cứu, nhưng đường dẫn ngoài hệ thống không được tự mở rộng quyền xem chỉ vì có ánh xạ mã.

Nhật ký nên ghi hành động, đối tượng, người thực hiện, vai trò, thời điểm, lý do, tham chiếu phê duyệt và thay đổi trước/sau theo mức được bảo vệ. Truy cập nhật ký cũng cần phân quyền. Tránh đưa số giấy tờ đầy đủ vào thông báo lỗi, lịch sử tìm kiếm hoặc nhật ký kỹ thuật không cần thiết. Người sửa dữ liệu không được tùy ý sửa luôn dấu vết của chính thay đổi đó.

## 7. Danh tính ổn định không đồng nghĩa quyền lợi hoặc công nợ bất biến

Người bệnh có thể là cùng một người nhưng quyền lợi bảo hiểm thay đổi theo thời điểm, nguồn xác nhận và dịch vụ. Sửa giấy tờ hay gộp hồ sơ không phải lệnh tính lại mọi khoản chi trả trong quá khứ.

Một khoản dịch vụ giả lập trên `LK-GIA-201` có tổng giá trị 500.000 đồng. Bảng phân bổ minh họa tại thời điểm lập dự kiến:

| Bên chịu | Số tiền | Trạng thái nghiệp vụ |
|---|---:|---|
| Bên bảo hiểm giả lập | 300.000 đồng | Dự kiến, chưa phải khoản đã được chấp nhận hoặc đã thanh toán |
| Người bệnh | 200.000 đồng | Phần dự kiến người bệnh chịu; giả sử đã thu đủ trong bài kiểm thử |
| Bên khác | 0 đồng | Không có bên chi trả khác trong tình huống này |
| Tổng | 500.000 đồng | Bằng tổng các phần phân bổ dự kiến |

Cần tách số tiền dự kiến chịu, số được chấp nhận, số đã thu và số đã hoàn. Trong ví dụ, 300.000 đồng dự kiến bảo hiểm chịu không được trình bày như tiền mặt cơ sở đã nhận. Một phần bảo hiểm chưa chấp nhận cũng không tự động chuyển thành khoản người bệnh phải trả nếu chưa có quyết định nghiệp vụ phù hợp.

Khi đổi giấy tờ của `NB-GIA-001`, không tạo khoản thu mới 200.000 đồng chỉ vì thông tin trên phiếu khác hiện tại. Khi gộp `NB-GIA-009`, không cộng thêm quyền lợi của hai bản ghi thành hai hạn mức cho cùng một người; cũng không xóa các nghĩa vụ hợp lệ đang có. Cần đối chiếu đúng chủ quyền lợi, nguồn xác nhận và thời điểm áp dụng.

Nếu dịch vụ đã thu tiền bị hủy, phải có hành động hủy dịch vụ và xử lý tài chính riêng theo chính sách giả lập đã chọn: điều chỉnh khoản phải thu, ghi khoản phải hoàn, hoàn tiền khi được phép, đối soát khoản yêu cầu bảo hiểm nếu có. Không xóa phiếu thu để đưa số dư về không. Việc sửa danh tính không thay thế cho quy trình hủy và hoàn.

## 8. Sản phẩm mẫu: hợp đồng nghiệp vụ cấp mã và bộ dữ liệu kiểm chứng

### 8.1. Dữ liệu gốc

Đây là các dữ kiện đủ cho kiểm thử của bài. Các ca bên dưới độc lập; luôn đưa dữ liệu về trạng thái gốc trước khi chạy ca khác, trừ bước được mô tả trong cùng ca. Không cộng dồn số tiền hay số giao dịch giữa các ca.

| Đối tượng | Dữ kiện giả lập ban đầu |
|---|---|
| Người A | `NB-GIA-001`, `HS-GIA-001`, giấy tờ `GT-GIA-A-CU`; được xác minh theo quy trình giả lập |
| Bản ghi nghi trùng của A | `NB-GIA-009`, `HS-GIA-009`, chưa có giấy tờ đã xác minh; cần đối soát, chưa được kết luận trùng chỉ nhờ nhãn tên |
| Người B | `NB-GIA-002`, `HS-GIA-002`, giấy tờ `GT-GIA-B`; là người khác A nhưng cùng dùng một đầu mối liên hệ giả lập `LHHE-GIA-CHUNG` |
| Lịch hẹn của A | `LH-GIA-101`, ngày vận hành giả lập `D1`, từ 09:00 đến 09:30, nguồn lực `NGUON-GIA-01`, trạng thái đã xác nhận |
| Lượt của A | `LK-GIA-201`, thuộc `NB-GIA-001`, đã mở từ `LH-GIA-101` |
| Dịch vụ của A | `CD-GIA-301`, thuộc `LK-GIA-201`; giá trị 500.000 đồng; phân bổ dự kiến như mục 7 |
| Khoản thu của A | `PT-GIA-501`, đã thu 200.000 đồng từ người bệnh cho dịch vụ; chưa nhận tiền từ bảo hiểm |
| Kết quả của A | `KQ-GIA-401-v1`, thuộc `CD-GIA-301`, đã phát hành; nội dung chuyên môn không nằm trong dữ liệu bài học |

Để kiểm tra vòng đời không gây mâu thuẫn, ca hủy dịch vụ dùng biến thể riêng: `CD-GIA-301` **chưa thực hiện**, chưa có kết quả, nhưng đã thu tiền như trên. Ca điều chỉnh kết quả dùng trạng thái gốc đã có kết quả; không đồng thời hủy dịch vụ đó trong cùng ca.

### 8.2. Ví dụ hoàn chỉnh từ tiếp nhận đến tra cứu lịch sử

**Bối cảnh và đầu vào:** cơ sở giả lập tiếp nhận A lần đầu, chưa xuất trình giấy tờ; chính sách giả lập cho phép cấp mã trong trạng thái chưa xác minh. Yêu cầu tạo có khóa chống lặp `YC-GIA-TAO-A`; nhân viên đã tìm các ứng viên bằng thông tin được phép và ghi nhận chưa đủ căn cứ chọn bản ghi đang có. Không nhập tên, số điện thoại hoặc giấy tờ thật. Những bản ghi nghi trùng trong bảng 8.1 chỉ được đưa vào hàng đợi đối soát khi có tín hiệu, không bị tự gộp trong kịch bản này.

**Luồng đầu-cuối:**

1. Tiếp nhận lưu kết quả tìm kiếm và nguồn yêu cầu, rồi tạo `NB-GIA-001` cùng `HS-GIA-001`; trạng thái bản ghi là `Đang sử dụng`, mức xác minh là `Chưa xác minh`. Hệ thống ghi `YC-GIA-TAO-A` đã xử lý thành công.
2. Phản hồi bị mất. Tiếp nhận gửi lại đúng yêu cầu trên; hệ thống trả lại `NB-GIA-001`, không sinh người bệnh hoặc tập hồ sơ thứ hai. Yêu cầu độc lập có nội dung giống nhau vẫn phải qua tìm trùng, không được tự coi là cùng yêu cầu chỉ vì dữ liệu giống.
3. A bổ sung `GT-GIA-A-CU`. Vai trò được phép đối chiếu theo quy trình giả lập, lưu nguồn và thời điểm xác nhận, thêm giấy tờ vào cùng `NB-GIA-001`. Không sửa ngày tạo người bệnh thành ngày xác minh.
4. Khi có xác nhận hẹn, hệ thống tạo `LH-GIA-101`; đến lúc tiếp nhận mới mở `LK-GIA-201`. Dịch vụ tạo `CD-GIA-301`, thu ngân ghi `PT-GIA-501` thu 200.000 đồng. Phần bảo hiểm 300.000 đồng vẫn là dự kiến chưa nhận tiền. Bộ phận dịch vụ phát hành `KQ-GIA-401-v1` thuộc chỉ định đó, không nhập nội dung chuyên môn vào bộ dữ liệu học tập.
5. Người có quyền tra cứu bằng mã người bệnh thấy đúng lịch hẹn, lượt, chỉ định và kết quả được phép. Thu ngân đối chiếu được phiếu thu và phân bổ chi trả mà không cần đọc toàn bộ kết quả. Trạng thái cuối khớp dữ liệu gốc của A ở bảng 8.1; B và bản ghi 009 không bị thay đổi.

**Sản phẩm đầu ra dùng để nghiệm thu:** bộ điều kiện dưới đây đi cùng bảng dữ liệu 8.1, không chỉ là mô tả màn hình.

| Mã | Given – Điều kiện trước | When – Sự kiện | Then – Kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | Tìm kiếm đã ghi nhận; chưa có giấy tờ; được phép tiếp nhận tạm | Gửi `YC-GIA-TAO-A` lần đầu | Có đúng một `NB-GIA-001` và một `HS-GIA-001`; mức xác minh chưa xác minh; nhật ký có vai trò tạo và nguồn yêu cầu |
| AC-02 | AC-01 đã thành công nhưng mất phản hồi | Gửi lại cùng khóa và cùng nội dung | Trả lại cùng mã, số bản ghi không tăng; lưu được quan hệ với lần xử lý trước |
| AC-03 | Khóa trên đã dùng cho nội dung ban đầu | Gửi cùng khóa nhưng đổi đối tượng hoặc nội dung tạo | Không ghi đè kết quả cũ, báo xung đột để đối soát; đây không phải quyền sửa người bệnh |
| AC-04 | Đúng A đã bổ sung giấy tờ, người xử lý có quyền | Xác nhận `GT-GIA-A-CU` theo quy trình giả lập | Bổ sung giấy tờ, cập nhật mức xác minh trên 001; giữ nguồn, thời điểm và lịch sử; không cấp lại mã |
| AC-05 | Hẹn 101 đã xác nhận nhưng chưa tiếp nhận | Tra cứu rồi mở lượt khi tiếp nhận | Trước tiếp nhận không có lượt do hẹn tự tạo; sau đó 201 tham chiếu đúng 101 và 001 |
| AC-06 | Dịch vụ 301, phiếu thu 501 và kết quả v1 đã phát sinh | Đối chiếu khi hoàn tất luồng | Một chỉ định, một phiếu thu, một kết quả v1 vẫn có mã riêng; thu người bệnh 200.000 đồng, bảo hiểm thực nhận 0 đồng, dự kiến bảo hiểm 300.000 đồng |
| AC-07 | Vai trò không có quyền kết quả hoặc gộp | Tra cứu bằng mã hoặc thử gộp | Chỉ thấy phạm vi được cấp; yêu cầu vượt quyền bị chặn và có dấu vết kiểm tra phù hợp |

**Bốn quyết định thiết kế cần giải thích:**

- Tách trạng thái bản ghi khỏi mức xác minh để tiếp nhận tạm không trở thành xác nhận giấy tờ hoặc quyền lợi. Nhờ vậy bước 3 bổ sung bằng chứng thay vì “đổi người”.
- Gắn khóa chống lặp với yêu cầu, không với tên hay giấy tờ. Cách này ngăn tạo trùng do mất phản hồi nhưng không âm thầm gộp hai người có dữ liệu mô tả giống nhau.
- Giữ mã từng giao dịch và phân bổ theo bên chi trả. Bổ sung giấy tờ không nhân đôi lượt hoặc khoản thu, và 300.000 đồng dự kiến không bị tính thành tiền đã nhận.
- Áp quyền khi truy xuất đối tượng liên quan, không chỉ khi mở màn hình người bệnh. Có mã hợp lệ vẫn không đủ để xem kết quả hoặc gộp hồ sơ.

**Nhánh ngoại lệ:** nếu `GT-GIA-A-CU` đã được xác minh trên một bản ghi khác với thông tin mâu thuẫn, không hoàn tất bước 3 bằng ghi đè hoặc tự gộp. Tạo hồ sơ đối soát với người phụ trách, giữ mức xác minh phù hợp và ghi phạm vi tạm hạn chế theo chính sách giả lập; các giao dịch đang thuộc 001 không tự chuyển chủ. Chỉ quyết định đã được phê duyệt mới kết thúc đối soát. Nếu không xác nhận được hai bản ghi là cùng người, giữ tách biệt và lưu kết luận, không xem “không gộp” là lỗi xử lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng giấy tờ làm mã hồ sơ: đổi giấy tờ thì tạo mã mới | Nhầm bằng chứng với khóa liên kết; tách rời lịch sử hoặc tạo trùng | Sai: thay `NB` khi thay `GT`. Đúng: giữ mã đang dùng, thêm bản ghi giấy tờ với nguồn, trạng thái và lịch sử |
| Gộp vì cùng liên hệ hoặc tên | Dùng tín hiệu tìm kiếm làm kết luận; có thể đưa kết quả của B vào A | Giữ A và B riêng, ghi ứng viên đối soát; chỉ gộp sau xác minh và phê duyệt theo quyền |
| Ép nhập giấy tờ giả chung để qua trường bắt buộc | Biểu mẫu không biểu diễn được thiếu dữ liệu; tạo trùng giả và xác minh giả | Cho phép trạng thái chưa có giấy tờ, giao người phụ trách bổ sung; không đưa chuỗi tạm vào trường giấy tờ đã xác minh |
| Gộp bằng xóa 009 và sao chép các giao dịch sang 001 | Nhầm hợp nhất cách tra cứu với tạo dữ liệu; mất nguồn gốc, đếm hai lần | Giữ ánh xạ và quyết định gộp; mỗi hẹn, lượt, chỉ định, kết quả, phiếu thu vẫn chỉ tồn tại một lần |
| Mã cũ tự mở được toàn bộ dữ liệu sau gộp | Cộng quyền của hai tài khoản theo ánh xạ mã; lộ kết quả ngoài phạm vi | Đánh giá lại quan hệ người đại diện/cổng tra cứu; kiểm thử trường hợp bị từ chối, không chỉ trường hợp được xem |
| Xóa phiếu thu khi đổi giấy tờ hoặc hủy dịch vụ | Nhầm danh tính, vòng đời dịch vụ và kế toán; không đối soát được tiền đã nhận | Giữ phiếu thu gốc; hủy dịch vụ, điều chỉnh phải thu và hoàn được ghi riêng, phân biệt bảo hiểm dự kiến với thực nhận |
| Sửa tên trên kết quả để che lỗi gán nhầm người | Coi sửa hành chính là đổi chủ kết quả; sai lịch sử phát hành và quyền xem | Với lỗi hành chính cùng người, tạo phiên bản có liên kết thay thế. Với sai người, chuyển quy trình sửa gán sai, kiểm tra bản đã chia sẻ |

## Bài thực hành

Sáu bài sau độc lập, dùng dữ liệu gốc ở mục 8.1 và khôi phục dữ liệu trước mỗi bài. Thứ tự đi từ nhận diện và đối chiếu đến xung đột lịch, gộp có giao dịch và các ngoại lệ tài chính, kết quả. Mỗi bài cần đầu ra là quyết định, đối tượng giữ/thay đổi và bằng chứng có thể quan sát được.

**Ca A: Hai người dùng chung liên hệ.** A và B dùng `LHHE-GIA-CHUNG`. Một đề xuất gộp dựa trên thông tin liên hệ được đưa ra. Hãy quyết định đề xuất có đủ căn cứ không và kiểm tra phạm vi dữ liệu mỗi bên được xem trên cổng tra cứu.

**Ca B: Tạo lại sau thay giấy tờ.** A cung cấp `GT-GIA-A-MOI`; nhân viên không tìm thấy khi chỉ tra giấy tờ mới và định tạo người bệnh mới. Hãy nêu bước đối chiếu tiếp theo, mã phải tiếp tục dùng và lịch sử cần giữ. Sau đó giả lập gửi lại cùng một yêu cầu tạo mã do mất phản hồi để kiểm tra việc tạo trùng vì thao tác lặp.

**Ca C: Đặt trùng lịch qua hai bản ghi.** Giả sử sau đối soát có đủ căn cứ rằng `NB-GIA-009` là A. Yêu cầu mới từ mã 009 đặt cùng `NGUON-GIA-01`, `D1`, 09:15 đến 09:45. Quy tắc giả lập không cho nguồn lực này nhận hai hẹn hoạt động giao nhau và cảnh báo người bệnh có hẹn giao nhau. Hãy kiểm tra trước và sau khi mã 009 được liên kết sang mã 001. Không chỉ kiểm tra hai mã chuỗi có giống nhau hay không.

**Ca D: Gộp hồ sơ có dữ liệu đang chạy.** Căn cứ xác minh đã xác nhận 009 là bản ghi trùng của A, mã tiếp tục sử dụng được phê duyệt là `NB-GIA-001`. Mã 009 có một lịch hẹn riêng `LH-GIA-109`, không trùng với `LH-GIA-101`, chưa mở lượt và chưa có khoản thu. Hãy liệt kê đối tượng cần giữ, cách tra cứu mã cũ và những quyền cần rà soát trước khi hoàn tất gộp.

**Ca E: Hủy dịch vụ đã thu tiền.** Dùng biến thể chưa thực hiện của dịch vụ. Chính sách giả lập cho phép hủy toàn bộ, không thu phí hủy, hoàn đủ số người bệnh đã nộp; chưa gửi yêu cầu bảo hiểm. Hãy chỉ ra số tiền mỗi bên cần xử lý và dấu vết phải tồn tại sau hoàn. Việc A đổi giấy tờ trước khi yêu cầu hoàn có được làm mất liên kết phiếu thu không?

**Ca F: Điều chỉnh kết quả có lưu vết.** Dùng trạng thái gốc có `KQ-GIA-401-v1`. Người có thẩm quyền đề nghị sửa một lỗi hành chính trong kết quả, không đổi người bệnh hoặc chỉ định. Hãy nêu phiên bản, trạng thái hiệu lực, nguồn gốc và quyền cần kiểm tra. Nếu xác định kết quả thực ra thuộc B thì có còn dùng đúng luồng này không?

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành A–F</summary>

| Ca | Kết quả mong đợi và bằng chứng quan sát |
|---|---|
| A | Không gộp A với B chỉ vì dùng chung liên hệ. Giữ hai mã riêng. Tài khoản liên hệ không tự có quyền xem cả hai hồ sơ; kiểm tra từng quan hệ được ủy quyền theo phạm vi và hiệu lực. |
| B | Tiếp tục tìm ứng viên bằng dữ liệu được phép và đối chiếu theo quy trình; khi xác nhận đúng A thì giữ `NB-GIA-001`, `HS-GIA-001`. Giữ giấy tờ cũ cùng dấu vết thay thế, bổ sung giấy tờ mới. Việc gửi lại cùng yêu cầu không làm tăng số bản ghi người bệnh; có thể xác định yêu cầu đã xử lý và kết quả trước đó. |
| C | Khung mới giao khung 09:00–09:30 trong 15 phút. Không xác nhận thêm một hẹn vi phạm quy tắc nguồn lực. Cảnh báo người bệnh phải xét ánh xạ 009 sang 001 sau khi đã xác minh; gộp danh tính không phải là hành động hủy hoặc gộp lịch hẹn. Nếu trước đối soát đã có hai hẹn, đưa vào xử lý xung đột và giữ lịch sử quyết định, không xóa ngầm một hẹn. |
| D | Tra cứu từ 001 thấy đúng các đối tượng được phép của A, gồm hẹn 101 và 109 nhưng không sao chép chúng. Mã 009 không nhận giao dịch mới theo quy tắc gộp; tra cứu mã cũ theo quyền dẫn tới quan hệ đã gộp. Giữ nguồn gốc tạo dưới 009 và quyết định gộp. Một lượt, một chỉ định, một kết quả và phiếu thu của dữ liệu gốc vẫn giữ định danh riêng. Quyền cổng tra cứu và quyền các bộ phận được đánh giá lại, không tự cộng hợp. |
| E | Giá trị dịch vụ sau hủy và phân bổ dự kiến còn lại đều bằng 0 theo chính sách ca này. Hủy phần dự kiến bảo hiểm 300.000 đồng, không ghi hoàn tiền bảo hiểm vì chưa nhận khoản đó. Ghi khoản phải hoàn người bệnh 200.000 đồng; sau hoàn thành công, số đã thu gộp vẫn là 200.000, số đã hoàn là 200.000, số thu ròng là 0. Phiếu thu gốc, quyết định hủy và giao dịch hoàn vẫn tồn tại, liên kết cùng người và dịch vụ. Đổi giấy tờ không cắt liên kết này. |
| F | Giữ v1 để truy vết; tạo v2 với lý do, người thực hiện, người duyệt theo phân quyền, thời điểm và quan hệ thay thế. Sau phê duyệt/phát hành phù hợp, v2 là bản hiệu lực và v1 được đánh dấu đã được thay thế, không biến mất. V2 vẫn thuộc `NB-GIA-001`, `LK-GIA-201`, `CD-GIA-301`; kiểm tra nơi đã nhận v1 và cách xử lý thông báo điều chỉnh theo quy trình. Nếu sai người sang B, chuyển quy trình sửa gán sai danh tính có kiểm soát, không chỉ sửa tên hoặc dùng gộp hồ sơ. |

Trong ca E, trước khi hoàn tiền thành công, còn nghĩa vụ hoàn 200.000 đồng. Không ghi “đã hoàn” chỉ vì đã duyệt; nếu thao tác hoàn được gửi lại sau mất phản hồi, cần đối soát trạng thái để không hoàn hai lần. Những số liệu này chỉ kiểm chứng quan hệ viện phí trong tình huống giả lập, không áp dụng tỷ lệ bảo hiểm cho một dịch vụ thực tế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một người bệnh chưa có giấy tờ vẫn có thể có mã nội bộ hợp lệ nhưng chưa được xác minh danh tính?
2. `Patient.id` và mã nghiệp vụ trong `Patient.identifier` có nhất thiết là cùng một giá trị không? Khi trao đổi một mã ngoài cơ sở cần biết thêm điều gì?
3. Cùng giấy tờ đã xác minh trên hai bản ghi có đủ để hệ thống tự gộp ngay không? Vì sao?
4. Vì sao gộp hai mã của cùng một người không làm số lượt khám giảm tương ứng và cũng không tạo quyền xem hợp nhất tự động?
5. Một dịch vụ có 300.000 đồng dự kiến bảo hiểm chịu nhưng chưa được chấp nhận, chưa trả tiền. Có thể báo cáo cơ sở đã nhận 300.000 đồng này không?
6. Khi một bản kết quả đã phát hành được thay bằng phiên bản mới, điều gì phải còn truy được ngoài nội dung bản mới?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra 1–6</summary>

1. Mã nội bộ phục vụ liên kết trong phạm vi cơ sở, còn mức xác minh phản ánh căn cứ đã kiểm tra. Tách hai khái niệm cho phép tiếp nhận theo chính sách mà không bịa giấy tờ hoặc tự xác nhận quyền lợi.
2. Không nhất thiết. `Patient.id` định danh tài nguyên trên máy chủ, còn `Patient.identifier` chứa mã nghiệp vụ. Khi trao đổi mã cần biết phạm vi/đơn vị hoặc hệ thống phát hành để không nhầm hai giá trị giống nhau thuộc hai miền khác nhau.
3. Không. Đây là xung đột mạnh cần kiểm tra nguồn, khả năng nhập sai hoặc gán sai. Tự gộp có thể làm dữ liệu hai người khác nhau bị truy cập chung; cần quyết định có căn cứ và đúng thẩm quyền.
4. Gộp thay cách xác định một người và cách tra cứu, không xóa các lần phục vụ thực tế. Quyền theo nhiệm vụ, quan hệ đại diện và phạm vi dữ liệu phải được xét lại, không suy ra từ phép gộp mã.
5. Không. Dự kiến phân bổ, được chấp nhận và thực nhận là các trạng thái khác nhau. Trong dữ kiện này bảo hiểm thực nhận bằng 0; không tự chuyển phần chưa chấp nhận sang người bệnh.
6. Phải truy được phiên bản cũ, quan hệ thay thế, lý do, người thực hiện/phê duyệt, thời điểm và đối tượng người bệnh–lượt–chỉ định. Cần xác định nơi từng nhận bản cũ để xử lý điều chỉnh theo quy trình; nếu sai người thì dùng luồng sửa gán sai riêng.

</details>

## Checklist nghiệm thu

Các điều kiện sau dùng để trao đổi với tiếp nhận, quản lý hồ sơ, bộ phận chuyên môn, viện phí và đội triển khai. Chúng không thay cho quy trình riêng của cơ sở.

- [ ] **Cấp mã:** hai yêu cầu độc lập không được nhận cùng mã trong cùng phạm vi; gửi lại một yêu cầu đã xử lý không tạo thêm bản ghi.
- [ ] **Không có giấy tờ:** quy trình biểu diễn được việc chưa xác minh mà không cần bịa số giấy tờ. Trạng thái và hàng đợi xử lý tiếp theo nhìn thấy được với vai trò có trách nhiệm.
- [ ] **Đổi giấy tờ:** mã người bệnh và liên kết tới hồ sơ, lịch hẹn, lượt, chỉ định, kết quả, viện phí không thay chỉ vì giấy tờ thay đổi.
- [ ] **Xung đột giấy tờ:** nếu cùng một giấy tờ đã xác minh xuất hiện trên hai bản ghi, hệ thống đưa vào đối soát có kiểm soát; không tự kết luận gộp và không âm thầm ghi đè chủ giấy tờ.
- [ ] **Gộp trùng:** có quyết định hợp lệ, mã tiếp tục sử dụng, cách xử lý mã cũ, danh sách đối tượng chịu tác động và bằng chứng kiểm tra sau gộp. Không nhân đôi dữ liệu hay xóa nguồn gốc.
- [ ] **Phân quyền:** biết mã hoặc có phiếu cũ không đủ để truy cập dữ liệu; người không có quyền gộp không thực hiện được cả trên màn hình và qua luồng tích hợp tương ứng.
- [ ] **Tài chính:** số tiền phải chịu, đã thu, đã được chấp nhận và đã hoàn được tách rõ theo từng bên. Sửa danh tính không tự tạo thu, hoàn hoặc tính lại quyền lợi.
- [ ] **Lưu vết:** có thể giải thích ai sửa thông tin gì, vì sao, dựa trên quyết định nào; tài liệu đã phát hành không bị sửa lặng lẽ để khớp dữ liệu hiện tại.
- [ ] **Báo cáo và trao đổi:** phân biệt số người bệnh sau đối soát với số lượt khám. Gộp hai mã có thể làm số người duy nhất giảm một, nhưng không vì thế làm mất một lượt hoặc giảm doanh thu hợp lệ. Hệ thống nhận dữ liệu ngoài cơ sở không được giả định mã không kèm nơi phát hành là duy nhất toàn cục.

## Kết luận

Thiết kế tốt bắt đầu từ việc giữ đúng ranh giới: mã người bệnh để liên kết ổn định, hồ sơ để quản lý tập thông tin, giấy tờ để làm căn cứ xác minh, còn lịch hẹn, lượt khám, chỉ định và kết quả có vòng đời riêng. Tạo mới không chỉ là sinh một chuỗi ký tự; đó là quyết định sau tìm kiếm và đối chiếu. Sửa giấy tờ không đổi người, gộp trùng không xóa giao dịch, biết mã không tạo quyền xem, và danh tính ổn định không tự xác nhận quyền lợi hay công nợ. Các ranh giới này giúp phát hiện lỗi trước khi chúng lan từ tiếp nhận sang kết quả, viện phí và đối chiếu bảo hiểm.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu kỹ thuật chính thức để đối chiếu khái niệm; không biến mô hình giả lập trong bài thành yêu cầu pháp lý hoặc một triển khai FHIR bắt buộc. Khi áp dụng, phải chốt phiên bản chuẩn, chính sách cơ sở và phạm vi trao đổi.

1. [HL7 FHIR R4 – Patient](https://hl7.org/fhir/R4/patient.html) — Tra mục Patient ids and Patient resource ids và Linking Patients để phân biệt mã tài nguyên, mã nghiệp vụ và quan hệ bản ghi trùng. Không coi mọi bản ghi liên kết là trùng cần gộp.
2. [HL7 FHIR R4 – Identifier](https://hl7.org/fhir/R4/datatypes.html#Identifier) — Tra `system`, `value`, `type`, `use`, `period`, `assigner` để mô tả phạm vi duy nhất và vòng đời mã, thay vì so riêng một chuỗi giấy tờ.
3. [IHE IT Infrastructure – Patient Identifier Cross-referencing for mobile (PIXm)](https://profiles.ihe.net/ITI/PIXm/) — Tra phạm vi quản lý và đối chiếu mã người bệnh giữa các miền định danh; dùng khi phân tích trao đổi liên cơ sở, không xem đối chiếu mã là cấp quyền xem toàn bộ hồ sơ.
