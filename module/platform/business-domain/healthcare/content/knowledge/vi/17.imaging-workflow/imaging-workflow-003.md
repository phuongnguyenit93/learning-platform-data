# Quản lý mã ca thực hiện và liên kết ảnh với đúng lượt dịch vụ

> **Trọng tâm bài học:** Liên kết mã ca và tham chiếu đầu ra với đúng lượt bằng loại mã, nguồn cấp, quan hệ và phiên bản có căn cứ. **Nguyên tắc cốt lõi:** Hai mã tồn tại không chứng minh chúng thuộc nhau; mọi đính chính phải giữ lịch sử, kiểm lại quyền và nơi sử dụng, không tự tạo hoạt động hay nghĩa vụ tiền mới.

## Mục tiêu học tập

- Phân biệt mã hồ sơ, lịch, lượt, yêu cầu dịch vụ, mã ca nội bộ, mã bộ đầu ra và mã bản kết quả.
- Lập một hợp đồng định danh có loại mã, nguồn cấp, phạm vi và phiên bản, thay vì ghép bằng họ tên hoặc thời gian gần nhất.
- Thiết kế bảng ánh xạ lưu cả căn cứ, hiệu lực và lịch sử đính chính của liên kết.
- Mô tả ai được phát hiện, xác minh, phê duyệt, sửa nguồn và xác nhận lại một liên kết sai.
- Đối soát số ca, bộ đầu ra, tài liệu, phiên bản và nghĩa vụ tiền ở đúng hạt dữ liệu, không nhân phí theo số liên kết.

## 1. Phạm vi: nối đúng bằng chứng, không diễn giải nội dung ảnh

Trong luồng hình ảnh, một người có thể có hai lượt phục vụ trong cùng ngày; một yêu cầu có thể được đổi lịch; một ca có thể có nhiều tham chiếu đầu ra. Nếu phần mềm gắn mọi đầu ra trong ngày vào lượt đang mở gần nhất, màn hình có vẻ đầy đủ nhưng quan hệ nghiệp vụ lại sai. Viện phí có thể đếm hai phiên bản thành hai dịch vụ, còn người dùng được phép xem lượt này có thể nhìn thấy tham chiếu của lượt khác.

Bài thuộc `BUSINESS_DOMAIN_HEALTHCARE`, vận dụng kiến thức BA đã có trong `BUSINESS_ANALYSIS` vào chuỗi hồ sơ → lịch hẹn → lượt → chỉ định → ca thực hiện → tham chiếu đầu ra → kết quả và viện phí/bảo hiểm. Trọng tâm là **định danh, nguồn, ánh xạ, phiên bản, quyền và khả năng giải thích liên kết tại từng thời điểm**, không trình bày lại phương pháp BA tổng quát.

> **Ranh giới bắt buộc:** Mọi mã, tổ chức, vai trò, giờ, số tiền và chính sách trong bài đều giả lập. “Ảnh” chỉ xuất hiện dưới dạng tham chiếu dữ liệu trừu tượng; người học không mở, tạo, chỉnh sửa hoặc diễn giải ảnh. Quyết định chuyên môn là đầu vào do người có thẩm quyền cung cấp, không do mô hình hành chính suy ra. Bài không hướng dẫn lựa chọn chỉ định, vận hành thiết bị, thông số, thủ thuật, chẩn đoán hay điều trị. Không dùng ca học tập để truy cập, chia sẻ hoặc thay đổi hồ sơ thật.

## 2. Một hành trình nhưng nhiều đối tượng độc lập

### 2.1. Đừng dùng từ “ca” thay cho mọi loại mã

| Đối tượng | Câu hỏi nghiệp vụ | Mã minh họa | Không được suy ra |
|---|---|---|---|
| Hồ sơ đại diện cho người bệnh | Hệ thống đang nói tới bản ghi chủ thể nào? | `HS-I03` | Tên giống nhau là cùng người; mọi hệ thống dùng cùng mã |
| Lịch hẹn | Khoảng thời gian nào đã được bố trí? | `LH-I31` | Có lịch là đã có hoạt động thực tế |
| Lượt phục vụ | Ngữ cảnh tiếp nhận, phục vụ nào? | `LK-I31` | Cùng ngày, cùng người thì là cùng lượt |
| Yêu cầu dịch vụ/chỉ định | Phạm vi nào đã được vai trò có quyền yêu cầu? | `CD-I31` | Một dòng yêu cầu luôn bằng một bộ ảnh hay một khoản thu |
| Công việc điều phối | Ai nhận xử lý phần hành chính nào? | `CV-I31` | Nhận việc là đã thực hiện hoặc đã phát hành kết quả |
| Ca thực hiện trong mô hình nội bộ | Lần/phạm vi vận hành nào cần theo dõi riêng? | `CA-I31` | Mã ca nội bộ luôn là một mã chuẩn ảnh hoặc bằng mã lượt |
| Bộ đầu ra được tham chiếu | Nhóm dữ liệu đầu ra nào được nguồn thông báo? | `BO-I31` | Cổng đã nhận tham chiếu là liên kết đã được xác nhận |
| Tài liệu kết quả | Bản phát hành nào đang được quản lý? | `KQ-I31/v1` | Có phiên bản mới là có lần dịch vụ mới |
| Dòng phí, khoản thu, khoản hoàn | Nghĩa vụ và dòng tiền nào đã được ghi nhận? | `PG-I31`, `THU-I03`, `HT-I33` | Số bộ đầu ra hoặc số bản tin là căn cứ tăng phí |

“Mã ca” trong bài là khái niệm thiết kế nghiệp vụ của cơ sở giả lập. Khi khảo sát hệ thống thật, BA phải hỏi từng bên đang dùng từ này cho **một yêu cầu, một lần phục vụ, một mục công việc hay một nhóm đầu ra**. Hai màn hình cùng ghi “mã ca” có thể đang nói đến hai đối tượng khác nhau.

### 2.2. Phân biệt mã nghiệp vụ nội bộ với định danh kỹ thuật

Một mã do hệ thống điều phối cấp và một định danh bộ dữ liệu do hệ thống ảnh cấp có thể cùng xuất hiện trên biên bản đối soát. Không nên thay một mã bằng mã còn lại chỉ vì thường thấy chúng đi đôi.

