# Pseudonymization là gì

> **Chương:** Pseudonymization và anonymization  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Chủ đề chính:** Hiểu bản chất của *pseudonymization* (thay thế hoặc xử lý định danh theo cách cần thông tin bổ sung được bảo vệ riêng mới gắn lại với cá nhân), những giới hạn của nó, cách thiết kế và kiểm chứng trong hệ thống thực, và sự khác biệt với *anonymization* (ẩn danh hóa).

Một nền tảng học tập muốn phân tích việc hoàn thành khóa học mà không cho nhóm phân tích biết tên, email hoặc số điện thoại của từng người. Đội kỹ thuật thay trường email bằng giá trị như **learner_8724**, lưu bảng ánh xạ ở hệ thống khác rồi gửi sự kiện học tập sang kho dữ liệu. Người phân tích vẫn có thể liên kết các sự kiện thuộc cùng mã để tính tỷ lệ học liên tục, nhưng muốn biết đó là ai phải truy cập bảng ánh xạ có thẩm quyền. Đây có thể là một **thiết kế pseudonymization**, nếu thông tin bổ sung được phân tách và bảo vệ thật sự, đồng thời các trường còn lại không dễ tiết lộ danh tính.

Tuy nhiên, nếu nhóm phân tích cũng có quyền xem bảng ánh xạ, mã được tạo bằng **SHA-256(email)** không có khóa, hoặc tập dữ liệu còn chứa ngày sinh đầy đủ, mã bưu chính chi tiết và chuỗi hành vi rất hiếm, việc thay email có thể tạo **cảm giác an toàn giả**. Một người có thể bị nhận diện hoặc liên kết với nguồn khác mà không cần biết bảng ánh xạ.

**Pseudonymization không có nghĩa dữ liệu đã trở thành vô danh.** Nó là một biện pháp hữu ích nhằm **giảm khả năng quy dữ liệu trực tiếp về cá nhân và hạn chế hậu quả khi một tập dữ liệu bị truy cập sai**, nhưng chỉ có giá trị khi đi cùng phân quyền, tách khóa/bảng ánh xạ, giới hạn mục đích, tối thiểu hóa dữ liệu, quản lý chia sẻ, lưu giữ/xóa và đánh giá rủi ro liên kết.

Bài học nằm trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, với mục tiêu tìm hiểu bảo vệ quyền riêng tư trong **toàn bộ vòng đời dữ liệu cá nhân**: xác định mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể, Privacy by Design, bên nhận dữ liệu, retention/xóa và đánh giá tác động quyền riêng tư. Khi học pseudonymization, hãy đặt câu hỏi không chỉ **“đã đổi tên trường chưa?”**, mà là **“ai còn có thể nhận diện ai, bằng cách nào, cho mục đích nào và dưới sự kiểm soát nào?”**

> **Lưu ý pháp lý và thuật ngữ:** Một ví dụ tham khảo là khái niệm *pseudonymisation* trong Điều 4(5) GDPR: dữ liệu không còn quy được về một chủ thể cụ thể nếu thiếu thông tin bổ sung, với điều kiện thông tin bổ sung được giữ riêng và có biện pháp kỹ thuật, tổ chức ngăn quy gán trái phép. Theo logic của GDPR, dữ liệu được pseudonymize vẫn thường là **dữ liệu cá nhân** nếu có thể quy về một người bằng thông tin bổ sung hoặc phương tiện hợp lý. Đây là ví dụ để học khái niệm, **không mặc định GDPR áp dụng cho mọi hoạt động ở Việt Nam**, cũng không thay việc xác định định nghĩa, nghĩa vụ và điều kiện xử lý theo pháp luật hiện hành trong từng trường hợp. Các thuật ngữ “bút danh hóa”, “giả danh hóa”, “mã hóa định danh” trong thực tế có thể được dùng không nhất quán; trong bài này sử dụng **pseudonymization** để tránh nhầm với anonymization và encryption.

## 1. Mục tiêu học tập

Sau khi học xong, người học có thể:

1. Giải thích **pseudonymization là gì**, vì sao thay email bằng một mã chưa đủ để kết luận dữ liệu đã được bảo vệ tốt.
2. Phân biệt pseudonymization với **anonymization, masking, hashing, encryption, tokenization, aggregation** và **synthetic data**.
3. Nhận diện **direct identifier, indirect/quasi-identifier, mapping table, additional information, linkage key** và rủi ro tái nhận diện.
4. Phân tích các nguy cơ **singling out, linkability, inference, dictionary attack, join attack và linkage giữa nhiều tập dữ liệu**.
5. Chọn phương pháp phù hợp giữa **mã ngẫu nhiên có bảng ánh xạ, HMAC có khóa, mã hóa phù hợp và tokenization service** theo nhu cầu sản phẩm.
6. Thiết kế **key/mapping separation, IAM, phân vùng mục đích, tenant isolation, nhật ký sử dụng, key rotation và retention**.
7. Giải thích vì sao pseudonymized data vẫn cần quản trị **mục đích, pháp lý, thông báo, quyền của chủ thể và xóa dữ liệu**.
8. Lập sơ đồ luồng xử lý và mô hình threat/risk cho dữ liệu dùng trong **analytics, AI, test, log và chia sẻ bên thứ ba**.
9. Tạo **data contract, sổ đăng ký kiểm soát và bằng chứng kiểm thử** để xác minh tính hiệu quả của pseudonymization.
10. Viết kết luận trung thực: **đã giảm khả năng nhận diện trong phạm vi nào, ai vẫn có thể liên kết và còn rủi ro gì**.

## 2. Định nghĩa cốt lõi của pseudonymization

### 2.1. “Không thể quy gán nếu không có thông tin bổ sung”

Hãy hình dung dữ liệu gốc:

| student_id | email | course_id | progress |
| --- | --- | --- | --- |
| 1042 | learner.one@example.invalid | COURSE-A | 80% |
| 2093 | learner.two@example.invalid | COURSE-A | 40% |

Nhóm phân tích chỉ nhận:

| pseudonym | course_id | progress |
| --- | --- | --- |
| P-K7A2 | COURSE-A | 80% |
| P-H3D9 | COURSE-A | 40% |

Bảng ánh xạ riêng:

| source_ref | pseudonym |
| --- | --- |
| 1042 | P-K7A2 |
| 2093 | P-H3D9 |

Các email và mã đều là **dữ liệu giả**. Trong thiết kế tốt, người phân tích không có quyền xem bảng ánh xạ; nhóm vận hành bảng ánh xạ không mặc nhiên có quyền tải toàn bộ lịch sử học. Khi cần thực hiện quyền của chủ thể, một workflow có thẩm quyền mới phối hợp tra cứu trong phạm vi cần thiết.

**Điểm mấu chốt** là dữ liệu phân tích **không trực tiếp quy về người khi thiếu thông tin bổ sung đã tách và bảo vệ**. Thay tên cột hay che giao diện không tạo ra sự phân tách này.

### 2.2. “Thông tin bổ sung” là gì?

Thông tin bổ sung có thể là:

- Bảng ánh xạ **user_id ↔ pseudonym**.
- Khóa bí mật dùng tạo **HMAC** từ định danh gốc.
- Khóa giải mã và metadata xác định đối tượng.
- Kết hợp một số dữ liệu khác mà tổ chức nắm giữ.
- Bảng tham chiếu ở vendor hoặc tenant khác.
- Tri thức riêng của nhân viên hoặc dữ liệu công khai cho phép đối chiếu.

Không nhất thiết có một bảng hai cột mang tên **mapping_table**. Nếu vẫn có cách hợp lý để quy một mã về cá nhân thông qua những tài nguyên bổ sung, cần đánh giá pseudonymization trên **toàn bộ bối cảnh và người có khả năng truy cập**.

### 2.3. Thông tin bổ sung phải được bảo vệ riêng

Một kiến trúc kém:

> Dataset phân tích dùng **pseudonym** nhưng bảng ánh xạ nằm trong cùng database, cùng tài khoản đọc, cùng backup và cùng file export.

Một kiến trúc tốt hơn:

> Dataset được lưu trong vùng phân tích với quyền hạn chế. Bảng ánh xạ nằm ở **identity/pseudonymization service** riêng, có IAM, phê duyệt mục đích, kiểm soát truy vấn, khóa được quản lý và log truy cập. Không ai có quyền kết hợp tùy ý nếu không có nhiệm vụ được duyệt.

**Tách bằng tên bảng là chưa đủ** khi cùng tài khoản kỹ thuật vẫn đọc được cả hai.

### 2.4. Pseudonymization không đòi mất khả năng liên kết mọi sự kiện

Một mục tiêu hợp lệ của pseudonymization là **cho phép nối sự kiện của cùng một người trong một phạm vi cần thiết**, ví dụ tính tỷ lệ giữ chân theo khóa học, nhưng giảm khả năng biết danh tính. Nếu không cần liên kết theo cá nhân, dùng **aggregation hay cách giảm dữ liệu mạnh hơn** có thể thích hợp hơn.

### 2.5. Không phải mọi chuỗi lạ đều là pseudonym

Giá trị như **USER0001**, **hash:3a...**, **UUID**, **token_abc** có thể chỉ là định danh khác. Cần xác định:

1. Có thể tra ngược từ giá trị đó về cá nhân thế nào?
2. Ai có quyền làm việc đó?
3. Dữ liệu khác còn tiết lộ người không?
4. Mã có liên kết được nhiều nguồn/mục đích không?
5. Khóa/ánh xạ được tách và bảo vệ như thế nào?

Không thể kết luận chất lượng pseudonymization chỉ bằng **hình dạng chuỗi**.

### 2.6. Nhận diện trực tiếp và gián tiếp

**Định danh trực tiếp** có thể gồm tên, email, số điện thoại hoặc số nhận diện trong bối cảnh.

**Định danh gián tiếp/quasi-identifier** có thể gồm tuổi, ngày sinh, giới hạn địa lý, nghề nghiệp, mốc thời gian, thiết bị, tuyến di chuyển hoặc tổ hợp hành vi hiếm. Từng trường có thể chưa chỉ đến một người, nhưng **kết hợp lại có thể thu hẹp còn một cá nhân**.

Ví dụ: tên bị xóa, nhưng một bản ghi “học viên duy nhất ở lớp nhỏ X, đăng nhập lúc 02:03 vào ngày Y và từng đăng bài công khai cùng giờ” có thể dễ quy về người.

### 2.7. Dữ liệu sau pseudonymization vẫn có thể là dữ liệu cá nhân

Trong nhiều khung pháp lý, khả năng liên kết lại bằng thông tin bổ sung hoặc phương tiện hợp lý khiến tập dữ liệu tiếp tục thuộc phạm vi bảo vệ dữ liệu cá nhân. Vì vậy:

- Không tự bỏ căn cứ/điều kiện xử lý.
- Không tự chuyển dữ liệu cho mọi vendor.
- Không coi mã định danh đã thay là lý do giữ vô thời hạn.
- Không tự miễn quyền truy cập, đính chính, xóa hoặc các quyền khác khi chúng áp dụng.
- Không gọi dữ liệu là **“anonymous”** trong hợp đồng, hồ sơ PIA/DPIA hay thông báo nếu chưa đánh giá tương ứng.

## 3. So sánh pseudonymization và anonymization

### 3.1. Mục tiêu khác nhau

**Pseudonymization** giảm khả năng liên kết trực tiếp đến danh tính trong một phạm vi và dựa vào việc bảo vệ thông tin bổ sung; vẫn có thể giữ khả năng truy xuất có kiểm soát cho mục đích hợp lệ.

**Anonymization** nhằm xử lý dữ liệu để một cá nhân **không thể bị nhận diện bằng các phương tiện được xem là hợp lý trong bối cảnh và luật áp dụng**, có tính tới rủi ro liên kết nguồn khác, công nghệ và tác nhân. Anonymization có ngưỡng đánh giá thực tế/pháp lý nghiêm ngặt hơn việc đổi ID; không phải một thuộc tính bất biến chỉ nhờ xóa cột tên.

### 3.2. Bảng phân biệt

| Tiêu chí | Pseudonymization | Anonymization |
| --- | --- | --- |
| Có thể tồn tại thông tin cho phép quy lại cá nhân? | **Có**, cần bảo vệ riêng | Mục tiêu là không còn nhận diện bằng phương tiện hợp lý theo đánh giá |
| Có thể nối sự kiện cùng một người? | Thường **có** nếu cần | Có thể vẫn tồn tại cấu trúc thống kê, nhưng khả năng nhận diện cần được đánh giá riêng |
| Bảng ánh xạ/khóa | Thường có hoặc có phương thức liên kết | Không thể chỉ giữ bảng ánh xạ rồi gọi dữ liệu là vô danh |
| Có tự hết phạm vi pháp luật bảo vệ dữ liệu cá nhân? | **Không** | Chỉ khi thực sự thỏa tiêu chí theo luật/bối cảnh |
| Nguy cơ nổi bật | Lộ ánh xạ, liên kết xuyên mục đích, quasi-ID | Singling out, liên kết nguồn ngoài, suy luận lại |
| Dùng phù hợp | Analytics theo người có kiểm soát; vận hành tách danh tính | Báo cáo tổng hợp, thống kê không cần phân biệt cá nhân |
| Có thể tái nhận diện theo thiết kế? | Có thể theo workflow được phép | Không nên dựa trên khả năng “mở khóa” danh tính như pseudonymization |

### 3.3. Không có “anonymization 100%” chỉ từ một thao tác

Một bảng đã bỏ email có thể vẫn chứa hành vi độc nhất. Một tập dữ liệu lớn hôm nay có thể bị liên kết với nguồn công khai mới trong tương lai. Đánh giá anonymization cần xem **mục đích, nhóm nhận, thông tin ngoài dữ liệu, công nghệ, mức rủi ro, khả năng singling out/linkability/inference và cập nhật khi bối cảnh thay đổi**.

Không nhất thiết mọi rủi ro tưởng tượng bằng công nghệ phi thực tế đều có cùng trọng số; tiêu chí **phương tiện hợp lý** và mức đánh giá phải theo luật, khoa học và bối cảnh được thẩm định.

### 3.4. Xóa danh tính khỏi tên trường không đủ

Ví dụ bảng:

| hashed_email | exact_birth_date | workplace | rare_diagnosis |
| --- | --- | --- | --- |
| 8f3… | 1992-04-17 | Một cơ sở nhỏ | Chẩn đoán hiếm |

Ngay cả khi không biết email, ngày sinh, nơi làm việc và tình trạng hiếm có thể làm người nhận **suy ra danh tính từ thông tin công khai**. Cần xem cả **những thuộc tính còn lại**, không chỉ trường bị băm.

### 3.5. Pseudonymization và ẩn danh hóa có thể là hai bước khác nhau

Một luồng hợp lý:

1. Thay ID trực tiếp bằng pseudonym trước khi đưa sự kiện vào môi trường phân tích.
2. Giới hạn trường thời gian/vị trí và loại dữ liệu thừa.
3. Tính thống kê tổng hợp trên nhóm đủ lớn.
4. Đánh giá rủi ro nhận diện lại của kết quả trước khi công bố.
5. Chỉ công bố đầu ra phù hợp, không xuất bảng pseudonym cho mọi người.

**Bước 1 chưa tự khiến bước 4 trở nên không cần.** Khi mục tiêu chỉ là báo cáo tổng số, có thể thiết kế tính tổng ngay tại nguồn và không tạo tập sự kiện theo người ngoài nhu cầu.

### 3.6. “Dữ liệu phi cá nhân” là kết luận có phạm vi

Nếu một nhóm đánh giá rằng một bản báo cáo thực sự đã được anonymize theo luật/bối cảnh, kết luận nên nêu **phiên bản dữ liệu, phương pháp, đối tượng nhận, nguồn ngoài được xem xét, rủi ro còn lại và điều kiện thay đổi**. Không dùng kết luận cho một bản báo cáo để tuyên bố mọi bản dữ liệu khác cùng pipeline đều vô danh.

## 4. Pseudonymization khác hashing, encryption và masking như thế nào?

### 4.1. Hashing một định danh

Hash (ví dụ SHA-256) chuyển đầu vào thành chuỗi băm theo thuật toán. Tuy nhiên, email và số điện thoại thuộc **không gian giá trị có thể đoán/thu thập**. Kẻ có danh sách email có thể băm từng giá trị rồi so sánh. Vì vậy:

> **SHA-256(email) không có khóa ≠ bảo đảm pseudonymization có bảo vệ tốt.**

Hash không cần khả năng giải mã để bị **dictionary attack**. Một salt công khai theo bản ghi có thể khiến việc đối chiếu hàng loạt khó hơn trong một số tình huống nhưng **không tự biến dữ liệu thành vô danh**; tính phù hợp phụ thuộc mục đích và mô hình nguy cơ.

### 4.2. HMAC có khóa

**HMAC** dùng khóa bí mật khi tạo mã từ dữ liệu, nhờ đó người không có khóa khó tự tính giá trị tương ứng để đối chiếu danh sách. Nó có thể hữu ích cho pseudonym ổn định nếu cần join trong phạm vi. Nhưng:

- Nếu khóa lộ, có thể tính lại mã cho các ứng viên và đối chiếu.
- HMAC quyết định trên cùng đầu vào/khóa thường sinh cùng đầu ra → **linkability**.
- Nếu email chưa chuẩn hóa, thay chữ hoa/thường hoặc Unicode có thể đổi kết quả.
- Nếu quá nhiều nhóm dùng cùng khóa, một mã theo người có thể nối dữ liệu qua nhiều mục đích.
- Khóa ở chung dataset hoặc trong code repo làm mất ý nghĩa phân tách.

**HMAC là một công cụ, không phải bảo đảm rằng toàn bộ dataset đã pseudonymized tốt.**

### 4.3. Encryption

Encryption giúp bảo vệ tính bí mật và trong một số thiết kế cho phép giải mã có thẩm quyền. Nếu dữ liệu được mã hóa nhưng **người phân tích có khóa**, việc đó không mang lại phân tách danh tính như mong muốn. Encryption có thể là một thành phần trong pseudonymization nếu **key segregation, IAM và dữ liệu còn lại** được thiết kế phù hợp.

Mã hóa toàn bộ một file rồi gửi kèm khóa trong cùng email **không giảm đáng kể khả năng người nhận truy cập dữ liệu**.

### 4.4. Tokenization

**Tokenization** thường thay giá trị gốc bằng token và lưu hoặc quản lý cách tra lại ở một dịch vụ/vault. Token có thể:

- Sinh ngẫu nhiên, khó đoán.
- Ổn định trong một phạm vi.
- Có hạn và điều kiện sử dụng.
- Chỉ được tra ngược qua API được kiểm soát.

Nhưng tokenization không tự đủ nếu vault và dataset dùng chung quyền, token là ID dễ đoán, hoặc những cột khác tiết lộ cá nhân.

### 4.5. Masking/redaction

Ví dụ hiển thị **n***@example.invalid** hoặc ****1234**. Đây có thể là giảm tiết lộ trên giao diện; dữ liệu gốc còn ở backend. Nếu hệ thống vẫn trả đầy đủ email trong JSON response và chỉ che trên frontend, hiệu quả bảo vệ rất giới hạn.

### 4.6. Aggregation

Thay vì giữ lịch sử một người, báo cáo “850/1.000 học viên hoàn thành khóa A” thường giảm chi tiết cá nhân hơn. Tuy nhiên nhóm rất nhỏ, chuỗi truy vấn khác nhau hoặc thống kê quá chi tiết có thể dẫn tới suy luận. Aggregation không tự chứng minh anonymization; cần đánh giá rủi ro đầu ra.

