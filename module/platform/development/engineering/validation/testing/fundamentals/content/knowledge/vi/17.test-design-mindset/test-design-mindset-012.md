# Nhận diện những tổ hợp chưa được kiểm chứng

Một chức năng đăng ký lớp có thể được kiểm thử riêng với tài khoản học viên, riêng trên trình duyệt desktop, riêng khi mạng ổn định và riêng khi lớp còn chỗ. Từng ca đều PASS. Nhưng điều gì xảy ra khi học viên dùng điện thoại qua mạng chập chờn đúng lúc lớp chỉ còn một chỗ? Điều gì xảy ra khi giảng viên mở trang danh sách trong khi quyền phân công vừa bị thu hồi? Một lỗi có thể chỉ xuất hiện khi nhiều yếu tố cùng tác động, dù từng yếu tố đã được thử riêng.

Đó là vấn đề của **tương tác giữa các yếu tố (factor interactions)**. Một test suite có thể bao phủ nhiều giá trị riêng lẻ nhưng vẫn bỏ sót các tổ hợp quan trọng giữa vai trò, trạng thái dữ liệu, thiết bị, cấu hình, thời điểm, mạng và phụ thuộc. Người thiết kế kiểm thử cần nhìn ra những tổ hợp chưa được kiểm chứng, xác định tổ hợp nào có ý nghĩa, rồi chọn tập ca đủ mạnh theo rủi ro và chi phí.

Bài học thuộc chương **Tư duy thiết kế ca** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào cách mô hình hóa yếu tố, phát hiện khoảng trống tổ hợp, dùng pairwise và t-way testing, xử lý ràng buộc, bổ sung tổ hợp rủi ro cao và chứng minh phạm vi đã kiểm tra.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao kiểm tra từng yếu tố riêng lẻ chưa đủ để phát hiện lỗi tương tác.
2. Xác định factor, value/level, trạng thái, điều kiện và ràng buộc hợp lệ của một tính năng.
3. Ước lượng sự bùng nổ số tổ hợp khi nhiều yếu tố có nhiều giá trị.
4. Phân biệt exhaustive testing, one-factor-at-a-time, pairwise và t-way combinatorial testing.
5. Đọc ma trận kiểm thử để nhận diện cặp, bộ ba hoặc tổ hợp rủi ro chưa xuất hiện.
6. Xây dựng tập ca pairwise có xét ràng buộc và bổ sung mixed-strength cho vùng rủi ro cao.
7. Kết hợp tổ hợp tĩnh với trạng thái, thứ tự hành động, concurrency và thời điểm.
8. Đánh giá combination coverage theo số lượng và trọng số rủi ro, đồng thời ghi rõ giới hạn.
9. Chuẩn bị fixture, môi trường, seed và evidence để tái hiện tổ hợp thất bại.

## 1. Vì sao phải kiểm tra tổ hợp?

### 1.1. Kiểm tra riêng từng yếu tố có thể bỏ sót lỗi tương tác

Giả sử nhóm kiểm thử đã có:

- Học viên đăng ký lớp trên desktop: PASS.
- Học viên đăng ký lớp trên mobile: PASS.
- Mạng ổn định: PASS.
- Mạng chập chờn: PASS.
- Lớp còn nhiều chỗ: PASS.
- Lớp chỉ còn một chỗ: PASS.

Những kết quả riêng lẻ không chứng minh rằng mọi kết hợp đều hoạt động. Khi mobile gửi lại request do timeout, trong lúc một học viên khác chiếm chỗ cuối, lỗi có thể xuất hiện ở cơ chế idempotency hoặc đồng bộ capacity. Tương tác giữa thiết bị, mạng, concurrency và trạng thái lớp có thể tạo ra một đường đi chưa từng được chạy.

Một số lỗi thường chỉ xuất hiện khi:

- Một vai trò cụ thể dùng một chức năng trong một trạng thái dữ liệu cụ thể.
- Một browser kết hợp với một locale hoặc cấu hình accessibility.
- Một feature flag bật trong khi dependency đang ở phiên bản cũ.
- Retry xảy ra đúng lúc transaction đã commit nhưng response bị mất.
- Một quyền bị thu hồi trong khi session cũ vẫn còn hiệu lực.
- Nhiều request cùng cập nhật một tài nguyên ở ranh giới capacity.
- Dữ liệu Unicode, timezone hoặc định dạng số kết hợp với một locale cụ thể.

### 1.2. Ví dụ: từng chiều đều PASS nhưng tổ hợp FAIL

Một hệ thống hỗ trợ hai loại client và hai trạng thái mạng:

| Client | Mạng | Kết quả đã biết |
| --- | --- | --- |
| Desktop | Ổn định | PASS |
| Desktop | Chập chờn | PASS |
| Mobile | Ổn định | PASS |
| Mobile | Chập chờn | Chưa kiểm tra |

Nếu test suite chỉ thử ba dòng đầu, mọi giá trị riêng lẻ đã xuất hiện: Desktop, Mobile, ổn định và chập chờn. Tuy nhiên cặp Mobile + chập chờn vẫn thiếu. Có thể lỗi chỉ xuất hiện khi ứng dụng mobile retry upload theo cách khác desktop.

Ví dụ này nhỏ, nhưng khi có nhiều yếu tố, số tổ hợp tăng rất nhanh. Người kiểm thử cần một cách có hệ thống để nhận diện khoảng trống thay vì dựa vào trí nhớ.

### 1.3. Tương tác có thể là nguồn defect

Defect tương tác có thể nằm ở:

- **Điều kiện:** một nhánh chỉ được kích hoạt khi hai điều kiện cùng đúng.
- **Trạng thái:** hành động hợp lệ ở trạng thái A nhưng sai ở trạng thái B.
- **Dữ liệu:** hai trường riêng lẻ hợp lệ nhưng kết hợp lại vi phạm quy tắc.
- **Cấu hình:** một feature flag hoặc phiên bản dependency thay đổi cách xử lý.
- **Thời gian:** hai sự kiện đến theo thứ tự hoặc khoảng cách đặc biệt.
- **Phân quyền:** role hợp lệ nhưng không có quyền trên object/tenant cụ thể.
- **Môi trường:** browser, network, timezone hoặc locale tạo ra hành vi khác.

Một test suite mạnh phải có cách tìm và quản lý các tương tác có ý nghĩa này.

## 2. Mô hình hóa yếu tố và giá trị

