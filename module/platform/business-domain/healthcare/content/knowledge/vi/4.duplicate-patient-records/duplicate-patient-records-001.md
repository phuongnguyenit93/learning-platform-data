# Tiêu chí phát hiện hồ sơ nghi trùng và giới hạn ghép tự động

> **Trọng tâm bài học:** Thiết kế tiêu chí phát hiện hồ sơ nghi trùng và ranh giới giữa tìm ứng viên, xác minh danh tính và phê duyệt gộp. **Nguyên tắc cốt lõi:** Điểm tương đồng chỉ giúp phân luồng; thông tin mơ hồ hoặc mâu thuẫn phải chuyển người có thẩm quyền, không được tự gộp hay tự thay đổi quyền, giao dịch và kết quả.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt một dấu hiệu nghi trùng với bằng chứng đủ để xác nhận cùng người.
- Thiết kế quy tắc sinh ứng viên, so sánh thông tin và chuyển người có thẩm quyền xác minh.
- Nêu rõ hệ thống được tự động làm gì, phải dừng ở đâu và ai quyết định bước tiếp theo.
- Kiểm chứng quy tắc bằng dữ liệu giả lập, bao gồm các tình huống dễ ghép nhầm.
- Xác định tác động tới lịch hẹn, lượt khám, chỉ định, kết quả, viện phí, bảo hiểm và quyền truy cập trước khi duyệt gộp.

## 1. Vấn đề nghiệp vụ: tìm đúng người, không chỉ tìm chuỗi giống nhau

Một người bệnh có thể được cấp hai mã hồ sơ khi đặt lịch trực tuyến bằng tên không dấu, đến quầy với thông tin mới hoặc được tiếp nhận tại hai cơ sở chưa dùng chung danh mục người bệnh. Ngược lại, hai người khác nhau có thể cùng tên, cùng ngày sinh, cùng địa chỉ và dùng chung số điện thoại gia đình. Vì vậy, **hồ sơ nghi trùng là một giả thuyết cần kiểm chứng, không phải kết luận hai hồ sơ thuộc cùng một người**.

Trong vận hành cơ sở y tế, ghép nhầm có thể làm nhân viên nhìn thấy dữ liệu của người khác, gắn kết quả sai người, chuyển công nợ sai chủ thể hoặc đối chiếu nhầm quyền lợi bảo hiểm. Bỏ sót hồ sơ trùng cũng gây phân mảnh lịch sử, phát sinh kiểm tra lặp và sai lệch số lượng người bệnh. Mục tiêu phân tích nghiệp vụ không phải tối đa hóa số hồ sơ được gộp, mà là cân bằng khả năng phát hiện với mức rủi ro chấp nhận được của từng hành động.

Bài học giới hạn ở quy trình nghiệp vụ và quản trị dữ liệu. Không dùng tiêu chí trùng hồ sơ để chẩn đoán, lựa chọn điều trị hoặc diễn giải kết quả chuyên môn. Các mức điểm và ngưỡng trong ví dụ là giả định học tập, không phải tiêu chuẩn áp dụng chung cho cơ sở y tế.

## 2. Trước hết phải xác định đang so sánh đối tượng nào

| Đối tượng | Vai trò trong quy trình | Ví dụ mã giả lập | Không được suy ra chỉ từ việc nghi trùng hồ sơ |
|---|---|---|---|
| Hồ sơ người bệnh | Định danh một người trong phạm vi danh mục của cơ sở hoặc mạng lưới | NB-101 | Mọi tài liệu liên quan đều đúng và có thể gộp ngay |
| Lịch hẹn | Dự kiến thời gian, nơi và loại tiếp nhận | LH-501 | Hai lịch hẹn cùng người là cùng một cuộc hẹn |
| Lượt khám | Lần tiếp nhận thực tế và diễn biến xử lý nghiệp vụ của lần đó | LK-701 | Hai lượt khám gần nhau là bản sao cần xóa |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ gắn với lượt khám và trách nhiệm liên quan | CD-801 | Hai chỉ định cùng tên dịch vụ là một chỉ định |
| Kết quả | Thông tin được ghi nhận, xác nhận và trả theo chỉ định, có phiên bản khi điều chỉnh | KQ-901 | Được phép đổi người nhận kết quả hoặc sửa nội dung sau khi gộp hồ sơ |
| Chứng từ viện phí và quyền lợi bảo hiểm | Ghi nhận thu, hoàn, nghĩa vụ thanh toán và việc đối chiếu bên chi trả | PT-301, HSBT-401 | Số dư, hạn mức hoặc phần đồng chi trả có thể cộng hoặc chuyển tự động |

Hai hồ sơ được xác nhận thuộc cùng một người vẫn có thể chứa hai lượt khám hợp lệ. Hai lịch hẹn ở cùng thời điểm có thể cần xử lý đặt trùng lịch riêng. Một kết quả trông giống nhau có thể thuộc hai lần thực hiện khác nhau. Quyết định về định danh không thay thế quyết định về tính hợp lệ của giao dịch.

Cũng cần phân biệt:

- **Trùng bản ghi kỹ thuật:** cùng một thông điệp từ một nguồn được gửi lại, mang cùng mã sự kiện hoặc cùng khóa nguồn. Hệ thống có thể xử lý không tạo lặp nếu khóa và nội dung khớp quy tắc đã duyệt.
- **Trùng hồ sơ người bệnh:** có hai mã hồ sơ khác nhau nhưng có khả năng cùng một người. Cần giải quyết định danh.
- **Trùng giao dịch nghiệp vụ:** có thể là hai lịch hẹn, chỉ định hoặc khoản thu lặp. Phải kiểm tra theo quy trình của chính giao dịch đó.

Xử lý thông điệp gửi lại không đồng nghĩa với việc đã có quyền tự động gộp hai hồ sơ người bệnh.

## 3. Mô hình ba quyết định tách biệt

### 3.1. Phát hiện ứng viên

Câu hỏi: “Hai hồ sơ nào đáng đưa ra so sánh?” Hệ thống có thể dùng tên và ngày sinh, mã giấy tờ hoặc mã nguồn để lập danh sách. Kết quả chỉ là cặp ứng viên cùng lý do xuất hiện.

### 3.2. Xác nhận quan hệ định danh

Câu hỏi: “Có đủ bằng chứng kết luận cùng một người không?” Kết quả có thể là:

- Cùng người, đã được xác minh theo quy trình.
- Khác người, kèm lý do và bằng chứng phù hợp.
- Chưa đủ thông tin, giữ chờ xác minh.

Một nhãn “điểm tương đồng cao” không phải là trạng thái “đã xác minh”. Nhân viên không được bỏ qua thông tin mâu thuẫn chỉ vì hệ thống xếp hạng cặp đó ở đầu danh sách.

### 3.3. Duyệt và thực hiện gộp

Câu hỏi: “Với hai hồ sơ đã xác nhận cùng người, lúc này có được gộp không, theo phương án nào?” Có thể chưa được gộp vì còn lượt khám đang xử lý, kết quả bị tranh chấp, thu phí cần đối soát hoặc phạm vi dữ liệu nằm ngoài thẩm quyền. Khi đó, hệ thống vẫn giữ kết luận cùng người nhưng chặn hành động gộp cho đến khi đủ điều kiện.

Chuỗi trạng thái minh họa:

```mermaid
flowchart TD
    A["Phát hiện cặp nghi trùng và lưu lý do"] --> B["Người có thẩm quyền xác minh"]
    B --> C{"Kết luận định danh?"}
    C -->|Khác người| D["Đóng cặp có lý do và giữ riêng hồ sơ"]
    C -->|Chưa đủ bằng chứng| E["Giữ chờ và ghi bằng chứng cần bổ sung"]
    E --> B
    C -->|Cùng người| F["Lập phương án gộp và kiểm tra tác động"]
    F --> G{"Đủ quyền và điều kiện gộp?"}
    G -->|Chưa đủ| H["Chặn thực hiện và giao người xử lý ngoại lệ"]
    H --> F
    G -->|Đủ| I["Người có quyền phê duyệt phương án"]
    I --> J{"Phiên bản và giao dịch còn phù hợp?"}
    J -->|Đã thay đổi| F
    J -->|Còn phù hợp| K["Thực thi có kiểm soát và đối soát"]
    K --> L{"Đối soát đạt?"}
    L -->|Có| M["Hoàn tất và lưu dấu vết"]
    L -->|Không| N["Ghi lỗi có kiểm soát và xử lý khôi phục"]
```