### 4.7. Synthetic data

Dữ liệu nhân tạo có thể giúp dev/test mà không dùng hồ sơ người thật. Nhưng nếu tạo trực tiếp từ dataset thật theo cách ghi nhớ mẫu độc nhất hoặc sao chép nguyên nội dung, vẫn có nguy cơ tiết lộ. Phải đánh giá **nguồn tạo, tính tương đồng và khả năng suy ngược**; không dùng nhãn synthetic làm miễn trách nhiệm tự động.

### 4.8. So sánh ngắn

| Kỹ thuật | Bản chất | Điều không được suy |
| --- | --- | --- |
| SHA-256 không khóa | Hàm băm xác định | Không thể đối chiếu khi biết giá trị ứng viên |
| HMAC có khóa | Băm có xác thực với khóa bí mật | Không còn khả năng liên kết/tái nhận diện |
| Encryption | Bảo vệ bí mật với khóa | Người có khóa không thể biết danh tính |
| Tokenization | Thay bằng token, thường có vault | Token chắc chắn không liên kết người |
| Masking | Ẩn một phần trong ngữ cảnh | Backend hoặc bản xuất đã xóa dữ liệu |
| Aggregation | Tổng hợp nhiều bản ghi | Không thể suy cá nhân trong mọi nhóm |
| Anonymization | Kết quả xử lý không còn khả năng nhận diện theo tiêu chí được đánh giá | Chỉ bỏ một cột là đủ |
| Pseudonymization | Tách định danh/thông tin quy gán với biện pháp bảo vệ | Dữ liệu đã ra khỏi phạm vi bảo vệ |

## 5. Tại sao cần pseudonymization?

### 5.1. Giảm lộ danh tính cho người chỉ cần dữ liệu chức năng

Một nhóm phát triển chức năng gợi ý tài liệu có thể cần biết **chuỗi bài học đã hoàn thành**, không cần email/địa chỉ. Dùng pseudonym tách khỏi identity vault giúp hạn chế khả năng người truy cập data mart nhận biết cá nhân.

### 5.2. Giảm hậu quả khi một tập dữ liệu bị lộ

Nếu một data mart không chứa direct identifier và mapping/key được bảo vệ thực sự, khả năng gắn ngay mỗi row với người có thể giảm. Nhưng **quasi-identifier, hành vi độc nhất, leakage từ nguồn khác và quyền truy cập của attacker** vẫn quyết định tác động còn lại.

### 5.3. Phân tách quyền trong tổ chức

Support có thể cần nhìn danh tính để giúp cá nhân; Data Science có thể chỉ cần số liệu theo pseudonym; Privacy/DSR có quyền phối hợp trong trường hợp hợp lệ. Phân tách theo nhu cầu giảm **quyền tập trung** và khả năng dùng dữ liệu sai mục đích.

### 5.4. Hạn chế chia sẻ khi dùng nhà cung cấp

Nếu một processor chỉ cần tính toán trên tập event, có thể cung cấp pseudonym thay cho direct identifier. Nhưng bên nhận vẫn có thể biết danh tính qua nội dung, hành vi hoặc dữ liệu riêng; cần **đánh giá lại quyền, vai trò, mục đích và điều kiện chuyển/chia sẻ** thay vì chỉ ký NDA.

### 5.5. Hỗ trợ phân tích theo người khi thật sự cần

Một số bài toán cần biết **người A có học tiếp ngày thứ hai hay không** mà không cần biết A là ai. Pseudonym ổn định theo một mục đích có thể cho phép đo retention/cascade trong khi giảm lộ danh tính. Nếu chỉ cần tỷ lệ tổng, không giữ ID là lựa chọn giảm dữ liệu tốt hơn.

### 5.6. Không phải công cụ để “hợp thức hóa” mục đích mới

Pseudonymization **không tự cho phép** dùng dữ liệu học viên cho quảng cáo, huấn luyện AI hoặc phân tích cá nhân ngoài mục đích ban đầu. Cơ sở/điều kiện xử lý, thông tin, quyền và các hạn chế khác vẫn cần được xét.

## 6. Mô hình nguy cơ: nhận diện, liên kết và suy luận

### 6.1. Singling out — tách một người ra khỏi đám đông

Không biết tên, người nhận vẫn có thể xác định “đây là **một cá nhân duy nhất** trong dữ liệu” do chuỗi hành động hoặc vị trí hiếm. Một mã pseudonym ổn định càng dễ tạo hồ sơ dài theo thời gian.

### 6.2. Linkability — liên kết bản ghi hoặc tập dữ liệu

Nếu hai hệ thống cùng dùng pseudonym **P-123**, người nhận có thể nối dữ liệu học tập với hành vi mua hàng, cho dù không biết tên. Tác động với quyền riêng tư có thể lớn nếu thông tin này cho phép profiling. Thiết kế nên dùng **pseudonym theo mục đích, theo tenant, theo bên nhận hoặc theo tập dữ liệu** khi không cần liên kết xuyên phạm vi.

### 6.3. Inference — suy luận thuộc tính nhạy cảm

Hành vi có thể tiết lộ tình trạng sức khỏe, tín ngưỡng, khó khăn tài chính hoặc đặc điểm khác dù không có cột tương ứng. Ví dụ thời gian tham gia một lớp trợ giúp đặc thù có thể gợi ý tình huống cá nhân. Giảm định danh trực tiếp không tự giảm mọi khả năng suy luận.

### 6.4. Dictionary attack đối với hash không khóa

Kẻ tấn công có danh sách một triệu email phổ biến có thể tính SHA-256 của mỗi email rồi đối chiếu với hashed_email bị lộ. Không cần đảo ngược hàm băm theo toán học; chỉ cần **so khớp ứng viên**. Tương tự số điện thoại hoặc định danh có không gian đoán được.

### 6.5. Join attack với dữ liệu công khai

Tập học tập bỏ tên nhưng giữ **ngày/giờ sự kiện, tên khóa học hiếm và nơi làm việc**. Một người đăng công khai lịch học hoặc ảnh chứng nhận có thể giúp đối chiếu. Đánh giá phải xem **các nguồn bổ sung hợp lý**, không chỉ danh sách trường chính thức trong bảng.

### 6.6. Collusion và key compromise

Hai nhóm vốn không được phép nối dữ liệu có thể chia sẻ bảng ánh xạ hoặc khóa. Một tài khoản service được cấp quyền đọc cả data mart và identity vault cũng làm mất phân tách. **Cấu trúc tổ chức** và quyền thực tế quan trọng như thuật toán.

### 6.7. Tấn công từ truy vấn thống kê

Một giao diện chỉ trả số liệu tổng vẫn có thể bị khai thác bằng cách thay đổi bộ lọc để suy ra thông tin một người, đặc biệt nhóm nhỏ. Cần đánh giá **query limits, minimum group size, access controls, chống lặp truy vấn phân biệt và phương pháp giảm tiết lộ** khi phù hợp.

### 6.8. Rủi ro phụ thuộc người nhận

Một dataset có thể khó gắn danh tính đối với nhà nghiên cứu không có nguồn ngoài, nhưng dễ liên kết đối với nhà quảng cáo có dữ liệu thiết bị, cookie và lịch sử vị trí. Không tự kết luận “không nhận diện được” mà **không nêu ai đang đánh giá và họ có những phương tiện nào**.

## 7. Chọn loại pseudonym theo mục đích

### 7.1. Mã ngẫu nhiên với bảng ánh xạ

Tổ chức sinh một giá trị ngẫu nhiên đủ khó đoán cho mỗi đối tượng trong một phạm vi và lưu quan hệ với ID gốc ở **vault** được bảo vệ. Khi cần kết nối dữ liệu đã được phê duyệt, một service có quyền tra cứu.

Ưu điểm:

- Không lộ cấu trúc đầu vào như mã tuần tự.
- Có thể đặt **pseudonym khác nhau cho các bên nhận/mục đích**.
- Có thể thu hồi hoặc tạo lại mã theo yêu cầu và chính sách.
- Có thể tách việc tra ngược khỏi hệ thống phân tích.

Rủi ro:

- Mapping vault trở thành tài sản đặc biệt nhạy cảm.
- Quyền đọc vault quá rộng làm mất lợi ích.
- Một token dùng chung vẫn cho phép link nhiều dataset.
- Xóa mapping không tự xóa **dataset pseudonym** hay dữ liệu nhận diện gián tiếp.

### 7.2. HMAC có khóa để tạo mã xác định

HMAC phù hợp khi cần nhận **cùng pseudonym cho cùng một đầu vào trong một phạm vi**, mà không lưu bảng ánh xạ đầy đủ theo người. Ví dụ hệ thống tạo token cho user ID nội bộ dùng trong một data mart của khóa học A.

Điều kiện quan trọng:

- Khóa bí mật có entropy đủ cao, quản lý bằng hệ thống quản lý khóa.
- Không nhúng khóa trong client, query URL, file CSV, mã nguồn hay log.
- Phân tách khóa/ngữ cảnh theo tenant, mục đích hoặc bên nhận.
- Chuẩn hóa đầu vào có chính sách rõ, tránh vô tình ghép người sai.
- Quản lý version khóa, rotation và khả năng xử lý dữ liệu cũ.
- Bảo đảm người dùng dataset không có quyền tính HMAC tùy ý cho mọi định danh ứng viên.

Không cần có phép giải mã HMAC để rủi ro tái nhận diện xảy ra: một hệ thống có quyền **tính token từ định danh gốc** vẫn có thể tra hoặc làm lộ quan hệ.

### 7.3. Mã thay thế theo thời gian (rotating pseudonyms)

Thay vì dùng một pseudonym mãi mãi, có thể đổi mã theo kỳ:

- Theo phiên làm việc.
- Theo chiến dịch.
- Theo khóa học.
- Theo kỳ báo cáo.
- Theo dự án nghiên cứu.

Phương pháp giảm khả năng nối lịch sử dài nếu không cần, nhưng có thể làm mất khả năng tính **retention nhiều kỳ**. Cần xác định đúng bài toán; không chọn rotation chỉ vì nó nghe an toàn.

### 7.4. Pseudonym theo bên nhận

Một vendor AI có thể nhận mã **AI-P-…**, nhóm phân tích có mã **AN-P-…**, hệ thống gửi email dùng một định danh khác. Nếu không có cơ chế được phê duyệt, hai bên không thể nối trực tiếp cùng người chỉ bằng mã.

Nhưng nếu cả hai cùng có **timestamp, device ID hoặc chuỗi hành vi độc nhất**, vẫn có thể liên kết gián tiếp. Phải giảm các thuộc tính phụ.

### 7.5. Pseudonym theo tenant

Trong SaaS đa thuê, cùng nguồn user ID hoặc email có thể trùng giữa tenant A và B. Thiết kế token phải ngăn **cross-tenant correlation và authorization bypass**. Kết hợp tenant scope vào cơ chế định danh và IAM, không chỉ đặt prefix dễ sửa từ client.

### 7.6. Mã có thể tra ngược và mã không có API tra ngược

Một bảng ánh xạ cho phép trả từ token về ID gốc qua workflow. HMAC không có phép giải ngược trực tiếp nhưng bên giữ khóa/nguồn có thể tính lại để tìm tương ứng. Trong cả hai trường hợp, phải xem **ai thực sự có khả năng quy gán** và những đường gián tiếp.

### 7.7. Chọn mức ổn định nhỏ nhất đủ cho mục đích

| Nhu cầu | Phạm vi mã có thể cân nhắc | Điều phải kiểm |
| --- | --- | --- |
| Thống kê tổng số hoàn thành | Có thể không cần pseudonym | Có thể tính tổng tại nguồn không? |
| Theo dõi học tiếp trong một khóa | Pseudonym ổn định theo khóa | Không nối sang tài chính/khóa khác ngoài nhu cầu |
| Phân tích trải nghiệm nhiều khóa | Pseudonym theo dự án/nghiệp vụ được duyệt | Mục đích, retention và quyền |
| Chia sẻ cho vendor đánh giá bài | Token theo vendor/gói công việc | Vendor có dữ liệu bổ sung để nối không? |
| Hỗ trợ yêu cầu quyền | Mapping có thể tra theo workflow | Đúng thẩm quyền, audit và giới hạn |
| Theo dõi security incident | ID truy vết ngắn hạn/giới hạn quyền | Cần tính đến thời hạn và mục đích bảo mật |

## 8. Kiến trúc tách danh tính và dữ liệu hành vi

### 8.1. Sơ đồ một mô hình đơn giản

~~~mermaid
flowchart LR
    U[Ứng dụng / dịch vụ tài khoản] --> I[(Identity store)]
    U --> P[Pseudonymization service]
    P --> V[(Mapping vault / KMS)]
    P -->|Pseudonym, trường tối thiểu| A[(Analytics data mart)]
    A --> R[Nhà phân tích được cấp quyền]
    D[Workflow DSR có thẩm quyền] -->|Mã hồ sơ và phạm vi| P
    D -->|Yêu cầu xóa/đính chính theo luật| A
    S[Security / Privacy] -->|Kiểm soát, review, audit| P
    S -->|Giám sát quyền và sự kiện| V
    I -. Không cấp quyền trực tiếp .-> R
    V -. Không cấp quyền trực tiếp .-> R
~~~

Sơ đồ là khung đào tạo, không xác nhận rằng những thành phần đặt trong cùng cluster đã được phân tách tốt. Phải kiểm tra **IAM, service identity, network policy, key access, quyền admin, backup, log và vendor** thực tế.

### 8.2. Identity store

Chứa những trường cần cho hoạt động xác thực/tài khoản theo mục đích. Không dùng nó làm kho tiện lợi để tất cả các nhóm truy cập đầy đủ hồ sơ cá nhân.

### 8.3. Pseudonymization service

Nhiệm vụ có thể gồm:

- Sinh mã ngẫu nhiên hoặc tính HMAC theo thiết kế.
- Áp dụng scope tenant/mục đích/bên nhận.
- Quản lý version và trạng thái mã.
- Hạn chế quyền cấp mã/tra lại theo workflow.
- Ghi audit tối thiểu với người/role và mục đích.
- Điều phối xóa/rotation và trường hợp lỗi.

Dịch vụ này không nên cung cấp API **“resolveAnyToken”** cho tất cả nhân viên hoặc nhà phân tích.

### 8.4. Mapping vault

Cần quản lý như vùng có rủi ro cao:

- Quyền đọc/ghi được phân tách.
- MFA/privileged access theo chính sách.
- Đường truy cập mạng hạn chế và giám sát.
- Mã hóa lưu/truyền và quản lý khóa riêng.
- Hạn chế thao tác bulk export.
- Audit truy cập và phát hiện truy vấn bất thường.
- Backup/restore có cùng mức bảo vệ.
- Retention/logic xóa mapping có căn cứ.

### 8.5. Data mart

Không nên chứa direct identifier không cần. Cần xem **schema drift, trường text tự do, exact timestamp, IP, device identifier và dữ liệu hiếm** vì chúng có thể làm mất hiệu quả pseudonymization dù trường ID chính đã được thay.

### 8.6. Workflow tái liên kết có thẩm quyền

Đôi khi cần quy lại một mã về cá nhân để:

- Sửa/xóa dữ liệu theo quyền áp dụng.
- Điều tra sự cố có phạm vi.
- Sửa lỗi dữ liệu có thể gây hậu quả cho người.
- Đáp ứng nghĩa vụ cụ thể được thẩm định.

Quy trình cần **mục đích, chủ thể chịu trách nhiệm, phê duyệt, giới hạn truy vấn, evidence ID và log đã giảm dữ liệu**. Không tự cho rằng nhu cầu phân tích tò mò là lý do hợp lệ để tra lại danh tính.

### 8.7. Một hệ thống nhiều miền đòi hỏi phân tách thật

Chỉ tạo hai schema **identity** và **analytics** trong cùng database, nhưng dùng một tài khoản superuser cho ETL, BI và mọi notebook, thì sự tách biệt gần như hình thức. Kiểm tra **quyền hiệu dụng** của service account, quyền backup, observability và người quản trị hệ thống.

## 9. Nguyên tắc phân vùng mục đích và chống liên kết chéo

### 9.1. Pseudonym cho mục đích A không tự dùng cho B

Người học đồng ý hoặc được thông tin về phân tích tiến độ khóa học không đồng nghĩa tổ chức được kết hợp mã đó với lịch sử mua hàng để suy luận tài chính, nếu chưa đáp ứng điều kiện pháp lý và mục đích tương ứng.

**Một ID ổn định toàn tổ chức** là một nguồn rủi ro profiling xuyên mục đích.

### 9.2. Domain separation

Khi dùng HMAC, có thể thiết kế thông điệp đầu vào chứa **phiên bản định dạng, tenant ID, purpose ID và nguồn định danh** với encoding tránh mơ hồ. Ví dụ:

~~~text
HMAC(key_for_analytics,
     encode("v1", "tenant-7", "course-retention", "user-1042"))
~~~

Nếu các thành phần được nối bằng dấu phân cách dễ xuất hiện trong dữ liệu mà không có quy tắc escape, có thể xảy ra collision ở mức serialization. Hãy dùng **encoding có độ dài/structured serialization đáng tin** trong production.

### 9.3. Domain separation không tự thay quyền

Dù dùng khóa khác nhau cho các mục đích, một nhóm có quyền gọi service tính token cho mọi ID vẫn có thể nối dữ liệu. Phải giới hạn **ai có quyền yêu cầu mã cho ai và mục đích gì**.

### 9.4. Tránh pseudonym hóa cùng một kiểu mọi nơi

Nếu toàn bộ CRM, warehouse, support, AI và marketing cùng dùng mã **global_user_id** dưới tên pseudonym, bên nhận có thể kết hợp các tập dữ liệu. Sử dụng mapping theo domain và chỉ nối khi được phê duyệt giúp giảm khả năng ghép tự do.

### 9.5. Vẫn phải quản lý cột gián tiếp

Một pseudonym khác nhau theo mục đích nhưng hai tập cùng giữ **địa chỉ IP, vị trí chi tiết hoặc chuỗi timestamp** vẫn có thể ghép. Bảo vệ thông tin phụ thông qua:

- Giảm độ chính xác thời gian/vị trí khi không cần.
- Loại dữ liệu tự do chứa tên/email.
- Tổng hợp sự kiện khi phù hợp.
- Hạn chế nhóm nhỏ và dữ liệu ngoại lệ hiếm.
- Cấp quyền query/export và kiểm soát đầu ra.

### 9.6. Khi cần nối xuyên mục đích

Có thể có nhu cầu chính đáng, ví dụ hỗ trợ yêu cầu quyền hoặc phát hiện gian lận trong phạm vi được phép. Cần **workflow chuyên biệt**, xác định điều kiện xử lý và quyền chứ không mở khóa chung cho mọi analyst.

### 9.7. Nguyên tắc “liên kết tối thiểu”

Khi xây một dashboard, hãy hỏi: “Để trả lời câu hỏi nghiệp vụ, **có cần gắn một chuỗi hoạt động với một cá nhân trong bao lâu**?” Nếu chỉ cần tỷ lệ theo tuần, không tạo mã ổn định nhiều năm cho toàn bộ cuộc sống số của người đó.

## 10. Quản lý khóa, bảng ánh xạ và vòng đời

### 10.1. Khóa là tài sản nhạy cảm