Trước khi tạo tổ hợp, cần biết các chiều nào có thể ảnh hưởng đến hành vi.

### 2.1. Factor là gì?

**Factor** là một yếu tố đầu vào hoặc điều kiện có thể thay đổi kết quả kiểm thử. Mỗi factor có một tập giá trị hoặc mức (levels).

Ví dụ với luồng nộp bài:

| Factor | Các value/level |
| --- | --- |
| Vai trò | Học viên, giảng viên |
| Thiết bị | Desktop, mobile |
| Mạng | Ổn định, độ trễ cao |
| Trạng thái lớp | OPEN, CLOSED |
| Kích thước tệp | Nhỏ, gần giới hạn, vượt giới hạn |
| Định dạng tệp | PDF, DOCX |
| Session | Còn hiệu lực, hết hạn |
| Feature flag | Bật, tắt |

Factor có thể là thuộc tính người dùng, dữ liệu, cấu hình, môi trường, trạng thái, phiên bản hoặc hành vi phụ thuộc. Không nên chỉ nghĩ đến input trên form.

### 2.2. Chọn factor có ý nghĩa

Một factor nên được đưa vào mô hình khi có lý do hợp lý rằng nó ảnh hưởng tới hành vi hoặc rủi ro:

- Được nêu trong requirement hoặc contract.
- Có nhánh xử lý riêng trong code.
- Có lịch sử defect hoặc incident.
- Tạo khác biệt về quyền, dữ liệu hoặc môi trường.
- Có khả năng tương tác với factor khác.
- Thay đổi thường xuyên hoặc nằm trong phạm vi release.

Không cần đưa mọi thuộc tính vào một ma trận. Một factor không liên quan có thể làm tập tổ hợp phình to và tạo test ít giá trị. Ghi rõ lý do chọn hoặc loại factor giúp người review hiểu phạm vi.

### 2.3. Phân biệt factor, value và test data

- **Factor:** loại điều kiện, ví dụ trạng thái session.
- **Value/level:** giá trị của factor, ví dụ ACTIVE hoặc EXPIRED.
- **Test data:** dữ liệu cụ thể để thực hiện, ví dụ session fixture S-TEST-07 được cấu hình hết hạn.

Một value có thể được đại diện bởi nhiều bộ dữ liệu. Ví dụ level “file gần giới hạn” có thể có tệp đúng ngưỡng, thấp hơn một byte và cao hơn một byte. Khi boundary quan trọng, hãy biểu diễn những mức này thành các level riêng hoặc test bổ sung.

### 2.4. Phân vùng giá trị trước khi kết hợp

Không nên lấy từng giá trị ngẫu nhiên rồi tạo ma trận. Hãy dùng các kỹ thuật black-box đã biết để rút gọn và chọn mức đại diện:

- Equivalence partitioning: gom các giá trị được xử lý tương tự.
- Boundary value analysis: giữ lại giá trị ngay dưới, tại và ngay trên biên.
- State transition: chọn trạng thái và chuyển trạng thái có ý nghĩa.
- Decision table: xác định các điều kiện quyết định hành động.
- Risk analysis: thêm giá trị đặc biệt có hậu quả lớn.

Ví dụ factor “kích thước tệp” không cần hàng triệu giá trị. Có thể dùng ba level: nhỏ hợp lệ, đúng giới hạn, vượt giới hạn. Nếu có khác biệt xử lý giữa 0 byte và tệp nhỏ, thêm level rỗng.

### 2.5. Xác định ràng buộc giữa factor

Không phải mọi tổ hợp đều có thể xảy ra hoặc có ý nghĩa:

- Role học viên có thể nộp bài; role giảng viên có thể chấm bài.
- Một session EXPIRED không thể đồng thời là session ACTIVE trong cùng thời điểm.
- Một browser version chỉ tồn tại trên một số hệ điều hành.
- Feature flag chỉ bật trên tenant thử nghiệm.
- File vượt giới hạn có thể bị từ chối trước khi đi tới bước lưu.

Các điều kiện như vậy được gọi là **constraints**. Phải ghi rõ tổ hợp bị cấm, tổ hợp không áp dụng và tổ hợp chưa biết. Nếu không, công cụ sinh test có thể tạo ca vô nghĩa hoặc nhóm có thể vô tình bỏ qua một tổ hợp hợp lệ.

## 3. Sự bùng nổ tổ hợp

### 3.1. Exhaustive testing

Nếu có n factor với số level tương ứng là \(v_1, v_2, \ldots, v_n\), số tổ hợp đầy đủ là:

\[
N = \prod_{i=1}^{n} v_i
\]

Ví dụ:

| Factor | Số level |
| --- | ---: |
| Role | 3 |
| Browser | 4 |
| Network | 2 |
| Locale | 3 |
| Session state | 2 |
| Feature flag | 2 |
| **Tổng số tổ hợp** | **288** |

Chỉ sáu factor đã tạo 288 tổ hợp. Nếu thêm version, timezone, file type, concurrency và trạng thái dữ liệu, số lượng có thể tăng lên hàng nghìn hoặc hàng triệu.

Exhaustive testing hữu ích khi không gian nhỏ, điều kiện có thể liệt kê đầy đủ và rủi ro yêu cầu kiểm tra toàn bộ. Với hệ thống lớn, thường không khả thi để chạy tất cả tổ hợp trên mọi build.

### 3.2. One-factor-at-a-time (OFAT)

OFAT thay đổi một yếu tố trong khi giữ các yếu tố khác cố định. Cách này dễ hiểu khi khảo sát ảnh hưởng riêng của từng factor, nhưng có thể bỏ sót tương tác.

Ví dụ baseline là học viên + desktop + mạng ổn định. Các ca tiếp theo lần lượt đổi role, thiết bị hoặc mạng. Nếu không thử đồng thời mobile + mạng chập chờn, lỗi tương tác giữa hai yếu tố vẫn chưa được kiểm chứng.

OFAT không vô ích; nó phù hợp để cô lập một biến hoặc tìm ảnh hưởng chính. Nhưng không nên dùng nó làm bằng chứng duy nhất cho các rủi ro tương tác.

### 3.3. Pairwise testing

**Pairwise testing** (kiểm thử theo cặp) chọn tập test sao cho với mỗi cặp factor, mọi cặp giá trị hợp lệ của chúng xuất hiện ít nhất một lần trong tập test.

Ví dụ với ba factor nhị phân:

- Vai trò: Học viên, Giảng viên.
- Thiết bị: Desktop, Mobile.
- Mạng: Ổn định, Chập chờn.

Exhaustive cần \(2 \times 2 \times 2 = 8\) tổ hợp. Một tập pairwise có thể dùng bốn ca:

| Test | Vai trò | Thiết bị | Mạng |
| --- | --- | --- | --- |
| C1 | Học viên | Desktop | Ổn định |
| C2 | Học viên | Mobile | Chập chờn |
| C3 | Giảng viên | Desktop | Chập chờn |
| C4 | Giảng viên | Mobile | Ổn định |

Kiểm tra coverage:

- Vai trò × Thiết bị: cả bốn cặp đều xuất hiện.
- Vai trò × Mạng: cả bốn cặp đều xuất hiện.
- Thiết bị × Mạng: cả bốn cặp đều xuất hiện.

Tập bốn ca bao phủ tất cả cặp giá trị của ba factor nhị phân, trong khi exhaustive cần tám ca. Tuy nhiên, pairwise không bao phủ mọi tổ hợp ba yếu tố. Nếu defect chỉ xuất hiện khi Giảng viên + Mobile + Chập chờn cùng xảy ra, tập này chưa chắc phát hiện được.

### 3.4. T-way combinatorial testing

Pairwise là trường hợp t = 2. **t-way testing** yêu cầu mọi tổ hợp hợp lệ của từng nhóm t factor xuất hiện ít nhất một lần.

- 2-way: mọi cặp giá trị giữa từng cặp factor.
- 3-way: mọi tổ hợp giá trị hợp lệ của từng bộ ba factor.
- 4-way: mọi tổ hợp giá trị hợp lệ của từng bộ bốn factor.

Tăng t thường tăng số test cần chạy. Lựa chọn t phụ thuộc rủi ro, lịch sử defect, cấu trúc hệ thống và chi phí. Không có một mức t cố định phù hợp cho mọi tính năng.

### 3.5. Covering array và công cụ sinh tổ hợp

Một **covering array** là cách biểu diễn tập test có bảo đảm bao phủ tương tác ở mức t đã chọn, với số level và constraint xác định. Các công cụ combinatorial test generation có thể sinh tập ca nhỏ hơn exhaustive.

Công cụ giúp giảm thao tác thủ công, nhưng kết quả vẫn cần review:

- Factor và level có đúng test basis không?
- Constraint có đầy đủ và chính xác không?
- Các tổ hợp rủi ro cao có được thêm riêng không?
- Test data có thực thi được trên môi trường thật không?
- Có tổ hợp nào bị loại do cấu hình công cụ sai?

Không nên coi file output từ công cụ là test suite hoàn chỉnh nếu chưa xác minh mô hình và expected.

## 4. Nhận diện khoảng trống trong ma trận hiện có

### 4.1. Lập inventory các factor

Trước hết, ghi các factor, level, nguồn và owner:

| Factor | Level | Nguồn | Lý do có thể ảnh hưởng |
| --- | --- | --- | --- |
| Role | Học viên, Giảng viên, Quản trị | Access policy | Khác quyền và hành động |
| Browser | Browser A, Browser B | Hỗ trợ sản phẩm | Khác API/file handling |
| Network | Ổn định, chập chờn | NFR | Retry và timeout |
| Class state | OPEN, FULL, CLOSED | Business rule | Khác kết quả đăng ký |
| Session | ACTIVE, EXPIRED | Auth policy | Quyền thực hiện request |

### 4.2. Ghi lại những ca đã có

Không thể nhận diện khoảng trống nếu không biết test suite hiện tại đã thử gì. Với mỗi test run, ghi các giá trị factor thực tế, không chỉ tên ca.

| Test ID | Role | Browser | Network | Class state | Session |
| --- | --- | --- | --- | --- | --- |
| T01 | Học viên | Browser A | Ổn định | OPEN | ACTIVE |
| T02 | Học viên | Browser B | Ổn định | OPEN | ACTIVE |
| T03 | Giảng viên | Browser A | Chập chờn | OPEN | ACTIVE |
| T04 | Học viên | Browser A | Ổn định | FULL | ACTIVE |
| T05 | Quản trị | Browser B | Ổn định | CLOSED | ACTIVE |

Ma trận này cho biết mỗi ca đã chạy, nhưng chưa tự nói các cặp nào còn thiếu. Cần lập bảng pair coverage hoặc dùng công cụ đọc dữ liệu test để đối chiếu các cặp hợp lệ.

### 4.3. Tạo bảng cặp factor

Với mỗi cặp factor, liệt kê các cặp level hợp lệ và đánh dấu:

- Covered: đã có test run thực thi tổ hợp.
- Missing: chưa xuất hiện.
- Invalid: tổ hợp không thể xảy ra theo constraint.
- Unknown: chưa rõ hợp lệ hay không, cần xác minh.
- Planned: đã có ca nhưng chưa chạy.

Không đánh dấu Covered chỉ vì test case đã được viết. Coverage thực thi cần dựa trên test run thành công tới điểm kiểm tra liên quan và evidence phù hợp.

### 4.4. Ví dụ khoảng trống

Từ ma trận T01–T05, có thể thấy:

- Học viên + Browser B đã có, nhưng chỉ với mạng ổn định.
- Học viên + Browser A + FULL đã có, nhưng chưa thử session hết hạn.
- Giảng viên + Browser A + mạng chập chờn đã có, nhưng chỉ với lớp OPEN.
- Quản trị + Browser B + CLOSED đã có, nhưng chưa biết thao tác nào phù hợp với role này.
- Không có test Browser B + mạng chập chờn.
- Không có test Session EXPIRED kết hợp với lớp FULL hoặc CLOSED.

Đây là các tín hiệu khoảng trống, không phải kết luận rằng mọi tổ hợp đều cần chạy. Cần kiểm tra constraint, rủi ro và mục tiêu hành động trước khi bổ sung ca.

## 5. Quy trình thiết kế tập tổ hợp theo rủi ro

Một quy trình thực tế có thể gồm các bước sau.

### Bước 1 – Xác định mục tiêu và test basis

Chọn hành trình, requirement, API, component hoặc rủi ro cần kiểm tra. Ghi phiên bản tài liệu và build liên quan.

### Bước 2 – Xác định factor và level

Liệt kê các yếu tố có thể làm thay đổi kết quả: role, state, data class, browser, device, network, locale, timezone, feature flag, dependency version, concurrency và thời điểm.