Trong FHIR R4, `ImagingStudy` biểu diễn thông tin của một bộ dữ liệu hình ảnh và có các tham chiếu như chủ thể, lượt và yêu cầu được đáp ứng. Bản thân tài nguyên đó không chứa toàn bộ tệp ảnh. Bài chỉ tham khảo sự tách biệt giữa **thông tin mô tả**, **tham chiếu** và **nội dung được lưu ở nơi khác**; không thiết kế truy xuất hoặc xử lý ảnh. [HL7 FHIR R4: ImagingStudy](https://hl7.org/fhir/R4/imagingstudy.html).

Khi mô hình cần một mã ca nội bộ và một định danh đầu ra, hãy giữ cả hai cùng quan hệ được xác nhận. Không gọi `CA-I31` là một định danh chuẩn chỉ từ hình thức chuỗi. Mã minh họa trong bài không có giá trị dùng trên hệ thống thực.

## 3. Hợp đồng định danh phải có trước bảng ánh xạ

### 3.1. Cấu trúc nhận diện một mã

Một giá trị như `031` không tự nói rõ nó là mã người, mã yêu cầu hay mã ca. Bộ tham chiếu tối thiểu nên diễn đạt được:

| Thành phần | Mục đích | Ví dụ giả lập |
|---|---|---|
| Loại đối tượng | Không tìm mã ca trong bảng mã lượt | `case`, `encounter`, `output-set` |
| Nguồn cấp/không gian mã | Phân biệt hai hệ thống cùng dùng chuỗi `031` | `RIS-A`, `HIS-A`, `IDX-A` |
| Phạm vi tổ chức | Không ghép mã ở chi nhánh khác ngoài hợp đồng | `CS-I03` |
| Giá trị mã | Nhận diện ổn định trong không gian đã nêu | `CA-I31` |
| Phiên bản khi cần ghim | Biết quyết định dựa trên nội dung nào | `CA-I31/v2` |
| Khoảng hiệu lực ánh xạ | Biết quan hệ có hiệu lực tại thời điểm nào | Từ sự kiện đã được duyệt |

Không phải mọi hệ thống nguồn đều hỗ trợ version giống nhau. Nếu nguồn chỉ cung cấp số lần cập nhật hoặc dấu thời gian, BA phải ghi rõ mức bằng chứng sẵn có và cách phát hiện bản cũ; không tự đặt một hậu tố `/v2` rồi coi đó là bằng chứng từ nguồn.

### 3.2. Những cách ghép thuận tiện nhưng không đủ căn cứ

- **Họ tên và ngày sinh:** có thể dùng để mở việc xác minh hành chính theo chính sách, không đủ để tự xác nhận cùng hồ sơ.
- **Cùng ngày:** hai lượt trong cùng ngày vẫn cần mã riêng và căn cứ quan hệ.
- **Thời gian gần nhất:** bản tin đến muộn có thể bị gắn vào lượt mới hơn nhưng không liên quan.
- **Cùng mã dịch vụ:** có thể là hai yêu cầu độc lập đã được cho phép; không phải bằng chứng một bản ghi trùng.
- **Cùng mã ca dạng số:** thiếu nguồn cấp có thể làm va chạm hai không gian mã.
- **Lượt chưa đóng:** trạng thái mở không cấp quyền nhận mọi đầu ra của cùng người.

Một khóa không tìm thấy phải trở thành một ngoại lệ có chủ, không phải lý do để đổi mã trên bản tin cho vừa với dữ liệu đang có.

### 3.3. Bảng ánh xạ không chỉ có hai cột

| Trường | Ý nghĩa nghiệp vụ |
|---|---|
| Mã ánh xạ và phiên bản | Nhận diện một kết luận liên kết và các lần đính chính |
| Hai đầu tham chiếu | Đủ loại mã, nguồn, phạm vi, giá trị và phiên bản nguồn |
| Loại quan hệ | Thuộc lượt, đáp ứng yêu cầu, mô tả đầu ra hay thay thế liên kết |
| Trạng thái | Đề xuất, chờ xác minh, đã xác nhận, được thay thế, ghi nhận nhầm |
| Căn cứ | Nguồn quyết định, biên bản hoặc thông điệp có quyền |
| Người đề nghị/duyệt | Tách nhập dữ liệu khỏi quyền xác nhận |
| Hiệu lực nghiệp vụ | Quan hệ có hiệu lực từ khi nào theo căn cứ |
| Giờ hệ thống biết | Khi nào mỗi hệ thống tiếp nhận được kết luận |
| Liên kết trước/sau | Giữ phiên bản sai, lý do sửa và kết luận thay thế |
| Phạm vi bị ảnh hưởng | Bảng danh sách, chỉ mục, tài liệu, quyền và báo cáo nào cần kiểm lại |

Hai mốc “hiệu lực nghiệp vụ” và “hệ thống đã biết” phục vụ hai câu hỏi khác nhau. Không sửa một báo cáo cũ thành như thể nó đã biết kết luận được ban hành sau thời điểm chốt.

## 4. Quan hệ giữa lượt, chỉ định, ca và bộ đầu ra

### 4.1. Công bố chính sách của ca học tập, không áp đặt một-một

Ca giả lập của bài sử dụng các quy tắc sau:

1. Mỗi yêu cầu dịch vụ có một lượt nguồn đã được xác nhận tại phiên bản đang xét.
2. Một yêu cầu có thể có nhiều ca vận hành nếu có căn cứ tách phạm vi. Trong ca chính, mỗi yêu cầu đang hiệu lực chỉ có một ca.
3. Một ca chỉ có một lượt nguồn có hiệu lực trong mô hình này. Đề nghị chuyển liên kết phải qua xác minh, không tạo hai quan hệ hiện hành cạnh tranh.
4. Mỗi bộ đầu ra trong ca chính thuộc một ca có hiệu lực. Lịch sử đề xuất sai vẫn được giữ nhưng không được tính như quan hệ hiện hành thứ hai.
5. Tài liệu kết quả có định danh và phiên bản riêng; có thể tham chiếu nhiều đối tượng theo thiết kế được duyệt, nhưng không được gộp nghĩa vụ chỉ từ số tham chiếu.

Đây là quy tắc mô phỏng để kiểm chứng. Nếu hệ thống thật cho phép một bộ dữ liệu đáp ứng nhiều yêu cầu hoặc có cách nhóm khác, BA cần một quan hệ phạm vi rõ ràng và xác minh cardinality của chuẩn/tích hợp đang dùng. Không lấy số trường trên một màn hình để kết luận về mọi triển khai.

FHIR R4 tách yêu cầu dịch vụ khỏi hoạt động và đầu ra, vì vậy bài dùng `ServiceRequest` như tài liệu đối chiếu về ranh giới **yêu cầu** chứ không coi trạng thái yêu cầu là chứng cứ duy nhất của kết quả. [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html).

### 4.2. Một đường truy vết hợp lệ cần trả lời gì?

Với `BO-I32`, người dùng được phép phải lần được:

- Nguồn nào cấp `BO-I32`, bản mô tả nào đang được dùng?
- `BO-I32` tham chiếu `CA-I32` theo ánh xạ nào, ai xác nhận?
- Ca đó đáp ứng `CD-I32` ở phạm vi nào?
- Chỉ định thuộc `LK-I32` của hồ sơ đã được xác minh nào?
- Có lịch hoặc công việc nào liên quan nhưng không có quyền quyết định liên kết?
- Tài liệu hiện hành nào tham chiếu bộ đầu ra, tài liệu nào đã được thay?
- Những vai trò nào được xem từng lớp siêu dữ liệu hoặc mở nội dung ở hệ thống được phép?

Trong bài chỉ xét quyền và tham chiếu; không mở nội dung. Quyền biết một ca tồn tại cũng không nhất thiết cho phép biết mọi siêu dữ liệu của bộ đầu ra.

## 5. Tách các trục trạng thái

Một ô “đã có ảnh” có thể che ít nhất năm trạng thái độc lập:

| Trục | Các trạng thái minh họa | Điều không được suy ra |
|---|---|---|
| Tiếp nhận thông điệp | Đã nhận, lỗi cấu trúc, nhận lặp, cùng khóa khác nội dung | Đã nhận không có nghĩa đúng liên kết |
| Định danh và liên kết | Chưa đối chiếu, đang tranh chấp, đã xác nhận, được đính chính | Hợp lệ định dạng không có nghĩa đúng lượt |
| Tiến độ ca/công việc | Chờ nhận, đang theo dõi, nguồn xác nhận hoàn thành | Nguồn xác nhận không tự mở quyền cho mọi người |
| Tài liệu và quyền phát hành | Bản nháp, hiện hành, được thay thế, chưa đủ quyền công bố | Bản v2 không tự làm mất lịch sử v1 |
| Tài chính | Chưa đủ căn cứ, có nghĩa vụ, đã thu một phần, chờ hoàn, đã hoàn | Trạng thái tài liệu không chứng minh dòng tiền |

Các nhãn này là thiết kế nội bộ giả lập, không phải bảng mã bắt buộc của FHIR. Khi tích hợp, phải giữ cả trạng thái nguồn và trạng thái đối soát cục bộ, cùng quy tắc ánh xạ được quản lý phiên bản.

FHIR R4 cũng phân biệt lịch hẹn với lượt thực tế trong `Encounter`; bài chỉ dùng sự phân biệt ấy để tránh lấy mã lịch thay mã lượt. Quy tắc gộp/tách lượt cụ thể vẫn phụ thuộc phạm vi nghiệp vụ được cơ sở xác định. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html).

## 6. Luồng xác nhận liên kết từ đầu đến cuối

```mermaid
flowchart TD
    A["Nhận bản mô tả đầu ra và giữ bản nguồn"] --> B["Đối chiếu nguồn cấp và khóa thông điệp"]
    B --> C{"Khóa thông điệp đã được nhận?"}
    C -- Cùng nội dung --> D["Gắn lần nhận vào hồ sơ cũ"]
    C -- Khác nội dung --> E["Mở ngoại lệ có chủ"]
    C -- Chưa có --> F["Đối chiếu hồ sơ lượt yêu cầu và ca"]
    F --> G{"Quan hệ đã đủ căn cứ?"}
    G -- Chưa --> E
    G -- Đủ --> H["Kiểm quyền và phiên bản hiện hành"]
    H --> I{"Quyền và phiên bản còn hợp lệ?"}
    I -- Không --> E
    I -- Có --> J["Lưu ánh xạ có căn cứ và hiệu lực"]
    J --> K["Kiểm lại tài liệu chỉ mục và phạm vi quyền"]
    K --> L{"Các nơi sử dụng đã đọc lại đúng?"}
    L -- Chưa --> M["Giữ việc theo dõi và thông tin thiếu"]
    L -- Đủ --> N["Đóng đúng phạm vi đối soát"]
    E --> M
```

Sơ đồ chỉ mô tả xử lý bản ghi hành chính. Nhánh ngoại lệ không phải chỉ thị dừng một hoạt động chăm sóc; quyết định thực tế ngoài phạm vi phải do người có thẩm quyền và quy trình tương ứng quản lý.

### 6.1. Giữ nguồn trước khi dựng góc nhìn hiện hành

Thông điệp đến từ nguồn được lưu bằng mã tương quan cùng thời điểm nhận. Nếu có bất đồng, hệ thống không sửa bản nguồn cho khớp rồi xóa cảnh báo. Góc nhìn hiện hành có thể chưa công bố liên kết cho người dùng thông thường, trong khi người xử lý được phép vẫn nhìn thấy hồ sơ ngoại lệ và tham chiếu tối thiểu.

### 6.2. Đối chiếu cả chuỗi, không chỉ kiểm tra mã tồn tại

Giả sử `LK-I31`, `CD-I32` và `CA-I32` đều tồn tại. Điều đó chưa đủ: `CD-I32` có thể thuộc `LK-I32`, không phải `LK-I31`. Một bộ kiểm tra chỉ hỏi “có mã này không?” sẽ bỏ lọt lỗi quan hệ.