Nếu khóa HMAC hoặc encryption key bị lộ, bên có danh sách ứng viên có thể tính/giải được giá trị liên quan và gắn lại mã với danh tính. Vì vậy **KMS/HSM, IAM, quản lý môi trường, log và quy trình rotation** thường quan trọng hơn việc dùng tên thuật toán nghe mạnh.

### 10.2. Không đưa khóa vào các nơi dễ lộ

Tránh:

- Hardcode trong source repo.
- Đưa vào frontend/mobile app.
- Đặt trong file cấu hình được export cùng dataset.
- Gửi qua email, ticket hoặc chat.
- Ghi secret nguyên văn trong log/trace.
- Dùng chung khóa giữa dev, staging, production và vendor.
- Cho người phân tích tự đọc khóa từ notebook.

### 10.3. Key rotation

Thay khóa có thể làm **cùng một đầu vào sinh pseudonym mới**, gây gián đoạn join hoặc tạo hai ID cho một người. Thiết kế cần:

1. Xác định lý do rotation: định kỳ theo chính sách, nghi lộ, đổi scope.
2. Gắn **key version** không tiết lộ khóa.
3. Xác định data mart/tập nào cần tái tạo và phụ thuộc downstream.
4. Kiểm soát thời gian khóa cũ còn cần để đối soát.
5. Không tự giữ khóa cũ vĩnh viễn nếu trái mục đích/điều kiện.
6. Đánh giá lại quyền, backup key và nguy cơ tái nhận diện.
7. Kiểm chứng những đường DSR vẫn hoạt động sau rotation.

### 10.4. Key destruction không tự xóa mọi dữ liệu

Xóa khóa HMAC khiến không thể tính lại pseudonym từ nguồn theo cách đó, nhưng **dataset chứa các mã ổn định và hành vi** vẫn tồn tại. Xóa encryption key có thể giúp crypto-erasure trong kiến trúc phù hợp, nhưng không xóa plaintext đã xuất hay các bản sao khóa. Không tự ghi “đã anonymize” chỉ vì hủy một khóa.

### 10.5. Mapping table deletion

Xóa hàng mapping có thể làm giảm khả năng tái liên kết đối với một hệ thống, nhưng:

- Có thể còn backup bảng ánh xạ.
- Có thể còn mối nối khác trong log/vault khác.
- Dữ liệu phân tích có thể tự nhận diện gián tiếp.
- Việc mất mapping quá sớm có thể khiến không thực hiện được quyền sửa/xóa đối với dữ liệu còn liên kết cá nhân.

Phải thiết kế theo **các nghĩa vụ và vòng đời thật**, không dùng xóa mapping như đường tắt né yêu cầu quyền.

### 10.6. Hai loại retention

Phải quản lý riêng:

- **Retention dữ liệu pseudonymized** trong data mart.
- **Retention khóa/bảng ánh xạ/thông tin bổ sung**.

Khi data mart hết mục đích, cần xử lý theo lịch phù hợp, không vì mapping còn phải giữ mà data mart tự được giữ mãi. Ngược lại, xóa mapping phải được đánh giá ảnh hưởng DSR, backup, điều tra và nguy cơ mất tính toàn vẹn dữ liệu.

### 10.7. Backup của vault

Nếu mapping vault được sao lưu ra nơi có quyền rộng hơn, phân tách ở production có thể không còn giá trị. Cần xác minh **backup encryption, quyền restore, nơi lưu, retention và audit truy cập**, không bỏ quên cả bản copy để debug.

## 11. Vai trò của access control và tách nhiệm vụ

### 11.1. Ba năng lực cần hạn chế riêng

1. **Xem dataset pseudonymized.**
2. **Xem danh tính nguồn.**
3. **Tính/tra ngược pseudonym ↔ định danh.**

Một analyst có quyền thứ nhất không nên mặc định có cả ba. Một identity admin có quyền thứ hai không nhất thiết cần lịch sử hành vi. Một workflow DSR chỉ kết hợp hai nguồn khi có thẩm quyền và phạm vi.

### 11.2. Rủi ro từ quyền quản trị vượt cấp

Một cloud root account có thể đọc database, snapshot, key và log; tách bảng ở mức ứng dụng không đủ để loại hết rủi ro. Cần kiểm soát **privileged access, break-glass, IAM, MFA, audit và kiểm tra độc lập** theo mức rủi ro.

### 11.3. Không dùng phê duyệt trên giao diện làm bằng chứng duy nhất

Một button “được phép reidentify” ở frontend không bảo vệ API nếu backend cho phép mọi client gọi với bất kỳ token nào. Authorization phải được thực thi tại **server/service với danh tính nguồn yêu cầu và quyết định đáng tin**.

### 11.4. Giới hạn bulk lookup

Tra một mã để thực hiện yêu cầu quyền khác với **xuất toàn bộ mapping vault**. Xem cơ chế rate limit, mục đích, logging, approval cho tác vụ lớn và phát hiện truy vấn bất thường.

### 11.5. IAM của vendor

Vendor có thể vận hành KMS, vault, ETL hoặc data mart. Cần xác định ai thực tế có quyền truy cập và điều kiện hợp đồng/audit, không chỉ đọc nhãn “managed service”. Nếu vendor có cả dataset và bảng ánh xạ, cần đánh giá lại rủi ro liên kết.

### 11.6. Dữ liệu và log kiểm soát cũng có thể là dữ liệu cá nhân

Audit log ghi “nhân viên X đã tra pseudonym Y để xử lý yêu cầu Z” có thể liên kết cả nhân viên và chủ thể. Bảo vệ log theo mục đích, phân quyền và retention; không ghi bản gốc email, số định danh hoặc secret chỉ để chứng minh có audit.

### 11.7. Kiểm tra quyền hiệu dụng định kỳ

Đọc chính sách IAM không đủ; cần kiểm tra service account thực tế, token đã hết nhiệm vụ, quyền export, notebook, scheduled jobs và những nhóm có thể truy cập backup. Một sơ đồ phân quyền tốt nhưng quyền thực tế sai vẫn làm mất hiệu quả pseudonymization.

## 12. Những thuộc tính khiến pseudonymization mất tác dụng

### 12.1. Văn bản tự do

Ticket hỗ trợ, phản hồi khóa học, bình luận và prompt AI có thể chứa:

- Họ tên hoặc biệt danh.
- Email/số điện thoại.
- Địa chỉ, trường học, đơn vị công tác.
- Ảnh hoặc file đính kèm có định danh.
- Thông tin nhạy cảm của người khác.

Thay **user_id** bằng token nhưng giữ nguyên **ticket_body** có thể vẫn tiết lộ danh tính trực tiếp.

### 12.2. Vị trí và thời gian chi tiết

Chuỗi GPS, lịch đăng nhập đến giây, tuyến di chuyển hoặc thời gian tham gia sự kiện hiếm có thể dễ nối với dữ liệu công khai. Nếu nghiệp vụ chỉ cần phân tích theo tuần/địa bàn rộng, xem giảm độ chi tiết.

### 12.3. Rare attributes

Một nhóm chỉ có một người ở độ tuổi, nghề nghiệp hoặc khóa học đặc biệt có thể làm họ được nhận diện dù không có tên. Cần kiểm tra những tổ hợp hiếm và số lượng mẫu.

### 12.4. Stable device identifiers

Nếu đã pseudonymize **account_id** nhưng vẫn gửi **advertising ID, cookie ID, IP tĩnh hoặc fingerprint**, người nhận có thể nối hành vi. Phải phân loại tất cả định danh chứ không chỉ trường do Product đặt tên là PII.

### 12.5. Ngữ cảnh ngoài dataset

Một người biết lịch của lớp học hoặc một bài đăng công khai có thể suy được ai thuộc bản ghi. Không thể đánh giá rủi ro chỉ bằng việc chạy **grep(email)** trong CSV.

### 12.6. Ảnh, âm thanh và tệp đính kèm

Ảnh có thể nhận diện người, OCR có thể trích tên, âm thanh có thể chứa giọng hoặc lời tự giới thiệu; metadata tệp có thể chứa tác giả và vị trí. Pseudonymization bản ghi **không tự làm nội dung nhị phân trở nên không nhận diện**.

### 12.7. Embedding và đặc trưng suy luận

Embedding hoặc vector đặc trưng từ văn bản/hành vi có thể chứa thông tin có thể liên kết hoặc suy luận lại tùy mô hình và dữ liệu. Không mặc định “không đọc được bằng mắt” là đã vô danh.

### 12.8. Phân tích theo toàn bộ bối cảnh

Để đánh giá tập dữ liệu, lập **mô hình đe dọa**: ai nhận, họ biết gì, có thể join với nguồn nào, cần xác định người theo mục đích nào, và bảo vệ ở từng tầng ra sao. Một số trường hợp cần giảm dữ liệu hoặc aggregation thay vì pseudonymization.

## 13. Ví dụ trong phân tích học tập

### 13.1. Bài toán phân tích

Nền tảng muốn biết **người học tham gia khóa A có hoàn thành khóa B trong cùng chương trình không**. Analyst không cần xem họ tên, email hoặc số điện thoại để tính tỷ lệ chuyển tiếp giữa khóa.

### 13.2. Dataset đầu vào cần giảm

Nguồn gốc có thể gồm:

| Field | Mục đích ban đầu | Có cần trong data mart này? |
| --- | --- | --- |
| user_id | Quản lý tài khoản | Có thể thay bằng pseudonym |
| email | Đăng nhập/liên hệ | **Không** |
| phone | Liên hệ/xác thực | **Không** |
| full_name | Hiển thị hồ sơ | **Không** |
| course_id | Phân tích khóa học | **Có** |
| completion_status | Phân tích hoàn thành | **Có** |
| event_timestamp_seconds | Theo dõi sự kiện | Có thể chỉ cần ngày/tuần |
| source_ip | Bảo mật/kết nối | **Không** cho mục đích này |
| support_text | Giải quyết khiếu nại | **Không** |
| pseudonym_for_course_analytics | Theo dõi chuyển tiếp trong phạm vi | Có thể dùng nếu cần |

### 13.3. Một luồng hợp lý

1. Data owner xác định mục đích và dữ liệu cần.
2. Privacy/Legal xem điều kiện xử lý và thông tin/quyền theo luật.
3. Engineering chỉ trích xuất **course_id, trạng thái và thời gian đã giảm**.
4. Pseudonym service tạo mã theo **mục đích phân tích chương trình**, không phải mã toàn tổ chức.
5. Dataset vào kho có quyền hạn chế, TTL và kiểm soát export.
6. Analyst tính tỷ lệ, nhóm và xu hướng.
7. Kết quả cần công bố được xem rủi ro nhóm nhỏ và có thể tổng hợp thêm.
8. Khi hết mục đích hoặc có yêu cầu quyền áp dụng, workflow xử lý dataset và mapping phù hợp.

### 13.4. Tại sao không chỉ dùng MD5(email)?

MD5 không phù hợp làm cơ chế bảo vệ bí mật định danh; quan trọng hơn, **email có thể đoán từ danh sách**, nên băm không khóa dễ đối chiếu. Một HMAC có khóa/ token ngẫu nhiên được bảo vệ riêng có thể tốt hơn, nhưng vẫn cần loại các trường gián tiếp và phân quyền.

### 13.5. Khi phân tích không cần theo người

Nếu câu hỏi chỉ là “Khóa A có bao nhiêu người hoàn thành trong tháng?”, có thể **tính tổng tại nguồn** và chỉ cung cấp kết quả đủ mức riêng tư. Đừng tạo bảng pseudonym theo hàng triệu người để giải bài toán một con số.

### 13.6. Lời tuyên bố nội bộ đúng mức

Nên nói:

> “Data mart phân tích khóa học không chứa email hoặc tên trực tiếp; định danh được thay bằng pseudonym theo chương trình, ánh xạ và quyền tra được bảo vệ riêng. Dữ liệu vẫn được quản trị như dữ liệu có thể liên quan cá nhân vì còn khả năng liên kết và các thuộc tính gián tiếp.”

Không nên nói:

> “Dữ liệu đã mã hóa tên nên hoàn toàn anonymous, mọi phòng ban được tùy ý dùng lại.”

## 14. Ứng dụng trong phát triển và kiểm thử

### 14.1. Vì sao dùng production data để test là rủi ro?

Môi trường dev/test thường có quyền rộng hơn, log debug dài, công cụ nhiều vendor và nhân viên thay đổi liên tục. Copy production database rồi thay tên có thể vẫn giữ email hash, địa chỉ, lịch sử hành vi và tài liệu đính kèm có khả năng nhận diện.

### 14.2. Ưu tiên dữ liệu giả khi phù hợp

Khi mục tiêu là kiểm tra logic ứng dụng, dữ liệu **synthetic được tạo độc lập** thường giảm rủi ro hơn việc biến đổi dữ liệu người thật. Cần chắc chắn không vô tình copy nguyên các chuỗi độc nhất từ production.

### 14.3. Khi cần đặc trưng thống kê thực

Một số test cần kiểm tra phân phối, độ lệch hoặc edge case. Có thể:

- Tạo mẫu tổng hợp từ thống kê được phép.
- Giảm độ chi tiết và loại dữ liệu hiếm.
- Pseudonymize các bản ghi cần thiết trong môi trường kiểm soát.
- Dùng dữ liệu mẫu nhỏ có điều kiện và quyền thích hợp.
- Kiểm tra khả năng nhận diện lại trước khi chuyển sang dev/test.

**Pseudonymization không tự thay một quyết định cho phép sử dụng production data trong test**.

### 14.4. Seeding dữ liệu và log debug

Nếu script seed giữ **original_user_id** hoặc email trong comment, test artifact, screenshot hoặc log, mục tiêu phân tách bị phá. Phải xem cả pipeline:

**Production extract → Transformation → Sandbox dataset → CI artifact → Logs → Backups → Cleanup**.

### 14.5. Developer không cần khóa production

Một thiết kế không tốt là cung cấp HMAC key production cho mọi developer để họ tạo pseudonym test. Hãy dùng **khóa test độc lập**, tài khoản thử và dữ liệu giả; nếu cần chuyển dữ liệu từ production, thực hiện ở vùng tin cậy với quyền giới hạn, không đưa key vào môi trường dev.

### 14.6. Giới hạn khả năng kết hợp nguồn

Một team QA có thể có bản pseudonymized của cơ sở học tập nhưng cũng có danh sách Support chứa email thật. Nếu cùng một mã hoặc thời gian/ID được dùng để join, có thể tái nhận diện. Cần **phân tách vai trò, mục đích và dòng dữ liệu**, không chỉ tên môi trường.

### 14.7. Cleanup và retention

Sau khi test kết thúc, xóa dataset, artifact, snapshot, notebook, ticket và cache theo quy định. Không mặc định dữ liệu đã pseudonymized được giữ vô thời hạn trong ổ máy cá nhân.

### 14.8. Kiểm thử tác động chức năng

Pseudonymization có thể thay độ dài/định dạng ID, gây lỗi foreign key, duplicate và join. Test cần xem **tính duy nhất theo scope, mã hóa canonical input, collision handling, cùng mục đích/tenant và version**. Không làm suy giảm tính đúng đắn dữ liệu trong khi tăng bảo vệ riêng tư.

## 15. Ứng dụng trong log, monitoring và observability

### 15.1. Log là điểm dễ bị quên

Một service có thể pseudonymize **user_id** trong event gửi Analytics nhưng lại log đầy đủ:

- URL query chứa email.
- Request body với tên, địa chỉ.
- Token xác thực.
- Header hoặc cookie định danh.
- Nội dung ticket hỗ trợ.
- Stack trace chứa dữ liệu nhạy cảm.

Khi một log vendor nhận nội dung này, pseudonymization ở data mart không giảm rủi ro tại đường log.

### 15.2. Theo dõi sự cố không nhất thiết cần định danh trực tiếp

Một số log có thể sử dụng:

- Correlation ID ngẫu nhiên theo request.
- Pseudonym theo tenant/mục đích bảo mật.
- Resource type và mã trạng thái.
- Nhóm lỗi, latency, thời điểm.
- Tỷ lệ hoạt động theo vùng hoặc chức năng.

Chỉ thêm định danh thực khi thật sự cần theo mục đích được thẩm định và có quyền phù hợp.

### 15.3. Pseudonym trong log có thể link theo thời gian

Nếu một mã cố định tồn tại nhiều năm qua mọi dịch vụ, nó hỗ trợ tạo hồ sơ hành vi chi tiết. Cần cân nhắc **log scope và retention**: mã theo phiên hoặc theo kỳ khi không cần theo dõi lâu dài, và khả năng kết nối có kiểm soát khi điều tra đúng quyền.

### 15.4. Không log khóa hoặc bảng ánh xạ

Việc debug hàm pseudonymize bằng cách log cả **email đầu vào, HMAC secret và token đầu ra** làm vô nghĩa việc bảo vệ. Dùng fixture giả và kiểm thử unit thay vì log dữ liệu thật.

### 15.5. Dữ liệu log có quyền của chủ thể

Tùy pháp luật và mục đích, log vẫn có thể thuộc phạm vi dữ liệu cá nhân, có retention/ngoại lệ và quyền tương ứng. Không tự loại log vì nhà cung cấp gọi nó là **telemetry**.

### 15.6. Tình huống cụ thể

**Trước:** lỗi API ghi “user learner.one@example.invalid failed payment 123456”.

**Sau:** hệ thống ghi “request_id REQ-FAKE-007, operation payment-check, status validation-error”; nếu có nhu cầu liên kết theo người khi điều tra, sử dụng **pseudonym được phân quyền** theo vụ việc.

Ví dụ chỉ dùng dữ liệu giả, không phải đề nghị ẩn thông tin bắt buộc cho điều tra khi có nghĩa vụ lưu.

### 15.7. Nhà cung cấp APM

Không mặc định APM chỉ nhận “thông số kỹ thuật”. Cần đánh giá request attributes, span tags, custom dimensions, body capture và processor/subprocessor, vùng xử lý, retention. Pseudonymize ở nguồn trước khi gửi nếu có thể và hợp pháp, không trông cậy vào một plugin che email sau khi dữ liệu đã đến vendor.

## 16. Pseudonymization trong AI, mô hình và vector

### 16.1. Thay tên trước khi gửi prompt là chưa đủ

Một đoạn văn:

> “Học viên ẩn danh P-482 là người duy nhất thuộc khóa X tại doanh nghiệp Y, đã cung cấp hồ sơ bệnh án ngày Z.”

dù không có tên/email vẫn có thể cho phép suy luận danh tính. Đối với AI, cần xem **ngữ cảnh, nội dung tự do, thuộc tính hiếm, prompt, output, log, embedding và nơi xử lý**.

### 16.2. Các đường dữ liệu cần vẽ

| Hoạt động AI | Dữ liệu có thể xử lý | Điểm kiểm soát |
| --- | --- | --- |
| Prompt construction | Ticket, hồ sơ, lịch sử | Giảm trường, loại định danh/quasi-ID không cần |
| Inference | Prompt và context retrieval | Vendor, vùng, mục đích, điều kiện |
| Logging | Prompt/output và metadata | Có giữ nội dung? TTL? Quyền? |
| Embedding | Văn bản/đặc trưng | Có khả năng liên kết hoặc truy hồi? |
| Retrieval index | Chunk và source pointer | Truy cập theo tenant/người |
| Fine-tuning | Dataset huấn luyện | Nguồn, điều kiện, rủi ro ghi nhớ |
| Output storage | Bản tóm tắt/câu trả lời | Có tái nhận diện, retention và quyền? |

### 16.3. Pseudonymization là một lớp