### Bước 3 – Rút gọn level có căn cứ

Dùng equivalence partitioning, boundary values và state model để chọn mức đại diện. Giữ riêng các biên hoặc trạng thái rủi ro cao; không gộp hai level nếu chúng có cách xử lý khác nhau.

### Bước 4 – Xác định constraints

Liệt kê tổ hợp không hợp lệ, không áp dụng và điều kiện phụ thuộc. Xác minh constraint với product, architecture hoặc owner của policy.

### Bước 5 – Đánh giá rủi ro tương tác

Xem hậu quả, khả năng xảy ra, exposure, lịch sử defect, độ phức tạp và khả năng phát hiện. Xác định cặp/bộ ba nào cần ưu tiên.

### Bước 6 – Chọn mức bao phủ

- Exhaustive cho vùng nhỏ hoặc bắt buộc.
- Pairwise cho tương tác phổ biến giữa nhiều factor.
- 3-way hoặc t-way cho nhóm factor có rủi ro tương tác cao.
- Mixed-strength khi chỉ một số factor cần mức t cao hơn.
- Directed tests cho incident, boundary, concurrency và tình huống đặc biệt.

### Bước 7 – Sinh và review test set

Dùng công cụ hoặc lập ma trận có kiểm soát. Review tính hợp lệ, khả năng thực thi, expected và test data. Bổ sung ca ngoài covering array khi risk analysis yêu cầu.

### Bước 8 – Thực thi và cập nhật coverage

Gắn mỗi test run với factor values thực tế. Đánh dấu covered chỉ khi condition tương ứng đã được thực thi và có evidence. Cập nhật khoảng trống khi factor, constraint hoặc requirement thay đổi.

~~~mermaid
flowchart TD
    A["Chọn hành trình và rủi ro"] --> B["Liệt kê factor và level"]
    B --> C["Xác định boundary và constraint"]
    C --> D["Đánh giá tương tác theo rủi ro"]
    D --> E["Chọn exhaustive / pairwise / t-way / directed"]
    E --> F["Sinh test set và review"]
    F --> G["Thực thi, thu evidence"]
    G --> H["Cập nhật combination coverage"]
    H --> I["Bổ sung tổ hợp còn thiếu hoặc rủi ro cao"]
~~~

## 6. Xử lý constraint và tổ hợp không hợp lệ

### 6.1. Phân loại tổ hợp

Khi xây dựng ma trận, mỗi tổ hợp nên được phân loại:

- **Valid:** có thể xảy ra và có ý nghĩa trong phạm vi.
- **Invalid:** bị cấm bởi quy tắc hoặc không thể tồn tại về mặt kỹ thuật.
- **Not applicable:** không áp dụng cho mục tiêu cụ thể, ví dụ role giảng viên không có hành động nộp bài.
- **Unknown:** chưa đủ thông tin để xác định; cần làm rõ trước khi loại khỏi phạm vi.

Không được coi Unknown là Invalid để giảm số ca. Một tổ hợp bị loại phải có lý do và nguồn xác nhận.

### 6.2. Ví dụ constraint

Giả sử các factor là Role, Action và Resource state:

| Role | Action | Resource state | Phân loại |
| --- | --- | --- | --- |
| Học viên | Nộp bài | Bài OPEN | Valid |
| Học viên | Chấm điểm | Bài SUBMITTED | Invalid theo policy |
| Giảng viên được phân công | Chấm điểm | Bài SUBMITTED | Valid |
| Giảng viên không được phân công | Chấm điểm | Bài SUBMITTED | Hợp lệ để kiểm tra từ chối |
| Người chưa đăng nhập | Xem bài riêng tư | Bài SUBMITTED | Hợp lệ để kiểm tra từ chối |

Lưu ý rằng một tổ hợp có thể không hợp lệ như hành động được phép nhưng vẫn rất quan trọng như một test âm. Ví dụ học viên chấm điểm là hành vi bị cấm, nhưng test case này vẫn phải được thực thi để xác minh hệ thống từ chối. Vì vậy, phân loại tổ hợp phải phân biệt “không thể xảy ra” với “hành vi có thể được gửi tới hệ thống nhưng phải bị từ chối”.

### 6.3. Constraint có thể phụ thuộc nhiều factor

Một số ràng buộc chỉ xuất hiện khi kết hợp ba hoặc nhiều factor:

- Browser B trên hệ điều hành C không hỗ trợ một codec.
- Feature flag mới chỉ được bật khi dependency đạt phiên bản tối thiểu.
- Một role chỉ có quyền trên tenant mà người đó được gán.
- Một loại file chỉ được upload ở trạng thái bài tập nhất định.

Nếu công cụ chỉ hỗ trợ constraint đơn giản, hãy kiểm tra mô hình đầu vào và bổ sung test có chủ đích. Không để công cụ tự loại tổ hợp mà nhóm chưa hiểu.

### 6.4. Constraint thay đổi theo thời gian

Quyền, trạng thái lớp, cấu hình và feature flag có thể thay đổi trong lúc test. Ghi rõ snapshot hoặc thời điểm hiệu lực của các factor. Một tổ hợp hợp lệ ở đầu test có thể trở thành không hợp lệ trước khi request được xử lý.

Với các tình huống này, cần test riêng việc kiểm tra lại quyền/trạng thái tại thời điểm thực thi, thay vì chỉ kiểm tra tổ hợp tĩnh.

## 7. Khi pairwise chưa đủ

### 7.1. Defect có thể phụ thuộc ba hoặc nhiều yếu tố

Pairwise bao phủ từng cặp nhưng không bảo đảm các bộ ba hoặc bộ bốn. Ví dụ:

- Role = Giảng viên.
- Browser = Mobile.
- Network = Chập chờn.

Mỗi cặp giá trị có thể đã xuất hiện ở test khác nhau, nhưng cả ba yếu tố chưa từng cùng xuất hiện. Nếu lỗi chỉ xảy ra khi trình duyệt mobile của giảng viên retry qua mạng chập chờn, pairwise có thể bỏ sót.

### 7.2. Chọn t theo rủi ro

Tăng interaction strength cho vùng có hậu quả cao:

| Rủi ro | Mức tương tác có thể cần | Lý do |
| --- | --- | --- |
| Nhãn giao diện hiển thị sai ở một browser | Pairwise có thể đủ cho sàng lọc ban đầu | Tác động thường giới hạn và dễ phát hiện |
| Phân quyền theo role và tenant | Pairwise cộng các test directed | Một số lỗi phụ thuộc role, tenant, ownership và trạng thái |
| Giao dịch bị xử lý lặp | 3-way hoặc test directed theo thời điểm/retry/state | Tương tác request, trạng thái commit và retry có thể gây hậu quả tài chính |
| Capacity bị vượt khi nhiều người đăng ký | Test concurrency chuyên biệt và invariant | Lỗi phụ thuộc lịch thực thi, không chỉ cấu hình tĩnh |
| Chức năng quan trọng có feature flag và dependency version | Mixed-strength hoặc tổ hợp đầy đủ trong vùng phát hành | Cấu hình kết hợp có thể thay đổi luồng thực thi |

Không chọn t chỉ vì con số cao có vẻ an toàn. Chọn dựa trên cơ chế lỗi, hậu quả, lịch sử và khả năng quan sát.

### 7.3. Mixed-strength testing

**Mixed-strength testing** dùng mức tương tác khác nhau cho các nhóm factor:

- Pairwise cho các yếu tố thông thường.
- 3-way cho role × tenant × resource state.
- 4-way hoặc exhaustive cho một vùng cấu hình nhỏ có rủi ro rất cao.
- Directed tests cho incident cụ thể hoặc lịch thực thi đặc biệt.

Cách này tập trung chi phí vào vùng quan trọng. Cần ghi rõ factor group nào được bao phủ ở mức nào để người đọc không hiểu nhầm toàn bộ mô hình đều có cùng strength.

### 7.4. Directed combinations và regression

Khi incident cho thấy một tổ hợp cụ thể gây lỗi, hãy lưu tổ hợp đó thành regression test ổn định. Không nên bỏ nó chỉ vì covering array mới không sinh lại tổ hợp tương tự.

Ví dụ incident:

- Role = Học viên.
- Session = vừa hết hạn.
- Network = response chậm.
- Action = retry nộp bài.

Nếu defect là request thứ hai được xử lý bằng session cũ và tạo bản ghi trùng, giữ nguyên tổ hợp này trong suite và thêm các biến thể có cơ sở.

## 8. Tổ hợp tĩnh không thay thế kiểm thử trình tự và thời gian

Pairwise/t-way thường mô hình hóa các giá trị factor trong một test row. Nó không tự mô tả thứ tự hành động, khoảng thời gian giữa sự kiện, lịch xen kẽ hoặc chuỗi chuyển trạng thái.

### 8.1. Phân biệt tổ hợp và trình tự

| Loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Combination | Các factor nào cùng hiện diện? | Mobile + mạng chập chờn + lớp còn một chỗ |
| Sequence | Hành động xảy ra theo thứ tự nào? | Gửi request → server commit → mất response → retry |
| Timing | Sự kiện xảy ra vào thời điểm nào? | Retry trước hay sau khi session hết hạn |
| Concurrency | Các hoạt động xen kẽ ra sao? | Hai học viên cùng chiếm chỗ cuối |
| State transition | Trạng thái đổi theo đường nào? | OPEN → FULL → CLOSED |

Một ma trận pairwise có thể giúp chọn cấu hình cho test, nhưng cần test sequence/state/concurrency riêng để kiểm tra hành vi theo thời gian.

### 8.2. Kết hợp factor với state model

Khi có trạng thái, hãy ghi:

- Trạng thái ban đầu.
- Các factor tại thời điểm bắt đầu.
- Hành động và sự kiện.
- Trạng thái trung gian có thể quan sát.
- Trạng thái cuối và bất biến.
- Thời gian chờ hoặc timeout.

Ví dụ session ACTIVE có thể chuyển thành EXPIRED trong lúc upload. Test cần xác định server kiểm tra session lúc bắt đầu, lúc commit hay cả hai theo chính sách. Chỉ đưa level ACTIVE/EXPIRED vào một ma trận tĩnh không đủ mô tả chuyển đổi này.

### 8.3. Concurrency và lịch xen kẽ

Lỗi race condition thường phụ thuộc lịch xen kẽ:

1. Request A đọc số chỗ còn lại.
2. Request B đọc cùng số chỗ.
3. A ghi registration.
4. B ghi registration.

Test cần điều khiển đồng bộ hoặc tạo tải đồng thời có kiểm soát, rồi xác minh invariant cuối. Một pairwise row có factor Network = Stable và Class state = One seat left không tự tạo ra concurrency.

### 8.4. Time-based combinations

Một số factor phụ thuộc thời gian:

- Trước, đúng và sau deadline.
- Token còn hạn, sắp hết hạn và hết hạn.
- Ngày chuyển tháng/năm hoặc daylight saving time.
- Job định kỳ chạy trong khi người dùng cập nhật dữ liệu.
- Cache vừa hết TTL hoặc vừa được invalidated.

Hãy dùng clock có thể điều khiển trong test khi phù hợp, hoặc thiết lập timestamp fixture rõ. Không dựa vào thời gian thực không kiểm soát nếu test cần tái hiện chính xác.

## 9. Ưu tiên tổ hợp theo rủi ro

Không phải mọi tổ hợp thiếu đều cần được kiểm tra ngay. Ưu tiên cần xem mức độ ảnh hưởng và khả năng xảy ra.

### 9.1. Các câu hỏi đánh giá

- Nếu tổ hợp này gây lỗi, tài sản hoặc nhiệm vụ nào bị ảnh hưởng?
- Hậu quả có liên quan đến dữ liệu nhạy cảm, tiền, quyền, an toàn hoặc tính toàn vẹn không?
- Người dùng hoặc hệ thống nào có thể gặp tổ hợp này?
- Tổ hợp có xuất hiện thường xuyên trong production không?
- Có defect/incident lịch sử tương tự không?
- Thay đổi code/config gần đây có làm tăng rủi ro không?
- Có kiểm soát khác giảm thiểu hậu quả không?
- Nếu xảy ra lỗi, khả năng phát hiện trước khi gây tác động là bao nhiêu?

### 9.2. Phân loại ưu tiên