Nếu giao diện có thao tác “liên kết”, đặc tả phải nói rõ đó là liên kết để so sánh, ánh xạ về một định danh chung hay đã cho phép xem lịch sử hợp nhất. Một liên kết làm lộ dữ liệu của hai hồ sơ vẫn là hành động nhạy cảm dù chưa xóa bản ghi nào.

Đối chiếu chuẩn: FHIR R4 biểu diễn quan hệ hồ sơ qua `Patient.link`, nhưng liên kết không bắt buộc máy chủ di chuyển toàn bộ tài liệu. Vì vậy, BA vẫn phải đặc tả riêng tác động và quyền sau gộp, không suy ra rằng có liên kết là đã đối soát xong. Xem [HL7 FHIR R4 — Patient, Linking Patients và Merging records](https://hl7.org/fhir/R4/patient.html).

## 4. Nhóm thông tin dùng để so sánh

### 4.1. Dữ liệu định danh và độ tin cậy của nguồn

| Nhóm dữ liệu | Giá trị khi phát hiện nghi trùng | Giới hạn cần ghi trong quy tắc |
|---|---|---|
| Mã hồ sơ nội bộ | Phân biệt bản ghi trong một danh mục | Hai mã khác nhau không chứng minh khác người; cùng mã ở hai cơ sở có thể không cùng phạm vi cấp mã |
| Mã người bệnh từ hệ thống nguồn | Đối chiếu khi tích hợp | Phải đi kèm hệ thống cấp mã và phạm vi duy nhất; không so sánh mã trần giữa các nguồn |
| Giấy tờ định danh đã kiểm chứng | Bằng chứng mạnh nếu đúng loại, đúng người và đúng phạm vi cấp | Có thể nhập nhầm, bị thay đổi, thiếu hoặc dùng sai người; một số trẻ em chưa có giấy tờ theo chính sách cơ sở |
| Họ tên và tên trước đây | Tìm ứng viên, đối chiếu biến thể | Trùng tên rất thường gặp; thay đổi tên không tự động tạo người mới |
| Ngày sinh và độ chính xác đã biết | Hỗ trợ phân biệt | Ngày sinh đầy đủ khác với chỉ biết năm sinh; ngày mặc định không được coi là đã xác minh |
| Thông tin giới tính trong hồ sơ hành chính | Hỗ trợ phát hiện bất nhất cần kiểm tra | Có thể có thay đổi hoặc sai nhập liệu; không dùng một mình để xác nhận hay loại trừ |
| Số điện thoại, thư điện tử | Liên hệ và tìm ứng viên | Có thể thuộc người thân, được dùng chung, đổi chủ hoặc tái sử dụng |
| Địa chỉ | Tăng ngữ cảnh so sánh | Một hộ gia đình hoặc khu nhà có nhiều người; địa chỉ có thể cũ hoặc ghi khác cách |
| Người đại diện, người giám hộ | Xác định mối liên hệ hỗ trợ tiếp nhận | Hai trẻ dùng cùng người giám hộ không phải cùng người; hồ sơ người giám hộ không phải hồ sơ trẻ |
| Thông tin thẻ hoặc quyền lợi bảo hiểm | Hỗ trợ đối chiếu bên chi trả | Có thời hạn, có thể thay đổi; khớp một trường không thay thế xác minh người được hưởng |

Độ tin cậy không chỉ nằm ở giá trị của trường. Mỗi dữ liệu quan trọng nên có nguồn, thời điểm cập nhật, tình trạng đã kiểm chứng hay chưa và người hoặc hệ thống xác nhận. “Nhập từ biểu mẫu công khai” khác với “nhân viên có thẩm quyền đã đối chiếu nguồn được phép sử dụng”.

Không yêu cầu người xác minh thu thập thêm dữ liệu nhạy cảm chỉ để tăng điểm. Quy trình phải nêu bằng chứng tối thiểu được phép dùng, cách truy cập và thời hạn xử lý. Thiếu giấy tờ hoặc chưa xác minh xong không được mặc nhiên biến thành quy tắc từ chối tiếp nhận; cơ sở cần một nhánh tiếp nhận tạm thời phù hợp chính sách.

### 4.2. Dữ liệu thiếu, dữ liệu khác và dữ liệu mâu thuẫn

Ba tình trạng này có ý nghĩa khác nhau:

- **Thiếu:** một hồ sơ không có ngày sinh đầy đủ. Không thể nói ngày sinh “không khớp”.
- **Khác nhưng có thể giải thích:** một hồ sơ giữ địa chỉ cũ, hồ sơ còn lại giữ địa chỉ mới. Cần xác định giá trị nào còn hiệu lực, không nhất thiết khác người.
- **Mâu thuẫn cần chặn:** hai mã giấy tờ khác nhau đều có bằng chứng kiểm chứng đang còn hiệu lực nhưng không có giải thích hợp lệ cho thay đổi. Không được lấy tên và điện thoại để bù điểm rồi gộp.

Người phân tích cần định nghĩa những mâu thuẫn nào buộc chuyển xác minh chuyên trách. Bảng quy tắc không được chỉ có cột “khớp/không khớp” nếu thực tế có dữ liệu không biết hoặc chưa kiểm chứng.

## 5. Chuẩn hóa để so sánh, không làm mất bản gốc

Chuẩn hóa giúp hệ thống tìm thấy biến thể nhập liệu. Nó không tự tạo ra bằng chứng định danh.

| Trường | Chuẩn hóa được đề xuất để tìm kiếm | Điều phải giữ lại |
|---|---|---|
| Họ tên | Bỏ khoảng trắng dư, thống nhất kiểu chữ; tạo thêm khóa tìm không dấu | Họ tên gốc có dấu, thứ tự thành phần và lịch sử sửa; khóa không dấu không là tên chính thức |
| Ngày sinh | Dùng định dạng thống nhất khi đầu vào rõ ràng | Mức chính xác: đầy đủ, chỉ tháng/năm hoặc chỉ năm; nguồn và dấu hiệu ngày mặc định |
| Số điện thoại | Chuẩn hóa mã quốc gia khi xác định được, tách ký tự trình bày | Chủ thể liên hệ là người bệnh hay người thân; tình trạng xác thực và thời gian hiệu lực |
| Giấy tờ | Bỏ ký tự trình bày nếu quy tắc loại giấy tờ cho phép | Loại giấy tờ, nơi/phạm vi cấp, số đầy đủ theo quyền, thời điểm kiểm chứng; không bỏ số 0 có nghĩa |
| Địa chỉ | Chuẩn hóa thành phần và tham chiếu địa danh theo quy ước | Địa chỉ gốc, thời điểm hiệu lực và trường hợp địa giới hoặc nơi cư trú thay đổi |

Không suy diễn ngày 01/01 từ một năm sinh còn thiếu rồi cho điểm như ngày sinh đầy đủ. Không hoán đổi ngày và tháng khi đầu vào không rõ. Không xóa một thành phần tên chỉ vì tên quá dài. Việc sửa dữ liệu chính thức cần quy trình riêng có lý do và lưu vết, khác với tạo khóa tìm kiếm.

## 6. Sinh ứng viên và so sánh theo nhiều bằng chứng

### 6.1. Sinh ứng viên đủ rộng nhưng kiểm soát được

Có thể dùng nhiều nhánh, lấy hợp các kết quả và loại cặp lặp:

1. Cùng mã giấy tờ sau chuẩn hóa, cùng loại và phạm vi cấp.
2. Tên tìm kiếm giống hoặc gần giống và ngày sinh đầy đủ giống nhau.
3. Số liên hệ giống nhau và có thêm thông tin định danh phù hợp.
4. Mã nguồn trùng trong đúng hệ thống cấp mã, nhưng xuất hiện dưới hai hồ sơ nội bộ.

Tên gần giống, số điện thoại hoặc địa chỉ đơn lẻ có thể sinh quá nhiều cặp. Quy tắc cần có giới hạn khối lượng, thứ tự ưu tiên và cách hiển thị lý do. Không để nhân viên xử lý một danh sách dài nhưng không biết vì sao mỗi cặp bị gắn cờ.

Không dùng dữ liệu chuyên môn như “cùng loại kết quả” hoặc “cùng đơn thuốc” làm bằng chứng nhận diện một người. Các dữ liệu này vừa nhạy cảm vừa có thể giống giữa nhiều người. Thời gian xuất hiện tại hai nơi cũng không đủ để tự kết luận khác người vì có thể là nhập muộn, sai thời gian hoặc quy trình từ xa.

### 6.2. Điểm tương đồng chỉ phục vụ phân luồng

Ví dụ chấm điểm minh họa cho một hệ thống giả lập:

| Bằng chứng thuận | Điểm minh họa |
|---|---:|
| Cùng mã giấy tờ, cùng loại và phạm vi cấp, cả hai đã kiểm chứng | 50 |
| Họ tên chuẩn hóa khớp hoàn toàn | 15 |
| Ngày sinh đầy đủ khớp, không phải giá trị mặc định | 20 |
| Số liên hệ khớp và được xác nhận là của chính người bệnh ở cả hai hồ sơ | 10 |
| Địa chỉ đang hiệu lực khớp | 5 |

Cách dùng trong ví dụ:

- Từ 70 điểm: ưu tiên đưa vào hàng đợi xác minh, **không tự động gộp**.
- Từ 35 đến 69 điểm: cần xác minh bổ sung trước khi kết luận.
- Dưới 35 điểm: chưa đủ bằng chứng để ưu tiên; không phải kết luận khác người.
- Có mâu thuẫn thuộc danh sách chặn: chuyển kiểm tra chuyên trách bất kể điểm số.

Các trường thiếu nhận 0 điểm thuận, không bị xem là đã chứng minh khác người. Tên gần giống có thể sinh ứng viên nhưng không được 15 điểm “khớp hoàn toàn” trong bảng này. Số liên hệ thuộc người giám hộ không được 10 điểm liên hệ cá nhân.

Không cộng hai lần cùng một bằng chứng. Tên có dấu và khóa không dấu được tạo từ tên đó chỉ là hai cách biểu diễn của một trường, không phải hai nguồn xác nhận độc lập. Thông tin đồng bộ từ cùng một nguồn sang hai hệ thống cũng không tự biến thành hai lần kiểm chứng.

Bảng điểm 0–100 ở đây là quy tắc học tập nội bộ, không phải xác suất cùng người và không tự chuyển đổi thành điểm 0–1 hay nhãn `match-grade` của FHIR. Thao tác `$match` của chuẩn không quy định một thuật toán hay một bộ đầu vào tối thiểu chung; hợp đồng tích hợp phải chốt riêng các điều kiện đó. Xem [HL7 FHIR R4 — Find patient matches using MPI based logic](https://hl7.org/fhir/R4/operation-patient-match.html).

Ngưỡng thật phải được thử trên tập dữ liệu đã gắn nhãn bởi người có thẩm quyền, bao gồm tên phổ biến, sinh đôi, trẻ em, thông tin thay đổi và trường hợp thiếu dữ liệu. Theo dõi riêng phát hiện đúng và ghép nhầm; không chỉ báo tỷ lệ “đã xử lý thành công”.

## 7. Giới hạn tự động hóa và điểm dừng bắt buộc

Cần phân biệt “máy làm được” với “nghiệp vụ cho phép máy làm”. Một chính sách thận trọng có thể quy định:

| Hành động | Mức tự động hóa phù hợp trong ví dụ | Điều kiện hoặc điểm dừng |
|---|---|---|
| Chuẩn hóa khóa tìm kiếm | Tự động | Không ghi đè dữ liệu định danh gốc |
| Phát hiện cặp nghi trùng, tính điểm | Tự động | Lưu phiên bản quy tắc, lý do và dữ liệu đầu vào phục vụ kiểm tra |
| Gắn cờ trong hàng đợi định danh | Tự động | Không tự hiển thị toàn bộ nội dung hồ sơ kia cho mọi người dùng |
| Hạn chế tạo hồ sơ mới khi phát hiện ứng viên | Nhắc kiểm tra trước | Có nhánh tiếp nhận tạm thời được phân quyền; không chặn cứng mọi ca vì nghi trùng |
| Xử lý thông điệp gửi lại có cùng khóa nguồn đã kiểm chứng | Có thể tự động không tạo lặp | Chỉ cùng sự kiện/cùng bản ghi nguồn; nếu cùng khóa nhưng nội dung mâu thuẫn thì dừng |
| Xác nhận hai mã hồ sơ khác nhau cùng người | Người có thẩm quyền quyết định | Bắt buộc khi thiếu, mâu thuẫn hoặc phụ thuộc thông tin dùng chung |
| Chuyển quan hệ lịch hẹn, lượt khám và tài liệu về hồ sơ giữ lại | Thực hiện theo phương án đã duyệt | Kiểm tra trạng thái liên quan, quyền truy cập và khả năng đối soát; không chỉ dựa vào điểm |
| Chọn giá trị định danh chính thức | Theo quy tắc được duyệt, có xác minh ngoại lệ | Không mặc định lấy bản mới nhất hoặc bản nhiều trường nhất |
| Hủy dịch vụ, hoàn tiền, sửa kết quả | Ngoài quyền của thao tác gộp | Đi theo quy trình có thẩm quyền riêng, giữ dấu vết liên kết |

**Không cho ghép tự động chỉ vì:**

- Cùng tên và ngày sinh.
- Cùng số điện thoại của gia đình, cùng địa chỉ hoặc cùng người giám hộ.
- Cùng số giấy tờ nhưng một bên chưa kiểm chứng hoặc đang bị nghi nhập sai.
- Điểm tổng cao trong khi còn bằng chứng mâu thuẫn.
- Có ba hồ sơ A, B, C mà A giống B và B giống C. Quan hệ nghi trùng không có tính bắc cầu để suy ra A và C cùng người.
- Cơ sở đang đông hoặc hàng đợi xác minh quá dài.

Nếu cơ sở muốn cho phép ánh xạ tự động tới định danh đã tồn tại khi tích hợp, phạm vi phải rất hẹp: nguồn đáng tin cậy được chỉ định, khóa nguồn có phạm vi duy nhất, hợp đồng dữ liệu rõ ràng, không có xung đột và đã có quyền xử lý. Ánh xạ đó không được âm thầm trở thành cơ chế gộp tất cả hồ sơ khác có thông tin gần giống. Chính sách trong bài vẫn yêu cầu người có thẩm quyền phê duyệt việc gộp hai hồ sơ người bệnh riêng biệt.

## 8. Luồng xác minh có trách nhiệm

### Bước 1: Lập hồ sơ nghi trùng

Lưu mã cặp, mã hai hồ sơ, lý do phát hiện, điểm nếu có, phiên bản quy tắc, thời gian và nguồn tạo. Mỗi cặp cần một chủ thể phụ trách để tránh hai nhóm cùng xử lý rồi đưa ra quyết định trái nhau.

### Bước 2: Đối chiếu tối thiểu trong phạm vi được phép

Nhân viên được phân quyền xem thông tin định danh cần thiết và nguồn kiểm chứng, không mặc nhiên mở toàn bộ kết quả hoặc thông tin thanh toán. Nếu cần xác minh với người bệnh hoặc người đại diện hợp lệ, dùng kênh đã được cơ sở phê duyệt; không tiết lộ nội dung hồ sơ khác để hỏi xem “có phải của anh/chị không”.

Thông tin từ một số điện thoại chưa xác thực không đủ cho phép chuyển quyền truy cập cổng người bệnh. Người xác minh phải kiểm tra thẩm quyền đại diện nếu trao đổi qua người giám hộ hoặc người thân.

### Bước 3: Ra quyết định có lý do

Ghi kết luận, người quyết định, thời điểm, loại bằng chứng đã kiểm tra và điểm mâu thuẫn đã được giải quyết ra sao. Nếu chưa đủ bằng chứng, ghi cụ thể việc còn thiếu và người chịu trách nhiệm bổ sung. Không có lựa chọn mặc định “cùng người” chỉ để đóng việc.

Với kết luận khác người, lưu lý do để tránh lặp lại cảnh báo giống hệt không cần thiết. Tuy nhiên, bằng chứng mới có thể mở lại cặp theo quy tắc rõ ràng; quyết định cũ không bị xóa.

### Bước 4: Kiểm tra điều kiện gộp

Trước khi duyệt, cần một bản tóm tắt tác động thay vì chỉ nút “Đồng ý”:

- Hồ sơ nào giữ vai trò chính và vì sao? Mã cũ sẽ được tra cứu thế nào?
- Hai bên có lượt khám đang mở, lịch hẹn sắp tới, chỉ định đang thực hiện hoặc kết quả chờ trả không?
- Có tài khoản cổng người bệnh, người được ủy quyền hoặc phạm vi truy cập khác nhau không?
- Có chứng từ đã thu, khoản phải hoàn hoặc yêu cầu bảo hiểm chưa đối chiếu không?
- Có tài liệu bị nghi gắn nhầm người không? Trường hợp đó phải được xử lý như ngoại lệ, không che bằng thao tác gộp.

### Bước 5: Thực hiện và đối soát

Thao tác gộp cần kiểm tra lại trạng thái và phiên bản hồ sơ tại thời điểm thực hiện. Nếu hồ sơ vừa được sửa hoặc phát sinh giao dịch mới sau phê duyệt, hệ thống phải đánh giá lại tác động hoặc yêu cầu duyệt lại theo chính sách. Không dựa mãi vào ảnh chụp dữ liệu cũ.

Sau thực hiện, kiểm tra khả năng tìm bằng mã cũ, quan hệ với từng lượt khám, quyền xem dữ liệu, số lượng tài liệu và đối soát tài chính. Nếu lỗi giữa chừng, không được báo hoàn tất. Cần có trạng thái lỗi có kiểm soát và phương án khôi phục hoặc điều chỉnh đã được thiết kế; không giả định mọi hệ thống đều có thể “tách lại” đơn giản.

## 9. Quyền truy cập và dấu vết: gộp đúng người chưa chắc đúng quyền

| Vai trò minh họa | Phạm vi cần cho công việc | Không mặc nhiên được làm |
|---|---|---|
| Nhân viên đặt lịch, tiếp nhận | Tìm người bệnh, xem dấu hiệu nghi trùng và thông tin định danh được phép | Xem toàn bộ kết quả để tự xác nhận danh tính; tự duyệt gộp ngoài quyền |
| Nhân viên quản lý định danh | Đối chiếu bằng chứng, ghi kết luận và đề xuất phương án | Sửa kết quả chuyên môn hoặc tự chuyển công nợ không qua quy trình |
| Người phê duyệt gộp | Xem tóm tắt tác động và duyệt trong phạm vi tổ chức | Duyệt các cơ sở hoặc loại dữ liệu ngoài thẩm quyền |
| Nhân viên chuyên môn đang xử lý lượt khám | Thấy cảnh báo cần thiết và xác nhận trạng thái xử lý liên quan | Dùng cảnh báo nghi trùng để tự đổi người của một kết quả |
| Nhân viên viện phí, bảo hiểm | Đối chiếu chứng từ và bên chi trả cho các giao dịch bị ảnh hưởng | Gộp quyền lợi hoặc hoàn tiền chỉ vì hai hồ sơ đã được liên kết |
| Quản trị kỹ thuật | Thực thi tác vụ được phân quyền, giám sát lỗi và nhật ký | Tự kết luận hai người là một dựa trên quyền quản trị hệ thống |

Tách vai trò đề xuất và phê duyệt khi mức rủi ro đòi hỏi. Nếu một cơ sở nhỏ cho phép một người làm nhiều bước, vẫn phải quy định quyền cụ thể, nhật ký và kiểm tra sau xử lý, không dùng tài khoản chung.

Nhật ký tối thiểu cần trả lời: ai làm, khi nào, dựa trên bằng chứng và phiên bản quy tắc nào, trạng thái trước/sau, mã hồ sơ nguồn/đích, các đối tượng chịu tác động, kết quả thực thi và người phê duyệt. Giá trị định danh đầy đủ chỉ xuất hiện trong nhật ký nếu thật sự cần và được bảo vệ; thông báo phổ thông nên dùng mã hồ sơ và thông tin che phù hợp.

Quyền xem lịch sử hợp nhất phải được đánh giá lại. Ví dụ, quyền đại diện cho trẻ A không được tự mở sang trẻ B chỉ vì hai trẻ cùng số liên hệ. Hai tài khoản cổng người bệnh không được tự hợp nhất phiên đăng nhập hoặc số liên hệ nhận mã xác thực sau khi có một cặp nghi trùng.

## 10. Tác động tới viện phí, bảo hiểm và kết quả phải kiểm tra riêng

### 10.1. Không nhập chung nghĩa vụ thanh toán bằng phép cộng đơn giản

Dữ liệu tài chính thường gắn với lượt khám, chỉ định, chứng từ và bên chi trả, không chỉ gắn mã hồ sơ. Phải giữ được ai đã trả, trả cho dịch vụ nào, khoản nào người bệnh chịu, khoản nào bên bảo hiểm hoặc bên thứ ba dự kiến chịu, cùng trạng thái đối chiếu.

Ví dụ giả lập: NB-101 và NB-202 được xác nhận cùng người, liên quan cùng LK-701 đã bị hiển thị dưới hai mã hồ sơ do lỗi liên kết. Một dịch vụ có giá giả định 600.000 đồng, phân bổ tạm tính: người bệnh 150.000 đồng, bên bảo hiểm 450.000 đồng. Phiếu thu PT-301 xác nhận đã thu 150.000 đồng từ người bệnh. Đây là phân bổ học tập, không phải công thức quyền lợi bảo hiểm thực tế.

Khi sửa quan hệ định danh:

- Giữ một nghĩa vụ của dịch vụ và chứng từ PT-301; không tạo nghĩa vụ thứ hai 600.000 đồng.
- Giữ 150.000 đồng đã thu gắn đúng người nộp, dịch vụ và lượt khám. Không tự hoàn vì có hai mã hồ sơ.
- Giữ 450.000 đồng là phần dự kiến bảo hiểm chịu cho đến khi được đối chiếu theo quy trình; không biến thành đã được chấp nhận chi trả.
- Nếu thực tế tồn tại hai lượt khám hoặc hai dịch vụ độc lập, phải đối chiếu từng đối tượng, không áp dụng ví dụ này để xóa một giao dịch.

Nếu phát hiện một dịch vụ đã thu tiền cần hủy, thao tác gộp không phải lệnh hủy. Phải có lý do hủy, trạng thái thực hiện dịch vụ, phê duyệt, xử lý khoản người bệnh đã trả và điều chỉnh phần bên bảo hiểm theo quy trình riêng. Nhật ký phải liên kết quyết định hủy với hồ sơ, chỉ định và chứng từ liên quan.

### 10.2. Không sửa âm thầm một kết quả đã xác nhận

Đưa lịch sử của hai hồ sơ về cùng người không đồng nghĩa được sửa nội dung hoặc đổi chỉ định của kết quả. Phải giữ mã kết quả, chỉ định và lượt khám nguồn. Nếu phát hiện kết quả từng gắn nhầm người, cần dừng việc tự động hợp nhất phần liên quan và chuyển quy trình xử lý sai định danh tài liệu. Người có thẩm quyền xác minh, điều chỉnh có phiên bản, ghi lý do, người thực hiện và các thông báo cần thiết theo chính sách.

Không ghi đè kết quả cũ để người sử dụng tưởng rằng dữ liệu luôn đúng từ đầu. Đồng thời không tự sao chép kết quả từ hồ sơ này sang hồ sơ khác chỉ vì hai tên giống nhau.

## 11. Sản phẩm mẫu: hồ sơ quyết định gộp có đối soát đầu-cuối

### Bối cảnh và đầu vào giả lập

Cơ sở học tập CS-GIA dùng hai hồ sơ NB-S01 và NB-S02 cho cùng một người đã được người quản lý định danh xác minh. Cả hai mang tên giả lập Đỗ An Nhiên, ngày sinh 14/03/1992 và giấy tờ GIA-S01 cùng loại, cùng phạm vi cấp. Thông tin được kiểm chứng theo chính sách giả lập; không dùng kết quả chuyên môn làm bằng chứng. Cặp CAP-S01 được máy phát hiện trước đó và chưa từng được tự gộp.

| Đối tượng đầu vào | Dữ kiện cần giữ |
|---|---|
| Định danh và quyền | NB-S01 phiên bản 4; NB-S02 phiên bản 2. Nhân viên QLDD-S01 đề xuất; PD-S01 có quyền duyệt trong CS-GIA. Chưa thay quyền cổng người bệnh hoặc người đại diện |
| Lịch hẹn | LICHHEN-S01 dưới NB-S01 và LICHHEN-S02 dưới NB-S02 cùng khung 09:00 ngày 15/06/2030, cùng điểm tiếp nhận; chưa xác minh đây là đặt lặp hay hai nhu cầu khác nhau |
| Lượt khám và dịch vụ đã thu | LK-S10 đang mở dưới NB-S02. CD-S10 chưa thực hiện; giá giả định 600.000 đồng. Người bệnh chịu 150.000 đồng và đã nộp theo PT-S10; bảo hiểm dự kiến chịu 450.000 đồng, chưa gửi yêu cầu thanh toán |
| Kết quả của dịch vụ khác | KQ-S20 phiên bản 1 đã xác nhận, gắn CD-S20 và LK-S10; không thuộc CD-S10. Có đề nghị sửa nhãn hành chính đơn vị tiếp nhận, không sửa nội dung chuyên môn hoặc người bệnh |

Các khoản tiền là phân bổ giả định, không mô tả quyền lợi bảo hiểm thực tế. Chính sách bài mẫu yêu cầu duyệt riêng gộp, xử lý lịch hẹn, hủy dịch vụ/hoàn tiền và điều chỉnh kết quả; được xác nhận cùng người chưa đủ để tự thực hiện các việc còn lại.

### Sản phẩm đầu ra hoàn chỉnh: phiếu quyết định và bằng chứng nghiệm thu

**Phiếu CAP-S01:** kết luận “cùng người”; người xác minh QLDD-S01 ghi loại nguồn đã đối chiếu và lý do; đề xuất giữ NB-S01 làm hồ sơ chính vì thuộc danh mục tiếp nhận được cơ sở chọn, không phải chỉ vì có số nhỏ hơn. PD-S01 phê duyệt trên NB-S01:v4 và NB-S02:v2, kèm danh sách đối tượng nêu trên. Mã NB-S02 được giữ để tra cứu về NB-S01 cùng lịch sử, không xóa dấu vết nguồn.

| Bước / quyết định | Người hoặc bộ phận chịu trách nhiệm | Đầu ra phải quan sát được |
|---|---|---|
| 1. Tiếp nhận ứng viên | Hệ thống và QLDD-S01 | CAP-S01 có lý do phát hiện, phiên bản quy tắc; QLDD-S01 xác minh cùng người bằng nguồn định danh được phép |
| 2. Duyệt phương án | PD-S01 | Quyết định có mã DUYET-S01, hai phiên bản và danh sách tác động; không bao gồm quyền tự hủy hay tự sửa kết quả |
| 3. Kiểm tra lại và gộp | Tác vụ được phân quyền | Kiểm tra phiên bản ngay trước thực thi; NB-S02 tra được sang NB-S01; LK-S10 vẫn mở; giữ cả hai lịch và mọi mã chỉ định/kết quả/chứng từ |
| 4. Xử lý đặt trùng lịch riêng | Nhân viên đặt lịch được phân quyền | Sau xác minh nhu cầu theo chính sách, người có quyền quyết định giữ LICHHEN-S01 và hủy LICHHEN-S02 với lý do đặt lặp, mã quyết định và lịch sử trạng thái; không do lệnh gộp tự hủy |
| 5. Hủy dịch vụ đã thu riêng | Bộ phận có quyền hủy và viện phí | Khi CD-S10 được xác nhận chưa thực hiện và được duyệt hủy: giữ giá và PT-S10 cũ trong lịch sử, nghĩa vụ hiện hành của người bệnh từ 150.000 về 0; phần dự kiến bảo hiểm từ 450.000 về 0, không phát sinh yêu cầu bảo hiểm |
| 6. Hoàn khoản đã thu | Viện phí, theo phê duyệt riêng | Lập PH-S10 liên kết PT-S10 và CD-S10, hoàn đúng 150.000 đồng cho người có quyền nhận. Trước khi thực hoàn: phải hoàn 150.000; sau khi xác nhận thực hoàn: đã thu 150.000 trừ đã hoàn 150.000 bằng 0, không xóa phiếu thu |
| 7. Điều chỉnh kết quả riêng | Người được phép điều chỉnh/xác nhận kết quả | KQ-S20:v2 sửa đúng nhãn hành chính theo phê duyệt, giữ v1, CD-S20, LK-S10, lý do và người thực hiện/xác nhận; lịch sử trả kết quả được giữ và đánh giá việc thông báo lại theo chính sách |
| 8. Đối soát và đóng | Quản lý định danh, viện phí và bộ phận liên quan | Tìm được bằng cả hai mã hồ sơ; 1 lượt khám không bị nhân đôi, 2 lịch vẫn có lịch sử, mỗi CD/KQ/PT/PH truy được nguồn; quyền truy cập đã kiểm tra; đóng CAP-S01 sau khi có bằng chứng đối soát |

Bộ tiêu chí Given–When–Then đi kèm phiếu:

| Mã | Given — tiền điều kiện | When — hành động | Then — kết quả kiểm chứng |
|---|---|---|---|
| AC-S01 | CAP-S01 mới chỉ có điểm cao, chưa có xác minh | Người dùng yêu cầu gộp | Từ chối gộp, giữ hai hồ sơ và ghi việc cần xác minh; không cấp thêm quyền xem |
| AC-S02 | DUYET-S01 hợp lệ, phiên bản còn khớp | Tác vụ gộp hoàn thành | NB-S02 tra được về NB-S01; LK-S10/CD-S10/CD-S20/KQ-S20/PT-S10 giữ mã và nguồn; không tự hủy hai lịch |
| AC-S03 | Hai lịch cùng khung còn tồn tại sau gộp | Chưa có quyết định xử lý đặt lặp | Sinh việc cho bộ phận đặt lịch, không tự chọn lịch cần hủy |
| AC-S04 | CD-S10 chưa thực hiện, hủy và hoàn được duyệt riêng | Đối soát sau hủy và hoàn | Người bệnh không còn nghĩa vụ CD-S10, thu ròng 0; bảo hiểm dự kiến 0, không ghi “bảo hiểm đã trả”; PT-S10 và PH-S10 còn liên kết |
| AC-S05 | KQ-S20:v1 đã xác nhận | Người có quyền thực hiện điều chỉnh được duyệt | Có v2 và lý do; v1 không bị ghi đè, không đổi sang CD-S10 hoặc đổi người nhận khi chưa xác minh quyền |
| AC-S06 | Sau phê duyệt phát sinh giao dịch hoặc thay phiên bản hồ sơ | Tác vụ chuẩn bị thực thi gộp | Dừng thực thi trên quyết định cũ, trả về đánh giá tác động/duyệt lại; không báo “hoàn tất” |

**Ba quyết định thiết kế quan trọng:** (1) Tách kết luận định danh khỏi phép gộp để điểm cao không vượt quyền phê duyệt. (2) Giữ mã nguồn và lịch sử đối tượng để vừa tra cứu bằng mã cũ vừa phân biệt hai giao dịch hợp lệ với một bản hiển thị lặp. (3) Đặt phê duyệt riêng cho lịch, tiền và kết quả để không dùng một nút gộp thay thế quyền của ba bộ phận. Kiểm tra lại phiên bản giúp ngăn phương án đúng lúc duyệt trở thành sai khi dữ liệu đã thay đổi.

**Nhánh ngoại lệ:** nếu KQ-S20 bị nghi gắn nhầm người thay vì chỉ sai nhãn hành chính, giữ phần liên quan ở trạng thái chờ, không sao chép hoặc đổi chủ kết quả. Người có thẩm quyền phải xác minh định danh tài liệu và duyệt phương án điều chỉnh có lưu vết trước khi tiếp tục. Nếu tác vụ mới cập nhật được một phần hệ thống, ghi trạng thái lỗi, khoanh vùng đối tượng đã đổi và đối soát/khôi phục theo phương án được duyệt; không hứa rằng chỉ cần “tách lại” là xong.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gộp hai trẻ vì cùng người giám hộ và liên hệ | Nhầm thông tin dùng chung với định danh; có thể làm lộ lịch sử của trẻ kia | Chỉ dùng làm dấu hiệu; kiểm tra riêng từng trẻ và thẩm quyền đại diện, giữ riêng khi chưa xác minh |
| Cho phép điểm cao bù hai giấy tờ đang mâu thuẫn | Cộng điểm che bằng chứng chặn, dễ ghép nhầm người | Áp dụng danh sách chặn trước kết luận; chuyển chuyên trách dù điểm cao, lưu cách giải quyết mâu thuẫn |
| Tự điền 01/01 từ năm sinh rồi cho điểm khớp ngày sinh | Chuyển dữ liệu không biết thành bằng chứng giả | Lưu mức chính xác và cờ mặc định; chỉ biết năm → không có 20 điểm ngày sinh đầy đủ |
| Cộng điểm tên có dấu và tên không dấu hai lần | Hai biểu diễn của cùng trường bị coi là hai nguồn độc lập | Chỉ tính một lần bằng chứng tên; dữ liệu đồng bộ cùng nguồn cũng không coi là xác minh độc lập |
| Chọn toàn bộ thông tin của bản mới nhất làm chuẩn | Mới hơn không đồng nghĩa đúng hoặc đã kiểm chứng; có thể đổi sai kênh trả kết quả | Chốt quy tắc chọn theo từng trường, nguồn/hiệu lực/bằng chứng; trường tranh chấp phải xác minh |
| Cảnh báo hiển thị mọi thông tin hồ sơ thứ hai hoặc tự gộp quyền cổng | Lẫn quyền xử lý định danh với quyền đọc dữ liệu và quyền đại diện | Cảnh báo che phù hợp, phân luồng cho người có quyền; kiểm tra lại từng phạm vi và kênh nhận, không nhập chung tài khoản |
| Lệnh gộp tự xóa khoản thu, hủy chỉ định hoặc ghi đè kết quả | Làm mất nguồn tài chính và lịch sử xác nhận; sai phần từng bên chịu | Giữ mã/nguồn, mở quy trình hủy–hoàn riêng cho chứng từ và quy trình sửa có phiên bản cho kết quả |
| Gửi lại cùng thông điệp tạo thêm hồ sơ, hoặc cùng khóa khác nội dung bị ghi đè | Chưa tách chống lặp kỹ thuật khỏi xác minh hai người bệnh | Cùng nguồn/mã/sự kiện và nội dung → xử lý không lặp; cùng khóa nhưng mâu thuẫn → hàng đợi ngoại lệ, không tự gộp |

## Bài thực hành

Toàn bộ mã, tên, ngày sinh và ký hiệu liên hệ sau đây là dữ liệu học tập. Các mã như `GIA-A01` không phải số giấy tờ thật; `LH-A`, `LH-GD` trong cột liên hệ là ký hiệu liên hệ giả lập, không phải số điện thoại. Mã lịch hẹn dùng tiền tố `LICHHEN-`, như `LICHHEN-S01`, để tránh nhầm ký hiệu.

### Bộ dữ liệu và chính sách dùng cho bài tập

Chính sách của cơ sở giả lập:

1. Tự động phát hiện và xếp hàng đợi; người quản lý định danh quyết định quan hệ cùng người.
2. Gộp hai mã hồ sơ riêng biệt cần người có quyền phê duyệt sau khi xem tác động.
3. Dùng bảng điểm ở mục 6.2 chỉ để phân luồng. Mâu thuẫn mạnh không được bù bằng điểm.
4. Không tự hủy lịch hẹn, chỉ định, khoản thu hoặc sửa kết quả khi xử lý nghi trùng.

Trong bộ dữ liệu này, các mã giấy tờ có tiền tố `GIA-` đều thuộc cùng loại và cùng phạm vi cấp giả lập. Các địa chỉ ghi trong bảng là giá trị hiện hành trên từng hồ sơ tại thời điểm so sánh, nhưng chưa chứng minh nơi cư trú thực tế nếu có tranh chấp. Nhận định “đã kiểm chứng” là dữ kiện nguồn cần được người có thẩm quyền kiểm tra lại khi xác minh cặp, không phải quyền bỏ qua bước xác minh.

| Cặp | Hồ sơ thứ nhất | Hồ sơ thứ hai | Dữ kiện bổ sung |
|---|---|---|---|
| A | NB-101: Trần An Minh; 12/04/1990; giấy tờ GIA-A01 đã kiểm chứng; liên hệ cá nhân LH-A; địa chỉ Khu A | NB-202: Tran An Minh; 12/04/1990; GIA-A01 đã kiểm chứng; liên hệ cá nhân LH-A; địa chỉ Khu A | Hai giá trị giấy tờ cùng loại và phạm vi cấp. Tên không dấu khớp theo khóa tìm. Có một lượt khám đang mở và một khoản thu cần đối chiếu |
| B | NB-303: Nguyễn Bình An; 08/09/2016; chưa có giấy tờ; liên hệ LH-GD của người giám hộ; địa chỉ Khu B | NB-304: Nguyễn Bình Ân; 08/09/2016; chưa có giấy tờ; liên hệ LH-GD của người giám hộ; địa chỉ Khu B | Nguồn tiếp nhận ghi là hai trẻ khác nhau, cần xác minh thẩm quyền và bằng chứng trước khi đóng cặp |
| C | NB-405: Lê Thu Hà; 02/02/1988; GIA-C01 đã kiểm chứng; liên hệ LH-C; địa chỉ Khu C | NB-406: Lê Thu Hà; 02/02/1988; GIA-C02 đã kiểm chứng; liên hệ LH-C; địa chỉ Khu C | Hai giấy tờ cùng loại nhưng khác số, không có giải thích thay đổi; liên hệ cá nhân ở cả hai hồ sơ |
| D | NB-507: Phạm Hoài Nam; chỉ biết năm 1975; không có giấy tờ; không có liên hệ; địa chỉ Khu D | NB-508: Phạm Hoài Nam; 01/01/1975; không có giấy tờ; liên hệ người thân; địa chỉ Khu D | Ngày 01/01 của NB-508 được đánh dấu là giá trị mặc định khi chỉ biết năm |
| E | NB-609: Võ Gia Linh; 22/06/1993; GIA-E01 đã kiểm chứng; liên hệ cá nhân LH-E1; địa chỉ Khu E1 | NB-610: Võ Gia Linh; 22/06/1993; GIA-E01 đã kiểm chứng; liên hệ cá nhân LH-E2; địa chỉ Khu E2 | Hồ sơ thứ hai mới hơn, có ghi nhận thay đổi nơi cư trú nhưng chưa đối chiếu; một kết quả đang chờ trả |
| F | NB-711 nhận thông điệp nguồn HT-X, mã nguồn SRC-71, sự kiện EVT-09 | Thông điệp gửi lại có cùng HT-X, SRC-71, EVT-09 và nội dung giống | Hệ thống chưa tạo hồ sơ thứ hai; cần quyết định xử lý gửi lại |

Năm bài dưới đây độc lập, dùng lại bộ dữ liệu chung nhưng không cần kết quả của bài trước. Không thêm dữ kiện xác minh chưa có và không xử lý ca mơ hồ bằng suy đoán.

### Bài 1 — Phân luồng cặp A (cơ bản)

Đầu vào: chỉ cặp A, bảng điểm mục 6.2 và chính sách trên. Đầu ra: một dòng quyết định gồm có/không sinh ứng viên, lý do, từng thành phần điểm, tổng điểm và trạng thái tiếp theo; thêm bốn việc phải kiểm tra liên quan lượt khám, khoản thu, quyền và cập nhật mới. Nêu rõ điểm có cho phép tự gộp không.

### Bài 2 — Thiếu dữ liệu và liên hệ dùng chung (biên)

Đầu vào: chỉ cặp D và B; ngày 01/01 ở D là mặc định, liên hệ ở B thuộc người giám hộ. Đầu ra: bảng hai dòng nêu lý do sinh ứng viên, điểm D, bằng chứng không được tính và quyết định phải chuyển ai. Với B, viết hai quy tắc về hiển thị cảnh báo và quyền đại diện khi chưa có kết luận, cùng kết quả mong đợi nếu xác minh là hai trẻ khác nhau.

### Bài 3 — Mâu thuẫn mạnh ở cặp C (ngoại lệ)

Đầu vào: chỉ cặp C; hai giấy tờ khác số đều cùng loại và chưa có giải thích thay đổi. Đầu ra: bảng điểm thuận, quy tắc chặn và danh sách nguyên nhân cần người có thẩm quyền xác minh; viết một tiêu chí Given–When–Then chứng minh hệ thống không dùng điểm để vượt chặn. Chốt trạng thái khi chưa giải quyết được mâu thuẫn.

### Bài 4 — Gửi lại thông điệp F (thiết kế kiểm soát tích hợp)

Đầu vào: chỉ cặp F. Kiểm tra thêm hai nhánh giả lập: cùng HT-X/SRC-71/EVT-09 nhưng nội dung khác; hoặc mã SRC-71 xuất hiện dưới hệ thống HT-Y chưa có ánh xạ được duyệt. Đầu ra: bảng quyết định ba nhánh nêu có tạo lặp/ghi đè không, trạng thái và dấu vết cần giữ. Giải thích vì sao kiểm soát gửi lại không cho phép tự gộp hai mã hồ sơ khác nhau.

### Bài 5 — Phương án có kiểm soát cho cặp E (tổng hợp)

Đầu vào: chỉ cặp E; liên hệ/địa chỉ mới chưa đối chiếu, có một kết quả chờ trả, chưa xác nhận cùng người. Đầu ra: tính điểm và viết phương án sáu bước từ phát hiện đến đối soát, chỉ rõ người xác minh, người duyệt, bằng chứng còn thiếu, lựa chọn giá trị theo từng trường và quyền/kênh nhận kết quả. Thêm một nhánh nếu hồ sơ thay đổi sau phê duyệt và một nhánh nếu kết quả bị nghi gắn nhầm người. Không tự chọn hồ sơ chính chỉ vì mới hơn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

**Cặp A:** sinh ứng viên với bằng chứng thuận mạnh. Điểm là 50 + 15 + 20 + 10 + 5 = **100**. Tên khớp sau chuẩn hóa không dấu chỉ đóng góp một lần. Hàng đợi có thể ưu tiên cao nhưng vẫn cần người có quyền xác minh và phê duyệt gộp. Kiểm tra lượt khám đang mở, quan hệ của khoản thu, quyền truy cập và các cập nhật xảy ra trong lúc chờ. Không tự đóng lượt khám hoặc tự hoàn khoản thu.

Bốn kiểm tra là: trạng thái LK đang mở; CD/PT và phần từng bên chịu; quyền xem/đại diện; phiên bản và giao dịch mới. Mỗi kiểm tra có chủ thể phụ trách trước phê duyệt vì xác nhận định danh không quyết định tính hợp lệ của giao dịch.

### Bài 2

**Cặp D:** sinh ứng viên do tên, năm sinh và địa chỉ phù hợp, nhưng bằng chứng yếu. Điểm thuận là 15 + 5 = **20**. Không có 20 điểm ngày sinh vì một bên chỉ biết năm và bên kia là ngày mặc định. Không có 10 điểm liên hệ. Dưới ngưỡng ưu tiên không có nghĩa chắc chắn khác người; cần bổ sung dữ liệu nếu nhiệm vụ tiếp nhận đòi hỏi quyết định. Không tự biến ngày 01/01 thành ngày sinh đã xác nhận.

**Cặp B:** sinh ứng viên vì tên tìm kiếm, ngày sinh và địa chỉ gần như trùng; đây chính là ca dễ ghép nhầm. Cùng liên hệ của người giám hộ không cho điểm liên hệ cá nhân. Dữ kiện nguồn nói hai trẻ khác nhau là lý do dừng gộp, cần người có thẩm quyền đối chiếu bằng chứng và ghi kết luận. Nếu xác nhận khác người, giữ riêng hai mã; quyền đại diện gắn đúng từng trẻ theo hồ sơ được xác minh. Không ghép vì khóa tìm không dấu làm “An” và “Ân” giống nhau.

Cảnh báo chỉ hiện dữ liệu trong quyền của nhân viên; nếu không đủ quyền, chuyển người quản lý định danh thay vì mở rộng quyền để tiện so sánh. Trong khi chờ và sau khi xác minh khác người, quyền đại diện vẫn phải được gắn riêng đúng từng trẻ; kết luận khác người có lý do giúp tránh cảnh báo lặp, không xóa lịch sử.

### Bài 3

**Cặp C:** sinh ứng viên. Điểm thuận từ tên, ngày sinh, liên hệ và địa chỉ là 15 + 20 + 10 + 5 = **50**. Hai giấy tờ khác nhau đều đã kiểm chứng tạo mâu thuẫn chặn. Không được vì 50 điểm hoặc một trường liên hệ chung mà kết luận cùng người. Chuyển xác minh nguyên nhân: khác người, nhập sai, lịch sử thay đổi hay dữ liệu nguồn sai. Chưa có câu trả lời thì giữ riêng.

Tiêu chí: **Given** cặp C có hai giấy tờ mâu thuẫn chưa giải quyết, **When** yêu cầu duyệt gộp dù hệ thống có điểm thuận, **Then** chặn thực thi, giữ hai hồ sơ, ghi lý do và chuyển chuyên trách. Trạng thái phù hợp là chờ xác minh mâu thuẫn, không phải khác người đã xác nhận hoặc cùng người đã xác nhận.

### Bài 4

**Cặp F:** không cần tạo hồ sơ người bệnh thứ hai từ bản gửi lại. Có thể áp dụng quy tắc xử lý không lặp theo khóa nguồn đã quy định. Nếu cùng EVT-09 nhưng nội dung thay đổi hoặc định danh khác, phải đưa vào ngoại lệ tích hợp; không im lặng ghi đè. Tình huống này không chứng minh rằng hệ thống được tự gộp hai mã người bệnh khác nhau trong các cặp còn lại.

| Nhánh | Đáp án và lý do |
|---|---|
| Cùng HT-X/SRC-71/EVT-09, cùng nội dung | Không tạo bản ghi mới do gửi lại; ghi nhận lần tiếp nhận và trả kết quả xử lý theo hợp đồng chống lặp, vì đây là cùng sự kiện nguồn |
| Cùng khóa, khác nội dung | Không ghi đè âm thầm; đưa vào ngoại lệ với khóa, dấu vết nội dung/phiên bản cần thiết theo quyền, để người phụ trách xác minh xung đột |
| HT-Y chưa có ánh xạ được duyệt | Không coi SRC-71 trần là cùng định danh HT-X và không tự gộp; tra theo phạm vi nguồn hoặc chờ xác minh tích hợp, vì mã chỉ có nghĩa trong hệ thống cấp |

### Bài 5

**Cặp E:** sinh ứng viên. Điểm thuận là 50 + 15 + 20 = **85**. Liên hệ và địa chỉ khác không nhận điểm thuận; có thể do thay đổi nhưng chưa được mặc nhiên xác nhận. Người có thẩm quyền kiểm tra lịch sử thay đổi và danh tính. Kết quả chờ trả phải còn đúng chỉ định, lượt khám và kênh người nhận được phép sau khi gộp. Không mặc định lấy mọi giá trị ở hồ sơ mới hơn làm đúng; không đổi kênh nhận kết quả trước khi xác minh quyền.

Phương án sáu bước: (1) lưu ứng viên và điểm 85, lý do và phiên bản; (2) người quản lý định danh xác minh giấy tờ cùng loại/phạm vi và lịch sử thay đổi, kết luận hoặc giữ chờ; (3) lập bảng chọn từng trường theo bằng chứng/hiệu lực, chưa xác minh thì không thay kênh liên hệ; (4) người có quyền duyệt phương án hồ sơ chính, tài liệu và phạm vi quyền; (5) kiểm tra phiên bản trước thực thi, thay đổi thì quay về đánh giá tác động/duyệt lại; (6) đối soát mã cũ, quan hệ KQ–CD–LK và quyền trả kết quả trước đóng việc. Nếu nghi kết quả sai người, dừng phần liên quan và chuyển quy trình xác minh/điều chỉnh tài liệu có phiên bản, không chuyển kết quả để “làm sạch” cặp.

Trong các cặp A đến E, **không có cặp nào được tự động gộp** theo chính sách giả lập. Kết quả bài tập là phân luồng và xác định bằng chứng, không phải đoán người nào “có vẻ giống” người nào.

</details>

## Câu hỏi tự kiểm tra

1. Mã hồ sơ nội bộ khác nhau có chứng minh khác người không? Cùng một mã trần ở hai nguồn có chứng minh cùng người không?
2. Vì sao tạo khóa tên không dấu khác với sửa họ tên chính thức?
3. Nếu A nghi trùng B và B nghi trùng C, vì sao không được gộp cả nhóm theo tính bắc cầu?
4. Điểm 100 theo bảng học tập có nghĩa là xác suất cùng người 100% không?
5. Một liên kết giữa hai hồ sơ chưa xóa dữ liệu có thể vẫn làm phát sinh rủi ro quyền truy cập như thế nào?
6. Vì sao hai lượt khám hoặc hai chỉ định vẫn có thể hợp lệ sau khi xác nhận hai mã hồ sơ cùng người?
7. Tỷ lệ xác nhận trùng rất cao có đủ chứng minh quy tắc phát hiện tốt không? Cần nhìn thêm chỉ số nào?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Không ở cả hai trường hợp: một người có thể có nhiều mã; cùng chuỗi mã ở hai nguồn có thể được cấp cho hai người. Phải biết nguồn/phạm vi cấp và xác minh quan hệ định danh.
2. Khóa tìm là biểu diễn phục vụ so sánh và có thể làm nhiều tên khác nhau trở nên giống; họ tên chính thức cần nguồn, lý do và lưu vết khi sửa. Giữ bản gốc giúp kiểm tra lại.
3. Quan hệ nghi trùng chỉ là giả thuyết theo từng cặp, có thể dựa trên các bằng chứng khác nhau hoặc dùng chung. Phải kiểm tra mâu thuẫn và bằng chứng toàn nhóm, không suy ra cùng người từ chuỗi tương đồng.
4. Không. Đây là tổng trọng số giả định, không phải mô hình xác suất đã hiệu chỉnh. Nguồn nhập sai hoặc bằng chứng chặn vẫn có thể tồn tại; cần người có thẩm quyền xác minh và duyệt gộp.
5. Liên kết có thể mở lịch sử hợp nhất hoặc kênh trả kết quả cho người trước đó không có quyền. Phải kiểm tra quyền đọc, đại diện và tài khoản riêng, không coi “chưa xóa” là an toàn.
6. Định danh nói ai là chủ thể, còn lượt khám/chỉ định nói từng lần hoặc từng yêu cầu nghiệp vụ. Hai giao dịch của cùng người không tự biến thành một; phải đối chiếu trạng thái và mã nguồn trước xử lý lặp.
7. Không. Quy tắc quá hẹp có thể chỉ tìm ca dễ và bỏ sót ca khác; cần thêm ca ghép nhầm, ca trùng phát hiện muộn, hàng đợi quá hạn, cảnh báo lặp và ngoại lệ sau gộp, cùng mẫu số rõ ràng.

</details>

## Checklist nghiệm thu

Các tiêu chí sau kiểm tra ranh giới hành động, không chỉ kiểm tra nút gộp chạy được:

- [ ] Khi tên chỉ khác dấu hoặc khoảng trắng và ngày sinh đầy đủ khớp, hệ thống có thể sinh ứng viên, hiển thị lý do và giữ tên gốc; không tự đổi dữ liệu chính thức.
- [ ] Khi hai trẻ dùng chung người giám hộ và liên hệ, hệ thống không xác nhận cùng người từ hai trường dùng chung đó.
- [ ] Khi có mâu thuẫn thuộc danh sách chặn, trạng thái không thể chuyển sang được phép tự gộp dù tổng điểm cao.
- [ ] Khi ngày sinh thiếu hoặc là ngày mặc định, hệ thống không tính như ngày sinh đầy đủ đã khớp.
- [ ] Khi nhân viên không có quyền xem hồ sơ thứ hai, cảnh báo không làm lộ thông tin vượt quyền; tác vụ được chuyển cho người có thẩm quyền.
- [ ] Khi người xác minh kết luận chưa đủ bằng chứng, hệ thống lưu được phần cần bổ sung và giữ hai hồ sơ riêng; không ép chọn cùng người hoặc khác người.
- [ ] Khi phương án gộp đã duyệt nhưng có giao dịch mới phát sinh trước lúc thực hiện, hệ thống phát hiện thay đổi và xử lý lại điều kiện theo chính sách.
- [ ] Khi hai lịch hẹn cùng thời điểm tồn tại sau xác nhận cùng người, hệ thống giữ nguyên cho tới khi quy trình xử lý đặt trùng lịch quyết định; không tự hủy một lịch.
- [ ] Khi dịch vụ đã thu tiền được phát hiện có liên quan, hệ thống không tự hủy dịch vụ hoặc hoàn tiền; vẫn truy ra chứng từ, người nộp và phần từng bên chịu.
- [ ] Khi có kết quả đã xác nhận hoặc đang chờ trả, quan hệ với chỉ định, lượt khám, phiên bản và quyền nhận kết quả không bị mất; mọi điều chỉnh theo quy trình riêng có lưu vết.
- [ ] Khi một cặp đã xác nhận khác người, cùng lý do cũ không liên tục tạo việc lặp; bằng chứng mới vẫn có thể mở lại mà không xóa lịch sử quyết định.
- [ ] Khi cùng thông điệp được gửi lại, không tạo hồ sơ mới ngoài ý muốn; khi nội dung mâu thuẫn trên cùng khóa, hệ thống phát sinh ngoại lệ thay vì ghi đè âm thầm.

Với từng tiêu chí, cần chốt vai trò thực hiện, trạng thái đầu vào, kết quả mong đợi và bằng chứng kiểm tra. Không sử dụng dữ liệu người bệnh thật trong bộ ví dụ đào tạo hoặc kiểm thử không được phép.

## 12. Chỉ số theo dõi và câu hỏi cần chốt với cơ sở

### Chỉ số có ích

- Số cặp nghi trùng theo nguồn tạo hồ sơ, tách khỏi số hồ sơ đã xác nhận trùng.
- Tỷ lệ cặp được xác nhận cùng người, khác người và chưa đủ bằng chứng; luôn nêu rõ mẫu số.
- Số ca phát hiện ghép nhầm và mức tác động tới truy cập, giao dịch, kết quả hoặc viện phí. Đo riêng, không che trong tỷ lệ xử lý chung.
- Thời gian chờ và số cặp quá hạn xác minh, đặc biệt khi có lượt khám đang diễn ra.
- Số cảnh báo lặp không hữu ích và số cặp trùng được phát hiện muộn sau tiếp nhận.
- Số ngoại lệ sau gộp: quan hệ tài liệu chưa khớp, quyền xem sai, khoản thu hoặc phần bên chi trả chưa đối soát.

Một tỷ lệ xác nhận trùng cao có thể do quy tắc quá hẹp và bỏ sót nhiều cặp. Một số lượng gộp lớn có thể do tạo hồ sơ ban đầu còn kém hoặc kiểm soát gộp quá lỏng. Chỉ số phải hỗ trợ phát hiện vấn đề, không khuyến khích nhân viên đóng nhanh bằng cách gộp.

### Câu hỏi phải làm rõ trước khi triển khai

- Định danh người bệnh là duy nhất trong một cơ sở, một pháp nhân hay cả mạng lưới? Mã nguồn được cấp trong phạm vi nào?
- Nguồn nào được coi là đã kiểm chứng? Ai được xác minh và cần giữ bằng chứng ở mức nào?
- Những mâu thuẫn nào bắt buộc chặn, ai được giải quyết và có thời hạn xử lý bao lâu?
- Nhánh tiếp nhận khi chưa rõ danh tính hoặc chưa đủ giấy tờ hoạt động ra sao, tránh trì hoãn quy trình cần thiết thế nào?
- Hồ sơ nào được giữ làm hồ sơ chính? Khi nào được đổi giá trị định danh và quyền cổng người bệnh?
- Có cần tách người đề xuất với người duyệt không? Những trường hợp nào phải kiểm tra thêm trước khi gộp?
- Lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ đang xử lý có điều kiện khóa riêng nào?
- Phần người bệnh, bảo hiểm và bên thứ ba chịu được lưu và đối chiếu ở đâu? Ai được phê duyệt điều chỉnh từng phần?
- Nếu gộp sai hoặc tác vụ chỉ hoàn tất một phần, ai được khoanh vùng, khôi phục hoặc điều chỉnh, và làm sao biết dữ liệu nào đã bị ảnh hưởng?

## Kết luận

Thiết kế tốt tách rõ ba việc: **phát hiện nghi trùng, xác nhận cùng người và phê duyệt gộp**. Tên, ngày sinh, địa chỉ hoặc số liên hệ giống nhau chỉ là dấu hiệu. Điểm cao giúp ưu tiên xác minh, không vượt qua mâu thuẫn hay quyền hạn. Tự động hóa nên hỗ trợ tìm kiếm, phân luồng và chống tạo lặp kỹ thuật; các ca định danh mơ hồ phải được người có thẩm quyền kiểm chứng. Sau khi xác nhận, từng lịch hẹn, lượt khám, chỉ định, kết quả và nghĩa vụ thanh toán vẫn phải giữ đúng quan hệ, đúng quyền và đủ dấu vết.

## Tài liệu tham khảo

Các nguồn dưới đây giúp tra cứu mô hình định danh và giới hạn kỹ thuật; không thay thế chính sách phân quyền, phê duyệt hay quy định áp dụng tại cơ sở. Bảng điểm và mọi tình huống trong bài là thiết kế giả lập, không phải yêu cầu bắt buộc của FHIR/IHE hoặc công thức quyền lợi bảo hiểm.

1. [HL7 FHIR R4 v4.0.1 — Patient](https://hl7.org/fhir/R4/patient.html). Tra mục Patient ids, Linking Patients và Merging records để phân biệt mã nghiệp vụ, liên kết thay thế và việc di chuyển tài liệu không tự được bảo đảm.
2. [HL7 FHIR R4 — Find patient matches using MPI based logic](https://hl7.org/fhir/R4/operation-patient-match.html). Tra đầu vào, tập ứng viên, điểm tìm kiếm và giới hạn: chuẩn không quy định thuật toán hay đầu vào tối thiểu chung cho mọi MPI.
3. [IHE PMIR v1.6.0 — Volume 1](https://profiles.ihe.net/ITI/PMIR/volume-1.html). Tra phạm vi miền định danh, trách nhiệm nguồn, luồng hợp nhất và bảo vệ thông tin định danh. Hồ sơ này để chính sách/quy tắc nghiệp vụ do từng miền quyết định; xử lý tham chiếu tài liệu sau hợp nhất nằm ngoài phạm vi PMIR.
4. [ONC/HealthIT.gov — Patient Identity and Patient Record Matching](https://healthit.gov/standards-and-technology/patient-identity-and-patient-record-matching/). Tra khái niệm đối sánh theo nhiều trường nhân khẩu học và các nguồn chính thức về chất lượng dữ liệu định danh; dùng tham khảo thiết kế, không coi là quy định của Việt Nam.