Ngay cả khi đã thay direct identifier bằng token, mô hình vẫn có thể suy ra thông tin từ **nội dung hoặc đặc trưng**. Biện pháp bổ sung có thể gồm:

- Loại dữ liệu không cần trong prompt.
- Rút gọn đoạn tự do hoặc dùng template.
- Giới hạn retrieval theo tenant và quyền.
- Không lưu prompt khi không cần/được phép.
- Kiểm tra output tiết lộ thông tin.
- Giới hạn thời hạn và đường xóa.
- Sàng lọc PIA/DPIA theo luật khi rủi ro cao.

### 16.4. Không gán nhãn anonymous cho embedding

Vector không đọc được bằng mắt không có nghĩa không thể liên kết với dữ liệu gốc, tái hiện hoặc suy luận theo một mô hình. Cần đánh giá **mục đích, thông tin bên nhận có và nguy cơ cụ thể**.

### 16.5. Nếu cần liên hệ lại với người

Một AI hỗ trợ học có thể cần đưa phản hồi tới tài khoản thật. Việc này có thể được thực hiện qua **workflow có quyền và mapping** trong phạm vi, không phải đưa toàn bộ email và dữ liệu định danh vào prompt. Nhưng cần xác định hệ thống nào nối dữ liệu và ghi lại ai có thể tra.

### 16.6. Huấn luyện từ dataset pseudonymized

Không tự suy rằng model được huấn luyện trên pseudonymized data là **ngoài phạm vi dữ liệu cá nhân**, hoặc mọi kết quả đều an toàn. Cần xem khả năng ghi nhớ, lộ ví dụ huấn luyện, suy luận thuộc tính, các quyền và khả năng khắc phục.

## 17. Kết hợp với tối thiểu hóa dữ liệu và giới hạn mục đích

### 17.1. Câu hỏi quan trọng hơn “mã bằng cách nào”

> “Chúng ta **có cần biết đây là cùng một người** để giải quyết mục tiêu này không?”

Nếu không, có thể không cần pseudonym ổn định; dùng thống kê tổng hợp hoặc dữ liệu không liên kết có thể giảm rủi ro hơn.

### 17.2. Giảm dữ liệu trước rồi mới pseudonymize

Không đưa toàn bộ hồ sơ vào hệ thống rồi mới thay ID; tại nguồn có thể **loại trường không cần**, hạn chế thời gian, dùng phép tổng hợp, chọn sự kiện phù hợp. Pseudonymization xử lý phần cần giữ liên kết, không hợp thức hóa thu quá mức.

### 17.3. Dữ liệu có purpose ID

Một tập dữ liệu nên gắn **mục đích, owner, cơ sở/điều kiện xử lý, thời hạn, bên nhận và chính sách quyền**. Việc có token không thay metadata và trách nhiệm này.

### 17.4. Không tiếp tục xử lý chỉ vì khó tái nhận diện

Nếu mục đích phân tích đã kết thúc, cần xem retention/xóa dữ liệu pseudonymized; không tự giữ vì “dù sao cũng không có tên”.

### 17.5. Tổ hợp phương pháp

Ví dụ tốt hơn một phép băm đơn lẻ:

1. Loại email và số điện thoại.
2. Thay ID bằng mã theo mục đích.
3. Giảm độ chính xác timestamp.
4. Loại nhóm có kích thước quá nhỏ khỏi báo cáo công khai khi cần.
5. Đặt IAM, query controls và hạn lưu.
6. Kiểm tra khả năng liên kết với những tập dữ liệu mà bên nhận thực sự có.

### 17.6. Privacy by Design từ kiến trúc

Hỏi từ lúc thiết kế:

- Ai cần nhìn danh tính?
- Ai chỉ cần token?
- Ai được nối dữ liệu với nhau?
- Nếu khóa/vault lộ, hậu quả là gì?
- Nếu user yêu cầu sửa/xóa, làm sao tìm bản ghi có pseudonym?
- Nếu vendor thay vùng hoặc mục đích, cần đánh giá gì?

Khi những câu hỏi này có câu trả lời bằng kiến trúc và bằng chứng, pseudonymization mới trở thành **kiểm soát quyền riêng tư có thể vận hành**.

## 18. Pseudonymization và quyền của chủ thể dữ liệu

### 18.1. Không phải cách tránh nghĩa vụ về quyền

Trong nhiều trường hợp, dữ liệu pseudonymized vẫn có thể liên hệ người nên quyền liên quan theo luật vẫn phải được xem: **được thông tin, truy cập, đính chính, xóa, hạn chế hoặc các quyền khác** tùy điều kiện. Không được tự gắn nhãn “pseudonymized = không áp dụng DSR”.

### 18.2. Làm sao tìm dữ liệu khi có yêu cầu?

Một workflow có thể:

1. Tiếp nhận yêu cầu qua kênh được phép.
2. Xác minh danh tính/thẩm quyền tương xứng.
3. Xác định mục đích và những dataset thuộc phạm vi.
4. Dùng identity/mapping service có quyền để xác định pseudonym tương ứng theo scope.
5. Thực hiện sửa/xóa/hạn chế trong data mart và consumer.
6. Thu bằng chứng từng nguồn mà không sao chép dữ liệu thừa.
7. Xem mapping/backup/retention và ngoại lệ theo luật.
8. Trả lời đúng phạm vi kết quả đã kiểm chứng.

### 18.3. Xóa mapping trước có thể gây khó khăn

Nếu xóa bảng ánh xạ nhưng data mart vẫn giữ hồ sơ hành vi có thể liên kết gián tiếp, tổ chức có thể **khó tìm dữ liệu cần xóa hoặc đính chính**. Không được tùy tiện phá mapping chỉ để tuyên bố “bây giờ không biết là ai nên không cần xử lý quyền”.

### 18.4. Giảm lưu mapping sau khi không còn cần

Ngược lại, giữ mapping vô hạn cũng tạo rủi ro. Thiết kế phải cân bằng **khả năng đáp ứng nghĩa vụ, khả năng cần khắc phục, mục đích, mức rủi ro và lịch lưu** theo luật thực tế. Cần có kế hoạch cho cả mapping lẫn dữ liệu pseudonymized.

### 18.5. Tính đúng của đính chính

Nếu email/định danh gốc thay đổi, HMAC(email) có thể sinh mã mới, dẫn tới hai hồ sơ không nối được hoặc dữ liệu cũ bị bỏ lại. Sử dụng **ID nội bộ ổn định theo scope** khi phù hợp và quản trị thay đổi/merge/split identity bằng workflow, không tự băm email mỗi lần rồi coi tương đương một cá nhân.

### 18.6. Không tạo kho DSR mới chứa toàn bộ dữ liệu

Việc xử lý yêu cầu quyền cần log/bằng chứng, nhưng không nên sao chép nguyên tập hành vi và bảng ánh xạ vào ticket để “tiện xử lý”. Dùng mã yêu cầu, danh mục nguồn, kết quả kiểm chứng và quyền truy cập phù hợp.

### 18.7. Bên nhận độc lập và processor

Nếu dữ liệu pseudonymized được chia sẻ cho bên khác, trách nhiệm về quyền phụ thuộc **vai trò thực tế, pháp luật và hợp đồng**. Không mặc định có thể xóa trực tiếp mọi dữ liệu của một controller độc lập, cũng không được bỏ nghĩa vụ phối hợp với processor khi luật/hợp đồng yêu cầu.

### 18.8. Trả lời minh bạch

Một cách diễn đạt chính xác:

> “Chúng tôi sử dụng mã thay thế trong một số hoạt động phân tích để giảm khả năng người có quyền xem dữ liệu phân tích nhận biết trực tiếp tài khoản. Những dữ liệu này vẫn được bảo vệ và có thể được liên kết với tài khoản thông qua cơ chế có phân quyền khi cần thiết theo mục đích và nghĩa vụ áp dụng.”

Không nói “mọi dữ liệu đã được anonymize nên bạn không thể yêu cầu gì”, khi trên thực tế tổ chức vẫn có bảng ánh xạ.

## 19. Retention, xóa và xử lý bản sao

### 19.1. Hai dòng dữ liệu cần cùng vòng đời

Cần quản lý:

- **Dữ liệu hành vi/thuộc tính có pseudonym** trong analytics, AI, log, warehouse.
- **Thông tin bổ sung** như mapping, secret, key metadata và ID liên kết.

Không thể chỉ đặt retention cho data mart mà bỏ mapping vault, hoặc ngược lại.

### 19.2. Khi mục đích phân tích kết thúc

Xác định dữ liệu có phải xóa, tổng hợp, hoặc xử lý theo nghĩa vụ khác; đánh giá phần dữ liệu gốc và mọi bản sao. Một token không biến log, backup và tập dữ liệu thành thông tin được giữ vô hạn.

### 19.3. Xóa định danh gốc không tự xóa dữ liệu pseudonym

Nếu account gốc bị xóa nhưng warehouse vẫn có các hành vi gắn với token, cần xem **dữ liệu đó còn được quy về cá nhân bằng phương tiện hợp lý không** và nghĩa vụ/ngoại lệ nào áp dụng. Không tự kết luận mọi dataset đã trở thành anonymous.

### 19.4. Backup của mã và khóa

Một bản backup của mapping hoặc HMAC key có thể khiến dữ liệu vẫn có khả năng liên kết. Khi đánh giá retention/xóa, xem:

- Vùng và thời hạn backup.
- Người có quyền khôi phục.
- Key escrow/phiên bản.
- Restore guard và không tái đưa mapping cũ vào hệ thống ngoài mục đích.
- Chứng cứ và giới hạn xác minh.

### 19.5. Dataset dẫn xuất

Sau khi tạo pseudonym, dữ liệu có thể được sao chép vào notebook, dashboard, CSV, search index hoặc AI index. Những bản sao cần có data lineage và quy tắc retention/xóa phù hợp, không chỉ xóa bảng đầu tiên.

### 19.6. Crypto-erasure không phải chính sách xóa tổng quát

Nếu lưu trữ mã hóa theo khóa gắn scope, hủy đúng khóa và các bản sao khóa có thể làm ciphertext không còn đọc được trong thiết kế thích hợp. Nhưng bản plaintext ở log, export, kết quả AI hoặc bản copy có khóa khác vẫn cần xử lý. Không dùng hủy khóa thay thế mọi bước đối soát bản sao.

### 19.7. Khi có ngoại lệ giữ hợp lệ

Một số mục đích có nghĩa vụ hoặc ngoại lệ lưu giữ theo luật; cần **căn cứ, phạm vi, thời hạn/tiêu chí kết thúc và hạn chế dùng**. Không gắn chung “legal hold” cho toàn bộ data mart nếu chỉ cần một chứng từ cụ thể.

### 19.8. Bằng chứng xóa

Ghi **mã dataset, phiên bản, mục đích, kết quả xóa ở nguồn/consumer, kết quả mapping/khóa, backup/restore guard, ngoại lệ và người duyệt**, không cần lưu bản gốc danh tính trong hồ sơ chứng cứ.

## 20. Khi chia sẻ với vendor hoặc xuyên biên giới

### 20.1. Pseudonymization không tự loại nghĩa vụ chia sẻ

Một dataset có pseudonym vẫn có thể là dữ liệu cá nhân. Khi gửi cho vendor, cần xác định:

- Ai nhận và có vai trò gì?
- Mục đích xử lý và điều kiện tương ứng?
- Những trường dữ liệu thực tế gửi?
- Vendor có dữ liệu khác để tái nhận diện không?
- Có thêm processor/subprocessor hoặc AI không?
- Nơi xử lý và yêu cầu chuyển dữ liệu theo luật áp dụng?
- Retention, quyền và khả năng hỗ trợ xóa?
- Audit và cơ chế ứng phó sự cố?

### 20.2. Đừng gửi mapping hoặc khóa nếu không cần

Nếu vendor chỉ cần phân tích tỷ lệ học tiếp, họ thường không cần bảng tên↔token. Gửi kèm mapping khiến biện pháp phân tách vô nghĩa. Nếu workflow thực sự cần re-identification, phải có **mục đích, thẩm quyền, quyền và kiểm soát riêng**, không xem là thao tác mặc định.

### 20.3. Vendor có thể tái nhận diện bằng dữ liệu riêng

Một nhà quảng cáo có device graph có thể nối pseudonym cùng IP, thời điểm và hành vi, ngay cả không có bảng ánh xạ của tổ chức. Đánh giá phải đặt trong **bối cảnh người nhận**, không chỉ trong hệ thống nội bộ.

### 20.4. Không biến “pseudonymized” thành từ thay “encrypted”

Hợp đồng cần nêu **phương pháp, scope, quyền, trường còn lại và cam kết xử lý** chứ không đơn thuần khẳng định “data anonymized/secured”. Nói rõ bên nhận vẫn có thể nhận dữ liệu liên quan cá nhân theo luật tương ứng.

### 20.5. Địa điểm xử lý và quyền truy cập

Dù không có tên, dataset có thể được xử lý ngoài vùng dự kiến bởi cloud, support hoặc subprocessor. Nếu có nghĩa vụ thông báo/chuyển dữ liệu, phải đánh giá theo hoạt động; **pseudonymization có thể là biện pháp giảm rủi ro nhưng không tự thay cơ chế pháp lý bắt buộc**.

### 20.6. Quyền kiểm tra chứng cứ vendor

Có thể xem:

- Data contract: chỉ các trường được phép.
- Không nhận mapping/khóa không cần thiết.
- Quyền và log truy cập.
- Hạn chế liên kết dataset với nguồn khác.
- Retention và xóa.
- Chính sách subprocessor/AI.
- Bằng chứng kiểm thử hoặc báo cáo độc lập đúng phạm vi.

Nếu vendor không cung cấp bằng chứng cho một kiểm soát trọng yếu, phải ghi khoảng trống và quyết định theo thẩm quyền, không tự đánh dấu đạt.

### 20.7. Khi nghi dữ liệu bị lộ

Một tập pseudonymized bị lộ không tự có nghĩa “không ảnh hưởng cá nhân”. Cần đánh giá **khả năng liên kết lại, thông tin ngoài, secret có bị lộ, dữ liệu gián tiếp, nhóm người và hậu quả thực tế**. Nghĩa vụ điều tra/thông báo phụ thuộc pháp luật và tình huống, không có một kết luận miễn trừ chung.

## 21. Đánh giá rủi ro và mức độ hiệu quả của pseudonymization

### 21.1. Không phải một checkbox trong checklist

Một hồ sơ ghi “pseudonymization: yes” nhưng không nêu dữ liệu nào được biến đổi, ai giữ thông tin bổ sung và kiểm tra rủi ro nhận diện lại **chưa đủ cho kết luận kỹ thuật**. Cần ghi những điều có thể được kiểm chứng.

### 21.2. Mô hình tác nhân

| Tác nhân | Nguồn có thể truy cập | Câu hỏi rủi ro |
| --- | --- | --- |
| Analyst nội bộ | Data mart, dashboard, notebook | Có thể join sang hồ sơ tài khoản qua quyền khác không? |
| DBA/Cloud admin | DB, backup, service account | Có đọc cả dataset và mapping/key không? |
| Vendor analytics | Dataset được chuyển, dữ liệu của họ | Có thể dùng device graph hoặc dữ liệu thị trường để tái liên kết? |
| Support | Identity store, ticket | Có thể dùng pseudonym để truy ngược dữ liệu học không cần thiết? |
| Attacker có data mart | CSV/warehouse bị lộ | Có quasi-ID hoặc token ổn định dễ đối chiếu? |
| Attacker có vault/key | Mapping hoặc khóa bị lộ | Có thể quy lại người trên nhiều dataset/kỳ? |
| Người dùng dashboard | Chỉ số tổng hợp có bộ lọc | Có thể suy thông tin của nhóm nhỏ qua truy vấn nhiều lần? |

### 21.3. Ba câu hỏi cơ bản

1. **Singling out:** Có thể phân biệt một người duy nhất không?
2. **Linkability:** Có thể nối các hành vi/tập dữ liệu của họ không?
3. **Inference:** Có thể suy thuộc tính nhạy cảm dù không biết tên không?

Đây là khung thực hành hữu ích, không tự là kiểm định chứng nhận đủ mọi tiêu chí anonymization.

### 21.4. Các biến ảnh hưởng rủi ro

- Độ lớn/quy mô dataset và thời gian quan sát.
- Độ hiếm của thuộc tính hoặc tổ hợp.
- Độ chính xác thời gian và vị trí.
- Mức ổn định của token.
- Những data source có thể join được.
- Kiểm soát quyền đọc, export và tra lại.
- Khả năng vendor dùng dữ liệu ngoài.
- Kiến trúc khóa, backup, môi trường test.
- Sự thay đổi công nghệ hoặc nguồn công khai.
- Hậu quả nếu một người bị quy lại.

### 21.5. Ma trận đánh giá định tính

| Tình huống | Dấu hiệu rủi ro | Hành động gợi ý |
| --- | --- | --- |
| Mã ngẫu nhiên theo dự án, vault riêng | Rủi ro trực tiếp có thể thấp hơn | Test IAM, backup, quasi-ID và dữ liệu ngoài |
| SHA-256(email), không khóa | Có thể đối chiếu danh sách ứng viên | Xem HMAC/token và giới hạn mục đích |
| Token chung giữa CRM và quảng cáo | Linkability xuyên mục đích | Tách token theo bên nhận/điều kiện |
| CSV có lịch trình hiếm | Singling out và link attack | Giảm chi tiết, nhóm, hạn chế chia sẻ |
| AI prompt chứa free text | Tên/thông tin gián tiếp còn nguyên | Redaction theo ngữ cảnh, giảm trường, review |
| Mapping vault cùng quyền với data mart | Reidentification gần như trực tiếp | Phân tách quyền, workflow, auditing |
| Mapping bị lộ, dataset ở vendor | Nguy cơ quy lại danh tính tăng | Khoanh vùng, rotation có kế hoạch, đánh giá sự cố |
| Thống kê nhóm rất nhỏ | Suy luận cá nhân qua aggregate | Kiểm soát truy vấn/đầu ra và đánh giá lại |

### 21.6. Hậu quả với cá nhân

Không chỉ xét doanh nghiệp có thể bị phạt hoặc mất danh tiếng; xem nguy cơ **lộ sức khỏe, vị trí, thông tin học tập, hoàn cảnh gia đình, gian lận, quấy rối, phân biệt đối xử, mất cơ hội hoặc bị theo dõi**. Pseudonymization giảm một số đường rủi ro nhưng không bảo đảm mọi hậu quả bằng không.

### 21.7. Thời gian và môi trường làm thay đổi rủi ro

Một dataset khó nhận diện hôm nay có thể dễ liên kết nếu bên nhận có thêm dữ liệu công khai, mô hình mới hoặc bảng ánh xạ bị lộ. Cần **trigger đánh giá lại** khi thay schema, nguồn dữ liệu, người nhận, thời gian giữ, quyền, công nghệ hoặc có sự cố.

### 21.8. Không tự tuyên bố k-anonymity hay differential privacy đã đạt

Các mô hình như **k-anonymity, l-diversity, t-closeness** và **differential privacy** có mục tiêu, giả định và giới hạn riêng; chúng **không đồng nghĩa pseudonymization** và không phải nhãn trang trí. Nếu dùng, phải hiểu **quasi-ID, attacker model, privacy parameters, query composition, phạm vi và hiệu lực kiểm tra**. Ví dụ đặt k=5 không tự chứng minh không thể suy thông tin nhạy cảm hoặc dữ liệu là vô danh.

## 22. PIA/DPIA và quyền riêng tư theo thiết kế