Cần đối chiếu đồng thời: chủ thể qua ánh xạ định danh hợp lệ, lượt nguồn, yêu cầu, ca, phạm vi tổ chức, phiên bản và căn cứ tiếp nhận. Các quan hệ chưa được xác nhận được đưa vào hồ sơ bất đồng, không được dùng như điều đã đúng.

### 6.3. Đóng theo kết quả đã đọc lại

Một thông báo “cập nhật thành công” ở nơi sửa không chứng minh nơi sử dụng đã thôi hiển thị liên kết sai. Tiêu chí đóng gồm: nguồn có căn cứ đúng, bản hiện hành đọc lại đúng, lịch sử giữ được và mọi nơi cần xác nhận trong phạm vi đã có phản hồi. Những phần ngoài phạm vi hoặc chưa rõ phải tiếp tục có người theo dõi, không được che bằng một nút đóng toàn bộ.

## 7. Phân quyền và trách nhiệm sửa sai

| Vai trò giả lập | Được làm | Không được tự làm |
|---|---|---|
| Tiếp nhận | Báo mã lượt/lịch/hồ sơ nghi sai, cung cấp bằng chứng hành chính | Đổi chủ thể của bộ đầu ra hoặc sửa tài liệu đã phát hành |
| Điều phối hình ảnh | Kiểm tra mã ca, phạm vi được giao, mở và theo dõi ngoại lệ | Đọc nội dung vượt quyền, xác nhận thay nguồn không sở hữu |
| Quản trị định danh | Xác minh quan hệ giữa các mã hồ sơ theo thẩm quyền | Suy quyết định gộp hồ sơ thành quyền chuyển ảnh hoặc tiền |
| Chủ nguồn dữ liệu ca/đầu ra | Cung cấp, đề nghị hoặc sửa tham chiếu thuộc phạm vi được giao | Đổi liên kết tài khoản viện phí chỉ để hết chênh |
| Người duyệt liên kết | Phê duyệt quan hệ hoặc đính chính trên đúng phiên bản và căn cứ | Duyệt một bản đã thay đổi mà không rà lại |
| Quản trị tích hợp | Ghi nhận truyền lại, hỗ trợ đối soát nguồn/đích theo quyền | Tự kết luận người bệnh hay ca đúng chỉ từ nội dung bản tin |
| Viện phí | Đối soát nghĩa vụ, dòng phí và tiền trên chứng từ được phép | Thu hoặc hoàn vì có thêm bản ảnh/bản kết quả |
| Quản lý an toàn thông tin | Rà phạm vi truy cập, sự kiện công bố sai và bằng chứng hạn chế | Coi khóa một liên kết là đã thu hồi mọi bản sao đã có |

Quyền cần gắn với **hành động + loại dữ liệu + phạm vi tổ chức + thời hạn + phiên bản**, không chỉ một nhãn “quản trị”. Nếu người xử lý hết quyền giữa lúc mở hồ sơ và lúc xác nhận, quyết định phải được kiểm lại tại mốc có hiệu lực. Công việc không được mất chủ chỉ vì người dùng cũ không còn được xem toàn bộ dữ liệu.

## 8. Đính chính liên kết không phải ghi đè quá khứ

### 8.1. Ba thao tác khác nhau

1. **Sửa dữ liệu mô tả:** nguồn cập nhật thông tin hành chính không làm thay phạm vi hoặc chủ thể. Vẫn cần bản trước/sau và quyền.
2. **Đính chính quan hệ:** kết luận cũ gắn sai lượt hoặc chỉ định. Cần căn cứ, phê duyệt và phiên bản ánh xạ thay thế, cùng danh sách nơi bị ảnh hưởng.
3. **Tạo hoạt động mới:** chỉ khi có nguồn có thẩm quyền xác nhận một phạm vi/lần hoạt động khác. Không được tạo chỉ để hợp thức hóa một mã sai.

Ca học tập chỉ thực hiện loại hai trên bản ghi giả lập. Không có thao tác chỉnh sửa tệp ảnh, thiết bị hoặc nội dung chuyên môn.

### 8.2. Chuỗi bằng chứng của một đính chính

Một hồ sơ như `DC-LK-I32` nên giữ:

- Tham chiếu thông điệp và ánh xạ bị tranh chấp.
- Căn cứ thể hiện `CD-I32` và `CA-I32` thuộc `LK-I32` ở phiên bản nào.
- Người đề nghị, người phê duyệt và phạm vi quyền của từng người.
- Kết luận cũ, kết luận mới, lý do và thời điểm hiệu lực.
- Bản nguồn được cập nhật hoặc chứng từ nguồn xác nhận; không chỉ ghi một chú thích ở báo cáo.
- Danh sách chỉ mục/tài liệu/quyền đang dùng quan hệ cũ.
- Phản hồi từng nơi sau cập nhật và bằng chứng đọc lại.
- Phần tiền có cần mở việc riêng hay không, cùng kết luận rõ “không có hoạt động mới” khi đúng dữ kiện.

Nếu một tài liệu đã tham chiếu sai quan hệ, người có quyền phát hành tài liệu phải xử lý bản sửa theo quy trình. Điều phối không sửa nội dung hoặc xóa tài liệu giúp bên phát hành. Nếu bản sao đã ra ngoài phạm vi hệ thống quản lý, hồ sơ phải nêu điều đã chặn được, điều chưa biết và đầu mối xử lý được phép; không nói đã thu hồi hoàn toàn chỉ từ việc đổi liên kết trên màn hình.

## 9. Sản phẩm mẫu: cùng hồ sơ, hai lượt trong một ngày

### 9.1. Bộ dữ kiện đóng

Cơ sở giả lập `CS-I03` theo dõi hồ sơ `HS-I03`. Hai lượt nguồn đã được xác nhận là `LK-I31` và `LK-I32`, cùng một ngày D nhưng không được gộp. Tất cả mốc dùng UTC+07:00. Các dịch vụ X/Y/Z chỉ là mã trừu tượng, không mang nội dung chuyên môn.

| Đối tượng | Lượt nguồn đúng | Quan hệ được nguồn có quyền xác nhận |
|---|---|---|
| `LH-I31` | `LK-I31` | Lịch hẹn nguồn của lượt thứ nhất |
| `LH-I32` | `LK-I32` | Lịch hẹn nguồn của lượt thứ hai |
| `CD-I31`, dịch vụ X | `LK-I31` | Đáp ứng qua `CA-I31`, bộ đầu ra tham chiếu `BO-I31` |
| `CD-I32`, dịch vụ Y | `LK-I32` | Đáp ứng qua `CA-I32`, bộ đầu ra tham chiếu `BO-I32` |
| `CD-I33`, dịch vụ Z | `LK-I31` | Hủy trước thực hiện đã được phê duyệt riêng; không có ca hoặc bộ đầu ra |
| `KQ-I31/v1` | `LK-I31` | Tài liệu hiện hành tham chiếu `BO-I31` |
| `KQ-I32/v1`, sau đó `v2` | `LK-I32` | Hai phiên bản cùng tài liệu, bản đầu cần đính chính liên kết |

Chủ nguồn xác nhận X/Y đã có hoạt động hợp lệ, Z chưa thực hiện. Đây là dữ kiện đầu vào, không phải kết luận từ việc đọc ảnh. Ca không mở nội dung của `BO-I31`, `BO-I32` hoặc tài liệu.

### 9.2. Sự cố quan hệ

Bản mô tả `BO-I32/v1` tham chiếu đúng `CD-I32` và `CA-I32` nhưng lại ghi `LK-I31`. Hệ thống nhận bản tin không được chọn một trong hai lượt chỉ vì mã nào vừa được cập nhật gần nhất. Bộ đối chiếu phát hiện rằng chuỗi từ yêu cầu dẫn tới `LK-I32`, còn trường lượt trong bản mô tả dẫn tới `LK-I31`.

Cùng lúc, một bản chiếu cũ đã đề xuất quan hệ sai và bản nháp liên kết của `KQ-I32/v1` mang tham chiếu ấy. Trong giả định của ca, tài liệu này chưa được công bố cho người dùng thông thường; người có quyền xử lý có thể tra lịch sử. Nếu triển khai gặp trường hợp đã công bố, phải mở nhánh rà phạm vi ảnh hưởng riêng, không dùng giả định “chưa công bố” để bỏ qua.

### 9.3. Bốn lần nhận, ba thông điệp

| Mốc HIS nhận | Mã thông điệp | Nội dung mô tả | Kết luận được phép |
|---|---|---|---|
| 09:00 | `MSG-I31` | `BO-I31/v1` đúng `CD-I31/CA-I31/LK-I31` | Đủ căn cứ đối soát liên kết thứ nhất theo quyền |
| 09:05 | `MSG-I32` | `BO-I32/v1`, trường lượt mâu thuẫn | Giữ bản nguồn, mở `DC-LK-I32`, chưa công bố liên kết thứ hai |
| 09:07 | `MSG-I32` gửi lại cùng nội dung | Cùng khóa nguồn và cùng nội dung | Một lần nhận lặp; không thêm bộ đầu ra, hồ sơ ngoại lệ hoặc phí |
| 09:20 | `MSG-I32-CORR` | `BO-I32/v2`, nguồn xác nhận lượt đúng `LK-I32` | Bản sửa có mã quan hệ thay thế, chờ kiểm phiên bản/quyền và xác nhận lại |