| Mức ưu tiên | Dấu hiệu | Hành động |
| --- | --- | --- |
| P0/critical theo chính sách dự án | Có thể gây lộ dữ liệu nghiêm trọng, giao dịch sai hoặc phá vỡ invariant quan trọng | Thiết kế directed test và gate rõ trước phát hành |
| Cao | Nhiều người dùng có thể gặp; có lịch sử lỗi hoặc thay đổi lớn | Bổ sung pairwise/t-way và regression trong release scope |
| Trung bình | Tác động giới hạn, có workaround hoặc ít exposure | Đưa vào suite định kỳ hoặc ma trận browser/config |
| Thấp | Tác động nhỏ và ít khả năng xảy ra | Chọn mẫu đại diện, theo dõi và xem xét khi có thay đổi |

Đây là cách phân loại minh họa. Dự án phải dùng thang severity/priority đã thống nhất; không tự tạo một nhãn thay thế quy trình quản lý rủi ro.

### 9.3. Ưu tiên tổ hợp có lịch sử defect

Một tổ hợp từng gây incident có giá trị cao hơn một tổ hợp chỉ được chọn ngẫu nhiên. Ghi lại:

- Điều kiện gây lỗi.
- Factor values liên quan.
- Cơ chế defect.
- Cách phát hiện và bằng chứng.
- Test regression đã tạo.
- Các biến thể có thể tái diễn.

Không chỉ lưu đúng input cũ; hãy xem factor nào là nguyên nhân, factor nào chỉ tình cờ xuất hiện.

### 9.4. Thay đổi làm tăng rủi ro tương tác

Sau khi thay đổi một factor hoặc thành phần, cần xem những tương tác liên quan:

- Thêm browser/version mới.
- Thay đổi authentication/session.
- Bật feature flag.
- Nâng dependency hoặc database engine.
- Thay đổi retry policy.
- Đổi schema/event contract.
- Chuyển dịch vụ sang vùng triển khai khác.

Regression selection nên mở rộng quanh các factor bị thay đổi và các phụ thuộc liên quan, không chỉ chạy lại test cùng file code.

## 10. Đo combination coverage

Coverage tổ hợp giúp trả lời những cặp hoặc nhóm factor nào đã được thực thi trong phạm vi đã định.

### 10.1. Pair coverage

Với một cặp factor A và B, liệt kê mọi cặp level hợp lệ. Pair coverage là:

\[
Pair\ coverage =
\frac{\text{số cặp level hợp lệ đã được kiểm tra}}
{\text{tổng số cặp level hợp lệ trong phạm vi}}
\times 100\%
\]

Tử số phải dựa trên test run có evidence, không chỉ test case được tạo. Mẫu số cần loại các cặp bị constraint cấm, nhưng constraint phải được ghi và review.

### 10.2. T-way coverage

Tương tự, t-way coverage đo tỷ lệ các tổ hợp level hợp lệ của từng nhóm t factor đã được thực thi. Với mô hình lớn, báo cáo nên cho biết:

- Giá trị t.
- Factor group nào nằm trong phạm vi.
- Constraint áp dụng.
- Build và môi trường.
- Các tuple đã covered và missing.

Một con số “100% pairwise” không nói rằng mọi tổ hợp ba chiều hoặc mọi sequence đã được kiểm tra.

### 10.3. Risk-weighted combination coverage

Không phải cặp nào cũng có mức quan trọng như nhau. Có thể gán trọng số rủi ro đã thống nhất cho từng cặp hoặc tuple:

\[
Weighted\ coverage =
\frac{\sum \text{trọng số của tổ hợp đã được kiểm tra}}
{\sum \text{trọng số của mọi tổ hợp hợp lệ trong phạm vi}}
\times 100\%
\]

Trọng số cần có cơ sở và người chịu trách nhiệm. Không dùng phép tính này để che một tổ hợp bắt buộc chưa được test: các risk gate quan trọng vẫn phải được kiểm tra riêng.

### 10.4. Planned, executed và verified

Nên phân biệt:

- **Planned:** đã có test case.
- **Executed:** đã chạy.
- **Observed:** đã thu được actual.
- **Verified:** evidence đủ để đánh giá condition.
- **Passed:** actual đạt expected.
- **Failed:** actual sai expected.
- **Blocked/Not run:** chưa có kết luận.

Một tổ hợp có test run nhưng bị setup lỗi không nên được tính là verified coverage. Một tổ hợp đã chạy và FAIL vẫn là đã được kiểm chứng về mặt phát hiện defect; nhưng chưa đạt chất lượng sản phẩm.

### 10.5. Coverage không phải bằng chứng an toàn tuyệt đối

Combination coverage cho biết mức độ bao phủ theo mô hình factor đã chọn. Nó không chứng minh:

- Factor inventory đã đầy đủ.
- Level đại diện cho mọi giá trị thực.
- Constraint không loại nhầm tổ hợp quan trọng.
- Expected và oracle đúng.
- Tất cả lỗi chỉ phụ thuộc tối đa t yếu tố.
- Sequence, timing và concurrency đã được bao phủ.

Hãy báo cáo coverage cùng giả định, giới hạn và rủi ro còn lại.

## 11. Chuẩn bị dữ liệu và môi trường cho tổ hợp

Một tổ hợp chỉ có giá trị nếu có thể thực thi đúng và tái hiện được.

### 11.1. Fixture riêng cho từng test

- Tạo tài khoản theo role và quyền xác định.
- Tạo dữ liệu ở đúng trạng thái ban đầu.
- Gắn ID hoặc namespace riêng cho test run.
- Không để test song song chia sẻ dữ liệu mutable nếu không chủ ý kiểm tra concurrency.
- Xác minh setup trước khi thực thi.
- Cleanup theo procedure và kiểm tra cleanup hoàn tất.

### 11.2. Cấu hình môi trường có kiểm soát

Ghi rõ:

- Browser, OS, device và version.
- Network profile và proxy nếu có.
- Locale, timezone và clock.
- Feature flag và config snapshot.
- Dependency/service version.
- Database schema/migration.
- Concurrency, load và resource limit.

Không nên gọi hai môi trường là tương đương nếu cấu hình khác nhau ở yếu tố có thể ảnh hưởng kết quả.

### 11.3. Lưu seed và factor values

Với dữ liệu ngẫu nhiên hoặc tổ hợp được sinh tự động, lưu:

- Seed hoặc generator input.
- Factor values của từng row.
- Constraint version.
- Phiên bản công cụ sinh test.
- Test data IDs.
- Build và môi trường.

Khi phát hiện defect, cần tái hiện được đúng tổ hợp đã gây lỗi. Nếu chỉ lưu tên test case mà không lưu factor values thực tế, việc điều tra có thể không đủ.