### 22.1. Khi nào nên sàng lọc đánh giá tác động?

Tùy luật/bối cảnh, cần xem xét sâu khi pseudonymization phục vụ:

- Hồ sơ sức khỏe, tài chính, trẻ em hoặc nhóm dễ tổn thương.
- Kết hợp dữ liệu nhiều dịch vụ quy mô lớn.
- Theo dõi vị trí hoặc hành vi kéo dài.
- Profiling/đánh giá tự động ảnh hưởng đáng kể.
- Dữ liệu nhạy cảm chuyển cho vendor/AI bên ngoài.
- Mã ổn định xuyên mục đích/tenant.
- Khả năng liên kết lại dễ dàng bởi nhiều người có quyền.
- Một sự cố lộ mapping/key hoặc nguồn hỗ trợ nhận diện mới.

Không có một điểm số hoặc số bản ghi chung tự quyết định mọi nghĩa vụ PIA/DPIA; cần xem **pháp luật áp dụng và rủi ro thực tế**.

### 22.2. Câu hỏi cốt lõi trong PIA/DPIA

1. Mục đích nào thực sự cần liên kết dữ liệu theo người?
2. Vì sao aggregation/synthetic data không đáp ứng?
3. Những trường nào vẫn là direct/quasi-identifier?
4. Ai có dataset và ai có mapping/key?
5. Có khả năng link với nguồn ngoài của vendor không?
6. Ai có thể yêu cầu reidentify và theo quy trình nào?
7. Dữ liệu/mapping/key lưu trong bao lâu?
8. Người dùng được thông tin và thực hiện quyền ra sao?
9. Nếu lộ token, mapping hoặc key, hậu quả là gì?
10. Những kiểm soát nào có bằng chứng hoạt động, còn rủi ro nào?

### 22.3. Đánh giá biện pháp thay thế

Có thể so sánh:

| Thiết kế | Dữ liệu phải lưu | Chức năng đạt được | Rủi ro nổi bật |
| --- | --- | --- | --- |
| Giữ email trực tiếp trong analytics | Email và hành vi | Join dễ | Lộ danh tính, lạm dụng |
| Hash email không khóa | Hash và hành vi | Join ổn định | Dictionary attack, cross-link |
| Token theo mục đích + vault riêng | Token và hành vi | Join theo scope | Lộ vault, quasi-ID |
| HMAC khóa theo tenant/mục đích | HMAC và hành vi | Join ổn định trong scope | Key compromise, stable linkage |
| Aggregation tại nguồn | Chỉ chỉ số tổng | Báo cáo tổng hợp | Không phục vụ phân tích theo người; nguy cơ nhóm nhỏ |
| Synthetic data độc lập | Dữ liệu giả | Dev/test | Cần xem fidelity cho bài toán và rủi ro sao chép |

Chọn dựa trên **tính cần thiết, quyền, chi phí, giá trị và rủi ro**, không mặc định một thuật toán là tốt nhất mọi trường hợp.

### 22.4. Thiết kế tài liệu hóa quyết định

Mỗi quyết định nên có:

- Định danh data flow/dataset.
- Mục đích và nhóm người.
- Điều kiện/cơ sở xử lý theo luật.
- Kỹ thuật pseudonymization và scope.
- IAM/mapping/key architecture.
- Bên nhận và nơi xử lý.
- Kịch bản tái nhận diện và biện pháp.
- Retention, DSR, xóa.
- Bằng chứng thử và chủ sở hữu.
- Rủi ro còn lại, phê duyệt và trigger đánh giá lại.

### 22.5. Pseudonymization là một kiểm soát, không phải kết luận PIA

Một bản PIA ghi “mitigation: pseudonymization” vẫn cần chứng minh **triển khai cụ thể và hiệu lực**. Nếu mapping vẫn được đưa vào cùng file xuất, biện pháp được chọn chưa có giá trị mong đợi.

## 23. Từ threat model sang kiểm soát triển khai

### 23.1. Gắn nguy cơ với control

| Nguy cơ | Kiểm soát khả thi | Bằng chứng kiểm chứng |
| --- | --- | --- |
| Analyst xem cả mapping | IAM tách vai trò/vault, approval | Access review và negative tests |
| Hash email bị đối chiếu | Token ngẫu nhiên hoặc HMAC khóa | Thiết kế, key access, test candidate matching theo scope |
| Liên kết xuyên vendor | Token theo bên nhận, schema giảm | Data contract, sample output không có global ID |
| Reidentify qua free text | Redaction theo ngữ cảnh, hạn dữ liệu | Test mẫu nội dung giả có tên/email |
| Quasi-ID hiếm | Giảm độ chi tiết, nhóm/kiểm soát xuất | Phân tích uniqueness và test suy luận |
| Lộ khóa | KMS/HSM, IAM, rotation, monitoring | Audit key access và diễn tập incident |
| Dữ liệu trong log | Schema allowlist, scrub dữ liệu | Log sampling có kiểm soát |
| DSR không tìm được token | Workflow mapping có thẩm quyền | Test DSR trên fixture |
| Backup vault mở rộng quyền | Backup IAM, encryption, retention | Cấu hình và restore test |
| AI vendor nhận payload thừa | Filter trường, privacy gate | Test prompt và network egress |

### 23.2. Biện pháp bù trừ có thể cần

Không phải hệ thống nào cũng triển khai tách vật lý. Có thể tăng:

- Cấp quyền theo vai trò và nhiệm vụ.
- Thời hạn token ngắn.
- Giới hạn truy vấn/mức xuất.
- Monitoring và báo động bất thường.
- Dữ liệu theo tenant/mục đích.
- Mã hóa và secrets management.
- Kiểm tra độc lập và vulnerability testing phù hợp.

**Không dùng một biện pháp bù trừ trên giấy để bỏ qua rủi ro không được đánh giá.**

### 23.3. Giảm thiểu thiệt hại khi khóa lộ

Xây runbook xác định dataset nào dùng key/version bị ảnh hưởng, khả năng đối chiếu với nguồn ngoài, ai đã truy cập, biện pháp hạn chế và rotation/migration phù hợp. **Key rotation** không làm dữ liệu đã lộ trước đó “chưa từng bị lộ”.

### 23.4. Tách môi trường

Dev/test không dùng khóa production. Một key theo scope có thể được quản lý ở KMS/HSM production, trong khi dữ liệu thử dùng key giả độc lập. Kiểm tra cả **CI secrets, notebook, debug dumps và observability**.

### 23.5. Giám sát sau phát hành

Schema drift có thể thêm **email, IP, exact location, free text** vào data mart mà không qua pseudonymization. Cần data contracts, tests, alert cho trường mới và review khi vendor đổi API.

### 23.6. Không đánh đồng bảo mật và quyền riêng tư

Mã bí mật và IAM tốt có thể giảm truy cập trái phép, nhưng nếu tổ chức vẫn ghép hồ sơ học với quảng cáo ngoài mục đích hoặc giữ dữ liệu quá hạn, vấn đề privacy vẫn tồn tại. **Security là điều kiện hỗ trợ, không thay purpose limitation, minimization, transparency và quyền cá nhân**.

## 24. Quy trình thực hiện một dự án pseudonymization

### 24.1. Mười hai bước

1. **Xác định mục đích:** Vì sao cần dữ liệu theo người và trong bao lâu?
2. **Xác định dữ liệu:** Direct/quasi-ID, free text, file, embedding và bản sao.
3. **Xác định vai trò:** Data owner, controller/processor theo luật, bên nhận/vendor.
4. **Đánh giá phương án:** Aggregation, synthetic, giảm trường hoặc pseudonymization.
5. **Chọn threat model:** Ai có thể truy cập và liên kết theo cách nào?
6. **Chọn kỹ thuật:** Random token/vault, HMAC, encryption hoặc kết hợp phù hợp.
7. **Thiết kế phân tách:** IAM, vault/KMS, tenant/purpose domain, log và backup.
8. **Triển khai data contract:** Chỉ xuất trường cần, không để ID gốc rò rỉ.
9. **Kiểm thử chức năng:** Token ổn định/khác scope, rotation, collision, error handling.
10. **Kiểm thử privacy:** Negative IAM, linkability, quasi-ID, output, vendor access.
11. **Phê duyệt/phát hành:** Xác nhận điều kiện pháp lý, thông tin/quyền, PIA/DPIA nếu cần.
12. **Vận hành và cập nhật:** Giám sát, retention/xóa, DSR, thay đổi nguồn/vendor và sự cố.

### 24.2. Sơ đồ quy trình

~~~mermaid
flowchart TD
    A[Nhu cầu sử dụng dữ liệu] --> B[Định nghĩa mục đích và tính cần thiết]
    B --> C{Có thể dùng dữ liệu tổng hợp/giả không?}
    C -- Có --> D[Ưu tiên giảm dữ liệu phù hợp]
    C -- Không --> E[Phân loại direct/quasi ID và người nhận]
    E --> F[Threat model: ai có thể nối/tái nhận diện?]
    F --> G[Chọn mã ngẫu nhiên, HMAC hoặc tokenization phù hợp]
    G --> H[Tách vault/key, scope và quyền]
    H --> I[Giảm trường, xử lý free text và schema contract]
    I --> J[Kiểm thử chức năng, privacy và DSR]
    J --> K{Đã đạt điều kiện và kiểm chứng?}
    K -- Chưa --> L[Sửa thiết kế hoặc giảm phạm vi]
    L --> F
    K -- Có --> M[Phê duyệt và phát hành trong phạm vi]
    D --> M
    M --> N[Giám sát drift, thay đổi vendor/key và retention]
    N --> O[Đánh giá lại khi có trigger]
    O --> B
~~~

### 24.3. Không cho phép pipeline “xong biến đổi là được xuất”

Một ETL job có thể đã đổi ID nhưng vẫn giữ trường **email trong extra_metadata** hoặc đưa CSV mapping vào cùng bucket. Cổng phát hành phải kiểm tra **payload thật, quyền, data contract, vị trí và kỳ**, không chỉ trạng thái bước kỹ thuật.

### 24.4. Phê duyệt phải có nguồn đáng tin

Một trường **privacy_approved: true** do developer nhập tay trong config không tự thay phê duyệt. Dùng workflow được phân quyền có audit, nguồn thực thi và cơ chế thu hồi khi thay đổi.

### 24.5. Phản ứng khi có sai lệch

Khi phát hiện dữ liệu lộ định danh hoặc mapping/key sai quyền:

- Đánh giá và hạn chế luồng theo thẩm quyền.
- Bảo toàn bằng chứng cần thiết.
- Xác định dataset/đối tượng/bên nhận và thời điểm.
- Đánh giá rủi ro nhận diện lại và nghĩa vụ pháp lý.
- Thực thi biện pháp khắc phục/rotation có kế hoạch.
- Kiểm chứng lại và cập nhật PIA/data map/thông báo khi cần.

Không tự tuyên bố đã hết nguy cơ chỉ vì vừa thay token.

## 25. Vai trò, RACI và điều kiện phê duyệt

### 25.1. Những người tham gia

| Vai trò | Trách nhiệm chính |
| --- | --- |
| **Product/Business owner** | Xác định mục đích, nhu cầu liên kết và quyết định phạm vi sản phẩm theo thẩm quyền |
| **Data owner/Governance** | Phân loại dữ liệu, dòng nguồn–đích và retention |
| **Privacy/Legal** | Xem luật, điều kiện xử lý, thông báo, quyền và PIA/DPIA |
| **Security** | Threat model, key/IAM, giám sát và ứng phó sự cố |
| **Engineering/Architecture** | Chọn kỹ thuật, dịch vụ token, data contract và test |
| **SRE/Operations** | KMS, backup/restore, hạ tầng và khả năng vận hành |
| **Analytics/Data Science** | Đảm bảo kết quả phân tích đạt mà không đòi ID trực tiếp |
| **Vendor/Procurement** | Hợp đồng, bên nhận, subprocessor và bằng chứng |
| **Support/DSR owner** | Tiếp nhận yêu cầu quyền và phối hợp tra cứu/xóa đúng scope |
| **Audit/Risk** | Kiểm tra độc lập và giám sát ngoại lệ theo quy chế |

### 25.2. RACI minh họa

R = thực hiện; A = chịu trách nhiệm quyết định trong quy trình; C = tham vấn; I = được thông tin. **RACI không quyết định vai trò controller/processor theo pháp luật**.

| Hoạt động | Product/Data | Privacy/Legal | Engineering/Ops | Security | Analytics/Vendor |
| --- | --- | --- | --- | --- | --- |
| Xác định mục đích và dữ liệu tối thiểu | **A** | C | C | I | **R** mô tả nhu cầu |
| Đánh giá điều kiện xử lý/chia sẻ | C | **A/R** | C | C | C |
| Threat model và phương pháp bảo vệ | C | C | **R** thiết kế | **A/R** rủi ro bảo vệ | C |
| Tách key/vault/IAM và backend authorization | I | C | **A/R** | C/kiểm thử | I |
| Xác minh quasi-ID và độ liên kết | C | C | R kỹ thuật | **A** review | **R** phân tích |
| Kiểm thử DSR/retention/xóa | C | **A** phạm vi quyền | **R** | C | R với vendor |
| Phê duyệt dùng dữ liệu mới | **A** nghiệp vụ | R nghĩa vụ | R kiểm soát | C | C |
| Xử lý key compromise | C | R nghĩa vụ | **R** khoanh vùng | **A/R** incident | C |
| Kiểm tra vendor và vùng xử lý | C | R pháp lý | C | C | **A/R** liên hệ |

### 25.3. Tách người tạo mã khỏi người có quyền tra

Người quản trị data mart có thể có khả năng xem data mart nhưng không tự có quyền truy vấn vault. Người làm DSR có thể được phép tra dưới workflow chứ không có quyền export mapping hàng loạt. Điều này giúp tránh **tập trung danh tính và hành vi** vào một vai trò.

### 25.4. Phạm vi quyết định ngoại lệ

Một analyst yêu cầu “cần email thật để kiểm tra cho nhanh” phải nêu mục đích, tính cần thiết, người duyệt và thời hạn. Không dùng tình huống gấp hoặc thói quen làm việc làm lý do tắt pseudonymization toàn hệ thống.

### 25.5. Giám sát sau khi cấp quyền

Quyền có thể thay đổi sau release do nhân viên chuyển team, vendor thêm support hoặc service account được cấp wildcard. Cần **review quyền hiệu dụng**, không chỉ sơ đồ ban đầu.

### 25.6. Tính độc lập của kết luận

Trong tình huống rủi ro cao, nên có review bởi người không tự triển khai toàn bộ biện pháp; ít nhất **bằng chứng và kết luận được kiểm tra bởi vai trò có thẩm quyền khác**, không chỉ người viết code tự tick đạt.

## 26. YAML minh họa: sổ đăng ký kiểm soát pseudonymization

Mẫu này dùng **tên giả, không có dữ liệu người thật và không chứa khóa bí mật**. Dấu **pending** có nghĩa chưa xác minh, không phải phê duyệt. Trước khi sử dụng thật cần xây nguồn dữ liệu, người chịu trách nhiệm và luồng phê duyệt đáng tin.

~~~yaml
control_register_id: "PSEUDO-EXAMPLE-001"
module: "SECURITY_DATA_PROTECTION_PRIVACY"
chapter: "Pseudonymization và anonymization"
lesson: "Pseudonymization là gì"
processing_activity:
  name: "Phân tích tiến độ học tập theo chương trình"
  activity_reference: "ACTIVITY-FAKE-01"
  data_subjects: ["learner"]
  purpose: "Đo tỷ lệ hoàn thành và tiếp tục học theo khóa"
  processing_conditions_review: "pending_legal_assessment"
  notice_reference: "pending_approved_notice"
  pii_status_after_transform: "PSEUDONYMIZED_NOT_ANONYMOUS"
data_minimization:
  input_categories:
    - "account_reference"
    - "course_reference"
    - "completion_state"
    - "event_time"
  excluded_fields:
    - "email"
    - "phone"
    - "full_name"
    - "ip_address"
    - "free_text_comment"
  timestamp_granularity: "week"
  rare_attribute_review: "pending"
pseudonymization:
  method: "HMAC_SHA256_OR_APPROVED_VAULT_TOKEN"
  method_selection: "pending"
  domain_scope:
    tenant: "TENANT-FAKE-7"
    purpose: "course-retention"
    recipient: "internal-analytics"
  token_stability: "stable_within_defined_scope"
  key_reference: "kms-reference-not-secret"
  key_version: "pending"
  key_material_in_dataset: false
  key_material_in_logs: false
  mapping_store_reference: "approved-identity-vault-if_used"
  reversible_lookup_policy: "authorized-workflow-only"
  vault_access_review: "pending"
  privileged_access_monitoring: "pending"
transformed_dataset:
  dataset_reference: "course-events-pseudo-demo"
  data_store: "analytics-mart-demo"
  allowed_columns:
    - "purpose_scoped_pseudonym"
    - "course_reference"
    - "completion_state"
    - "event_week"
  direct_identifiers_present: false
  output_sensitivity: "personal_data_review_required"
  allowed_use: ["course-retention-analysis"]
  unrelated_use: "not_authorized"
  export_scope: "approved_roles_only"
linkage_risk:
  singling_out: "pending_review"
  cross_dataset_linkability: "pending_review"
  inference: "pending_review"
  external_information_of_recipient: "pending_review"
  source_and_period: "pending"
rights_and_lifecycle:
  dsr_reidentification_path: "pending_authorized_design"
  rectification_deletion_propagation: "pending_test"
  data_retention_rule: "pending_purpose_and_law_review"
  mapping_retention_rule: "pending"
  key_retention_and_rotation: "pending"
  backup_and_restore_review: "pending"
  vendor_deletion_support: "pending_if_applicable"
third_parties:
  recipients: []
  subprocessor_review: "pending_if_applicable"
  cross_border_review: "pending_if_applicable"
  vendor_linkability_assessment: "pending_if_applicable"
verification:
  test_references: []
  negative_iam_test: "pending"
  no_raw_pii_export_test: "pending"
  free_text_and_quasi_id_test: "pending"
  cross_purpose_linkage_test: "pending"
  key_rotation_test: "pending"
  dsr_test: "pending"
  schema_drift_test: "pending"
  backup_restore_test: "pending"
governance:
  business_owner: "learning-product-owner"
  data_owner: "data-governance-owner"
  technical_owner: "data-platform-owner"
  privacy_reviewer: "designated-privacy-role"
  security_reviewer: "security-assurance-owner"
  authorized_release_reference: null
  review_triggers:
    - "new_identifying_field"
    - "new_data_source_or_recipient"
    - "changed_key_or_mapping_permissions"
    - "new_ai_usage"
    - "change_in_purpose_or_retention"
    - "suspected_reidentification_or_key_compromise"
status: "NOT_APPROVED_FOR_RELEASE"
~~~

### 26.1. Vì sao ghi trạng thái PSEUDONYMIZED_NOT_ANONYMOUS?

Để ngăn nhóm tiếp theo nhìn token rồi suy ra dataset có thể công bố không giới hạn. Một công ty có thể cần đánh giá anonymization độc lập cho một **kết quả tổng hợp cụ thể**; pseudonymization ở nguồn không thay đánh giá đó.

### 26.2. Key reference không phải key

Sổ đăng ký chỉ nên có **tham chiếu tới khóa ở hệ thống được quản lý** và version; không lưu plaintext secret hoặc khả năng export vật liệu khóa vào YAML. Truy cập mapping/khóa là một luồng quyền riêng cần được review.