Một thông điệp mới không nhất thiết là một bộ đầu ra mới. `MSG-I32-CORR` tạo phiên bản mô tả tiếp theo của `BO-I32`; không tạo `BO-I33` để che lỗi. Hai phiên bản mô tả của `BO-I32` cũng không chứng minh có hai hoạt động dịch vụ.

### 9.4. Trình tự giải quyết có người chịu trách nhiệm

1. Điều phối mở `DC-LK-I32`, giữ tham chiếu bản mâu thuẫn và giao chủ nội bộ `DP-I03`.
2. Chủ nguồn ca cung cấp căn cứ `XN-I32/v1`: `CD-I32` thuộc `LK-I32`, `CA-I32` đáp ứng yêu cầu đó. Vai trò xác minh không mở hoặc diễn giải nội dung ảnh.
3. Người có quyền duyệt `QD-LK-I32/v1` trên đúng phiên bản căn cứ. Bản nguồn sau đính chính là `BO-I32/v2`; bản v1 còn tra được.
4. Sổ ánh xạ lưu `MAP-I32/v2` thay kết luận sai của `MAP-I32/v1`. Quan hệ v1 được đánh dấu không còn hiện hành, không bị xóa.
5. Bên sở hữu tài liệu tạo `KQ-I32/v2` sửa tham chiếu hành chính, giữ `KQ-I32/v1` và lý do. Không có lần hoạt động mới hoặc kết luận chuyên môn mới trong giả định.
6. Chỉ mục đích cập nhật theo quyền; danh sách của `LK-I31` thôi trình bày `BO-I32` như đầu ra hiện hành của lượt đó. Lịch sử sai vẫn chỉ hiện cho vai trò được phép xử lý.
7. Tại 09:25, đọc lại `LK-I32 → CD-I32 → CA-I32 → BO-I32/v2 → KQ-I32/v2`; kiểm chiều ngược từ bộ đầu ra về lượt và chủ thể.
8. Ghi bằng chứng phản hồi từ nơi sử dụng trong phạm vi. `DP-I03` chỉ đóng lệch liên kết khi các điều kiện đã đủ; phần tài chính về Z được theo dõi riêng.

### 9.5. Bảng kết luận và số đếm đúng

| Phạm vi | Kết luận cuối ca | Không được đếm hoặc công bố sai |
|---|---|---|
| Hồ sơ/lượt | Một hồ sơ đã xác nhận, hai lượt riêng | Không gộp lượt vì cùng ngày |
| Yêu cầu | Ba mã lịch sử: X/Y hiệu lực, Z hủy | Không xóa Z để báo chỉ có hai mã |
| Ca | Hai ca X/Y | Không tạo ca mới chỉ từ bản đính chính |
| Bộ đầu ra | Hai định danh `BO-I31`, `BO-I32` | Không đếm v1/v2 thành ba bộ |
| Mô tả bộ đầu ra | Ba phiên bản lịch sử, hai bản mô tả hiện hành | Bản sai không bị xóa nhưng không dùng như bản hiện hành |
| Tài liệu kết quả | Hai định danh, ba phiên bản, hai bản hiện hành | Không gọi ba phiên bản là ba lần dịch vụ |
| Truyền nhận | Bốn lần nhận, ba mã thông điệp | Không lấy bốn lần nhận làm bốn hoạt động |
| Ánh xạ hiện hành | Hai liên kết bộ đầu ra–ca hợp lệ, về đúng hai lượt | Bản ánh xạ sai là lịch sử, không cạnh tranh hiệu lực |

Các mẫu số này phục vụ các báo cáo khác nhau. Một bảng kiểm nguồn có thể hiển thị mọi phiên bản; bảng điều phối thông thường chỉ hiển thị trạng thái hiện hành theo quyền. Không dùng thao tác “ẩn dòng trùng” sau khi nối bảng để sửa một mô hình đếm sai.

### 9.6. Bộ bàn giao hành chính hoàn chỉnh

Sản phẩm bàn giao `BB-I03/v1`, chốt đối soát liên kết 09:25, gồm bảng kết luận, tham chiếu bằng chứng và các phép kiểm sau. Đây là mẫu ghi nhận dữ liệu, không phải giấy phép truy cập nội dung ảnh. Mỗi nơi sử dụng chỉ nhận phần tối thiểu theo quyền.

| Hạng mục đầu ra | Giá trị bàn giao tại 09:25 | Căn cứ / điều kiện đóng |
|---|---|---|
| Chuỗi hiện hành thứ nhất | `HS-I03 → LK-I31 → CD-I31 → CA-I31 → BO-I31/v1 → KQ-I31/v1` | Đối chiếu nguồn đã xác nhận; các mã mang nguồn cấp và phạm vi `CS-I03` |
| Chuỗi hiện hành thứ hai | `HS-I03 → LK-I32 → CD-I32 → CA-I32 → BO-I32/v2 → KQ-I32/v2` | `XN-I32/v1`, `QD-LK-I32/v1`, `MAP-I32/v2` và kết quả kiểm hai chiều |
| Lịch sử không còn hiện hành | `BO-I32/v1`, `MAP-I32/v1`, `KQ-I32/v1` còn được tham chiếu theo quyền | Có lý do thay thế, liên hệ bản thay và thời điểm; không xóa vết sai |
| Phạm vi hiển thị | Người chỉ có quyền `LK-I31` không thấy tham chiếu `BO-I32` như đầu ra của lượt mình | Kiểm vai trò ở nơi sử dụng, không chỉ kiểm đường dẫn hay chỉ mục trung tâm |
| Tổng kiểm soát | 2 lượt, 2 ca, 2 bộ đầu ra; 3 phiên bản mô tả; 2 tài liệu / 3 phiên bản; 4 lần nhận / 3 thông điệp | Lần nhận lặp không tạo đối tượng hoặc hồ sơ ngoại lệ mới |
| Việc tiền còn theo dõi riêng | Phí ròng 1.000.000; đang giữ 620.000; phải thu BH 500.000; phải hoàn NB 120.000 | Chưa có xác nhận chi lúc 09:25; chủ tài chính tiếp tục theo dõi `HT-I33` |

`DP-I03` ký nhận kết luận đóng **lệch liên kết** sau khi có phản hồi đọc lại từ các nơi bị ảnh hưởng trong phạm vi; không đóng thay khoản hoàn chưa thực hiện. Khi nguồn xác nhận `HT-I33` thành công 09:40, bộ phận tiền tạo ảnh chụp tài chính kế tiếp với tiền thuần 500.000 và phải thu BH 500.000. Không gán bằng chứng 09:40 vào hiểu biết của đợt 09:25.

**Bốn lựa chọn thiết kế và lý do:**

1. **Giữ định danh ổn định cùng nguồn cấp và quan hệ:** một giá trị mã đơn lẻ có thể trùng giữa nguồn; kiểm cả đường yêu cầu–ca–lượt phát hiện sai quan hệ dù từng mã có tồn tại.
2. **Tách ba chuỗi phiên bản mô tả, ánh xạ và tài liệu:** sửa một lớp không chứng minh hai lớp còn lại đã sửa. Bảng bàn giao ghim căn cứ đã duyệt và bằng chứng phản ánh ở từng lớp.
3. **Kiểm quyền tại nơi sử dụng:** đổi quan hệ sang lượt đúng có thể thay đổi người được thấy tham chiếu. Chỉ mục trung tâm đúng chưa đủ nếu bản chiếu giữ dữ liệu cũ hoặc quyền áp theo lượt sai.
4. **Chốt mẫu số và tiền theo từng mốc:** lần nhận, phiên bản và hoạt động là các hạt khác nhau; tách sổ tiền giúp không nhân phí khi nối lịch sử và không coi khoản hoàn mới duyệt là đã chi.

| Mã kiểm | Given — dữ kiện | When — thao tác hành chính | Then — kết quả đạt |
|---|---|---|---|
| SP-01 | `MSG-I32` đã nhận, mở `DC-LK-I32` | Nhận lại cùng nguồn, khóa và nội dung lúc 09:07 | Ghi thêm lần nhận vào dấu vết; vẫn một hồ sơ bất đồng, một `BO-I32`; không thêm phí |
| SP-02 | Có `BO-I32/v2`, `QD-LK-I32/v1` và quyền hợp lệ | Cập nhật `MAP-I32/v2`, `KQ-I32/v2` rồi đọc lại các nơi bị ảnh hưởng | Chuỗi hai chiều về `LK-I32` khớp; v1 còn lịch sử; chỉ đóng liên kết khi có bằng chứng đích |
| SP-03 | Người dùng chỉ được xem `LK-I31` | Mở danh sách đầu ra hiện hành của lượt đó sau sửa | Chỉ thấy đầu ra được phép của lượt mình; không lộ mã, bản sửa hoặc lý do hạn chế của `LK-I32` |
| SP-04 | Đợt 09:25 chưa biết xác nhận hoàn 09:40 | Đọc lại báo cáo lịch sử và lập đợt sau xác nhận | Đợt cũ giữ phải hoàn 120.000; đợt mới thể hiện hoàn thành, có thời điểm và căn cứ riêng |
| SP-05 | `HT-I33` thành công đã được ghi đúng một lần | Nguồn gửi lại cùng xác nhận thành công | Tiền thuần vẫn 500.000; BH còn phải thu 500.000; không hoàn NB thêm lần nữa |

