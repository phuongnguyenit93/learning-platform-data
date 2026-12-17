# Mô hình cơ sở, chi nhánh, khoa, phòng và điểm cung cấp dịch vụ

> **Trọng tâm bài học:** Tách đơn vị chịu trách nhiệm, địa điểm vật lý và điểm cung cấp dịch vụ để biết ai làm việc gì, ở đâu và trong khoảng hiệu lực nào. **Nguyên tắc cốt lõi:** Không dùng một cây khoa/phòng hoặc một mã chi nhánh để thay thế mọi quan hệ; mỗi lịch hẹn, lượt khám, chỉ định, kết quả và khoản tiền phải giữ đúng chủ thể, địa điểm, quyền thao tác và lịch sử của mình.

## Mục tiêu học tập

- Phân biệt cấp quản lý, đơn vị chuyên môn, địa điểm vật lý và điểm cung cấp dịch vụ.
- Chọn mô hình phù hợp với cơ sở một địa điểm, chuỗi nhiều chi nhánh hoặc khoa dùng chung nhiều địa điểm.
- Xác định nơi đặt lịch, nơi tiếp nhận, đơn vị chịu trách nhiệm, nơi thực hiện và bên thu tiền cho từng nghiệp vụ.
- Giữ đúng liên kết giữa hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả khi cấu trúc tổ chức thay đổi.
- Dùng dữ liệu giả lập để kiểm chứng lịch trùng, hồ sơ trùng, hủy dịch vụ đã thu tiền và điều chỉnh kết quả có lưu vết.

## 1. Bài toán: một tên gọi có thể che khuất nhiều đối tượng

Trong vận hành cơ sở y tế, một câu như “chuyển người bệnh sang phòng khám 201” có thể mang nhiều nghĩa: đổi phòng vật lý, đổi nơi xếp hàng, chuyển đơn vị phụ trách lượt khám hoặc đặt một lịch hẹn mới. Nếu các nghĩa này cùng được biểu diễn bằng một trường `phong_id`, hệ thống khó kiểm soát lịch, phân quyền, chỉ định và viện phí.

Bài học tập trung vào cách mô hình hóa cấu trúc vận hành cho **BUSINESS_DOMAIN_HEALTHCARE**: từ đặt lịch, tiếp nhận và quản lý lượt khám đến chỉ định dịch vụ, trả kết quả, cấp phát thuốc, viện phí và đối chiếu quyền lợi bảo hiểm. Trọng tâm là các đối tượng và quan hệ đặc thù y tế, không lặp lại kiến thức BA cơ bản và không hướng dẫn chẩn đoán hay điều trị.

Tất cả tên đơn vị, mã, ngày và số tiền bên dưới đều là dữ liệu học tập giả lập. Các quy tắc chia tiền và quyền truy cập là giả định để phân tích, không phải quy định pháp lý hay chính sách bảo hiểm áp dụng ngoài bài học.

## 2. Tách năm lớp cấu trúc

### 2.1. Cơ sở và chi nhánh: xác định ranh giới vận hành trước

“Cơ sở y tế” có thể được tổ chức dùng để gọi một bệnh viện, một phòng khám, một địa điểm được cấp phép hoặc cả hệ thống nhiều địa điểm. BA cần thống nhất nghĩa của từ này với chủ sở hữu nghiệp vụ trước khi đặt tên thực thể.

Trong bài học, quy ước:

- **Cơ sở**: đơn vị vận hành cấp tổng thể trong phạm vi hệ thống đang phân tích, quản lý danh mục và chính sách chung.
- **Chi nhánh**: địa điểm hoạt động cụ thể thuộc cơ sở trong mô hình này, có địa chỉ, khung giờ vận hành và các nguồn lực cung cấp dịch vụ.
- **Pháp nhân, đơn vị ký hợp đồng, đơn vị xuất chứng từ**: các vai trò cần xác định riêng khi có khác biệt. Không suy ra rằng mọi chi nhánh là pháp nhân độc lập, cũng không suy ra toàn bộ hệ thống dùng cùng một đơn vị xuất chứng từ.

Một phòng khám chỉ có một địa điểm vẫn cần biểu diễn rõ địa điểm vận hành, dù giao diện không gọi đó là “chi nhánh”. Ngược lại, một thương hiệu có nhiều đơn vị pháp lý cần làm rõ ranh giới chia sẻ hồ sơ và trách nhiệm tài chính trước khi coi toàn bộ là một cơ sở thống nhất.

**Các câu hỏi chốt phạm vi:**

1. Một mã người bệnh được dùng ở toàn hệ thống hay chỉ trong từng đơn vị?
2. Chi nhánh nào tiếp nhận và chịu trách nhiệm quản lý lượt khám?
3. Đơn vị nào được thực hiện dịch vụ và đơn vị nào chịu trách nhiệm công bố kết quả?
4. Đơn vị nào thu, hoàn tiền, xuất chứng từ và gửi yêu cầu thanh toán cho bên bảo hiểm?
5. Chính sách nào dùng chung, chính sách nào được cấu hình riêng theo địa điểm và thời gian?

Các câu trả lời phải được xác nhận theo tổ chức thực tế. Cấu trúc phần mềm không tự quyết định tư cách pháp lý hoặc quyền hành nghề của một đơn vị.