### 26.3. Scope bắt buộc ghi rõ

Một mã chỉ ổn định trong **tenant–purpose–recipient** có thể giảm liên kết chéo. Nếu mục đích thực tế cần nối dữ liệu giữa các khóa học, scope phải được xác định nhất quán; không tự đặt mã mới mỗi ngày rồi âm thầm dùng mapping toàn cục để ghép lại.

### 26.4. Bản ghi YAML không tự chứng minh biện pháp có hiệu lực

Trường **direct_identifiers_present: false** là một khẳng định. Cần **schema/payload tests và kiểm tra dữ liệu tự do**; trường mới có thể được thêm qua ETL khiến khẳng định lỗi thời. Với nguồn dữ liệu thật, kiểm tra phải theo quyền và minimization phù hợp.

### 26.5. Không coi mọi giá trị pending như “đạt mặc định”

Nếu có một luồng vendor chưa biết bên nhận có dữ liệu bổ sung gì, cần ghi **chưa xác minh** và đánh giá theo mức rủi ro/điều kiện. Không tự coi thiếu bằng chứng là an toàn.

### 26.6. Có thể thêm versioning theo data lineage

Một triển khai lớn có thể ghi **schema version, transformation version, key version, pipeline release, dataset snapshot, test run ID** để khi một sai lệch xuất hiện, biết những dataset và bên nhận nào bị ảnh hưởng.

## 27. TypeScript minh họa: tạo pseudonym bằng HMAC theo mục đích

Ví dụ cho **Node.js ở phía máy chủ**, dùng dữ liệu giả; đoạn mã chỉ minh họa domain separation và yêu cầu khóa. **Không copy nguyên đoạn này làm hệ thống sản xuất** nếu chưa có secrets management, định nghĩa canonical ID, IAM, audit, key rotation và test cần thiết.

~~~ts
import { createHmac } from "node:crypto";

type PseudonymScope = {
  tenantRef: string;
  purposeRef: string;
  recipientRef: string;
};

type KeyHandle = {
  version: string;
  // Đã được lấy từ KMS / vùng tin cậy cho mục đích cụ thể.
  // Không ghi Buffer này vào log hoặc dataset.
  secret: Buffer;
};

function requireNonEmpty(label: string, value: string): string {
  if (!value || value.trim() !== value) {
    throw new Error("Invalid " + label);
  }
  return value;
}

function derivePurposeScopedPseudonym(
  subjectRef: string,
  scope: PseudonymScope,
  key: KeyHandle
): string {
  requireNonEmpty("subjectRef", subjectRef);
  requireNonEmpty("tenantRef", scope.tenantRef);
  requireNonEmpty("purposeRef", scope.purposeRef);
  requireNonEmpty("recipientRef", scope.recipientRef);
  requireNonEmpty("key version", key.version);

  if (key.secret.byteLength < 32) {
    throw new Error("Key must be generated and managed securely");
  }

  // Structured serialization tránh ghép mơ hồ các thành phần.
  // subjectRef là ID nội bộ ổn định thuộc scope, không dùng
  // email từ client nếu chưa có quy tắc canonicalization.
  const encoded = JSON.stringify([
    "pseudonym-v1",
    scope.tenantRef,
    scope.purposeRef,
    scope.recipientRef,
    subjectRef
  ]);

  const digest = createHmac("sha256", key.secret)
    .update(encoded, "utf8")
    .digest("base64url");

  return "p1_" + key.version + "_" + digest;
}

// Minh họa ngữ nghĩa scope, không gọi với key giả ngắn.
// Key phải lấy qua dịch vụ có quyền KMS/HSM, không gửi ra
// trình duyệt, CSV, log, repository hoặc môi trường dev.
//
// const pseudo = derivePurposeScopedPseudonym(
//   "USER-FAKE-1042",
//   {
//     tenantRef: "TENANT-FAKE-7",
//     purposeRef: "course-retention",
//     recipientRef: "internal-analytics"
//   },
//   trustedKeyHandle
// );
~~~

### 27.1. Tại sao dùng HMAC thay vì SHA-256(email)?

HMAC yêu cầu khóa bí mật để tính token từ ứng viên, giảm khả năng một người chỉ có dataset tự băm danh sách email và đối chiếu. Nhưng nếu **key bị lộ hoặc API tính HMAC không có quyền**, họ vẫn có thể lập bảng tra. Không coi HMAC là anonymization.

### 27.2. Vì sao thêm tenant/purpose/recipient?

Để mã trong các phạm vi khác nhau không trực tiếp trùng, hạn chế join tự do giữa các tập dữ liệu. Tuy vậy người có khóa và khả năng tính HMAC theo mọi scope vẫn có thể tương quan; phải bảo vệ service và IAM.

### 27.3. Vì sao encode thành mảng?

Nối chuỗi bằng dấu **|** hoặc **:** có thể mơ hồ nếu thành phần chứa dấu ấy. Serialization có cấu trúc giúp hạn chế nhầm đầu vào; production cần **canonical serialization/normalization** được chuẩn hóa và test, đặc biệt nếu nhiều ngôn ngữ/nền tảng cùng tạo mã.

### 27.4. Độ dài và collision

HMAC-SHA-256 có đầu ra đủ dài cho nhiều mục đích kỹ thuật khi triển khai đúng, nhưng vẫn cần xem **schema, encoding, uniqueness, truncation và xử lý va chạm**. Không tự rút còn vài ký tự để UI dễ đọc rồi coi vẫn an toàn.

### 27.5. Key version không phải bằng chứng an toàn

Prefix **p1_vX_** giúp hệ thống biết dùng phiên bản nào; nếu key cũ bị lộ, prefix không bảo vệ được. Không đưa **secret** vào token hay metadata hiển thị.

### 27.6. Cơ chế tra ngược

HMAC không có phép “decrypt” trực tiếp. Một workflow DSR có ID nguồn hợp lệ có thể **tính token tương ứng theo scope/key version** để tìm bản ghi. Nếu cần trả từ token về ID, có thể cần mapping vault hoặc nguồn dữ liệu được bảo vệ riêng. Không cho analyst gọi API tự nhập danh sách email để đoán danh tính.

### 27.7. Rotation ảnh hưởng dữ liệu cũ

Nếu đổi key, cùng một ID sẽ ra token khác. Cần chính sách version, backfill/di chuyển, quyền với key cũ và khả năng thực hiện quyền/xóa; không giữ key cũ vô hạn theo thói quen hoặc phá key trước khi xử lý dữ liệu còn thuộc nghĩa vụ.

### 27.8. Giới hạn của ví dụ

Ví dụ không tự kiểm tra **lawful basis, minimization, reidentification từ quasi-ID, API authorization, audit, KMS access, backup, vendor hoặc thay đổi schema**. Những nội dung đó cần kiểm soát hệ thống và thẩm định riêng.

## 28. SQL minh họa: tách mapping vault khỏi data mart

Ví dụ chỉ mô tả **schema và nguyên tắc truy cập**, không bao gồm câu lệnh triển khai quyền thật theo một DB cụ thể. Một môi trường sản xuất cần xác định engine, quyền, network, KMS, encryption, audit và backup riêng.

~~~sql
-- Cấu trúc giả, không có dữ liệu cá nhân thật.
-- Hai schema không tự đồng nghĩa đã tách quyền:
-- phải có IAM, DB roles, service accounts và network policy.

CREATE TABLE identity_vault_demo (
    scope_ref           VARCHAR(100) NOT NULL,
    source_subject_ref  VARCHAR(100) NOT NULL,
    pseudonym_ref       VARCHAR(120) NOT NULL,
    token_version       VARCHAR(20) NOT NULL,
    created_at          TIMESTAMP NOT NULL,
    PRIMARY KEY (scope_ref, source_subject_ref),
    UNIQUE (scope_ref, pseudonym_ref)
);

CREATE TABLE course_analytics_demo (
    purpose_scope_ref   VARCHAR(100) NOT NULL,
    pseudonym_ref       VARCHAR(120) NOT NULL,
    course_ref          VARCHAR(80) NOT NULL,
    completion_state    VARCHAR(32) NOT NULL,
    event_week          VARCHAR(10) NOT NULL
);

-- Dataset analyst: không có email, tên, phone hoặc source ID.
SELECT
    purpose_scope_ref,
    course_ref,
    event_week,
    COUNT(*) AS observed_events
FROM course_analytics_demo
GROUP BY purpose_scope_ref, course_ref, event_week;

-- Cấm mặc định analyst tự JOIN bảng vault; cách thực thi
-- là phân quyền và chính sách tại server/DB, không chỉ
-- bỏ câu JOIN khỏi tài liệu hướng dẫn.
~~~

### 28.1. Bảng ánh xạ là vùng cần bảo vệ

Trong ví dụ, **identity_vault_demo** giữ quan hệ trực tiếp giữa nguồn và pseudonym. Nếu một tài khoản BI có SELECT cả hai bảng, pseudonymization mất tính phân tách đối với tài khoản đó.

### 28.2. Không cần vault cho mọi phương pháp

Với HMAC xác định, có thể không lưu bảng ánh xạ cho mọi người, nhưng vẫn cần quản lý khóa và nguồn ID, cùng khả năng liên kết lại theo workflow. Với random token, vault thường là thành phần cần được thiết kế rõ.

### 28.3. Không tự tin một query tổng hợp đã đủ riêng tư

Lệnh SQL **COUNT(*)** chưa loại nguy cơ nhóm nhỏ hoặc suy luận khi có nhiều bộ lọc. Để công bố báo cáo phải xem **kết quả, đối tượng nhận, nhóm hiếm và nguồn ngoài**.

### 28.4. SQL schema không chứa thời hạn và quyền

Hệ thống thật cần lifecycle/retention, CRUD và quyền, kiểm soát export, log, backup, DSR và schema change. Ví dụ SQL không được dùng như chứng chỉ rằng dữ liệu đã pseudonymize tốt hoặc đã anonymize.

### 28.5. Không tự giữ bảng ánh xạ sau khi mục đích mất hiệu lực

Đặt lịch và trigger xem lại cho vault. Nhưng xóa mapping quá sớm trong khi data mart vẫn có dữ liệu liên kết cá nhân có thể cản trở thực hiện quyền; cần đánh giá **cả hai dòng dữ liệu cùng nhau**.

## 29. Tám tình huống thực hành

Những tình huống sau là **giả định dùng để học**, không khẳng định hành vi của một dịch vụ thực tế hoặc kết luận nghĩa vụ pháp lý áp dụng cho mọi nơi.

### Tình huống A — Băm email không khóa rồi gọi là anonymous

**Bối cảnh:** Nhóm marketing muốn chia sẻ danh sách học viên với vendor. Kỹ sư thay email bằng **SHA-256(email)**, giữ nguyên thời điểm đăng nhập và chuỗi khóa học. Họ đặt tên file **anonymous_learners.csv** và đề nghị bỏ DPA/đánh giá vì “không có email”.

**Phân tích:** Email có thể đoán hoặc thu thập từ danh sách ngoài, rồi băm và đối chiếu. Chuỗi khóa học/timestamp cũng có thể làm nhận diện gián tiếp. Kết luận anonymous không được chứng minh, và việc pseudonymize không tự miễn điều kiện chia sẻ dữ liệu.

**Hướng xử lý:**

1. Phân loại mục đích thật của vendor và điều kiện xử lý/chia sẻ.
2. Đánh giá có thể không gửi dữ liệu theo người hoặc dùng thống kê không.
3. Nếu cần liên kết theo người, xem HMAC khóa theo scope hoặc token từ vault.
4. Loại timestamp/trường không cần.
5. Kiểm thử candidate matching, linkability và quyền vendor.
6. Sửa tên/metadata dataset, hợp đồng và thông báo cho đúng phạm vi.

**Bài học:** **Hash không khóa không làm email trở thành vô danh theo mặc định.**

### Tình huống B — Bảng ánh xạ nằm cùng thư mục báo cáo

**Bối cảnh:** Đội Data tạo mã **P-0001**, **P-0002** cho học viên; file sự kiện không có tên. Nhưng file **mapping.xlsx** với email thật nằm cùng thư mục cloud drive, mọi người có quyền đọc cả hai.

**Phân tích:** Thông tin bổ sung không được bảo vệ riêng. Đối với người có quyền thư mục, việc quy lại danh tính rất dễ; một cột pseudonym chỉ tạo hình thức.

**Hướng xử lý:**

1. Thu hồi quyền và đánh giá bản sao đã được chia sẻ.
2. Tách mapping sang service/vault riêng, kiểm soát IAM và export.
3. Xem backup, lịch sử chia sẻ và link công khai.
4. Rà soát token/thuộc tính còn lại và rủi ro đã phát sinh.
5. Đặt workflow tra lại có phê duyệt.
6. Thử negative access: analyst không mở được vault.

**Bài học:** **Bảo vệ “thông tin bổ sung” là điều kiện cốt lõi, không phải trang trí.**

### Tình huống C — Cùng token trong giáo dục và quảng cáo

**Bối cảnh:** Nền tảng học tập dùng **pseudonym_id** ổn định trong analytics tiến độ. Sau đó nhóm quảng cáo muốn dùng cùng mã trong hệ thống quảng cáo để đo doanh thu theo người. Vendor quảng cáo có dữ liệu thiết bị, cookie và hành vi từ nhiều nền tảng.

**Phân tích:** Mã ổn định cho phép liên kết chéo và profiling, kể cả không có tên. Vendor có thể có nguồn bổ sung để suy luận. Thay một tên cột không hợp thức hóa mục đích mới.

**Hướng xử lý:**

1. Đánh giá mục đích và điều kiện pháp lý của hoạt động mới.
2. Xác định có cần dữ liệu theo người hay chỉ số tổng.
3. Không chia sẻ mã toàn cục như mặc định.
4. Nếu hoạt động được phép, cân nhắc token theo bên nhận/scope và giới hạn trường.
5. Đánh giá thông báo, lựa chọn/quyền, retention và vendor.
6. Kiểm tra linkability với dữ liệu bên nhận thực tế có.

**Bài học:** **Một token chung có thể là khóa nối dữ liệu xuyên mục đích.**

### Tình huống D — Tập dữ liệu ít người, nhận diện qua thời gian

**Bối cảnh:** Data mart của một khóa có ba học viên không còn tên nhưng giữ thời điểm hoàn thành đến giây, mã nơi làm việc và điểm kiểm tra chi tiết. Một học viên công khai bài đăng nhận chứng chỉ đúng lúc trong dữ liệu.

**Phân tích:** Thông tin ngoài có thể cho phép singling out và đối chiếu dù không biết token mapping. Phân tách vault tốt vẫn không giải quyết mọi quasi-identifier.

**Hướng xử lý:**

1. Xác định câu hỏi phân tích có cần timestamps đến giây không.
2. Giảm thành tuần hoặc một khoảng phù hợp.
3. Xem ẩn/nhóm các giá trị hiếm.
4. Kiểm tra rủi ro khi xuất dashboard cho nhóm nhỏ.
5. Đánh giá nguồn công khai/bên nhận có thể dùng.
6. Không gọi tập này anonymous chỉ vì đã xóa tên.

**Bài học:** **Dữ liệu gián tiếp có thể là đường tái nhận diện mạnh hơn direct ID đã bị loại.**

### Tình huống E — Dữ liệu production được “làm sạch” cho dev

**Bối cảnh:** Nhóm thử nghiệm sao chép bảng users, đổi email thành token ngẫu nhiên nhưng giữ support_ticket_body, ảnh đính kèm và địa chỉ giao hàng. Dataset được tải vào sandbox vendor và backup không có TTL.

**Phân tích:** Free text và file có thể chứa trực tiếp thông tin cá nhân; sandbox có người nhận, quyền và retention riêng. Việc đổi email không đủ.

**Hướng xử lý:**

1. Ưu tiên synthetic data độc lập cho test chức năng.
2. Nếu vẫn cần dữ liệu thật, đánh giá điều kiện và giảm trường thật sự.
3. Loại/redact văn bản và tệp có định danh theo bối cảnh.
4. Giới hạn quyền, vendor, vùng và thời hạn.
5. Không dùng khóa/mapping production trong dev.
6. Xóa sandbox, snapshot, artifact và log khi hết mục đích.

**Bài học:** **Pseudonymization một trường không thay an toàn toàn chuỗi dev/test.**

### Tình huống F — HMAC key bị lộ trong CI log

**Bối cảnh:** Dữ liệu phân tích dùng HMAC với khóa được cho là bí mật. Một job CI in toàn bộ biến môi trường khi lỗi, khiến khóa xuất hiện trong build log mà nhiều developer và vendor hỗ trợ đọc được.

**Phân tích:** Người có khóa và danh sách user ID/email ứng viên có thể tính lại token; độ bảo vệ giảm. Đổi khóa có thể cần migration và đánh giá dataset đã chia sẻ; không tự xóa được hậu quả quá khứ.

**Hướng xử lý:**

1. Theo runbook, hạn chế quyền và bảo toàn bằng chứng cần thiết.
2. Xác định log, người có quyền, thời gian và phạm vi dữ liệu liên quan.
3. Đánh giá rủi ro tái nhận diện và nghĩa vụ theo luật.
4. Chặn log secrets, quản lý qua KMS và cấp quyền ít nhất.
5. Lập kế hoạch rotation/migration và xử lý khóa cũ.
6. Kiểm chứng vault/backup/CI không còn đường lộ tương tự.

**Bài học:** **Bí mật khóa và quyền thực tế quyết định giá trị của HMAC.**

### Tình huống G — Xóa account nhưng mã pseudonym vẫn trong AI index

**Bối cảnh:** Người dùng có yêu cầu xóa hợp lệ theo phạm vi đã được thẩm định. Ứng dụng xóa account và một số bảng nguồn, nhưng vector index của hệ thống AI còn embedding và đoạn văn học tập liên kết với pseudonym cũ. Nhóm kỹ thuật xóa mapping rồi thông báo mọi dữ liệu “hoàn toàn vô danh”.

**Phân tích:** Mapping mất không tự xóa dữ liệu hoặc bảo đảm embedding/đoạn văn không thể nhận diện lại. Xóa mapping trước có thể khiến hệ thống khó tìm bản ghi cần xử lý.

**Hướng xử lý:**

1. Đối chiếu data lineage và các index/outputs thuộc phạm vi.
2. Đánh giá tính cá nhân và nghĩa vụ dữ liệu dẫn xuất.
3. Tìm cách xác định pseudonym bằng workflow có quyền trước khi cần xử lý.
4. Xóa/giới hạn tại AI index và nguồn liên quan theo luật.
5. Kiểm tra nguồn có thể tái tạo embedding.
6. Ghi bằng chứng kết quả, ngoại lệ và hạn chế.

**Bài học:** **Xóa ánh xạ không phải đường tắt để xóa quyền hoặc biến dữ liệu thành vô danh.**

### Tình huống H — Analyst tự tra danh tính để “kiểm tra chất lượng”

**Bối cảnh:** Analyst có data mart với pseudonym và phát hiện một chuỗi hành vi bất thường. Họ xin thêm quyền đọc identity vault và xuất hàng nghìn mã–email vào notebook cá nhân để kiểm tra lỗi, không có phê duyệt mục đích.

**Phân tích:** Họ kết hợp dữ liệu phân tích với danh tính và tạo bản sao mới ngoài phạm vi, dù ý định nói là kiểm thử chất lượng. Việc có công việc nội bộ không tự cho phép re-identification hàng loạt.

**Hướng xử lý:**