### 11.4. Kiểm soát dữ liệu nhạy cảm

Khi factor có role, tenant hoặc quyền, dùng tài khoản và dữ liệu giả trong môi trường được phép. Không thử truy cập tài nguyên người dùng thật hoặc dùng credential thật để lấp tổ hợp còn thiếu. Evidence cần che token, cookie, mật khẩu và nội dung riêng tư.

## 12. Tự động hóa sinh và kiểm tra tổ hợp

### 12.1. Khi nào nên dùng công cụ

Công cụ combinatorial testing hữu ích khi:

- Có nhiều factor và level.
- Constraint đủ rõ để mô hình hóa.
- Cần tạo tập pairwise/t-way lặp lại.
- Muốn so sánh coverage giữa các phiên bản mô hình.
- Cần phát hiện cặp/tuple còn thiếu trong test run.

Với vài factor, ma trận thủ công có thể đủ. Khi mô hình lớn hoặc thay đổi thường xuyên, công cụ giúp giảm lỗi tính toán.

### 12.2. Quy trình với công cụ

1. Khai báo factor và level.
2. Khai báo constraint.
3. Chọn strength và phạm vi.
4. Sinh test rows.
5. Review row có hợp lệ và thực thi được không.
6. Ánh xạ row thành test data/procedure.
7. Chạy test và thu actual.
8. Nhập kết quả thực thi để cập nhật coverage.
9. So sánh với mô hình mới khi factor hoặc constraint thay đổi.

### 12.3. Pseudocode kiểm tra cặp còn thiếu

~~~python
factors = {
    "role": ["student", "instructor"],
    "device": ["desktop", "mobile"],
    "network": ["stable", "unstable"],
}

executed_rows = [
    {"role": "student", "device": "desktop", "network": "stable"},
    {"role": "student", "device": "mobile", "network": "unstable"},
    {"role": "instructor", "device": "desktop", "network": "unstable"},
]

for each pair_of_factors in all_factor_pairs(factors):
    valid_pairs = enumerate_valid_value_pairs(pair_of_factors)
    covered_pairs = values_seen_in(executed_rows, pair_of_factors)
    missing_pairs = valid_pairs - covered_pairs
    report(pair_of_factors, missing_pairs)
~~~

Đây là pseudocode mô tả ý tưởng, không phải chương trình hoàn chỉnh. Triển khai thật cần xử lý constraint, dữ liệu thiếu, row bị blocked, factor không áp dụng và test run chưa tới điểm kiểm tra. Với ví dụ trên, cặp Instructor + Mobile chưa xuất hiện; các cặp liên quan network cũng cần được đối chiếu để xác định chính xác khoảng trống.

### 12.4. Không tự động tin mọi row được sinh

Generator có thể tạo tổ hợp hợp lệ về mặt mô hình nhưng không khả thi trên môi trường. Ví dụ Browser B không tồn tại trên OS C, hoặc một role không có endpoint tương ứng. Cần review với người hiểu nghiệp vụ và kỹ thuật.

Nếu row không thực thi được:

- Xác định constraint bị thiếu hay môi trường chưa hỗ trợ.
- Cập nhật mô hình có review.
- Không âm thầm bỏ row.
- Ghi lý do và tác động lên coverage.

## 13. Ví dụ xuyên suốt: kiểm tra luồng nộp bài

### 13.1. Factor inventory

Một nền tảng học tập hỗ trợ nộp bài qua web:

| Factor | Level đại diện |
| --- | --- |
| Role | Học viên, Giảng viên |
| Device | Desktop, Mobile |
| Network | Ổn định, Chập chờn |
| Assignment state | OPEN, CLOSED |
| File size | Nhỏ, Gần giới hạn, Vượt giới hạn |
| Session | ACTIVE, EXPIRED |

### 13.2. Constraints và test âm

- Học viên là role thực hiện nộp bài; giảng viên không dùng luồng này để nộp thay học viên nếu policy không cho phép.
- CLOSED là trạng thái phải từ chối nộp, nhưng vẫn là một level cần test.
- Session EXPIRED là một điều kiện hợp lệ để kiểm tra từ chối hoặc yêu cầu xác thực lại.
- File vượt giới hạn là input có thể gửi tới server và phải được từ chối; không loại nó như tổ hợp không thể xảy ra.
- Kết hợp file size với network có ý nghĩa vì upload lớn qua mạng chập chờn có thể kích hoạt retry và timeout.

### 13.3. Chọn mức bao phủ

Nhóm chọn:

- Pairwise cho role, device và network để sàng lọc tương tác phổ biến.
- Directed tests cho học viên + file gần giới hạn + mạng chập chờn.
- Directed negative tests cho session hết hạn + assignment OPEN và session ACTIVE + assignment CLOSED.
- Test 3-way cho role + session + assignment state vì liên quan authorization và deadline.
- Concurrency test riêng cho hai request nộp cùng một ý định.

Lựa chọn này được giải thích bằng rủi ro, không phải giả định pairwise đủ cho mọi defect.

### 13.4. Ma trận pairwise minh họa

Với ba factor Role, Device và Network, có thể dùng tập:

| Test | Role | Device | Network |
| --- | --- | --- | --- |
| P1 | Học viên | Desktop | Ổn định |
| P2 | Học viên | Mobile | Chập chờn |
| P3 | Giảng viên | Desktop | Chập chờn |
| P4 | Giảng viên | Mobile | Ổn định |

Mọi cặp giá trị giữa ba factor đều xuất hiện ít nhất một lần. Đây chỉ là phần pairwise của mô hình; assignment state, file size, session và concurrency cần được bao phủ theo các test bổ sung đã nêu.

### 13.5. Khoảng trống còn lại

Sau khi chạy P1–P4, nhóm chưa được phép kết luận:

- File gần giới hạn trên mobile đã hoạt động.
- Session hết hạn trong lúc upload được xử lý đúng.
- Người học không thể nộp khi assignment vừa đóng.
- Retry không tạo bản nộp trùng.
- Hai request đồng thời không ghi đè hoặc tạo hai bản ghi.
- Người khác không tải được tệp bằng cách thay submission ID.

Mỗi điểm cần condition, expected và evidence riêng. Nếu rủi ro cao, giữ chúng thành regression hoặc release gate.

## 14. Ghi nhận defect do tương tác

Khi defect chỉ xảy ra trong một tổ hợp, report phải ghi factor values chính xác.