Đối chiếu thuật ngữ: HL7 FHIR R4 phân biệt [Organization](https://hl7.org/fhir/R4/organization.html) cho cấu trúc tổ chức với [Location](https://hl7.org/fhir/R4/location.html) cho nơi hoạt động. Bài học dùng sự phân biệt đó để rà soát mô hình khái niệm, không coi tên “chi nhánh” là bằng chứng về tư cách pháp lý hoặc bắt buộc ánh xạ mỗi lớp thành một tài nguyên FHIR riêng.

### 2.2. Khoa và phòng chức năng: đơn vị tổ chức

Khoa và phòng chức năng biểu diễn **ai chịu trách nhiệm về hoạt động**, chẳng hạn khoa khám bệnh, khoa xét nghiệm, phòng kế toán hoặc bộ phận tiếp nhận. Một đơn vị có thể có nhân sự, người phụ trách, phạm vi công việc và cấp quản lý cha.

Không nên mặc định mọi khoa chỉ nằm trong một chi nhánh. Có hai cách tổ chức phổ biến cần phân biệt:

- **Đơn vị riêng từng chi nhánh**: khoa xét nghiệm của chi nhánh A và khoa xét nghiệm của chi nhánh B có hai mã đơn vị, hai trách nhiệm quản lý riêng.
- **Đơn vị chuyên môn dùng chung**: một khoa xét nghiệm phụ trách hoạt động ở A và B; các điểm thực hiện thuộc hai chi nhánh nhưng có chung đơn vị chuyên môn chịu trách nhiệm.

Tên giống nhau không đủ kết luận là cùng đơn vị. Người phân tích cần hỏi ai quản lý, ai duyệt nghiệp vụ, ai xem số liệu và ai chịu trách nhiệm khi có sự cố vận hành.

### 2.3. Phòng vật lý: nơi có thể được sử dụng theo ca

Phòng vật lý là không gian tại một địa điểm xác định, có thể thuộc một tòa nhà, tầng hoặc khu vực. Mã phòng phải phân biệt được hai phòng cùng có biển tên “201” ở hai chi nhánh.

Ví dụ:

- `PH-A-201`: phòng 201, chi nhánh A.
- `PH-B-201`: phòng 201, chi nhánh B.

Một phòng có thể được nhiều đơn vị sử dụng ở những thời điểm khác nhau. “Phòng kế toán” thường là tên đơn vị chức năng; “phòng 201” thường là không gian vật lý. Nếu phòng kế toán làm việc tại phòng 201, đó là quan hệ sử dụng địa điểm, không phải hai tên của cùng một đối tượng.

Đổi biển tên, đổi đơn vị sử dụng hoặc chuyển sang tầng khác cần được phân biệt với việc tạo một phòng hoàn toàn mới. Quy tắc nhận diện tài sản và lịch sử địa điểm phải được thống nhất trong phạm vi triển khai.

### 2.4. Điểm cung cấp dịch vụ: đầu mối vận hành

Điểm cung cấp dịch vụ là nơi nghiệp vụ được tổ chức để tiếp nhận hoặc thực hiện một nhóm công việc. Điểm có thể là quầy tiếp nhận, bàn lấy mẫu, phòng thực hiện dịch vụ, quầy trả kết quả, quầy thu ngân hoặc quầy cấp phát thuốc. Không phải mọi điểm đều tạo ra một dịch vụ tính phí.

Một điểm cần có:

- Mã ổn định và tên hiển thị dễ tìm.
- Chi nhánh vận hành và đơn vị chịu trách nhiệm.
- Loại công việc được phép thực hiện.
- Lịch hoạt động, thời gian hiệu lực và trạng thái có tiếp nhận hay không.
- Phòng hoặc khu vực sử dụng theo từng khoảng thời gian, nếu có.
- Nguồn lực và năng lực phục vụ, nếu nghiệp vụ cần đặt chỗ hay xếp hàng.

Điểm cung cấp dịch vụ không nhất thiết trùng với một phòng. Trong một phòng có thể có hai quầy; một điểm có thể chuyển phòng theo ca. Với dịch vụ từ xa, đầu mối vận hành có thể không có phòng tiếp đón người bệnh, nhưng vẫn phải xác định chi nhánh quản lý và trách nhiệm xử lý.

Nếu một điểm chuyển hẳn sang chi nhánh khác, cần có quyết định nghiệp vụ: kết thúc điểm cũ và tạo điểm mới, hay duy trì cùng định danh với lịch sử thay đổi. Bài học chọn **mã điểm gắn với một chi nhánh**; chuyển sang chi nhánh khác sẽ tạo mã mới và lưu liên hệ kế thừa. Nhờ đó, lịch hẹn cũ không vô tình đổi địa chỉ.

### 2.5. Dịch vụ và nơi cung cấp dịch vụ là hai đối tượng khác nhau

Danh mục dịch vụ mô tả **việc gì có thể được cung cấp**. Điểm cung cấp dịch vụ mô tả **đầu mối nào có thể tiếp nhận hoặc thực hiện việc đó**. Một dịch vụ có thể được cung cấp ở nhiều điểm; một điểm có thể hỗ trợ nhiều dịch vụ.

Cần một quan hệ cấu hình trung gian, ví dụ `CungCapDichVu`, để ghi nhận:

- Dịch vụ nào, tại điểm nào, trong khoảng hiệu lực nào.
- Có nhận lịch trực tiếp hay chỉ nhận chỉ định nội bộ.
- Khung giờ, nguồn lực cần có và mức công suất đã xác định.
- Điều kiện vận hành và phạm vi đối tượng thanh toán đã được xác nhận.
- Bảng giá hoặc chính sách áp dụng được tham chiếu riêng, có hiệu lực theo thời điểm.

Việc một điểm có trong danh mục không chứng minh điểm đó đang mở, còn chỗ hay đủ điều kiện thực hiện một dịch vụ tại thời điểm được chọn. Những kiểm tra này cần đọc đồng thời cấu hình hiệu lực và nguồn lực vận hành.

## 3. Mô hình giả lập cho một cơ sở hai chi nhánh

### 3.1. Dữ liệu cấu trúc ban đầu

Cơ sở giả lập **An Bình**, mã `CS-AB`, quản lý hai địa điểm:

| Mã | Đối tượng | Mô tả và trách nhiệm |
|---|---|---|
| `CN-A` | Chi nhánh Trung Tâm | Địa điểm tiếp nhận và thực hiện một số dịch vụ |
| `CN-B` | Chi nhánh Bắc | Địa điểm tiếp nhận, thực hiện và chuyển một phần chỉ định sang A |
| `DV-KB-A` | Đơn vị khám bệnh A | Đơn vị tổ chức hoạt động khám tại A |
| `DV-KB-B` | Đơn vị khám bệnh B | Đơn vị tổ chức hoạt động khám tại B |
| `DV-XN` | Đơn vị xét nghiệm dùng chung | Phụ trách các điểm được giao ở cả A và B |
| `DV-TC` | Bộ phận tài chính dùng chung | Quản lý nghiệp vụ thu, hoàn và đối chiếu theo phạm vi được phân công |
| `DV-DUOC-A` | Đơn vị cấp phát thuốc A | Quản lý điểm cấp phát tại A trong tình huống học tập |

Các điểm vận hành:

| Điểm | Chi nhánh | Đơn vị chịu trách nhiệm | Vị trí ngày 15/09/2026 | Vai trò |
|---|---|---|---|---|
| `D-TN-A` | A | Đơn vị tiếp nhận A | Quầy tiếp nhận sảnh A | Tiếp nhận, xác nhận thông tin |
| `D-KHAM-A1` | A | `DV-KB-A` | `PH-A-201` trong ca sáng | Nhận lịch và lượt khám |
| `D-KHAM-B1` | B | `DV-KB-B` | `PH-B-201` trong ca sáng | Nhận lịch và lượt khám |
| `D-MAU-B1` | B | `DV-XN` | `PH-B-102` | Tiếp nhận công việc lấy mẫu đã được giao |
| `D-XN-A1` | A | `DV-XN` | `PH-A-105` | Thực hiện công việc xét nghiệm đã được giao |
| `D-TNQ-A` | A | `DV-TC` | Quầy thu ngân A | Thu, hoàn theo quyền và phân công |
| `D-THUOC-A` | A | `DV-DUOC-A` | Quầy cấp phát A | Tiếp nhận và ghi nhận cấp phát theo hồ sơ hợp lệ |

Đơn vị tiếp nhận A là một đơn vị tổ chức riêng được khai báo trong mô hình khi triển khai; bảng đầu chỉ liệt kê những đơn vị cần đối chiếu ở nhiều bước. Một điểm không được tham chiếu đến một mã đơn vị chưa tồn tại trong danh mục thực tế.

### 3.2. Đừng ép toàn bộ mô hình thành một cây

Có thể dùng cây để hiển thị cơ sở và chi nhánh, hoặc cây cấp quản lý của các đơn vị. Tuy nhiên, toàn bộ mô hình có quan hệ dùng chung và quan hệ theo thời gian nên không phải một cây duy nhất.

```mermaid
flowchart TD
    CS["CS-AB: Cơ sở An Bình"] --> A["CN-A: Trung Tâm"]
    CS --> B["CN-B: Bắc"]
    CS --> XN["DV-XN: Đơn vị dùng chung"]
    A --> PA["PH-A-105: Phòng vật lý"]
    B --> PB["PH-B-102: Phòng vật lý"]
    A --> DA["D-XN-A1: Điểm thực hiện"]
    B --> DB["D-MAU-B1: Điểm tiếp nhận công việc"]
    XN -. "chịu trách nhiệm" .-> DA
    XN -. "chịu trách nhiệm" .-> DB
    DA -. "sử dụng theo thời gian" .-> PA
    DB -. "sử dụng theo thời gian" .-> PB
```

Mũi tên từ cơ sở đến đơn vị dùng chung thể hiện quan hệ quản lý của tình huống. Đường từ chi nhánh đến điểm thể hiện nơi vận hành. Đường nét đứt thể hiện những quan hệ khác, không phải cấp cha trong cùng một cây.

Ba hệ quả quan trọng:

1. Chọn chi nhánh không đồng nghĩa chọn khoa; một khoa có thể phục vụ nhiều chi nhánh.
2. Chọn khoa không đồng nghĩa chọn phòng; phòng được phân công theo lịch sử dụng.
3. Chọn phòng không đồng nghĩa còn khả năng đặt lịch; công suất còn phụ thuộc điểm, nhân sự, thiết bị và loại dịch vụ đã cấu hình.

## 4. Các thực thể và quan hệ tối thiểu cần làm rõ

### 4.1. Danh mục cấu trúc

Bảng dưới là mô hình khái niệm, không bắt buộc phải là các bảng dữ liệu có đúng tên này.

| Thực thể/quan hệ | Thông tin nghiệp vụ tối thiểu | Quy tắc cần kiểm chứng |
|---|---|---|
| Cơ sở | Mã, tên, phạm vi vận hành | Mã ổn định, không dùng tên làm khóa |
| Chi nhánh | Mã, cơ sở quản lý, địa chỉ, múi giờ, thời gian hoạt động | Lịch hẹn phải chỉ ra đúng địa điểm và thời gian địa phương |
| Đơn vị tổ chức | Mã, loại khoa/phòng/bộ phận, đơn vị cha, người hoặc vai trò phụ trách | Cây quản lý không có vòng lặp; đơn vị cha phải hợp lệ |
| Phạm vi đơn vị tại chi nhánh | Đơn vị, chi nhánh, khoảng hiệu lực, trách nhiệm | Đơn vị chỉ xuất hiện trong lựa chọn khi được phân công và còn hiệu lực |
| Phòng vật lý | Mã, chi nhánh, tòa/tầng/khu, tên hiển thị | Hai phòng 201 ở hai chi nhánh có mã khác nhau |
| Điểm cung cấp dịch vụ | Mã, chi nhánh, loại điểm, đơn vị chịu trách nhiệm, trạng thái | Phải xác định nơi vận hành và trách nhiệm tại thời điểm sử dụng |
| Phân công điểm vào phòng | Điểm, phòng, bắt đầu, kết thúc, hình thức chia sẻ | Không vượt sức chứa hoặc xung đột với cách sử dụng đã công bố |
| Danh mục dịch vụ | Mã dịch vụ, tên, loại công việc | Không gắn cứng một dịch vụ với duy nhất một phòng |
| Cung cấp dịch vụ tại điểm | Dịch vụ, điểm, khoảng hiệu lực, hình thức tiếp nhận | Không nhận lịch ngoài khoảng cung cấp đã được cấu hình |
| Phân công nguồn lực | Nhân sự/thiết bị/nhóm nguồn lực, điểm, khoảng thời gian, công suất | Cùng một nguồn lực không bị sử dụng vượt công suất ở nhiều điểm |
| Phân công người dùng | Người dùng, vai trò, đơn vị/chi nhánh, thời gian hiệu lực | Quyền phụ thuộc phạm vi và hành động, không chỉ chức danh |

Khi một điểm cần hai đơn vị cùng tham gia, phải xác định rõ trách nhiệm chính và trách nhiệm phối hợp. Không để trường đơn vị chính trống rồi mặc định ai cũng có quyền xử lý. Nếu mô hình cần thay đổi đơn vị chính theo ca, quan hệ phân công cũng phải có thời gian hiệu lực và kiểm soát chồng lấn.

### 4.2. Bội số quan hệ phải được nói thành lời

- Một cơ sở có thể quản lý nhiều chi nhánh trong phạm vi mô hình đã thống nhất.
- Một đơn vị tổ chức có thể được phân công ở nhiều chi nhánh; mỗi chi nhánh có nhiều đơn vị hoạt động.
- Một phòng vật lý thuộc một chi nhánh tại một thời điểm trong mô hình của bài học.
- Một điểm thuộc một chi nhánh; điểm có thể sử dụng các phòng khác nhau ở các khoảng thời gian khác nhau.
- Một phòng có thể chứa nhiều điểm nếu nghiệp vụ cho phép dùng chung và sức chứa được kiểm soát.
- Một dịch vụ được cung cấp ở nhiều điểm; một điểm cung cấp nhiều dịch vụ trong phạm vi cấu hình.
- Một nhân sự hoặc thiết bị có thể được phân công qua nhiều điểm, nhưng việc dùng chung phải tuân thủ lịch và công suất.

Không ghi “một phòng có nhiều điểm” rồi tự động cho phép đặt nhiều lịch cùng lúc. Bội số mô tả khả năng liên kết; công suất và xung đột được kiểm soát bằng quy tắc riêng.

### 4.3. Quy tắc theo thời gian

Giả sử `D-KHAM-A1` dùng `PH-A-201` buổi sáng và chuyển sang `PH-A-202` buổi chiều. Nên ghi hai phân công có khoảng hiệu lực, thay vì sửa trực tiếp phòng của điểm và làm toàn bộ lịch sử chuyển theo.

Quy ước thời gian của tình huống:

- Khoảng phục vụ có dạng `[bắt đầu, kết thúc)`: tính từ đầu, không bao gồm thời điểm cuối.
- Hai khoảng trùng nhau khi `bắt_đầu_1 < kết_thúc_2` và `bắt_đầu_2 < kết_thúc_1`.
- Nếu cần thời gian chuẩn bị giữa hai lượt, thời gian đó là một phần của khoảng chiếm dụng nguồn lực hoặc một quy tắc riêng được cấu hình rõ.
- Các mốc trong bài dùng cùng một múi giờ đã cấu hình cho hai chi nhánh.

Với quy ước này, 08:00–08:20 và 08:20–08:40 không trùng. Nếu có 5 phút chuẩn bị sau lượt đầu, khoảng chiếm dụng có thể kéo đến 08:25, khi đó phải kiểm tra lại lịch tiếp theo.

## 5. Gắn cấu trúc với hồ sơ người bệnh và các giao dịch

### 5.1. Năm đối tượng không được nhập làm một

| Đối tượng | Đại diện cho điều gì? | Quan hệ với cấu trúc cơ sở |
|---|---|---|
| Hồ sơ định danh người bệnh | Danh tính và các mã nhận diện của một người trong phạm vi được phép quản lý | Có thể có mã dùng chung và mã cục bộ từng đơn vị; không lấy chi nhánh làm bản chất danh tính |
| Lịch hẹn | Cam kết hoặc dự kiến phục vụ trong tương lai | Ghi chi nhánh, điểm, thời gian, dịch vụ dự kiến và nguồn lực cần giữ |
| Lượt khám | Một lần tiếp nhận/đợt phục vụ được quản lý theo quy tắc của cơ sở | Có nơi tiếp nhận, đơn vị quản lý và các lần chuyển giao nếu phát sinh |
| Chỉ định dịch vụ | Yêu cầu thực hiện một công việc cụ thể trong lượt hoặc quy trình liên quan | Tách nơi yêu cầu, nơi tiếp nhận công việc và nơi thực hiện |
| Kết quả | Đầu ra được ghi nhận cho chỉ định đã thực hiện | Gắn với chỉ định, đơn vị thực hiện, người lập/duyệt và phiên bản công bố |

“Hồ sơ” còn có thể được dùng để chỉ tập tài liệu của một lượt khám. Trong tài liệu phân tích cần gọi rõ **hồ sơ định danh người bệnh** và **hồ sơ nghiệp vụ của lượt khám**, tránh dùng cùng một từ cho hai đối tượng.

Một người có nhiều lịch hẹn và nhiều lượt khám. Lịch hẹn có thể bị hủy hoặc không đến mà chưa có lượt khám. Lượt đến trực tiếp có thể được tiếp nhận mà không có lịch hẹn trước. Một lượt có nhiều chỉ định. Một chỉ định có thể có các thành phần kết quả, kết quả sơ bộ hoặc các phiên bản điều chỉnh; số lượng và trạng thái phải theo loại dịch vụ đã xác nhận.

Việc chuyển điểm phục vụ không mặc nhiên tạo người bệnh mới, lịch hẹn mới hay lượt khám mới. Quy tắc nào tạo lượt mới, chuyển tiếp lượt cũ hoặc chỉ đổi nơi thực hiện phải được mô tả riêng. Bài học không giả định mọi cơ sở đều dùng cùng một quy tắc tạo lượt khám.

### 5.2. Nơi tiếp nhận, nơi yêu cầu và nơi thực hiện

Trong tình huống An Bình:

1. Người bệnh đặt lịch tại `CN-B`, điểm `D-KHAM-B1`.
2. Bộ phận tiếp nhận xác nhận danh tính và tạo lượt `LK-1001` do `CN-B` quản lý.
3. Một chỉ định `CD-1001` được lập trong lượt này, đơn vị yêu cầu là `DV-KB-B`.
4. Công việc tiếp nhận mẫu được giao cho `D-MAU-B1` tại B.
5. Công việc thực hiện tương ứng được giao cho `D-XN-A1` tại A, theo quy trình nội bộ đã cấu hình.
6. Kết quả gắn với `CD-1001`, lưu nơi thực hiện là A và đơn vị chịu trách nhiệm là `DV-XN`.

Đây là luồng dữ liệu và trách nhiệm vận hành; bài học không quy định thao tác chuyên môn với mẫu hoặc cách diễn giải kết quả.

Nếu chỉ lưu một trường `chi_nhanh_id` trên toàn bộ hồ sơ, sẽ không biết đó là chi nhánh đặt lịch, tiếp nhận, yêu cầu, thực hiện hay thu tiền. Các vai trò địa điểm này phải được đặt tên và lưu riêng khi khác nhau.

### 5.3. Những liên kết cần giữ trên giao dịch

| Giao dịch | Thông tin cấu trúc cần giữ |
|---|---|
| Lịch hẹn | Người bệnh, chi nhánh dự kiến, điểm dự kiến, dịch vụ, nguồn lực, khoảng thời gian, trạng thái |
| Tiếp nhận/lượt khám | Người bệnh, lịch hẹn nguồn nếu có, chi nhánh tiếp nhận, đơn vị quản lý, thời điểm mở lượt |
| Chỉ định | Lượt nguồn, dịch vụ, đơn vị/người yêu cầu, điểm tiếp nhận công việc, đơn vị và điểm thực hiện, trạng thái |
| Kết quả | Chỉ định, lần thực hiện nếu có, nơi thực hiện thực tế, người lập/duyệt, phiên bản và trạng thái công bố |
| Cấp phát thuốc | Yêu cầu cấp phát hợp lệ, điểm cấp phát, đơn vị quản lý tồn, giao dịch cấp phát/hoàn trả và người thực hiện |
| Khoản phải thu, thu và hoàn | Đối tượng chịu tiền, đơn vị ghi nhận, điểm thu/hoàn, nguồn chỉ định hoặc cấp phát, chứng từ tham chiếu |
| Đối chiếu bảo hiểm | Phạm vi quyền lợi được xác minh, các khoản đề nghị, chấp nhận hoặc từ chối, đơn vị gửi và kỳ đối chiếu |

Không cần chép toàn bộ danh mục vào từng giao dịch. Cần giữ định danh và đủ thông tin lịch sử để hiểu đúng giao dịch tại thời điểm phát sinh. Khi giá, địa chỉ hiển thị hay đơn vị phụ trách có thể thay đổi, phải chọn cách lưu phiên bản danh mục hoặc bản chụp thông tin cần thiết theo chính sách lưu trữ đã xác nhận.

## 6. Đặt lịch, xếp hàng và nguồn lực dùng chung

### 6.1. Các lớp kiểm tra khác nhau

Để nhận một lịch hẹn, hệ thống có thể cần kiểm tra đồng thời:

1. Chi nhánh đang hoạt động tại thời điểm hẹn.
2. Đơn vị và điểm được phân công đúng chi nhánh, còn hiệu lực.
3. Điểm hỗ trợ dịch vụ được chọn trong khung giờ đó.
4. Phòng/khu vực, người phục vụ và thiết bị bắt buộc không vượt công suất.
5. Chính sách trùng lịch của người bệnh được đáp ứng.
6. Người thao tác có quyền đặt hoặc chuyển lịch trong phạm vi liên quan.

Đây là các điều kiện nghiệp vụ độc lập. Chọn đúng phòng vẫn có thể không đặt được vì nhân sự đang được phân công ở chi nhánh khác.

Công suất cần gắn với loại nguồn lực. Phòng có hai chỗ chờ không đồng nghĩa có hai người phục vụ; một điểm có hai bàn hoạt động cũng không đồng nghĩa thiết bị dùng chung có công suất hai. Nếu điểm phục vụ nhiều người đồng thời, phải định nghĩa đơn vị công suất và cách phân bổ thay vì áp dụng quy tắc “một điểm, một lịch” cho mọi nơi.

### 6.2. Lịch hẹn khác hàng đợi

Lịch hẹn giữ một khoảng phục vụ dự kiến. Hàng đợi biểu diễn thứ tự chờ tại một điểm trong quá trình vận hành. Một người bệnh có thể đến sớm, đến muộn, được chuyển điểm hoặc có các công việc song song, nên số thứ tự hàng đợi không thay thế mã lịch hẹn hay mã lượt khám.

Khi chuyển từ `D-KHAM-A1` sang một điểm khác:

- Lưu điểm cũ, điểm mới, lý do và người quyết định.
- Xác định chuyển lịch dự kiến hay chuyển hàng đợi hiện tại.
- Giải phóng nguồn lực cũ và kiểm tra nguồn lực mới theo một thao tác nghiệp vụ nhất quán.
- Giữ nguyên liên kết người bệnh và lượt khám nếu quy tắc không yêu cầu mở lượt khác.
- Cập nhật thông tin hướng dẫn đến đúng địa điểm; không chỉ đổi tên phòng trên màn hình nội bộ.

### 6.3. Tránh tranh chấp khi hai người cùng đặt

Một màn hình báo “còn chỗ” có thể đã cũ. Tại thời điểm xác nhận, phải kiểm tra lại công suất và ghi nhận giữ chỗ nhất quán. Hai yêu cầu cạnh tranh cho một nguồn lực công suất một không được cùng thành công chỉ vì đều đọc trạng thái rảnh trước đó.

BA cần mô tả kết quả chấp nhận được: một lịch được xác nhận, yêu cầu còn lại nhận thông báo xung đột và không phát sinh giữ chỗ mồ côi. Cách khóa hoặc xử lý đồng thời là quyết định thiết kế kỹ thuật, nhưng quy tắc nghiệp vụ và cách người dùng xử lý thất bại phải rõ.

## 7. Quyền truy cập theo vai trò, phạm vi và hành động

### 7.1. Thuộc cùng cơ sở không có nghĩa xem được mọi hồ sơ

Quyền cần xét ít nhất bốn yếu tố:

- **Vai trò**: tiếp nhận, người thực hiện, người duyệt kết quả, thu ngân, quản trị danh mục.
- **Phạm vi**: chi nhánh, đơn vị, điểm hoặc danh sách công việc được giao.
- **Quan hệ công việc**: đang tiếp nhận người bệnh, đang xử lý chỉ định hay đang đối chiếu tài chính.
- **Hành động**: xem, tạo, sửa trước công bố, duyệt, điều chỉnh sau công bố, hoàn tiền, thay đổi cấu hình.

Tài khoản thuộc `DV-XN` dùng chung không mặc nhiên có quyền xem mọi thông tin của người bệnh tại cả A và B. Họ được truy cập phần thông tin cần cho nhiệm vụ đã được phân công. Người thu ngân cần số tiền, nguồn khoản thu và thông tin định danh phù hợp, nhưng không mặc nhiên cần đọc nội dung kết quả.

### 7.2. Ma trận minh họa cho tình huống

| Vai trò | Phạm vi giả lập | Được làm | Không được tự suy ra |
|---|---|---|---|
| Tiếp nhận B | Điểm tiếp nhận thuộc B | Tìm người bệnh theo quyền, xác minh dữ liệu, tạo hoặc liên kết lượt B | Được sửa kết quả hoặc duyệt gộp mọi hồ sơ toàn hệ thống |
| Điều phối `DV-XN` | Các điểm đã phân công tại A và B | Xem và điều phối công việc thuộc đơn vị | Được đọc toàn bộ hồ sơ không liên quan |
| Nhân sự thực hiện A | Công việc giao tại `D-XN-A1` | Ghi nhận tiến độ, lập đầu ra trong phạm vi được giao | Được tự công bố hoặc điều chỉnh kết quả nếu thiếu quyền |
| Người duyệt kết quả | Phạm vi dịch vụ và đơn vị được giao | Duyệt, công bố, duyệt điều chỉnh theo quy trình | Được xóa phiên bản đã công bố để thay thế âm thầm |
| Thu ngân A | Ca quầy và phạm vi tài chính được phân công | Thu và lập đề nghị hoàn theo quyền | Được hủy chỉ định đã thực hiện hoặc thay đổi quyền lợi bảo hiểm tùy ý |
| Quản trị cấu trúc | Danh mục được phân công | Đề xuất hoặc cập nhật cấu hình có hiệu lực | Được truy cập nội dung lâm sàng chỉ vì có quyền quản trị danh mục |

Nếu cho phép truy cập ngoại lệ, quy trình phải chỉ rõ người được phép, lý do, thời hạn và hoạt động rà soát. Không thiết kế một nút “xem tất cả” không giới hạn chỉ để xử lý một số ít tình huống đặc biệt.

### 7.3. Các sự kiện cần lưu vết

Nhật ký cần xác định được ai, với vai trò và phạm vi nào, đã làm gì, lúc nào và vì lý do nào. Các sự kiện quan trọng gồm:

- Thay đổi điểm/phòng hoặc đơn vị được giao cho lịch hẹn, lượt khám, chỉ định.
- Gộp hoặc tách lại hồ sơ định danh theo quy trình được phép.
- Duyệt và điều chỉnh kết quả đã công bố.
- Hủy khoản phải thu, hoàn tiền và điều chỉnh phân bổ bên chịu tiền.
- Thay đổi cấu trúc, công suất, phạm vi cung cấp dịch vụ và phân quyền.

Nhật ký không được biến thành bản sao không kiểm soát của mọi nội dung nhạy cảm. Quyền đọc nhật ký, trường dữ liệu được lưu và thời hạn lưu cũng phải được thiết kế theo nhu cầu nghiệp vụ và quy định áp dụng đã xác nhận.

## 8. Viện phí và quyền lợi bảo hiểm trong cấu trúc nhiều địa điểm

### 8.1. Tách các vai trò tài chính

Một dịch vụ có thể được yêu cầu ở B, thực hiện ở A và được thu tại một quầy dùng chung. Vì vậy cần phân biệt:

| Vai trò | Câu hỏi cần trả lời |
|---|---|
| Đơn vị yêu cầu | Ai tạo nhu cầu sử dụng dịch vụ trong lượt khám? |
| Đơn vị thực hiện | Ai ghi nhận hoàn thành công việc? |
| Đơn vị ghi nhận khoản phải thu | Ai quản lý khoản tiền phải thanh toán? |
| Điểm thu/hoàn | Giao dịch thu hoặc hoàn được thao tác ở đâu? |
| Đơn vị xuất chứng từ | Đơn vị nào được xác định cho chứng từ theo chính sách hợp lệ? |
| Bên chịu tiền | Người bệnh, bên bảo hiểm, tổ chức tài trợ hoặc bên khác chịu phần nào? |
| Đơn vị đối chiếu | Ai gửi và theo dõi yêu cầu thanh toán với bên thứ ba? |

Các vai trò có thể trùng nhau nhưng không được đồng nhất chỉ vì hệ thống hiện tại có một chi nhánh. Phân bổ doanh thu nội bộ giữa các đơn vị cũng khác phân bổ số tiền người bệnh hoặc bảo hiểm phải chịu.

### 8.2. Ví dụ chia tiền giả lập

Với một chỉ định có giá đã chốt **500.000 đồng**, tình huống giả định quyền lợi đã được kiểm tra và xác nhận như sau:

| Bên chịu | Số tiền |
|---|---:|
| Người bệnh | 150.000 đồng |
| Bên bảo hiểm | 300.000 đồng |
| Doanh nghiệp tài trợ | 50.000 đồng |
| **Tổng** | **500.000 đồng** |

Phép kiểm tra bắt buộc: `150.000 + 300.000 + 50.000 = 500.000`.

Cần quản lý riêng số tiền **dự kiến được bên thứ ba chi trả**, số tiền **đã được chấp nhận** và số tiền **đã thực nhận**. Có tên bảo hiểm trong hồ sơ không chứng minh dịch vụ tại mọi chi nhánh đều được chấp nhận thanh toán.

Nếu bên bảo hiểm sau đó chỉ chấp nhận 280.000 đồng, chênh lệch 20.000 đồng phải đi qua quy trình xử lý đã được phê duyệt. Không tự động chuyển sang người bệnh chỉ vì thiếu tiền ở bên bảo hiểm. Có thể cần xác minh lại quyền lợi, điều chỉnh yêu cầu, áp dụng thỏa thuận hợp lệ hoặc phê duyệt xử lý khoản chênh lệch.

### 8.3. Thanh toán và trạng thái dịch vụ không đi cùng một chiều đơn giản

Các trạng thái sau là độc lập:

- Dịch vụ: được yêu cầu, được tiếp nhận, đang thực hiện, hoàn thành, bị hủy theo điều kiện cho phép.
- Khoản phải thu: đang hiệu lực, điều chỉnh hoặc hủy theo giao dịch hợp lệ.
- Thu tiền: chưa thu, thu một phần, đã thu.
- Hoàn tiền: chưa đề nghị, chờ duyệt, đã duyệt, đã hoàn hoặc thất bại.
- Yêu cầu bảo hiểm: chưa gửi, đã gửi, được chấp nhận một phần/toàn bộ, bị từ chối hoặc cần bổ sung.

Hủy một dịch vụ chưa thực hiện không đồng nghĩa tiền tự quay về người bệnh. Hệ thống cần trả nguồn lực, dừng công việc liên quan, điều chỉnh khoản phải thu, xử lý bên thứ ba và hoàn phần thực thu theo từng trạng thái thích hợp.

## 9. Thay đổi cấu trúc mà không làm sai lịch sử

### 9.1. Đổi tên, chuyển phòng, ngừng tiếp nhận và giải thể

| Thay đổi | Xử lý nghiệp vụ cần làm rõ |
|---|---|
| Đổi tên khoa hoặc điểm | Giữ mã nếu vẫn là cùng đối tượng; lưu thời gian hiệu lực tên mới |
| Đổi phòng của một điểm trong ca | Ghi phân công vị trí mới; xác định các lịch chịu tác động và thông tin cần cập nhật |
| Đổi đơn vị chịu trách nhiệm | Ghi hiệu lực, xử lý công việc đang mở và cập nhật quyền tương ứng |
| Tạm ngừng nhận lịch | Chặn lịch mới trong khoảng ngừng; không tự xóa lịch đã xác nhận |
| Ngừng hoạt động điểm | Xử lý lịch tương lai, hàng đợi, chỉ định chưa xong và trách nhiệm trả kết quả |
| Đóng chi nhánh | Có kế hoạch cho hồ sơ, công việc, tồn thuốc, thu/hoàn, chứng từ và đối chiếu còn tồn |

Không xóa cứng khoa, điểm hoặc phòng đã được giao dịch tham chiếu. Một điểm ngừng hoạt động vẫn phải truy được lịch sử đã thực hiện tại đó.

### 9.2. Kiểm tra tác động trước khi áp dụng

Trước khi ngừng `D-KHAM-A1` từ một ngày cụ thể, cần có danh sách tác động gồm:

- Lịch tương lai chưa hủy và nguồn lực đang được giữ.
- Lượt đang chờ phục vụ hoặc đang được quản lý tại điểm.
- Chỉ định còn việc, kết quả chưa công bố hoặc kết quả cần điều chỉnh.
- Khoản đã thu, khoản còn phải thu, yêu cầu hoàn và đối chiếu chưa xong.
- Quyền truy cập cần kết thúc hoặc chuyển giao.
- Bảng chỉ dẫn, tin xác nhận và thông tin địa điểm người bệnh đang sử dụng.

Thay đổi có hiệu lực trong tương lai không được sửa ngược địa điểm thực hiện của giao dịch quá khứ. Nếu dữ liệu cũ ghi sai, phải có nghiệp vụ sửa sai có lý do và lưu vết, tách khỏi việc cập nhật danh mục thông thường.

## 10. Sản phẩm mẫu: một lượt tại B, dịch vụ thực hiện tại A

### 10.1. Bối cảnh và đầu vào

Đây là một lần chạy giả lập độc lập với bốn bài thực hành. Dùng cấu trúc An Bình ở mục 3: một người bệnh đã được xác minh, mã `NB-M01`, đặt lịch `LH-1001` ngày 15/09/2026, 09:00–09:20 tại `D-KHAM-B1`, phòng `PH-B-201`. Giả định điểm còn hiệu lực, nguồn lực bắt buộc đều sẵn sàng và người thao tác có đúng quyền. Lượt `LK-1001` được tiếp nhận tại B; chỉ định `CD-1001` dùng mã dịch vụ giả lập `DVKT-M01`, do `DV-KB-B` yêu cầu, giao tiếp nhận công việc tại `D-MAU-B1` và thực hiện tại `D-XN-A1` thuộc `DV-XN`.

Riêng sản phẩm mẫu bổ sung hai điểm đã khai báo và còn hiệu lực trong ngày: `D-TRA-B` tại `CN-B`, do `DV-KB-B` quản lý để chuyển bản kết quả đã công bố cho người nhận đã xác minh theo quyền; `D-TNQ-B` tại `CN-B`, do `DV-TC` quản lý để thu và lập đề nghị hoàn theo phân công. Cả hai có vị trí quầy tại sảnh B, không dùng chung định danh với các quầy A.

Giá chốt 500.000 đồng; quyền lợi giả lập đã được xác minh và chấp nhận: người bệnh chịu 150.000, bảo hiểm 300.000, doanh nghiệp 50.000 đồng. Giả định luồng này không có cấp phát thuốc. Không tạo giao dịch thuốc chỉ để đủ các bước, không mô tả thao tác hoặc nội dung chuyên môn y tế.

### 10.2. Sản phẩm đầu ra: bộ liên kết và quy tắc nghiệm thu

Bảng dưới là hồ sơ đối chiếu cuối luồng thành công, đủ cho nhóm triển khai dựng dữ liệu kiểm thử và kiểm tra liên kết, không phải thông điệp FHIR.

| Bước | Bản ghi cuối luồng | Liên kết và trách nhiệm phải giữ |
|---|---|---|
| 1. Xác nhận lịch | `LH-1001`: đã đến | Người bệnh `NB-M01`, điểm dự kiến B, phòng dự kiến `PH-B-201`, khoảng 09:00–09:20 và các giữ chỗ nguồn lực |
| 2. Tiếp nhận | `LK-1001`: đã kết thúc theo quy tắc giả lập sau khi hoàn tất việc phục vụ | Tham chiếu `NB-M01`, `LH-1001`; nơi tiếp nhận `CN-B`, đơn vị quản lý `DV-KB-B` |
| 3. Giao chỉ định | `CD-1001`: hoàn thành | Thuộc `LK-1001`, dịch vụ `DVKT-M01`, đơn vị yêu cầu B; đơn vị thực hiện `DV-XN`, điểm thực hiện A |
| 4. Điều phối công việc | `CV-1001-B`, `CV-1001-A`: hoàn thành | Hai công việc cùng tham chiếu `CD-1001`; điểm tiếp nhận công việc B và điểm thực hiện A không bị ghi đè lẫn nhau; giữ chỗ đã kết thúc |
| 5. Công bố kết quả | `KQ-1001-v1`: đã công bố | Tham chiếu `CD-1001`, `CV-1001-A`; nơi thực hiện `CN-A`, người lập/duyệt có phân công hợp lệ và thời điểm công bố |
| 6. Trả kết quả | `TRA-1001`: đã chuyển cho đúng người nhận theo quyền | Tham chiếu đúng `KQ-1001-v1`; điểm trả `D-TRA-B`, người nhận `NB-M01` đã xác minh; lưu người chuyển và thời điểm; không biến B thành nơi thực hiện |
| 7. Ghi nhận phải thu | `PT-1001`: 500.000 đồng, đã đối chiếu đủ | Tham chiếu `CD-1001`, đơn vị tài chính `DV-TC`; giữ giá và ba phần chịu tiền đã chốt |
| 8. Thu và đối chiếu | `TH-1001-NB`: 150.000; `TH-1001-BH`: 300.000; `TH-1001-DN`: 50.000 đồng, đều thành công | Người bệnh trả tại `D-TNQ-B` với người thu được phân công hợp lệ; hai khoản bên thứ ba chỉ ghi thực nhận khi có xác nhận. Mỗi khoản tham chiếu `PT-1001` và đúng bên trả; tổng thực nhận 500.000 đồng, còn phải thu 0 |

Không dùng việc đóng lượt làm bằng chứng đã nhận đủ tiền. Trong lần chạy này, khi `LK-1001` vừa kết thúc, hai khoản bên thứ ba có thể vẫn đang chờ; chỉ đến bước 8, sau bằng chứng nhận tiền và đối chiếu, khoản phải thu mới được đánh dấu tất toán.

| Mã | Given — Điều kiện | When — Hành động | Then — Kết quả nghiệm thu |
|---|---|---|---|
| QT-01 | Điểm B có hiệu lực và các nguồn lực đều còn công suất | Xác nhận `LH-1001` | Lịch và giữ chỗ cùng thành công; nếu công suất đã thay đổi thì không xác nhận và không để giữ chỗ mồ côi |
| QT-02 | `NB-M01` đã được xác minh, người thao tác được tiếp nhận ở B | Mở `LK-1001` từ lịch | Liên kết đúng người và lịch, ghi nơi tiếp nhận B; không tạo hồ sơ người bệnh mới do chỉ định chuyển sang A |
| QT-03 | Điểm A được cấu hình nhận `DVKT-M01`, còn hiệu lực và có nguồn lực | A nhận `CV-1001-A` | Giữ đơn vị yêu cầu B và nơi thực hiện A trên những trường riêng; không đổi chủ thể của lượt |
| QT-04 | Công việc đã hoàn thành, người lập và người duyệt được phân quyền cho dịch vụ tại đơn vị thực hiện | Công bố `KQ-1001-v1` rồi chuyển cho B | Bản công bố truy được chỉ định và nơi thực hiện A; quyền đọc của B phải được kiểm tra theo nhiệm vụ, không phát sinh quyền sửa |
| QT-05 | Giá và phân bổ đã chốt, có bằng chứng từng khoản đã nhận | Đối chiếu `PT-1001` | Tổng bên chịu = 500.000; tổng thực nhận = 500.000; chỉ tất toán khi ba khoản được xác nhận, không lấy 300.000 dự kiến bảo hiểm làm tiền đã về |
| QT-06 | `D-XN-A1` tạm ngừng trước khi nhận việc | Đề nghị giao công việc đến A | Không giao vào điểm ngừng, không báo hoàn thành và không tạo kết quả giả; giữ chỉ định chờ điều phối với lý do, giao người có quyền tìm điểm thay thế hợp lệ |

### 10.3. Vì sao chọn thiết kế này và xử lý ngoại lệ

1. **Tách trách nhiệm khỏi địa điểm:** `DV-XN` chịu trách nhiệm chuyên môn vận hành còn `D-XN-A1` chỉ ra điểm thực hiện. Chuyển phòng trong A không tạo khoa mới hoặc đổi nơi tiếp nhận lượt B.
2. **Giữ chuỗi định danh nghiệp vụ:** hồ sơ, lịch, lượt, chỉ định, công việc và kết quả có mã riêng để truy ngược đầu-cuối. Hủy lịch hoặc đổi điểm không được làm mất tài liệu đã phát sinh.
3. **Kiểm tra theo hiệu lực và từng hành động:** dữ liệu danh mục đúng hôm qua không chứng minh điểm mở hôm nay; quyền lập không thay thế quyền duyệt. Có thể cho xem tình trạng công việc mà không cho đọc toàn bộ kết quả.
4. **Tách phân bổ khỏi dòng tiền:** ba bên chịu 500.000 đồng là một phép đối chiếu; ba khoản thực nhận là một phép đối chiếu khác. Đơn vị thực hiện A không tự quyết ai phải chịu phần bảo hiểm chưa trả.

Nhánh ngoại lệ `QT-06` dừng ở trạng thái chờ điều phối, không tự đổi sang một điểm chưa xác minh. Nếu tìm được điểm thay thế, người có quyền kiểm tra dịch vụ, nguồn lực, phạm vi truy cập và tác động quyền lợi/giá trước khi ghi thay đổi có lý do; giữ lịch sử điểm cũ và mới. Nếu không có điểm phù hợp, chuyển quyết định dời/hủy cho đúng người có quyền; nếu đã thu tiền thì áp dụng quy trình điều chỉnh và hoàn theo điều kiện thực tế, không xóa khoản thu.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả vận hành | Cách sửa hướng phân tích |
|---|---|---|
| Một bảng “phòng” chứa cả khoa, bộ phận và phòng vật lý | Đổi nơi làm việc vô tình đổi đơn vị chịu trách nhiệm | Tách đơn vị tổ chức, phòng vật lý và quan hệ sử dụng |
| Mỗi khoa bắt buộc chỉ có một chi nhánh | Nhân bản đơn vị dùng chung, phân quyền và báo cáo khó nhất quán | Xác minh khoa dùng chung hay khoa riêng; thêm quan hệ phạm vi khi cần |
| Dịch vụ gắn cứng với phòng | Chuyển phòng phải sửa cả danh mục dịch vụ | Tách dịch vụ, điểm cung cấp và lịch phân công phòng |
| Dùng tên “201” làm định danh | Hai địa điểm bị xem là cùng nguồn lực | Dùng mã ổn định, hiển thị thêm chi nhánh/khu/tầng |
| Lưu một chi nhánh cho cả lượt và tất cả chỉ định | Không phân biệt nơi tiếp nhận và nơi thực hiện | Đặt tên rõ từng vai trò địa điểm trên đúng đối tượng |
| Tạo hồ sơ người bệnh mới khi chuyển chi nhánh | Hồ sơ bị phân mảnh và khó nhận biết trùng | Tìm định danh trong phạm vi được phép, giữ mã cục bộ bằng liên kết |
| Gộp hồ sơ đồng thời gộp các lượt | Mất lịch sử và có thể sai tài chính | Tách quyết định định danh khỏi xử lý từng giao dịch |
| Cho quản trị danh mục toàn quyền xem kết quả | Phạm vi truy cập vượt nhu cầu công việc | Phân quyền quản trị cấu hình riêng với quyền xem nội dung |
| Hủy dịch vụ bằng cách xóa chỉ định và khoản thu | Không đối chiếu được tiền và công việc | Dùng trạng thái, giao dịch đảo/điều chỉnh và tham chiếu nguồn |
| Sửa kết quả bằng cách cập nhật bản đã công bố | Không biết ai đã nhận phiên bản nào | Dùng phiên bản, duyệt điều chỉnh và luồng thông báo |
| Ngừng điểm rồi chuyển toàn bộ lịch sử sang điểm mới | Báo cáo quá khứ sai nơi thực hiện | Giữ lịch sử, chỉ chuyển công việc tương lai bằng nghiệp vụ rõ ràng |

## Bài thực hành

Bốn ca dưới đây độc lập; không cộng số tiền hoặc nối các mã người bệnh giữa các ca. Người học chỉ đánh giá quy tắc vận hành và mô hình dữ liệu, không đánh giá nội dung chuyên môn y tế.

### Bài 1 — Ca A: đặt trùng lịch dù khác điểm

**Dữ kiện**

Ngày 15/09/2026, nhân sự giả lập `NS-01` được cấu hình là nguồn lực công suất một, làm việc tại `CN-A`. Hai điểm cùng dùng nguồn lực này:

| Lịch | Người bệnh | Điểm | Phòng | Thời gian | Nguồn lực | Trạng thái |
|---|---|---|---|---|---|---|
| `LH-A01` | `NB-A01` | `D-KHAM-A1` | `PH-A-201` | 08:00–08:20 | `NS-01` | Đã xác nhận |
| Đề nghị `LH-A02` | `NB-A02` | `D-KHAM-A2` | `PH-A-202` | 08:10–08:30 | `NS-01` | Chưa xác nhận |

`D-KHAM-A2` là điểm giả lập bổ sung, được phép cung cấp dịch vụ trong khung giờ này. Cả hai phòng đều rảnh đối với các nguồn lực khác. Không có thời gian chuẩn bị bổ sung. Tổ chức không cho phép vượt công suất của `NS-01`.

**Yêu cầu**

1. Có được xác nhận `LH-A02` không? Xung đột nằm ở cấp nào?
2. Nếu đề nghị chuyển `LH-A02` sang 08:20–08:40, kiểm tra nào đã đạt và những kiểm tra nào vẫn phải làm?
3. Nếu hai yêu cầu mới đồng thời tranh chấp khoảng 09:00–09:20 của `NS-01`, kết quả hệ thống phải bảo đảm điều gì?

**Đầu ra cần nộp:** bảng quyết định cho hai khung giờ được hỏi và một tiêu chí nghiệm thu khi hai yêu cầu đến đồng thời.

### Bài 2 — Ca B: hai hồ sơ ở hai chi nhánh có thể là cùng một người

**Dữ kiện**

| Hồ sơ | Họ tên giả lập | Ngày sinh | Điện thoại | Nơi tạo |
|---|---|---|---|---|
| `NB-B11` | Nguyễn Minh An | 12/03/1990 | 0900000011 | `CN-A` |
| `NB-B92` | Nguyễn Minh An | 12/03/1990 | 0900000011 | `CN-B` |

`NB-B11` có lượt `LK-B01` tại A, chỉ định `CD-B01` và kết quả đã công bố `KQ-B01-v1`. `NB-B92` có lịch `LH-B92` tại B và một khoản thu được liên kết với giao dịch của hồ sơ này. Chưa có kết luận xác minh hai hồ sơ là cùng một người. Theo quy tắc giả lập, tên, ngày sinh và số điện thoại trùng chỉ tạo cảnh báo nghi trùng; gộp hồ sơ cần bước xác minh và quyền duyệt riêng.

**Yêu cầu**

1. Có được tự gộp khi tiếp nhận thấy trùng ba trường không?
2. Sau khi xác minh hợp lệ và được duyệt gộp, thông tin nào cần được giữ?
3. Việc gộp có làm lượt `LK-B01` đổi từ chi nhánh A sang B không? Có được gộp hai giao dịch thu chỉ vì chung người bệnh không?
4. Cần lưu gì để có thể truy vết và xử lý nếu sau này phát hiện gộp nhầm?

**Đầu ra cần nộp:** quyết định xử lý nghi trùng trước xác minh, bảng liên kết cần giữ sau gộp và danh sách thông tin kiểm toán phục vụ tách lại nếu gộp nhầm.

### Bài 3 — Ca C: hủy dịch vụ đã thu tiền ở một chi nhánh, dự kiến thực hiện ở chi nhánh khác

**Dữ kiện**

Chỉ định `CD-C01` thuộc lượt tiếp nhận tại `CN-B`, được giao thực hiện tại `D-XN-A1`. Giá chốt là 500.000 đồng. Các bên chịu tiền đúng như bảng ở mục 8.2: người bệnh 150.000 đồng, bảo hiểm 300.000 đồng, doanh nghiệp 50.000 đồng.

Quầy thu tại B đã thu đủ 150.000 đồng từ người bệnh, giao dịch `TH-C01`. Chưa nhận tiền của hai bên còn lại và chưa gửi yêu cầu thanh toán cho họ. Dịch vụ chưa bắt đầu thực hiện; chưa có kết quả. Nguồn lực dự kiến vẫn đang được giữ. Theo chính sách giả lập đã phê duyệt, được hủy toàn bộ không phí và hoàn đủ phần người bệnh đã trả. Người đề nghị hủy không có quyền tự duyệt hoàn.

**Yêu cầu**

1. Chỉ đổi trạng thái `CD-C01` sang hủy đã đủ chưa?
2. Cần giải phóng nguồn lực ở đâu và cập nhật công việc nào?
3. Người bệnh được hoàn bao nhiêu? Hai bên còn lại được hoàn bao nhiêu?
4. Hồ sơ cần thể hiện thế nào nếu đã duyệt hoàn nhưng giao dịch hoàn tiền thất bại?

**Đầu ra cần nộp:** bảng trạng thái dịch vụ/công việc/nguồn lực/tài chính và bảng số tiền hoàn cho ba bên, gồm cả trạng thái khi lệnh hoàn thất bại.

### Bài 4 — Ca D: điều chỉnh kết quả đã công bố

**Dữ kiện**

Chỉ định `CD-D01` được yêu cầu từ lượt tại `CN-B`, thực hiện ở `D-XN-A1` thuộc A. Kết quả `KQ-D01-v1` đã được người có quyền duyệt công bố. Sau đó, đơn vị thực hiện phát hiện một trường thông tin hành chính trên bản công bố bị nhập sai. Tình huống chỉ yêu cầu sửa thông tin hành chính, không thay đổi hoặc diễn giải thông số chuyên môn.

Quy tắc giả lập: mọi thay đổi sau công bố phải tạo phiên bản điều chỉnh, có lý do, người sửa, người duyệt và thời điểm hiệu lực. Bản gốc phải truy xuất được bởi người có quyền. Nhóm đã nhận bản cũ cần được thông báo theo luồng nội bộ đã cấu hình và có ghi nhận việc chuyển thông báo.

**Yêu cầu**

1. Có được mở khóa `v1`, sửa và lưu đè không?
2. Phiên bản `v2` phải tham chiếu những đối tượng nào?
3. Khi tiếp nhận B tra cứu bản hiện hành, cần thấy gì? Người có quyền kiểm tra lịch sử cần thấy gì?
4. Quyền sửa có phát sinh chỉ vì người dùng thuộc đơn vị đã yêu cầu dịch vụ không?

**Đầu ra cần nộp:** mô hình liên kết hai phiên bản, ma trận quyền sửa/duyệt/xem và quy tắc hiển thị, thông báo khi bản điều chỉnh chưa duyệt và đã công bố.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Đáp án Bài 1 — Ca A

Không xác nhận `LH-A02` ở 08:10–08:30 vì `NS-01` bị chiếm dụng đồng thời 08:10–08:20. Hai điểm và hai phòng khác nhau không loại bỏ xung đột nhân sự dùng chung.

Khoảng 08:20–08:40 không trùng `LH-A01` theo quy ước `[bắt đầu, kết thúc)` và giả định không có thời gian chuẩn bị. Vẫn phải kiểm tra lịch mới nhất của nhân sự, giờ hoạt động, điểm có cung cấp dịch vụ, phòng, thiết bị, công suất và lịch người bệnh. Việc đổi giờ chỉ giải quyết xung đột đã biết, không chứng minh mọi điều kiện khác đã đạt.

Hai yêu cầu đồng thời tranh một nguồn lực công suất một chỉ được tối đa một yêu cầu xác nhận. Yêu cầu còn lại phải biết bị từ chối do xung đột, không được tạo lịch xác nhận thiếu nguồn lực hoặc giữ nguồn lực mà không có lịch hợp lệ.

### Đáp án Bài 2 — Ca B

Ba trường trùng tạo nghi vấn, chưa phải kết luận danh tính. Tiếp nhận thực hiện quy trình xác minh hoặc chuyển yêu cầu cho người có quyền, không tự gộp.

Sau khi đủ điều kiện gộp:

- Chọn định danh tồn tại sau gộp theo quy tắc được phê duyệt, giữ các mã cũ như định danh liên kết có truy vết.
- Liên kết lịch, lượt, chỉ định, kết quả và khoản thu đến đúng người đã xác minh, nhưng giữ nguyên mã và lịch sử giao dịch.
- Giữ chi nhánh tiếp nhận/thực hiện và đơn vị chịu trách nhiệm của từng giao dịch. `LK-B01` vẫn là lượt tại A.
- Không gộp lượt khám hoặc cộng gộp các giao dịch thu chỉ vì đã xác định cùng một người. Những giao dịch đó có nguồn, trạng thái và chứng từ riêng.
- Lưu nguồn hồ sơ, bằng chứng xác minh theo quyền được phép, quyết định gộp, người duyệt, thời điểm và ánh xạ các liên kết trước/sau.

Khi phát hiện gộp nhầm, việc tách lại cần quy trình riêng có duyệt, xem xét cả giao dịch phát sinh sau gộp và truy vết được từng thay đổi. Một thao tác “hoàn tác” mù có thể đưa kết quả hoặc tiền sang sai người.

### Đáp án Bài 3 — Ca C

Hủy chỉ định là một phần của luồng, chưa hoàn tất nghĩa vụ tài chính. Cần thông báo cho nơi thực hiện A, kết thúc công việc chờ theo trạng thái phù hợp, giải phóng nguồn lực đang giữ và ghi lý do hủy. Chi nhánh B là nơi tiếp nhận và đã thu tiền, nhưng không vì thế mà công việc tại A tự biến mất.

Số tiền kiểm chứng:

| Khoản | Xử lý trong tình huống |
|---|---|
| 150.000 đồng đã thu từ người bệnh | Đề nghị và duyệt hoàn 150.000 đồng, tham chiếu `TH-C01` |
| 300.000 đồng dự kiến bảo hiểm chịu | Hủy nghĩa vụ/yêu cầu dự kiến tương ứng; hoàn tiền bằng 0 vì chưa nhận tiền |
| 50.000 đồng dự kiến doanh nghiệp chịu | Hủy nghĩa vụ/yêu cầu dự kiến tương ứng; hoàn tiền bằng 0 vì chưa nhận tiền |
| 500.000 đồng khoản phải thu gốc | Điều chỉnh/hủy bằng giao dịch có tham chiếu, không xóa dấu vết giá và phân bổ ban đầu |

Tổng thực thu trước hoàn là 150.000 đồng, nên tổng hoàn thực tế là 150.000 đồng, không phải 500.000 đồng. Đây là ca được hủy toàn bộ không phí; không suy rộng cách xử lý này cho dịch vụ đã thực hiện hoặc thỏa thuận khác.

Nếu lệnh hoàn thất bại, chỉ định vẫn có thể ở trạng thái đã hủy, nhưng tài chính phải hiển thị còn nghĩa vụ hoàn 150.000 đồng và trạng thái hoàn thất bại/chờ xử lý. Chỉ đánh dấu đã hoàn khi có bằng chứng giao dịch thành công. Việc gửi lại phải tránh hoàn hai lần cho cùng nghĩa vụ.

### Đáp án Bài 4 — Ca D

Không ghi đè `v1`. Tạo `KQ-D01-v2` liên kết với `CD-D01`, lần thực hiện liên quan nếu có, `KQ-D01-v1`, nơi thực hiện A, đơn vị chịu trách nhiệm, người sửa/duyệt và lý do. Lưu thời điểm công bố từng phiên bản; không sửa thời điểm gốc để làm như chưa từng có điều chỉnh.

Khi `v2` đã được duyệt công bố, màn hình tra cứu hiển thị bản hiện hành có dấu hiệu đã điều chỉnh, phiên bản và thời điểm phù hợp. Người có quyền kiểm tra lịch sử xem được `v1`, `v2` và chuỗi thay đổi. Nếu `v2` còn chờ duyệt thì chưa thay thế bản công bố hiện hành; cần hiển thị tình trạng đang xử lý theo quyền của từng người dùng.

Quyền sửa không phát sinh từ việc thuộc chi nhánh B hoặc đơn vị yêu cầu. Phải có quyền đối với loại kết quả, đơn vị thực hiện và hành động điều chỉnh. Luồng thông báo cho nhóm đã nhận bản cũ cần được ghi nhận; công bố `v2` không chứng minh mọi người nhận đã đọc bản mới.

</details>

## Câu hỏi tự kiểm tra

1. Một khoa dùng chung A và B có buộc phải tạo hai mã khoa không? Điều gì quyết định việc tách mã?
2. Vì sao mã phòng `201` không đủ làm định danh toàn hệ thống, dù nhân viên tại mỗi chi nhánh đều nhận ra biển tên đó?
3. Một điểm có cấu hình cung cấp dịch vụ nghĩa là chắc chắn đặt được lịch hôm nay hay không? Còn thiếu những kiểm tra nào?
4. Khi lịch hẹn bị hủy trước ngày đến, hệ thống có nhất thiết phải tạo rồi hủy một lượt khám tương ứng không? Vì sao?
5. Quyền quản trị danh mục điểm có bao hàm quyền đọc mọi kết quả tại điểm đó không? Nêu ranh giới cần kiểm tra.
6. Một chỉ định do B yêu cầu, A thực hiện và quầy B thu tiền cần giữ những vai trò địa điểm nào riêng biệt? Vì sao không chỉ lưu một chi nhánh?
7. Điều gì xảy ra với lịch sử kết quả và khoản thu khi một điểm ngừng hoạt động? Vì sao chuyển toàn bộ sang điểm mới là sai?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–7</summary>

1. **Không bắt buộc.** Nếu là cùng đơn vị chịu trách nhiệm thì dùng một định danh với quan hệ phân công tại A/B và khoảng hiệu lực. Chỉ tách khi thực sự có hai đơn vị quản lý, phê duyệt và trách nhiệm độc lập; tên giống hay khác không đủ quyết định.
2. **Biển tên không duy nhất ngoài ngữ cảnh chi nhánh.** Hai phòng 201 tại A/B là hai nơi và có thể có lịch độc lập. Dùng mã ổn định như `PH-A-201`, `PH-B-201`, kèm chi nhánh/khu/tầng để hiển thị đúng nơi.
3. **Chưa đủ.** Phải kiểm tra điểm và quan hệ cung cấp còn hiệu lực, giờ hoạt động, nguồn lực/công suất thực tế, chính sách lịch người bệnh và quyền thao tác. Danh mục chỉ mô tả khả năng cấu hình chứ không xác nhận một chỗ đang rảnh.
4. **Không nhất thiết.** Lịch là dự kiến phục vụ, lượt là lần tiếp nhận theo quy tắc cơ sở. Nếu chưa tiếp nhận và quy tắc không yêu cầu mở lượt thì giữ lịch đã hủy cùng lịch sử, không dựng một lượt khám giả.
5. **Không.** Quản trị cấu hình khác quyền xem nội dung. Quyền đọc kết quả phải được kiểm tra riêng theo vai trò, phạm vi, quan hệ công việc và hành động; việc biết mã điểm không chứng minh nhu cầu đọc hồ sơ.
6. **Giữ nơi tiếp nhận/đơn vị quản lý lượt B, đơn vị yêu cầu B, điểm tiếp nhận công việc nếu có, đơn vị/điểm thực hiện A, điểm trả kết quả và điểm thu/hoàn B theo thực tế.** Các vai trò có trách nhiệm và báo cáo khác nhau; một trường chi nhánh làm mất nguồn gốc khi chúng không trùng nhau.
7. **Lịch sử giữ nguyên nơi phát sinh.** Điểm cũ chuyển trạng thái cùng thời điểm hiệu lực, vẫn truy được giao dịch theo quyền. Chỉ chuyển công việc tương lai qua quyết định có lưu vết; gán toàn bộ dữ liệu cũ sang điểm mới làm sai báo cáo, đối chiếu và trách nhiệm trả kết quả.

</details>

## Checklist nghiệm thu

Bộ quyết định trước khi chốt mô hình phải có bằng chứng đạt cho từng mục sau, không chỉ một sơ đồ cây:

- [ ] Có từ điển được chủ sở hữu nghiệp vụ xác nhận cho cơ sở, chi nhánh, khoa/phòng chức năng, phòng vật lý và điểm dịch vụ; không dùng một thực thể thay tất cả.
- [ ] Mỗi khoa dùng chung hoặc riêng được xác định bằng đơn vị chịu trách nhiệm; quan hệ khoa–chi nhánh có bội số và khoảng hiệu lực, cây quản lý không có vòng lặp.
- [ ] Mỗi điểm chỉ rõ chi nhánh, đơn vị chịu trách nhiệm và loại công việc tiếp nhận/thực hiện/trả kết quả/thu tiền; không có tham chiếu đến mã đơn vị chưa tồn tại.
- [ ] Quan hệ dịch vụ–điểm và điểm–phòng có hiệu lực; thử đổi phòng theo ca không làm thay đổi địa điểm lịch sử của giao dịch cũ.
- [ ] Đã thử hai điểm tranh cùng nhân sự công suất một: lịch chồng không cùng xác nhận; ca đồng thời không tạo hai giữ chỗ vượt công suất hoặc giữ chỗ mồ côi.
- [ ] Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả bằng mã/liên kết riêng; thử hủy lịch trước tiếp nhận không sinh lượt giả.
- [ ] Ca nghi trùng ở hai chi nhánh không tự gộp theo tên/ngày sinh/điện thoại; sau gộp có duyệt vẫn giữ mã cũ, nguồn hồ sơ, lượt và khoản thu, có quy trình xử lý gộp nhầm.
- [ ] Chỉ định đi qua A/B lưu riêng nơi yêu cầu, điểm tiếp nhận công việc, nơi thực hiện, nơi trả kết quả, thu/hoàn; truy ngược được đơn vị và địa điểm thực tế.
- [ ] Ma trận quyền có vai trò, phạm vi, quan hệ công việc và hành động; thử tài khoản quản trị cấu trúc không xem kết quả và người yêu cầu B không tự sửa kết quả A nếu thiếu quyền.
- [ ] Từng khoản phải thu đối chiếu được tổng các bên chịu; tiền dự kiến, được chấp nhận và thực nhận tách riêng. Ca hủy 500.000 đồng chỉ hoàn 150.000 đồng đã thực thu, có duyệt và chống hoàn lặp.
- [ ] Ca sửa thông tin hành chính sau công bố tạo phiên bản mới, giữ bản cũ, lý do/người sửa/người duyệt/thời điểm và ghi nhận chuyển thông báo; bản chờ duyệt không âm thầm thay bản hiện hành.
- [ ] Thử ngừng điểm có danh sách lịch tương lai, việc đang mở, tồn thuốc nếu có, kết quả, nghĩa vụ thu/hoàn và đối chiếu; không xóa lịch sử hoặc để dữ liệu vượt quyền sau chuyển giao.

## Tổng kết

Nếu sơ đồ vẫn trả lời mọi câu hỏi bằng duy nhất một “khoa/phòng”, mô hình chưa đủ rõ. Đích đến là liên kết đúng **ai chịu trách nhiệm, ở đâu, làm việc gì, vào thời điểm nào và với quyền hạn nào**, đồng thời bảo toàn hồ sơ người bệnh, lịch sử phục vụ và nghĩa vụ tài chính.

## Tài liệu tham khảo

Các tài liệu dưới đây thuộc bản phát hành cố định HL7 FHIR R4 v4.0.1, dùng để đối chiếu ranh giới khái niệm. Chúng không thay thế quy định cấp phép, phân quyền hay hợp đồng bảo hiểm tại cơ sở; mô hình bài học không tuyên bố là đặc tả triển khai FHIR.

1. [HL7 FHIR R4 — Organization](https://hl7.org/fhir/R4/organization.html): tra Scope and Usage, Boundaries and Relationships và `partOf` để phân biệt đơn vị tổ chức với cấu trúc địa điểm.
2. [HL7 FHIR R4 — Location](https://hl7.org/fhir/R4/location.html): tra ranh giới với Organization, định danh, trạng thái, phân cấp địa điểm và đơn vị quản lý nơi cung cấp dịch vụ.
3. [HL7 FHIR R4 — HealthcareService](https://hl7.org/fhir/R4/healthcareservice.html): tra `providedBy`, `location` và quan hệ với Schedule để mô tả dịch vụ được cung cấp bởi đơn vị tại các địa điểm; không đồng nhất với một chỉ định cụ thể.
4. [HL7 FHIR R4 — Schedule](https://hl7.org/fhir/R4/schedule.html): tra mục Actor và Checking availability để xác định những lịch nguồn lực phải cùng kiểm tra; dữ liệu lịch khả dụng tách với dữ liệu cuộc hẹn có thông tin người bệnh.