1. Xác định có thể kiểm tra lỗi bằng ID giả hoặc thống kê không.
2. Nếu cần reidentify, dùng workflow có thẩm quyền, phạm vi tối thiểu và người duyệt.
3. Không cấp quyền SELECT vault toàn bộ chỉ để xử lý một case.
4. Không đưa mapping vào notebook/ticket ngoài quyền.
5. Ghi audit tối thiểu và dọn bản sao theo quy trình.
6. Review IAM và cơ chế break-glass.

**Bài học:** **Tách quyền tra lại danh tính là kiểm soát thiết yếu, kể cả với nhân viên được tin tưởng.**

## 30. Những trường hợp biên cần cân nhắc

### 30.1. Mã ngẫu nhiên nhưng có dữ liệu hiếm

Token random khó đoán không tự che một người duy nhất trong nhóm hiếm. Vẫn cần kiểm tra timestamp, vị trí, tổ hợp hoạt động và thông tin ngoài.

### 30.2. Một mã trong cùng cohort qua nhiều năm

Mã ổn định tăng giá trị phân tích dài hạn nhưng mở rộng khả năng profiling. Cần xem thời hạn thật sự cần, mục đích và khả năng dùng mã theo kỳ/cấp độ khác.

### 30.3. Người dùng đổi email

Nếu băm email để sinh pseudonym, email đổi có thể làm mất liên kết hoặc tạo hồ sơ mới. Nên xem ID nội bộ ổn định trong scope, mapping có quản trị và cách xử lý merge/split identity theo thẩm quyền.

### 30.4. Cùng người trong nhiều tenant

Nếu user dùng cùng email ở tenant A/B, một mã global có thể giúp nối hai tenant ngoài mục đích. Cần tenant-aware scope, quyền và test chống cross-tenant join.

### 30.5. Vendor có quyền tra thông tin từ chính họ

Không biết mapping của tổ chức không đủ nếu vendor biết IP, thiết bị, email khác hoặc profile ngoài. Phân tích rủi ro theo **bên nhận thực tế**, không chỉ nội bộ.

### 30.6. Một số luật có định nghĩa khác

Cách phân loại dữ liệu cá nhân, anonymization, hashing và nghĩa vụ theo từng nước có thể khác. Không tự kết luận rằng bài học về một điều khoản GDPR quyết định toàn bộ hoạt động ở Việt Nam hay nước khác.

### 30.7. Một kết quả thống kê rất nhỏ

Báo cáo “100% của một nhóm một người hoàn thành khóa trị liệu X” có thể suy ra thông tin của một cá nhân dù dữ liệu nguồn được pseudonymize. Phải đánh giá **đầu ra và quyền xem**.

### 30.8. Tệp đính kèm có ảnh mặt người

Thay user_id bằng token không làm ảnh, nội dung âm thanh hoặc OCR hết tính định danh. Có thể cần loại file khỏi mục đích phân tích hoặc phương pháp xử lý thích hợp.

### 30.9. JSON lồng nhau

ETL bỏ email ở cột trên cùng nhưng giữ **metadata.contact.email** hoặc **events[].properties.phone**. Data contract và test phải bao gồm nested fields, free text và schema thay đổi.

### 30.10. Vendor đổi subprocessor AI

Dữ liệu pseudonymized có thể được gửi tới vùng/công ty khác với nguồn bổ sung khác. Cần xem lại mục đích, vai trò, điều kiện chuyển/chia sẻ, khả năng liên kết và thông báo khi cần.

### 30.11. Reidentification theo yêu cầu quyền

Việc tra token về account để thực thi DSR có thể chính đáng trong phạm vi, nhưng phải kiểm tra danh tính người yêu cầu, quyền và log, tránh dùng quy trình như API tìm tên tùy ý.

### 30.12. Hủy khóa mà dataset còn tồn tại

Một dataset có token HMAC ổn định và hành vi hiếm vẫn có nguy cơ dù key bị hủy. Nếu có bản sao key, hoặc vendor có dữ liệu ngoài, khả năng liên kết lại có thể còn cao.

### 30.13. Chia sẻ báo cáo tổng hợp nhưng query động

Một dashboard có filter linh hoạt có thể trả nhiều nhóm rất nhỏ, cho phép suy thông tin cá nhân qua chênh lệch giữa truy vấn. Cần kiểm soát mức nhóm/đầu ra và rủi ro truy vấn lặp, không chỉ pseudonymize nguồn.

### 30.14. Dữ liệu trẻ em hoặc nhạy cảm

Đặc điểm data subject và hậu quả tái nhận diện có thể cao hơn; cần xem giảm dữ liệu, quyền, vendor và đánh giá tác động theo pháp luật/bối cảnh.

### 30.15. Pseudonymization bị vô hiệu bởi quyền admin

Một hệ thống phân quyền ứng dụng tốt nhưng backup và KMS có cùng tài khoản admin dùng chung có thể tạo đường nối khác. Cần review quyền **end-to-end**, kể cả break-glass và nhà cung cấp hạ tầng.

### 30.16. Dataset thật cho demo công khai

Không tự đưa một dataset pseudonymized lên GitHub hoặc tài liệu public. Công khai làm tăng nguồn đối chiếu và khả năng tái nhận diện, có thể là hoạt động chia sẻ với người nhận rộng hơn nhiều so với mục đích ban đầu.

### 30.17. Kết quả kiểm thử chưa đạt nhưng vẫn triển khai

Một test negative IAM fail nghĩa là analyst xem được vault. Không nên thay tên cột **mapping** thành **reference** rồi đánh dấu đạt; phải sửa quyền thực tế hoặc giảm luồng theo thẩm quyền.

### 30.18. Dữ liệu đã thực sự anonymized theo đánh giá

Nếu một kết quả được đánh giá đạt tiêu chí anonymization theo luật/bối cảnh, nó có thể được quản lý khác với dữ liệu pseudonymized. Nhưng cần **hồ sơ phương pháp, giới hạn, đối tượng nhận và đánh giá khi môi trường thay đổi**; không chuyển kết luận đó sang mọi bản xuất.

## 31. Kiểm thử và bảng kiểm vận hành

### 31.1. Kiểm thử chức năng pseudonym

| Test | Đầu vào giả | Kết quả mong đợi |
| --- | --- | --- |
| Cùng nguồn và cùng scope | User A, tenant X, purpose P hai lần | Token ổn định theo thiết kế |
| Khác mục đích | User A, P và Q | Token khác hoặc chỉ liên kết qua workflow có quyền |
| Khác tenant | User A, tenant X/Y | Không vô tình tạo global ID khi không cần |
| Khác bên nhận | User A, vendor A/B | Token theo recipient nếu được thiết kế |
| Cùng nguồn, đổi key version | User A, key v1/v2 | Khác version, migration và DSR vẫn theo kế hoạch |
| Input không hợp lệ | ID rỗng, scope rỗng | Reject an toàn, không log PII/secret |
| Trùng hoặc lỗi encoding | ID Unicode/các ký tự phân cách | Quy tắc canonicalization rõ, không ghép nhầm |
| Giới hạn độ dài | ID rất dài được tạo giả | Không gây lỗi tài nguyên/DoS hoặc collision do cắt sai |
| Không có quyền | Analyst gọi mapping resolve | Bị từ chối ở backend, có audit phù hợp |
| DSR được duyệt | Workflow có scope hợp lệ | Xác định đúng token và xử lý dữ liệu thuộc phạm vi |

### 31.2. Kiểm thử privacy của payload

1. Kiểm tra không có email, phone, họ tên, số nhận diện hoặc source ID ở các cột ngoài allowlist.
2. Kiểm tra nested JSON và metadata phụ.
3. Kiểm tra free text có thể chứa định danh.
4. Kiểm tra file/ảnh/OCR/âm thanh nếu được đưa vào dataset.
5. Kiểm tra timestamp và vị trí có chi tiết quá mức không.
6. Kiểm tra nhóm hiếm, singling out và thống kê nhỏ.
7. Kiểm tra pseudonym có nối được với dataset khác không cần thiết không.
8. Kiểm tra người nhận thực tế có nguồn ngoài nào đáng kể.
9. Kiểm tra log/trace không ghi dữ liệu trước pseudonymization.
10. Kiểm tra mapping/key không nằm cùng export hoặc bucket.

### 31.3. Kiểm thử quyền và tách môi trường

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Analyst xem data mart | Chỉ trường cần cho mục đích |
| Analyst đọc vault | Từ chối trừ workflow được phê duyệt |
| Analyst gọi API resolve hàng loạt | Từ chối hoặc chuyển thẩm quyền theo quy chế |
| Identity operator xem hành vi toàn bộ | Không có quyền mặc định |
| Developer đọc key production | Không có quyền theo nhu cầu thường |
| KMS/vault admin qua break-glass | Có mục đích, hạn, giám sát và review |
| Vendor mới được cấp quyền | Đánh giá vai trò, vùng, dữ liệu và hạn |
| Backup/restore | Giữ nguyên phân tách và không đưa mapping vào môi trường rộng quyền |
| CI job thất bại | Không in secret, dataset gốc hoặc payload nhạy cảm |
| Nhân viên rời dự án | Quyền/tokens hết hiệu lực theo quy trình |

### 31.4. Kiểm thử rủi ro liên kết

Không cần tiến hành tấn công không được phép; có thể sử dụng **dữ liệu giả và mô hình kiểm chứng được ủy quyền** để thử:

- Đối chiếu tập email ứng viên với hash không khóa.
- So khớp timestamp/khóa học hiếm giữa hai tập giả.
- Nối dữ liệu theo global token giữa hai mục đích.
- Khả năng suy ngược từ thống kê nhóm nhỏ.
- Tác động khi giả định một bảng mapping bị lộ.
- Tác động khi giả định vendor có device graph riêng.
- Sự thay đổi rủi ro khi tăng thời gian giữ từ vài tuần lên nhiều năm.

Ghi **mục tiêu, phạm vi, phương pháp, giới hạn và kết luận**, không đòi dữ liệu khách thật để dựng thử nghiệm nếu không cần.

### 31.5. Kiểm thử key rotation và lifecycle

1. Token mới có đúng scope/version?
2. Dữ liệu cũ còn được join theo cách được duyệt khi cần?
3. Có khả năng thực hiện DSR đối với bản cũ?
4. Có key cũ trong backup/CI/log/worker không?
5. Có đường revocation khi key bị nghi lộ?
6. Có phiên bản migration và rollback được kiểm soát?
7. Có nguy cơ tạo hai ID cho cùng người ngoài dự kiến?
8. Dữ liệu/mapping hết mục đích có được xử lý theo lịch?

### 31.6. Kiểm thử bên nhận và data contract

Khi gửi cho vendor:

- Có biết mục đích, vai trò và điều kiện xử lý?
- Có đúng nhóm trường cần không?
- Có gửi mapping/khóa không cần thiết không?
- Token có dùng chung nhiều vendor không?
- Vendor có khả năng link với dữ liệu ngoài không?
- Có quyền export, log, backup và subprocessor nào?
- Có điều kiện chuyển dữ liệu hoặc minh bạch phải đánh giá?
- Có cơ chế quyền, retention, xóa và sự cố?
- Có bằng chứng kiểm chứng đúng dịch vụ/kỳ và phạm vi không?

### 31.7. Bảng kiểm 60 giây cho người review

Một đề xuất ghi “đã pseudonymize” chỉ nên vượt qua bước kiểm tra sơ bộ khi trả lời:

1. **Đã thay/loại định danh gì?**
2. **Thông tin nào vẫn giúp quy lại hoặc nhận diện gián tiếp?**
3. **Ai giữ mapping/key và ai có thể truy cập cả hai phía?**
4. **Token ổn định trong phạm vi nào và có thể link ra ngoài không?**
5. **Mục đích, retention, quyền cá nhân và các điều kiện xử lý có được xem chưa?**
6. **Đã test payload, IAM, quasi-ID và đường xóa chưa?**
7. **Có bằng chứng và chủ sở hữu cho những khẳng định đó không?**

Nếu thiếu câu trả lời quan trọng, trạng thái thích hợp là **cần đánh giá bổ sung**, không tự công bố “anonymous”.

### 31.8. Checklist trước release

| Mục | Dấu hiệu đã chuẩn bị |
| --- | --- |
| Mục đích và minimization | Có lý do cần dữ liệu theo người và trường tối thiểu |
| Căn cứ/điều kiện và thông báo | Được thẩm định theo luật và hoạt động |
| Vai trò và phạm vi | Data map/recipient/purpose/tenant rõ |
| Phương pháp | Random token/HMAC/mã hóa theo thiết kế có căn cứ |
| Thông tin bổ sung | Có vùng tách, quyền và audit |
| Direct/quasi-ID | Được kiểm tra trong payload, free text và file |
| Linkability | Đã đánh giá qua các dataset/người nhận |
| Key lifecycle | Có KMS, version, rotation, retention và sự cố |
| DSR/retention | Workflow định vị/sửa/xóa và xử lý mapping |
| Vendor/cross-border | Có review khi áp dụng |
| Quyền và bảo mật | IAM negative tests, backup/restore |
| Bằng chứng và owner | Test reference, phê duyệt và trigger cập nhật |

### 31.9. Checklist sau release

- Theo dõi schema mới có direct ID hay metadata bị lộ.
- Kiểm tra quyền thực tế analyst/vault/key.
- Kiểm tra token dùng ở những dataset/vender mới.
- Theo dõi free text, AI prompt/output và log.
- Chạy review retention và DSR theo phạm vi.
- Đánh giá key rotation, backup và quyền privileged.
- Review thay đổi người nhận, subprocessor, data location.
- Kiểm tra sự kiện bất thường/vi phạm quyền.
- Cập nhật PIA/data map/notice khi có trigger.
- Không giữ dataset đã hết mục đích chỉ vì đã pseudonymize.

### 31.10. Kết luận kiểm tra phải có giới hạn

Một đánh giá có trách nhiệm có thể ghi:

> “Đã xác minh data mart X loại direct identifier theo schema và chuyển user ID sang HMAC theo mục đích P; key được giữ trong vùng quản lý khóa theo chính sách và analyst không có quyền lookup qua workflow thường. Kiểm thử mẫu không phát hiện email trực tiếp, nhưng còn cần rà soát dữ liệu free text/nhóm hiếm và đánh giá khả năng liên kết của vendor Y. Dataset tiếp tục được quản lý theo nghĩa vụ dữ liệu cá nhân áp dụng.”

Không nên dùng một kết luận như “dữ liệu chắc chắn vô danh mãi mãi” khi những điều ấy chưa được chứng minh.

## 32. Những ngộ nhận phổ biến

**“Bỏ họ tên là dữ liệu anonymous.”** Quasi-identifier, hành vi và thông tin ngoài có thể quy lại người.

**“Pseudonymization và anonymization là một.”** Pseudonymization thường giữ khả năng quy gán bằng thông tin bổ sung có kiểm soát; anonymization đòi đánh giá khác.

**“Dữ liệu pseudonymized chắc chắn không còn là dữ liệu cá nhân.”** Không tự động; phải xét luật và khả năng liên kết.

**“Một chuỗi UUID hoặc token bất kỳ luôn được bảo vệ tốt.”** Cần xem cách tạo, scope, quyền và dữ liệu phụ.

**“SHA-256(email) không thể đảo nên an toàn tuyệt đối.”** Có thể so khớp ứng viên bằng dictionary attack.

**“Salt công khai làm dữ liệu chắc chắn vô danh.”** Không tự loại rủi ro đoán/đối chiếu và thông tin gián tiếp.

**“HMAC có khóa nghĩa là không thể reidentify.”** Bên giữ khóa hoặc quyền tính token có thể tra; quasi-ID vẫn tồn tại.

**“Khóa lưu cùng dataset cũng không sao vì không ai biết dùng.”** Người có quyền có thể đọc cả hai; phân tách không còn ý nghĩa.

**“Có hai database schema là đã tách thông tin bổ sung.”** Cần kiểm tra tài khoản, quyền và backup thực tế.

**“Token phải ổn định toàn đời người mới hữu ích.”** Chọn phạm vi/ thời gian cần thiết tối thiểu cho mục đích.

**“Cùng token dùng cho mọi vendor sẽ dễ quản lý nên an toàn hơn.”** Làm tăng linkability xuyên mục đích/bên nhận.

**“Một khóa dùng chung cho mọi tenant là tốt nhất.”** Có thể tạo tương quan và tăng hậu quả khi khóa lộ.

**“Đã đổi token theo kỳ thì không ai liên kết được.”** Timestamp, IP, hành vi và các thuộc tính khác vẫn có thể ghép.

**“Data mart không có email nên không thể biết ai.”** Free text, ngày giờ, sự kiện hiếm hoặc nguồn khác vẫn có thể cho biết.

**“Địa chỉ IP và device ID là metadata không cần quản trị privacy.”** Chúng có thể nhận diện hoặc hỗ trợ liên kết.

**“Embedding không đọc được nên không liên quan dữ liệu cá nhân.”** Có thể còn thông tin có thể liên kết/suy luận theo mô hình.

**“Ảnh đính kèm không chứa user_id nên an toàn.”** Hình ảnh/âm thanh/OCR có thể chứa định danh trực tiếp.

**“Mô hình AI huấn luyện từ pseudonymized data là vô danh.”** Cần xem nguồn, khả năng ghi nhớ, suy luận và nghĩa vụ.

**“Ẩn email ở frontend nghĩa là đã pseudonymize API.”** Backend vẫn có thể trả dữ liệu trực tiếp.

**“Masking với dấu sao là xóa dữ liệu.”** Chỉ là che trong phạm vi hiển thị hoặc biến đổi cụ thể.

**“Mã hóa và pseudonymization thay thế lẫn nhau.”** Cần xem quyền giải mã/tra và dữ liệu còn lại.

**“Aggregation lúc nào cũng không có rủi ro nhận diện.”** Nhóm nhỏ và truy vấn lặp có thể gây suy luận.

**“Synthetic data luôn an toàn dù sao chép từ sản xuất.”** Có thể ghi nhớ/copy mẫu độc nhất; phải đánh giá cách tạo.

**“Pseudonymization cho phép lấy dữ liệu sản xuất đưa vào mọi môi trường test.”** Cần xem điều kiện, quyền, minimization, sandbox và xóa.

**“Người phân tích cần data thì có quyền vào mapping vault.”** Nhu cầu phân tích không tự cho quyền tra lại danh tính.

**“Chỉ Security cần biết khóa; Product không cần quan tâm mục đích.”** Quyền riêng tư còn cần mục đích, thông báo và retention.

**“Đã có HMAC thì không cần IAM hoặc KMS.”** Khóa và API có thể bị lộ nếu không có kiểm soát.

**“Key rotation xóa hậu quả đã chia sẻ dữ liệu trước đó.”** Dữ liệu và mapping cũ có thể đã lộ/copy.

**“Xóa key HMAC khiến dataset tự biến thành anonymous.”** Token và thuộc tính gián tiếp có thể vẫn liên kết được.

**“Xóa mapping nghĩa là không cần xử lý yêu cầu xóa.”** Dữ liệu còn tồn tại có thể vẫn liên quan cá nhân và nghĩa vụ.

**“Mapping cần giữ mãi vì để đáp ứng DSR.”** Cần mục đích, điều kiện, hạn và cách xử lý, không mặc định vô hạn.

**“Dữ liệu pseudonymized có thể gửi bất kỳ nước nào.”** Điều kiện chia sẻ/chuyển phải được xét theo luật áp dụng.

**“Vendor không có mapping thì chắc chắn không tái nhận diện được.”** Vendor có thể có nguồn ngoài, device graph hoặc quasi-ID.