**Nhánh biên độc lập để kiểm thiết kế:** nếu trước lúc duyệt nguồn đã phát hành v3 thay đổi quan hệ cần xác minh, hoặc quyền người duyệt không còn hiệu lực theo chính sách, không lấy quyết định cũ gắn sang dữ liệu mới. Giữ việc mở, giao `DP-I03` phối hợp chủ nguồn/người duyệt để kiểm lại căn cứ và phạm vi; chỉ sử dụng quyết định phù hợp phiên bản được xét. Không tự xóa kết luận v2 vốn hợp lệ ở thời điểm trước, không cộng dữ kiện nhánh giả định vào số đếm của ca chính và không tạo phí chỉ vì cần xác minh lại.

## 10. Viện phí: sửa liên kết không tự tạo hoặc xóa nghĩa vụ

### 10.1. Dữ kiện tài chính độc lập của ca

Tài khoản của từng lượt được giữ theo dữ liệu nguồn. Chính sách giả lập cho phép hủy toàn bộ Z trước thực hiện, không phí hủy. Phần BH của X/Y đã được bên chi trả xác nhận trong ca, không phải phản hồi quyền lợi dự kiến. Chưa có khoản thu nào khác, phí giao dịch hay thuế bổ sung.

| Dòng | Phí gốc | NB chịu trước hủy | BH chịu trước hủy | NB đã nộp | BH đã trả |
|---|---:|---:|---:|---:|---:|
| X, `CD-I31` | 600.000 | 240.000 | 360.000 | 240.000 | 100.000 |
| Y, `CD-I32` | 400.000 | 160.000 | 240.000 | 160.000 | 0 |
| Z, `CD-I33` | 300.000 | 120.000 | 180.000 | 120.000 | 0 |
| **Tổng trước điều chỉnh** | **1.300.000** | **520.000** | **780.000** | **520.000** | **100.000** |

Đính chính quan hệ `BO-I32` không chuyển dòng Y thành một dịch vụ mới của lượt thứ nhất. Dòng Y vốn được ghi đúng tài khoản `LK-I32`; trong ca không có yêu cầu chuyển tiền giữa tài khoản. Nếu thực tế dòng phí cũng sai tài khoản, phải mở hồ sơ tài chính có thẩm quyền riêng thay vì cho luồng sửa chỉ mục tự viết lại sổ tiền.

### 10.2. Hủy Z và hoàn NB là hai bằng chứng riêng

- Quyết định hủy `QD-HUY-I33` và xác nhận chưa thực hiện cho phép viện phí ghi điều chỉnh `DC-I33 = -300.000` tham chiếu phí gốc Z.
- Nghĩa vụ NB giảm 120.000, nghĩa vụ BH giảm 180.000. Vì BH chưa trả phần Z, không có tiền hoàn BH trong ca.
- Tài chính duyệt hoàn NB 120.000 theo khoản thu gốc và người có quyền nhận. Mới duyệt không có nghĩa tiền đã chi.
- Chỉ khi `HT-I33` được nguồn thanh toán xác nhận thành công tại 09:40 mới ghi tiền hoàn thực tế. Phản hồi lặp không tạo giao dịch thứ hai.

Đây là một nhánh tài chính có căn cứ riêng đã cho sẵn, không phải hệ quả tự động của việc phát hiện liên kết ảnh sai.

| Mốc tài chính | Phí ròng | Tổng tiền ghi sổ đang giữ | Còn phải thu BH | Phải hoàn NB |
|---|---:|---:|---:|---:|
| Sau giảm phí, trước xác nhận hoàn | 1.000.000 | 620.000 | 500.000 | 120.000 |
| Sau hoàn NB 120.000 thành công | 1.000.000 | 500.000 | 500.000 | 0 |

Trước hoàn: **1.000.000 = 620.000 + 500.000 − 120.000**.

Sau hoàn: **1.000.000 = 500.000 + 500.000**. Trong 500.000 tiền thuần có 400.000 từ NB và 100.000 từ BH. BH còn thiếu 260.000 của X và 240.000 của Y. Không dùng 120.000 phải hoàn NB để bù phần BH còn nợ.

Tại ảnh chụp 09:25 đã khớp liên kết nhưng chưa có bằng chứng chi 09:40, chỉ được dùng hàng “trước xác nhận hoàn”. Sau 09:40 tạo ảnh chụp tài chính mới hoặc bổ sung lịch sử theo quy trình, không giả rằng báo cáo cũ đã biết giao dịch tương lai.

### 10.3. Kiểm soát nhân đôi khi nối dữ liệu

Một dòng Y có thể nối với hai phiên bản mô tả, hai phiên bản tài liệu và hai lần nhận bản tin. Nếu cộng tiền sau phép nối đó, một dòng phí có thể xuất hiện nhiều lần dù giá không thay đổi.

BA cần yêu cầu:

1. Công bố một dòng đại diện cho dòng phí, ca, bộ đầu ra, phiên bản hay lần nhận.
2. Tổng hợp sổ phí theo khóa dòng/sự kiện phí có hiệu lực trước khi nối với lịch sử.
3. Giữ bảng tham chiếu truy vết riêng cho các phiên bản và lần truyền.
4. So tổng tiền và số khóa độc lập trước/sau nối; không loại trùng bằng số tiền vì hai khoản hợp lệ có thể bằng nhau.
5. Không lập bút toán giảm cho đề xuất phí chưa được ghi sổ; nếu có dòng trùng đã ghi phải điều chỉnh tham chiếu dòng cụ thể bằng người có quyền.

## 11. Ngoại lệ phải có đường xử lý rõ ràng

| Ngoại lệ | Kết luận tạm thời | Người giữ việc và bằng chứng cần thêm |
|---|---|---|
| Thiếu nguồn cấp mã ca | Chưa đủ căn cứ ánh xạ | Chủ nguồn xác nhận namespace/phạm vi, không đoán theo mẫu chuỗi |
| Cùng giá trị mã ở hai cơ sở | Hai tham chiếu khác nhau cho tới khi có ánh xạ được phép | Quản trị định danh hoặc chủ mã xác minh quan hệ cụ thể |
| Cùng thông điệp, cùng nội dung | Nhận lặp của bản ghi đã biết | Tích hợp lưu lần nhận, không tạo thêm ca/giá trị tài chính |
| Cùng khóa nhưng nội dung khác | Xung đột, chưa tự ghi đè | Chủ nguồn xác định phiên bản và thông điệp sửa hợp lệ |
| Hồ sơ nghi trùng nhưng chưa có quyết định | Chưa coi là cùng chủ thể | Quản trị định danh theo dõi; không tự chuyển đầu ra hoặc tiền |
| Lịch trùng nhưng chỉ một ca có căn cứ | Hai lịch không chứng minh hai ca | Điều phối kiểm chứng lịch/lượt; hủy lịch theo thẩm quyền riêng |
| Ca đúng nhưng lượt trong đầu ra sai | Lệch quan hệ, chưa công bố liên kết như đã đúng | Chủ nguồn + người duyệt liên kết giữ lịch sử và sửa đúng nguồn |
| Phiên bản nguồn đổi trong lúc duyệt | Bản duyệt cũ chưa đủ cho nội dung mới | Người duyệt rà lại bản hiện hành, không kế thừa phê duyệt mù |
| Nơi nguồn sửa xong, chỉ mục đích vẫn cũ | Chưa đóng toàn bộ đối soát | Chủ tích hợp/đích đọc lại và xác nhận phản ánh đúng |
| Bản sao có thể đã được người khác tải | Chưa biết đã kiểm soát hết phạm vi ảnh hưởng | Quản lý dữ liệu/an toàn thông tin rà theo quy trình được duyệt |
| Lượt đã kết thúc nhưng công nợ còn | Không có mâu thuẫn chỉ từ hai trạng thái | Viện phí theo dõi khoản còn phải thu, không mở ca mới |
| Hoàn tiền không rõ kết quả | Chưa giảm tiền thực giữ theo sổ như đã thành công | Thu ngân đối soát giao dịch gốc, không phát lệnh khác mã để thử |

Không phải mọi ngoại lệ đều có cùng mức chặn. BA phải ghi rõ đang tạm ngăn **ghi liên kết, hiển thị, sửa, xuất hay tính phí tự động**; không dùng một từ “khóa” chung để suy ra mọi hoạt động thực tế đều bị dừng.

## 12. Báo cáo, ảnh chụp dữ liệu và dấu vết

### 12.1. Ba báo cáo khác nhau

| Báo cáo | Hạt dữ liệu | Thông tin nên thấy |
|---|---|---|
| Danh sách điều phối hiện hành | Ca/phần việc trong phạm vi được phép | Lượt, yêu cầu, ca, trạng thái đối soát, người theo dõi, mốc cập nhật |
| Sổ liên kết và đính chính | Một phiên bản quan hệ | Hai đầu nguồn, căn cứ, người duyệt, hiệu lực, phiên bản thay thế |
| Biên bản kiểm soát tài chính | Dòng phí hoặc tổng hợp từng bên | Nghĩa vụ, thu/hoàn đã xác nhận, khoản chờ, tài khoản nguồn |