### 14.1. Trường cần ghi

- Test ID và scenario.
- Factor/level thực tế.
- Constraint/model version.
- Build, environment và config snapshot.
- Fixture IDs, seed và dữ liệu liên quan.
- Steps và thứ tự hành động.
- Expected và actual.
- Request/correlation ID, trace và timestamp.
- Tần suất tái hiện.
- Tổ hợp gần nhất đã PASS nếu hữu ích.
- Impact, severity, priority và phạm vi.

### 14.2. Ví dụ defect

~~~text
Title: Retry upload trên mobile qua mạng chập chờn tạo hai submission
Factors:
  Role = Student
  Device = Mobile
  Network = Intermittent
  Session = Active
  Assignment = Open
Precondition: Fixture có một bài tập OPEN và chưa có submission của học viên
Steps:
  1. Bắt đầu upload file thử.
  2. Mô phỏng response bị mất sau khi server nhận dữ liệu.
  3. Client retry cùng ý định nộp.
Expected: Một submission duy nhất, trạng thái nhất quán
Actual: Hai submission ID được tạo
Evidence: Request IDs, trace, object metadata, database records
Impact: Có thể tạo bản nộp trùng và gây nhầm lẫn khi chấm
~~~

Không chỉ ghi “lỗi trên mobile”. Nếu thiếu factor values và thời điểm mất response, nhóm khác khó tái hiện và không biết tương tác nào cần regression.

## 15. Bài tập thực hành: tìm tổ hợp chưa được kiểm chứng

Một chức năng đăng ký lớp có ba factor:

- Role: Học viên, Giảng viên.
- Device: Desktop, Mobile.
- Network: Ổn định, Chập chờn.

Test suite hiện có:

| Test | Role | Device | Network |
| --- | --- | --- | --- |
| T1 | Học viên | Desktop | Ổn định |
| T2 | Học viên | Mobile | Chập chờn |
| T3 | Giảng viên | Desktop | Chập chờn |

### Câu hỏi

1. Cặp Role × Device nào chưa được kiểm chứng?
2. Cặp Role × Network nào chưa được kiểm chứng?
3. Cặp Device × Network nào chưa được kiểm chứng?
4. Thêm một test nào để hoàn thành pairwise coverage cho ba factor nhị phân?
5. Pairwise coverage có chứng minh concurrency và retry đã được kiểm tra không?
6. Nếu incident trước đây chỉ xảy ra khi Giảng viên + Mobile + Chập chờn, cần làm gì?

### Lời giải định hướng

**1. Role × Device:** cặp Giảng viên + Mobile chưa xuất hiện. Các cặp Học viên + Desktop, Học viên + Mobile và Giảng viên + Desktop đã có.

**2. Role × Network:** cặp Giảng viên + Ổn định chưa xuất hiện. Các cặp Học viên + Ổn định, Học viên + Chập chờn và Giảng viên + Chập chờn đã có.

**3. Device × Network:** cặp Mobile + Ổn định chưa xuất hiện. Các cặp Desktop + Ổn định, Mobile + Chập chờn và Desktop + Chập chờn đã có.

**4. Thêm T4:**

| Test | Role | Device | Network |
| --- | --- | --- | --- |
| T4 | Giảng viên | Mobile | Ổn định |

T4 đồng thời bổ sung cả ba cặp đang thiếu; với ba factor nhị phân, tập bốn ca này đạt pairwise coverage.

**5. Không.** Pairwise chỉ chứng minh mọi cặp level đã xuất hiện trong các test run của mô hình. Nó không tự kiểm tra concurrency, retry, thứ tự sự kiện hoặc mọi tổ hợp ba chiều.

**6. Giữ tổ hợp Giảng viên + Mobile + Chập chờn thành directed regression test hoặc thêm 3-way coverage cho nhóm này.** Cần tái hiện incident với dữ liệu và điều kiện mạng có kiểm soát, xác minh expected và lưu evidence. Không loại bỏ test chỉ vì các cặp của nó đã được bao phủ ở những ca khác.

## 16. Checklist nhận diện tổ hợp chưa được kiểm chứng

### Mô hình factor

- [ ] Đã liệt kê role, data state, configuration, device, network, version, time và dependency có liên quan?
- [ ] Level được chọn từ equivalence partition, boundary, state model và risk?
- [ ] Mỗi factor có nguồn và lý do đưa vào?
- [ ] Constraint phân biệt rõ invalid, not applicable, valid negative test và unknown?

### Coverage và khoảng trống

- [ ] Đã thu factor values từ test run thực tế?
- [ ] Đã lập bảng pair/tuple hợp lệ và xác định missing?
- [ ] Planned, executed, observed và verified được phân biệt?
- [ ] Pairwise/t-way strength và factor scope được ghi rõ?
- [ ] Tổ hợp có lịch sử incident hoặc hậu quả cao đã có directed test?

### Thiết kế và thực thi

- [ ] Mức t được chọn theo rủi ro và cơ chế defect?
- [ ] Có test riêng cho sequence, timing, state transition và concurrency?
- [ ] Test data, seed, environment và config có thể tái hiện?
- [ ] Row do công cụ sinh đã được review về tính hợp lệ và khả năng thực thi?
- [ ] Evidence gắn với đúng factor values và test run?

### Báo cáo và cải tiến

- [ ] Coverage được tính trên tổ hợp hợp lệ và đã thực thi?
- [ ] Tổ hợp rủi ro bắt buộc chưa test được nêu rõ?
- [ ] Giới hạn của pairwise/t-way và mô hình factor được công bố?
- [ ] Defect ghi đủ factor values, thứ tự, thời điểm và evidence?
- [ ] Thay đổi requirement/config/dependency đã kích hoạt review lại tổ hợp liên quan?

**Ghi nhớ:** test từng giá trị riêng lẻ không chứng minh các yếu tố hoạt động đúng khi kết hợp. Hãy mô hình hóa factor và level, ghi constraint, tìm cặp hoặc tuple chưa xuất hiện, rồi chọn pairwise, t-way, mixed-strength và directed tests theo rủi ro. Pairwise giúp giảm số ca nhưng không thay thế kiểm thử trình tự, thời gian, concurrency hoặc các tổ hợp ba chiều đã biết là quan trọng. Một kết luận coverage đáng tin phải dựa trên test run và evidence thực tế, đồng thời nêu rõ mô hình, giả định và khoảng trống còn lại.