**“Một chứng nhận ISO tự chứng minh dataset đã anonymize.”** Scope chứng nhận khác kiểm tra khả năng nhận diện trong dữ liệu cụ thể.

**“Không có tên trong CSV thì không cần PIA/DPIA.”** Rủi ro, quy mô, dữ liệu nhạy cảm, AI và bối cảnh vẫn cần xem theo luật.

**“Một đánh giá anonymization cũ áp dụng cho mọi bản xuất sau.”** Schema, người nhận và nguồn ngoài có thể thay.

**“Không có báo cáo reidentification nghĩa là rủi ro bằng không.”** Có thể chưa kiểm hoặc thiếu phạm vi, không đồng nghĩa không có rủi ro.

**“Nếu một người vẫn nhận diện được thì mọi nỗ lực pseudonymization vô ích.”** Nó có thể giảm rủi ro đáng kể trong scope cụ thể, nhưng phải mô tả giới hạn và bổ sung controls.

**“Pseudonymized data được giữ vĩnh viễn vì không có tên.”** Mục đích, retention và quyền vẫn cần quản trị.

**“Đã phát hành công cụ tra tên thì ai có token cũng dùng được.”** Re-identification là tác vụ nhạy cảm cần authorization, scope và audit.

**“Phát hiện mapping lộ thì chỉ cần đổi tên file.”** Cần đánh giá truy cập, dữ liệu bị ảnh hưởng, key/vault và nghĩa vụ sự cố.

**“Một trạng thái approved=true do developer nhập là đủ.”** Phê duyệt cần nguồn tin cậy, không phải cờ hình thức.

**“Đã dùng pseudonymization thì không cần giảm dữ liệu.”** Đây là biện pháp bổ trợ, không thay minimization.

**“Không cần xem quyền người dùng vì không còn tên thật.”** Quyền áp dụng vẫn có thể tồn tại khi dữ liệu có thể liên kết.

## 33. Câu hỏi tự kiểm tra và bài tập thực hành

### 33.1. Câu hỏi khái niệm

1. Giải thích pseudonymization bằng một ví dụ dữ liệu học tập có bảng ánh xạ riêng.
2. Những loại **thông tin bổ sung** nào có thể cho phép quy pseudonym về cá nhân?
3. Vì sao thông tin bổ sung cần được giữ riêng và bảo vệ về mặt **kỹ thuật lẫn tổ chức**?
4. Pseudonymization khác anonymization thế nào về khả năng quy gán và nghĩa vụ pháp lý?
5. Một cột UUID thay email có đủ chứng minh pseudonymization tốt không? Nêu năm câu hỏi cần hỏi.
6. Tại sao SHA-256(email) có thể bị tra qua một danh sách email ứng viên mà không cần “giải mã hash”?
7. HMAC giảm rủi ro gì so với hash không khóa, và những rủi ro nào vẫn còn?
8. Mã token ngẫu nhiên với vault khác HMAC xác định ở điểm nào?
9. Một dịch vụ chỉ xem được token nhưng còn ngày giờ/vị trí chi tiết có thể suy ra người không?
10. Singling out, linkability và inference là ba loại rủi ro gì?
11. Pseudonymization có cho phép bỏ qua purpose limitation hay quyền của cá nhân không?
12. Khi nào aggregation tại nguồn có thể phù hợp hơn pseudonymization?
13. Khác biệt giữa masking, encryption, tokenization và synthetic data là gì?
14. Một báo cáo tổng hợp trên nhóm hai người đã chắc là vô danh chưa?
15. Làm sao biết một dataset không có tên vẫn có khả năng chứa dữ liệu cá nhân?

### 33.2. Câu hỏi kiến trúc

16. Phân biệt ba quyền: xem dataset, xem identity store và tra mapping.
17. Vì sao dùng cùng service account đọc vault và data mart làm giảm hiệu quả phân tách?
18. Có những quyền admin/backup nào có thể vượt qua phân tách ở ứng dụng?
19. Domain separation theo **tenant–purpose–recipient** có tác dụng gì và giới hạn ra sao?
20. Tại sao cần version/key rotation và cơ chế kiểm thử sau rotation?
21. Nếu email đổi, HMAC(email) tạo ID mới có thể gây những lỗi dữ liệu/quyền nào?
22. Tại sao cần kiểm soát cả free text, nested JSON, ảnh, âm thanh và embedding?
23. Nếu key HMAC bị lộ, có thể làm gì và điều nào không thể thu hồi tự động?
24. Khi xóa mapping, phải kiểm tra những dataset còn tồn tại nào?
25. Có thể dùng một pseudonym toàn cục cho mọi vendor để “dễ join” không? Nêu rủi ro và giải pháp.
26. Vì sao sự khác biệt giữa **purpose ID** và **recipient ID** có ý nghĩa cho liên kết?
27. Cách test API mapping không cấp quyền cho analyst là gì?
28. Một workflow DSR cần truy pseudonym, điều kiện nào phải được đáp ứng?
29. Một data lake mới xuất hiện có thể làm thay đổi đánh giá rủi ro thế nào?
30. Vì sao không nên log input ID, HMAC key và token cùng lúc trong debug?

### 33.3. Bài tập A — Tạo data mart tiến độ học tập

**Bối cảnh giả định:** Nền tảng có dữ liệu:

| Field nguồn | Giá trị giả |
| --- | --- |
| user_id | USER-FAKE-1042 |
| email | learner.one@example.invalid |
| course_id | COURSE-A |
| event_at | 2026-11-01T12:03:42Z |
| source_ip | 198.51.100.10 |
| completed | true |
| support_text | “Tôi muốn học tiếp” |

Nhóm phân tích cần tính **tỷ lệ hoàn thành theo khóa và theo tuần**.

**Yêu cầu:**

1. Chỉ ra trường nào không cần và vì sao.
2. So sánh hai giải pháp: thống kê tổng hợp và pseudonym theo khóa.
3. Nếu cần theo người, chọn scope mã và phương pháp.
4. Thiết kế bảng/luồng mapping tách khỏi data mart.
5. Xác định dữ liệu phụ có thể nhận diện lại.
6. Đặt quyền analyst, admin và workflow DSR.
7. Viết data contract đầu ra có trường tối thiểu.
8. Nêu retention và cách xử lý khi kết thúc mục đích.

**Tiêu chí đạt:** Không đưa email/IP/free text không cần, không gọi dataset anonymous chỉ vì đã thay ID.

### 33.4. Bài tập B — Kiểm tra rủi ro hash email

**Bối cảnh giả định:** Vendor yêu cầu dữ liệu để đánh giá chất lượng khóa học. Đội kỹ thuật tạo **SHA-256(lowercase(email))** rồi gọi đó là anonymous ID.

**Yêu cầu:**

1. Mô tả dictionary attack mà một bên có danh sách email ứng viên có thể thực hiện.
2. Phân tích khả năng vendor kết hợp với dữ liệu thiết bị/đăng ký khác.
3. Đề xuất phương án không gửi dữ liệu theo người khi có thể.
4. Nếu cần token, so sánh random token/vault và HMAC có khóa.
5. Thiết kế purpose/recipient scoping.
6. Xem điều kiện xử lý/chia sẻ, quyền và minh bạch.
7. Viết câu trả lời nội bộ nêu chính xác rủi ro còn lại.

**Tiêu chí đạt:** Nắm bản chất hash một chiều không chống so khớp ứng viên khi đầu vào đoán được.

### 33.5. Bài tập C — Thiết kế IAM cho bảng ánh xạ

**Bối cảnh giả định:** Kho dữ liệu có hai vùng **IdentityVault** và **AnalyticsMart** nhưng tài khoản kỹ thuật **data-admin** và **notebook-job** đều có quyền SELECT cả hai. Analyst có thể dùng notebook với tài khoản đó.

**Yêu cầu:**

1. Xác định rủi ro phân tách thất bại.
2. Vẽ lại vai trò: identity operator, analyst, DSR workflow, security auditor, DBA.
3. Đặt quyền xem và thao tác cho từng vai theo nhu cầu.
4. Thiết kế API tra lại có phê duyệt, mục đích, hạn và audit.
5. Đặt negative tests để chứng minh analyst không truy mapping.
6. Xem quyền cloud admin, KMS và backup.
7. Đề xuất cơ chế phát hiện bulk lookup bất thường.
8. Viết runbook nếu một tài khoản được cấp quyền sai trong kỳ.

**Tiêu chí đạt:** Không chỉ tạo schema khác mà có quyền thực thi và kiểm chứng thực tế.

### 33.6. Bài tập D — Pseudonymization trong dev/test

**Bối cảnh giả định:** Đội QA muốn copy 50.000 support tickets để test tìm kiếm. Ticket có nội dung tự do, ảnh, thông tin liên hệ và bản ghi sự kiện. Họ đề nghị thay user ID bằng UUID rồi upload file ZIP lên cloud drive của một vendor test.

**Yêu cầu:**

1. Phân tích liệu QA có thực sự cần dữ liệu thật không.
2. Đề xuất synthetic data/fixture trước khi lấy nguồn production.
3. Nếu cần mẫu thật có điều kiện, xác định phạm vi và giảm dữ liệu.
4. Xử lý free text, attachment, OCR và metadata.
5. Thiết kế token/vault không mang khóa production ra QA.
6. Đặt quyền vendor, nơi xử lý, hợp đồng và retention.
7. Thiết kế test phát hiện direct ID còn sót trong ZIP/log.
8. Lập kế hoạch xóa artifact, notebook, snapshot và tệp vendor sau test.

**Tiêu chí đạt:** Hiểu pseudonymization một field không an toàn cho toàn dataset, đặc biệt dữ liệu tự do và tệp.

### 33.7. Bài tập E — Đánh giá liên kết và nhóm hiếm

**Bối cảnh giả định:** Một data mart gồm mã pseudonym, khóa học, timestamp đến giây, giới hạn địa lý nhỏ, độ tuổi và điểm đánh giá. Một học viên đăng công khai ảnh nhận chứng chỉ vào cùng thời điểm.

**Yêu cầu:**

1. Chỉ ra những quasi-identifier và đường liên kết nguồn công khai.
2. Mô tả singling out, linkability và inference trong trường hợp này.
3. Đề xuất giảm độ chính xác thời gian/địa lý và xử lý nhóm hiếm.
4. So sánh cấp quyền dataset với chỉ cho dashboard tổng hợp.
5. Thiết kế test uniqueness/suy luận bằng dữ liệu giả.
6. Nêu trường hợp cần đánh giá anonymization đầu ra riêng.
7. Viết kết luận còn rủi ro, không khẳng định bảo vệ tuyệt đối.

**Tiêu chí đạt:** Phân tích được cả người nhận và dữ liệu ngoài, không chỉ cột pseudonym.

### 33.8. Bài tập F — Quản lý khóa và tình huống bị lộ

**Bối cảnh giả định:** Một khóa HMAC được dùng trong ba data marts và hai vendor. Khóa vô tình xuất hiện trong log CI; bản backup của khóa vẫn còn. Nhóm Security đề nghị đổi khóa ngay rồi coi sự cố kết thúc.

**Yêu cầu:**

1. Xác định dataset, version, vendor và người có thể đã truy cập.
2. Giải thích tại sao đổi khóa không xóa ảnh hưởng từ dataset cũ.
3. Lập phương án khóa mới phân tách theo mục đích/bên nhận.
4. Xem migration, data lineage và DSR sau rotation.
5. Đánh giá backup/escrow, quyền CI và log secrets.
6. Xem có nghĩa vụ điều tra/thông báo nào theo luật/hợp đồng không.
7. Thiết kế test chống lộ bí mật và ngăn quyền tái nhận diện quá rộng.
8. Ghi giới hạn kết luận khi chưa biết ai đã tải log.

**Tiêu chí đạt:** Không tự kết luận không có ảnh hưởng chỉ vì key đã bị thay.

### 33.9. Bài tập G — Quyền xóa trên dữ liệu pseudonymized

**Bối cảnh giả định:** Một người dùng có yêu cầu xóa thuộc phạm vi được xác định. Account DB xóa bản ghi gốc; data mart học tập vẫn có token, AI vector index còn summary và token mapping đã bị xóa trước đó.

**Yêu cầu:**

1. Phân loại những bản sao có thể liên quan dữ liệu cá nhân.
2. Đánh giá hậu quả của việc xóa mapping trước khi thực thi quyền.
3. Xây workflow DSR với identity service được bảo vệ.
4. Xác định phần nào được xóa, phần giữ có ngoại lệ, theo luật thực tế.
5. Thiết kế kiểm tra warehouse, AI index, backup, vendor.
6. Ngăn ETL/backfill tạo lại bản ghi.
7. Nêu cách ghi bằng chứng không chứa toàn bộ dataset.
8. Viết phản hồi người dùng không hứa “mọi byte đã biến mất”.

**Tiêu chí đạt:** Không dùng giả danh hóa hoặc xóa bảng ánh xạ để né quyền và trách nhiệm vòng đời.

### 33.10. Bài tập H — Đánh giá chia sẻ với bên thứ ba

**Bối cảnh giả định:** Tổ chức dự định chia sẻ sự kiện học tập pseudonymized cho một nhà cung cấp analytics ở vùng khác. Vendor có khả năng liên kết token với thiết bị và dùng subprocessor AI. Dataset cũng chứa chuỗi sự kiện nhạy cảm và timestamp chính xác.

**Yêu cầu:**

1. Đánh giá vai trò các bên, mục đích và điều kiện chuyển/chia sẻ.
2. Kiểm tra loại dữ liệu người nhận thực tế có thể truy cập.
3. Phân tích rủi ro liên kết với device graph.
4. Cân nhắc token theo bên nhận và dữ liệu giảm.
5. Thiết kế hạn chế sử dụng tiếp và hợp đồng/kênh bằng chứng phù hợp.
6. Xác định nơi xử lý, subprocessor, retention và quyền DSR.
7. Sàng lọc PIA/DPIA theo mức rủi ro và pháp luật.
8. Viết quyết định phê duyệt có điều kiện hoặc đề xuất giảm phạm vi.

**Tiêu chí đạt:** Không tự cho phép mọi chuyển dữ liệu chỉ vì đã thay ID.

### 33.11. Bài tập nhóm — Hội đồng Privacy by Design

**Tình huống:** Nền tảng học tập muốn kết hợp analytics tiến độ, phân tích hỗ trợ, đo hiệu quả marketing và gợi ý bài học bằng AI. Mỗi nhóm đều đề xuất dùng **một global pseudonym** để dễ join.

Phân vai:

- **Product:** Xác định mục tiêu và nhu cầu liên kết từng tính năng.
- **Data/Analytics:** Đề xuất những tập dữ liệu và phép đo thực sự cần.
- **Engineering:** Thiết kế token/vault/HMAC và data contract.
- **Security/SRE:** Phân quyền KMS, key rotation, log, backup và sự cố.
- **Privacy/Legal:** Xem mục đích, điều kiện xử lý, quyền, thông báo và PIA/DPIA.
- **Vendor Management:** Xác định các bên nhận, subprocessor và nơi xử lý.
- **Support/DSR:** Kiểm chứng khả năng truy và xử lý quyền theo scope.
- **Risk/Audit:** Đánh giá tính đầy đủ của bằng chứng và các ngoại lệ.

Nhóm phải cung cấp:

1. Bảng mục đích và lý do có/không cần liên kết theo cá nhân.
2. Ma trận dữ liệu tối thiểu, direct/quasi-identifier và bên nhận.
3. Kiến trúc tách identity store, pseudonymization service và data marts.
4. Kế hoạch token theo tenant–purpose–recipient thay global ID ở nơi không cần.
5. Threat model cho khả năng tái nhận diện từ dataset và nguồn ngoài.
6. Cơ chế key/mapping, privileged access, audit, retention/xóa.
7. Cơ chế DSR, quyền của cá nhân và ngoại lệ hợp lệ theo luật.
8. Kiểm thử payload, free text, linkability, negative IAM và key rotation.
9. Quyết định về vendor/AI và đánh giá tác động khi cần.
10. Kế hoạch giám sát và trigger review khi thêm data source.

### 33.12. Đáp án định hướng

Một bài làm đạt không cần chọn cùng một thuật toán cho mọi hoạt động. Nó phải:

- **Đúng mục đích:** Có lý do hợp lệ cần dữ liệu theo người.
- **Đúng dữ liệu:** Chỉ giữ trường/độ chi tiết cần thiết.
- **Đúng kỹ thuật:** Hiểu random token, HMAC, vault, encryption và giới hạn.
- **Đúng phân tách:** Thông tin bổ sung được bảo vệ bằng quyền thực tế.
- **Đúng bối cảnh:** Phân tích singling out, linkability, inference và nguồn ngoài.
- **Đúng phạm vi:** Không nối dữ liệu xuyên tenant/mục đích/vendor vô điều kiện.
- **Đúng pháp lý:** Không tự coi pseudonymized data là anonymous hay ngoài nghĩa vụ.
- **Đúng vòng đời:** Có retention, xóa, DSR, mapping/key và backup.
- **Đúng kiểm chứng:** Có test schema, quyền, linkability và sự cố.
- **Đúng giao tiếp:** Kết luận mức giảm rủi ro và giới hạn trung thực.

## 34. Kết luận

**Pseudonymization** là cách xử lý dữ liệu để việc quy một bản ghi về **một cá nhân cụ thể** cần thêm thông tin được bảo vệ riêng hoặc phương thức liên kết có kiểm soát. Nó có thể giúp tổ chức **giảm lộ danh tính trực tiếp**, phân tách quyền giữa nhóm tài khoản và nhóm phân tích, hạn chế một phần hậu quả khi dataset bị truy cập sai, đồng thời giữ khả năng nối dữ liệu theo người **trong phạm vi thực sự cần thiết**.

Tuy nhiên, **pseudonymization không đồng nghĩa anonymization**. Một hàm băm email không khóa, một UUID, một cột bị masking hoặc một data mart không còn tên vẫn có thể cho phép tái nhận diện qua **mapping, khóa, quasi-identifier, nội dung tự do, hành vi hiếm và nguồn dữ liệu ngoài**. Dữ liệu pseudonymized thường vẫn cần được quản trị theo yêu cầu pháp luật bảo vệ dữ liệu cá nhân áp dụng; không tự được dùng/chia sẻ vô hạn hoặc miễn quyền của chủ thể.

Một thiết kế có trách nhiệm phải bắt đầu từ **mục đích và tối thiểu hóa dữ liệu**, rồi chọn mức liên kết cần thiết, mã theo scope, tách mapping/khóa, kiểm soát IAM, chống liên kết ngoài nhu cầu và đánh giá rủi ro thực tế đối với người nhận. Nó cần được kiểm thử trên **toàn bộ luồng**, từ nguồn, API, log, AI, data mart, backup đến vendor, đồng thời có phương án **xử lý quyền, retention, xóa dữ liệu và key rotation**.

Trong tinh thần **Privacy by Design** của mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, pseudonymization là **một biện pháp giảm rủi ro có điều kiện và có thể kiểm chứng**, không phải chiếc nhãn “anonymous” bảo đảm an toàn tuyệt đối. Giá trị của nó nằm ở việc tổ chức chứng minh được **ai vẫn có thể quy dữ liệu về ai, qua phương tiện nào, cho mục đích nào, trong thời hạn nào và với những kiểm soát nào**, qua đó bảo vệ quyền riêng tư và khả năng giải trình trong toàn bộ vòng đời dữ liệu cá nhân.