Không mở toàn bộ nhật ký an ninh cho mọi người dùng để giải quyết nhu cầu theo dõi trạng thái. Có thể dựng báo cáo theo vai trò với dữ liệu tối thiểu, giữ nhật ký chi tiết trong phạm vi quản trị được phép.

### 12.2. Ba lớp bằng chứng bổ sung nhau

- **Sổ nghiệp vụ:** vì sao một ánh xạ được xác nhận hoặc được thay, ai chịu trách nhiệm và điều kiện đóng gì đã đạt.
- **Nguồn gốc phiên bản:** bản nào sinh từ nguồn nào, dựa vào quyết định nào, bản nào thay bản nào.
- **Nhật ký truy cập/thao tác:** ai đọc, xuất, đề nghị hoặc sửa, phạm vi nào, lúc nào, được chấp nhận hay từ chối.

FHIR R4 `Provenance` là nguồn tham khảo cho nguồn gốc và hoạt động tạo/sửa một phiên bản; `AuditEvent` tham khảo cho dấu vết sự kiện và truy cập. Chúng có phần giao nhau nhưng không thay được biên bản nghiệp vụ, quyền phê duyệt hoặc chứng từ tiền. [Provenance](https://hl7.org/fhir/R4/provenance.html), [AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

### 12.3. Ảnh chụp phải ghi mốc và điều chưa biết

Biên bản đối soát nên có: mã đợt/phiên bản, mốc nghiệp vụ, giờ lấy dữ liệu, nguồn đã lấy tới đâu, quy tắc đang dùng, người chốt, các ngoại lệ còn mở và phạm vi quyền của người đọc.

Một báo cáo chốt 09:10 có thể hợp lệ khi ghi “`BO-I32` đang mâu thuẫn”. Báo cáo 09:25 có thể ghi “đã khớp sau đính chính”. Không xóa báo cáo đầu để làm cho toàn bộ lịch sử trông như chưa từng sai. Nếu cần tái lập theo dữ liệu biết sau, phải ghi đó là một lần chạy lại với nguồn và mục đích mới.

## 13. Tiêu chí nghiệm thu theo hành vi có thể quan sát

| Mã | Đầu vào hoặc thao tác | Kết quả cần thấy |
|---|---|---|
| AC-01 | Một mã ca không có nguồn cấp, có hai ứng viên cùng chuỗi | Không tự ghép; tạo ngoại lệ có chủ, nêu dữ kiện thiếu |
| AC-02 | Cùng hồ sơ có hai lượt cùng ngày | Người dùng phân biệt được từng lượt; không mặc định chọn lượt gần nhất |
| AC-03 | `BO-I32/v1` chứa `CD-I32` nhưng ghi `LK-I31` | Phát hiện mâu thuẫn quan hệ, giữ bản nguồn và chưa công bố như liên kết hợp lệ |
| AC-04 | Nhận lại `MSG-I32` cùng nội dung | Bốn lần nhận nhưng vẫn ba thông điệp trong ca cuối; không thêm ca hoặc phí |
| AC-05 | Cùng khóa gửi lại nhưng thay lượt | Mở xung đột, không coi là retry an toàn và không ghi đè nội dung đã biết |
| AC-06 | Người chỉ có quyền xem đề nghị sửa ánh xạ | Từ chối sửa, có đường giao việc cho người có quyền và dấu vết thích hợp |
| AC-07 | Người duyệt xác nhận trên bản nguồn đã bị thay | Yêu cầu rà bản hiện hành trước khi có hiệu lực |
| AC-08 | Nguồn đính chính đúng, chỉ mục đích chưa cập nhật | Hồ sơ còn mở phần xác nhận đích; không báo đã đồng bộ toàn bộ |
| AC-09 | `MAP-I32/v2` và `KQ-I32/v2` có hiệu lực | Quan hệ hiện hành đúng `LK-I32`; lịch sử v1 và lý do thay còn tra theo quyền |
| AC-10 | Chạy báo cáo sau bản sửa tài liệu nhưng không có hoạt động mới | Hai tài liệu/ba phiên bản không biến thành ba lần dịch vụ hoặc phí mới |
| AC-11 | Duyệt hoàn Z nhưng chưa có chứng từ thành công | Phải hoàn NB 120.000; tiền ghi sổ giữ 620.000, phải thu BH500.000, chưa ghi đã hoàn |
| AC-12 | Hoàn Z thành công và nhận lại cùng xác nhận | Một lần chi 120.000, tiền thuần 500.000; lịch sử lần nhận lặp còn giữ |
| AC-13 | Người dùng chỉ được xem `LK-I31` | Không nhìn thấy đầu ra hiện hành của `LK-I32` chỉ do cùng hồ sơ hoặc do liên kết sai từng tồn tại |
| AC-14 | Báo cáo chốt 09:10 và chạy lại 09:25 | Hai phiên bản biên bản với nguồn/mốc đúng; không đưa bằng chứng 09:20 vào kết luận cũ |

Tiêu chí cần gắn với dữ liệu kiểm thử và bằng chứng readback, không chỉ xác nhận “nút lưu bấm được”. Việc sửa quan hệ ở một bảng nhưng không kiểm chiều ngược và quyền hiển thị vẫn chưa đủ nghiệm thu.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả nghiệp vụ | Cách làm rõ yêu cầu |
|---|---|---|
| Dùng mã lịch làm mã ca | Đổi lịch bị hiểu là hoạt động mới | Tách lịch, ca, phiên bản bố trí và căn cứ phát sinh ca |
| Ghép theo người và ngày | Đầu ra của hai lượt bị trộn | Dùng chuỗi tham chiếu đã xác nhận và ngoại lệ khi thiếu mã |
| Kiểm mỗi mã có tồn tại | Bỏ lọt ba mã đúng riêng lẻ nhưng sai quan hệ | Đối chiếu cả đường từ hồ sơ đến lượt/yêu cầu/ca/đầu ra |
| Đổi mã trên bản nguồn để hết cảnh báo | Mất bằng chứng vì sao đã sai | Giữ nguồn, thêm bản sửa và phiên bản ánh xạ có người duyệt |
| Coi bản tin mới là đầu ra mới | Đếm hoặc thu hai lần | Tách khóa thông điệp, định danh đối tượng và phiên bản |
| Gộp hồ sơ là tự chuyển mọi đầu ra | Vượt phạm vi quyết định định danh | Kiểm từng quan hệ, quyền và chứng từ bị ảnh hưởng |
| Chỉ sửa màn hình trung tâm | Hệ thống đích vẫn hiển thị sai | Danh mục nơi bị ảnh hưởng và xác nhận đọc lại từng nơi |
| Khóa đường dẫn là thu hồi hoàn toàn | Che phần bản sao chưa kiểm soát | Nêu khả năng thực thi, điều chưa biết và chủ việc rà soát |
| Cộng tiền sau khi nối lịch sử | Phí tăng theo số phiên bản/lần truyền | Tổng hợp sổ độc lập, giữ khóa và tổng kiểm soát |
| Hoàn đúng tiền nhưng sai người nhận | Sai nghĩa vụ dù tổng tiền khớp | Truy khoản thu gốc, người nộp và căn cứ người có quyền nhận |

## Bài thực hành

Các bài sau không cộng số với nhau hoặc với ca `CS-I03`. Chỉ sử dụng bảng mã, tham chiếu trừu tượng và tiền giả lập; không cần ảnh hoặc hồ sơ thật.

### Bài A — Cùng mã hiển thị ở hai nguồn

Nguồn `RIS-A` và `RIS-B` cùng gửi mã ca hiển thị `CA-050`. Cả hai cùng ngày D. `RIS-A:CA-050` thuộc `LK-A` và `CD-A`; `RIS-B:CA-050` thuộc `LK-B` và `CD-B`. Hai lượt đang gắn cùng một hồ sơ đã xác nhận nhưng là hai lượt riêng. Một bản tin `IDX-B:MSG-01` tham chiếu `RIS-B:CA-050`, thiếu trường lượt; nguồn chỉ định xác nhận `CD-B` thuộc `LK-B`. Người đọc chỉ có quyền xem `LK-A`.

Yêu cầu:

1. Lập khóa tham chiếu cần giữ và chỉ ra vì sao chuỗi `CA-050` riêng lẻ không đủ.
2. Nêu những đối chiếu và căn cứ còn phải kiểm trước khi xác nhận liên kết với `LK-B`.
3. Viết kết quả hiển thị được phép cho người đọc `LK-A`, không làm lộ dữ liệu của `LK-B`.
4. Nếu chưa đủ căn cứ, xác định công việc còn mở và người cần cung cấp bằng chứng.

### Bài B — Sửa liên kết nhưng bản đích còn cũ

Một bộ đầu ra trừu tượng `BO-B` được thông báo bằng `MSG-B1`, bản mô tả v1 tham chiếu nhầm `LK-B0`. Chủ nguồn ban hành v2 tham chiếu đúng `LK-B1`, có quyết định `QD-B/v1`. Người duyệt có quyền đối với `LK-B1`; hệ thống chỉ mục trung tâm đã cập nhật, nhưng bản chiếu ở quầy vẫn báo v1. Tài liệu `KQ-B/v1` chưa công bố, bộ phận phát hành đang tạo v2. Không có hoạt động dịch vụ mới và không thay giá.

Yêu cầu:

1. Lập danh sách đối tượng nào thay phiên bản, đối tượng nào không được tạo mới.
2. Chỉ ra ít nhất bốn bằng chứng phải có trước khi đóng hồ sơ lệch liên kết.
3. Viết một câu trạng thái trung thực khi nguồn đúng nhưng bản chiếu và tài liệu chưa hoàn tất.
4. Nêu vì sao không được thêm phí hoặc xóa v1 để làm báo cáo sạch.

### Bài C — Tiền không đi theo số phiên bản

Tài khoản giả lập có dịch vụ A giá 700.000, NB chịu 280.000 và BH chịu 420.000; dịch vụ B giá 200.000, NB chịu 80.000 và BH chịu 120.000. NB đã nộp đủ 360.000; BH mới trả 100.000 cho A. B được người có quyền xác nhận chưa thực hiện và hủy toàn bộ, không phí hủy. Điều chỉnh giảm đã ghi sổ. Hoàn NB 80.000 mới được duyệt, chưa có giao dịch chi thành công. Bản tài liệu của A có v1/v2 sửa liên kết, không có dịch vụ mới. Không có khoản tiền khác.

Yêu cầu:

1. Tính phí ròng, nghĩa vụ từng bên, tiền đang giữ, phải thu và phải hoàn trước chi.
2. Tính lại sau khi chi hoàn 80.000 thành công; nêu khoản BH nào không được hoàn bằng tiền vì chưa từng nhận.
3. Nếu thông báo thành công chi được gửi lại, bảng tiền có thay đổi lần hai không?
4. Nêu cách chứng minh v2 của tài liệu A không tạo thêm 700.000 nghĩa vụ.

### Bài D — Báo cáo theo đúng mốc

Đợt `DS-D/v1` chốt nghiệp vụ 10:00 và lấy dữ liệu 10:00, thấy `BO-D/v1` đang tranh chấp liên kết. Nguồn xác nhận `BO-D/v2` có hiệu lực nghiệp vụ 09:55, nhưng hệ thống báo cáo chỉ nhận lúc 10:08. Đợt `DS-D/v2` được yêu cầu chạy lại cùng mốc nghiệp vụ 10:00, lấy nguồn lúc 10:15. Không thay đổi giá hoặc số hoạt động. Nhật ký đợt cũ phải được giữ.

Yêu cầu:

1. Mô tả khác nhau giữa hiệu lực 09:55, thời điểm biết 10:08 và thời điểm lấy nguồn 10:15.
2. Lập hai dòng kết luận để không giả rằng đợt đầu đã thấy v2.
3. Liệt kê dữ liệu truy vết phải có nếu người kiểm tra hỏi vì sao hai đợt khác kết luận.
4. Viết hai tiêu chí nghiệm thu cho giữ lịch sử và không nhân phí khi chạy lại.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành A–D</summary>

### Đáp án Bài A

1. Giữ ít nhất loại đối tượng, nguồn cấp, phạm vi tổ chức đã kiểm chứng và giá trị mã: `case/RIS-A/CA-050` khác `case/RIS-B/CA-050`. Giữ cả khóa truyền `IDX-B:MSG-01` và tham chiếu gốc, không dùng mã truyền thay mã ca. Chuỗi `CA-050` riêng lẻ không chỉ ra không gian mã nào.
2. Bằng chứng `CD-B → LK-B` là một đoạn đường, chưa đủ tự ghép. Cần chủ nguồn xác nhận `RIS-B:CA-050` đáp ứng `CD-B`, đúng chủ thể, phạm vi và phiên bản/hiệu lực; xác minh bản tin thật sự tham chiếu ca đó và không xung đột nguồn có thẩm quyền. Sau đó kiểm quyền người xác minh, người duyệt và nơi sử dụng. Hai lượt cùng hồ sơ không thay các điều kiện này.
3. Trong danh sách `LK-A` không gắn hoặc hiển thị tham chiếu thuộc `LK-B`. Có thể trả thông báo chung theo chính sách, chẳng hạn “Không có mục đầu ra được phép hiển thị cho lượt này”; không nêu mã `LK-B`, ca của bên khác hoặc lý do hạn chế. Quyền đối với hồ sơ không mặc nhiên bao gồm mọi lượt.
4. Nếu thiếu căn cứ ca–yêu cầu hoặc phiên bản, giữ việc xác minh mở, giao điều phối nội bộ theo dõi. Chủ nguồn `RIS-B` cung cấp bằng chứng ca; chủ nguồn yêu cầu/lượt xác nhận quan hệ và hiệu lực; người có quyền mới duyệt. Không lấy ngày gần nhất hay người đọc `LK-A` để điền thay trường thiếu.

### Đáp án Bài B

1. Giữ định danh `BO-B`; bản mô tả v2 thay quan hệ v1. Ánh xạ và bản chiếu phải nhận phiên bản phù hợp; tài liệu giữ định danh `KQ-B`, v2 đính chính tham chiếu và vẫn lưu v1. Không tạo lượt, ca, bộ đầu ra hay dịch vụ mới chỉ vì sửa liên kết; khóa `MSG-B1` vẫn là khóa truyền.
2. Trước đóng phải có: căn cứ nguồn v2 cùng quan hệ đúng; quyết định `QD-B/v1` áp đúng phạm vi/phiên bản và người duyệt có quyền; lịch sử ánh xạ thay thế; bằng chứng đọc lại tại quầy và các đích bị ảnh hưởng; xác nhận tài liệu v2 và trạng thái phát hành phù hợp; kiểm quyền sau chuyển liên kết sang `LK-B1`. Trong dữ kiện, hai điều kiện đích/tài liệu còn thiếu nên chưa đủ đóng.
3. Trạng thái có thể ghi: “Nguồn và chỉ mục trung tâm đã phản ánh v2; còn chờ bản chiếu quầy và tài liệu đính chính, việc lệch liên kết chưa đóng.” Ghi chủ việc, mốc kiểm lại và bằng chứng còn thiếu, không đổi thành “hoàn tất” chỉ vì nguồn đúng.
4. Không có hoạt động mới hoặc thay giá nên không có căn cứ thêm phí; bản tài liệu mới không phải sự kiện tính phí. Xóa v1 làm mất khả năng giải thích thông báo trước đây và chứng minh quá trình đính chính; phải giữ quan hệ thay thế và giới hạn truy cập lịch sử theo quyền.

### Đáp án Bài C

1. Sau giảm B, phí ròng là 700.000; NB chịu 280.000, BH chịu 420.000. Đang giữ 460.000 = NB đã nộp 360.000 + BH đã trả 100.000. BH còn phải thu 320.000, NB phải hoàn 80.000. Kiểm: **700.000 = 460.000 + 320.000 − 80.000**. Quyết định duyệt hoàn chưa phải bằng chứng chi.
2. Sau hoàn NB 80.000 thành công, tiền thuần là 380.000 = NB 280.000 + BH 100.000, phải thu BH vẫn 320.000, phải hoàn NB bằng 0. Kiểm: **700.000 = 380.000 + 320.000**. Phần BH 120.000 của B được giảm nghĩa vụ, không hoàn tiền vì chưa nhận; khoản BH đã trả 100.000 vẫn phân bổ cho A.
3. Thông báo chi gửi lại cùng khóa giao dịch và nội dung chỉ bổ sung dấu vết nhận; không ghi chi lần hai. Tiền thuần vẫn 380.000. Nếu cùng khóa nhưng khác nội dung, mở bất đồng có chủ thay vì chấp nhận như giao dịch mới.
4. Đối chiếu hai phiên bản tài liệu A cùng định danh, cùng yêu cầu/ca và chứng từ hoạt động; lưu lý do đính chính hành chính, không có sự kiện tạo phí mới. Tổng hợp dòng phí A theo khóa sổ trước khi nối lịch sử, so tổng và khóa độc lập trước/sau nối: vẫn một nghĩa vụ A 700.000, không phải hai khoản cùng số tiền.

### Đáp án Bài D

1. 09:55 là hiệu lực nghiệp vụ mà nguồn xác nhận cho bản v2. 10:08 là lúc hệ thống báo cáo nhận/biết bản sửa. 10:15 là lúc lấy nguồn cho đợt chạy lại. Ba mốc trả lời ba câu hỏi khác nhau; hiệu lực lùi không chứng minh hệ thống đã biết v2 lúc 10:00.
2. Hai dòng kết luận cần ghi:

   | Đợt / mốc nghiệp vụ / mốc lấy nguồn | Bằng chứng có sẵn với đợt | Kết luận được phép |
   |---|---|---|
   | `DS-D/v1` / 10:00 / 10:00 | `BO-D/v1`; chưa nhận v2 | Còn tranh chấp liên kết theo hiểu biết của đợt đầu |
   | `DS-D/v2` / 10:00 / 10:15 | `BO-D/v2`, hiệu lực 09:55, nhận 10:08 | Kết luận theo bản sửa được nguồn xác nhận, ghi rõ đây là chạy lại; không ghi đè đợt đầu |

3. Giữ mã và phiên bản đợt, mốc chốt nghiệp vụ/lấy nguồn, múi giờ, các bản nguồn được dùng, thời điểm nhận, quan hệ thay thế, căn cứ xác nhận, bộ quy tắc lọc/đếm, người thực hiện có quyền, lý do chạy lại và chênh lệch kết quả. Dữ liệu này cho phép tái lập vì sao hai đợt cùng mốc nghiệp vụ nhưng khác hiểu biết.
4. **Given** đợt v1 đã chốt, **When** v2 được nhận và chạy lại, **Then** v1 và dấu vết vẫn đọc được theo quyền, v2 có mã đợt mới liên hệ v1 và giải thích chênh lệch. **Given** không thay hoạt động hoặc giá, **When** nối thêm v2/chạy lại, **Then** không tăng số ca/bộ đầu ra ổn định hay sinh sự kiện phí; tổng sổ phí trước/sau vẫn bằng nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai mã đều tồn tại vẫn có thể tạo thành một liên kết sai?
2. Khóa thông điệp, định danh bộ đầu ra và phiên bản mô tả trả lời ba câu hỏi khác nhau nào?
3. Khi chủ thể không đổi nhưng liên kết chuyển sang lượt đúng, vì sao phải kiểm lại quyền?
4. Khác nhau giữa quyết định duyệt đính chính, bản nguồn đã sửa và bằng chứng đích đã đọc lại là gì?
5. Vì sao báo cáo chốt trước xác nhận chi hoàn không được trình bày khoản hoàn như đã thực hiện?
6. Tách dấu vết nguồn gốc với nhật ký truy cập giúp kiểm tra điều gì, và hai loại này không thay thế được bằng chứng nào?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Kiểm tồn tại chỉ xác nhận từng đối tượng có thật trong phạm vi mô hình; không chứng minh quan hệ giữa chúng. Phải đối chiếu đúng loại mã, nguồn cấp, phạm vi, chủ thể, yêu cầu–ca–lượt và phiên bản/hiệu lực được nguồn có quyền xác nhận.
2. Khóa thông điệp nhận diện một lần truyền logic để xử lý lặp; định danh bộ đầu ra nhận diện đối tượng ổn định; phiên bản mô tả cho biết trạng thái dữ liệu của đối tượng ở một lần sửa. Nhận lại không nhất thiết có đối tượng mới; phiên bản mới cũng không nhất thiết có hoạt động hoặc phí mới.
3. Quyền có thể gắn theo lượt, vai trò và mục đích, không chỉ theo người bệnh. Chuyển quan hệ sang lượt đúng có thể thay tập người được xem; phải ngăn lộ dữ liệu qua bản chiếu cũ hoặc liên kết còn hiệu lực sai.
4. Quyết định ghi nhận thẩm quyền cho phép sửa đúng phạm vi; bản nguồn chứng minh dữ liệu nguồn đã đổi; đọc lại ở đích chứng minh nơi sử dụng đã phản ánh đúng bản được chấp nhận và quyền tương ứng. Một bằng chứng không tự thay hai bằng chứng còn lại.
5. Duyệt hoàn tạo trạng thái phải hoàn, không chứng minh tiền đã ra. Báo cáo cần phản ánh điều hệ thống biết tại mốc chốt/lấy nguồn; chỉ ảnh chụp sau bằng chứng chi thành công mới được ghi tiền thuần sau hoàn, kèm thời điểm và khóa giao dịch.
6. Nguồn gốc giúp truy ai/tổ chức nào tạo hoặc sửa bản nào dựa trên căn cứ nào; nhật ký truy cập ghi sự kiện xem/thao tác trong phạm vi kiểm soát. Chúng không tự cấp quyền duyệt, chứng minh mọi bản sao bên ngoài đã bị thu hồi, hoặc thay chứng từ thu/hoàn tiền thành công.

</details>

## 14. Những câu hỏi phải chốt với bên sở hữu nghiệp vụ

- “Ca thực hiện” ở mỗi hệ thống có đúng cùng ý nghĩa không? Ai sở hữu mã và trong phạm vi nào?
- Khi một yêu cầu có nhiều ca, căn cứ tách phạm vi và cách chống tính đôi được quản lý ở đâu?
- Mã bộ đầu ra nào ổn định, trường nào là phiên bản mô tả và trường nào chỉ là mã truyền?
- Một ánh xạ được xác nhận bởi vai trò nào, cần bằng chứng gì và có thể bị đính chính ra sao?
- Nếu chỉ có mã người và ngày, hệ thống mở việc xác minh cho ai thay vì tự ghép?
- Bản chiếu nào có thể giữ dữ liệu cũ và bằng chứng gì xác nhận chúng đã phản ánh bản sửa?
- Ai có quyền sửa nguồn ca, ai sở hữu tài liệu và ai phê duyệt phạm vi truy cập sau đính chính?
- Khi đầu ra đã được công bố sai, phần nào có thể hạn chế ngay và ai rà phạm vi ngoài khả năng quan sát?
- Dữ kiện nào đủ căn cứ tính phí, miễn/giảm, chuyển tài khoản hoặc hoàn tiền? Quyền sửa liên kết có tách khỏi các quyền này không?
- Báo cáo nào dùng góc nhìn hiện hành, báo cáo nào cần tái lập theo điều hệ thống đã biết lúc chốt?

## Checklist nghiệm thu / rà soát

- [ ] Mỗi mã tham chiếu có loại đối tượng, nguồn cấp và phạm vi; bản được ghim có phiên bản hoặc bằng chứng cập nhật mà nguồn thực sự hỗ trợ.
- [ ] Chuỗi hồ sơ–lượt–yêu cầu–ca–bộ đầu ra được đối chiếu hai chiều; không tự ghép bằng tên, cùng ngày hoặc lượt gần nhất.
- [ ] Mỗi quan hệ được chấp nhận có căn cứ, người có quyền, mốc hiệu lực và mốc tiếp nhận; quan hệ còn thiếu được giao chủ xử lý.
- [ ] Bản mô tả, ánh xạ và tài liệu giữ riêng chuỗi phiên bản; bản sửa tham chiếu bản trước và không xóa lịch sử sai.
- [ ] Quyền được kiểm lại sau đính chính tại từng nơi sử dụng; người chỉ được xem lượt thứ nhất không thấy dữ liệu lượt thứ hai.
- [ ] Nhận lặp cùng khóa/cùng nội dung không tạo thêm đối tượng, việc ngoại lệ hoặc phí; cùng khóa/khác nội dung phải mở bất đồng.
- [ ] Chỉ đóng lệch liên kết sau bằng chứng đọc lại nguồn, chỉ mục, bản chiếu và tài liệu trong phạm vi; nêu rõ nơi chưa kiểm được.
- [ ] Ca chính giữ đúng 2 lượt, 2 ca, 2 bộ đầu ra, 3 phiên bản mô tả, 2 tài liệu/3 phiên bản; phân biệt 4 lần nhận với 3 thông điệp.
- [ ] Tổng hợp sổ phí theo khóa dòng/sự kiện có hiệu lực trước khi nối lịch sử; chứng minh tổng tiền và khóa không tăng do phiên bản.
- [ ] Trước hoàn khớp 1.000.000 = 620.000 + 500.000 − 120.000; sau hoàn khớp 1.000.000 = 500.000 + 500.000 và đúng bên chi trả/người nhận.
- [ ] Mỗi ảnh chụp ghi mốc nghiệp vụ, lấy nguồn và điều chưa biết; không đưa bằng chứng 09:40 vào hiểu biết của đợt 09:25.
- [ ] Chỉ dùng dữ liệu giả lập và tham chiếu trừu tượng; không mở/diễn giải ảnh, thao tác thiết bị hay thêm chỉ dẫn chuyên môn lâm sàng.

## Kết luận

**Kết luận:** Một liên kết đúng không chỉ là hai mã cùng tồn tại. Nó phải có đúng loại mã và nguồn, đúng quan hệ theo phiên bản, đúng thẩm quyền, đúng mốc và bằng chứng kiểm lại ở nơi sử dụng. Khi sửa sai, giữ quá khứ để giải thích hiện tại; khi đếm hoặc đối soát tiền, dùng đúng đối tượng thay vì số bản tin, bản mô tả hoặc tài liệu.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở đối chiếu trực tiếp. Chỉ dùng để tham khảo ranh giới đối tượng và dấu vết dữ liệu; không suy ra quy tắc tài chính, pháp lý hoặc quy trình chuyên môn cho cơ sở thật.

1. [HL7 FHIR R4 — ImagingStudy](https://hl7.org/fhir/R4/imagingstudy.html): tham khảo mô tả bộ dữ liệu và các quan hệ tới chủ thể, lượt, yêu cầu; không đồng nhất bản ghi mô tả với nội dung ảnh hoặc mã ca nội bộ.
2. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): phân biệt yêu cầu với công việc/hoạt động và đầu ra đáp ứng yêu cầu.
3. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): phân biệt ngữ cảnh lượt với việc bố trí lịch; cách nhóm lượt cần được cơ sở xác định rõ.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo dấu vết nguồn gốc của bản tạo/sửa và liên hệ phiên bản.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo sự kiện truy cập và thao tác trong phạm vi kiểm soát, không thay quyền phê duyệt hay chứng từ tiền.

