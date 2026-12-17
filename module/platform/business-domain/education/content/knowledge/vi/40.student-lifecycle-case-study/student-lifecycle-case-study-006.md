# Xét lại điều kiện tiên quyết của SV0242 sau khi công nhận tín chỉ HP101

> **Trọng tâm bài học:** Đối chiếu hiệu lực công nhận HP101 với từng lần nộp đăng ký của SV0242 theo CT2025, không chỉ nhìn trạng thái học vụ mới nhất. **Nguyên tắc cốt lõi:** Bằng chứng có hiệu lực sau một lần nộp không tự làm lần đó hợp lệ hoặc giữ ưu tiên chỗ; lần nộp mới phải được xét lại tiên quyết và các điều kiện vào lớp riêng biệt.

## Mục tiêu học tập

- Phân biệt hiệu lực công nhận HP101, kết quả kiểm tra tiên quyết và kết quả phân bổ chỗ của từng lần đăng ký.
- Lập bảng diễn biến 08:55, 09:00 và 09:01 theo HV-2026.1, đúng CT2025 và giờ trường UTC+7.
- Kiểm chứng phạm vi quyết định đã duyệt mà không tự tạo điểm, lần thi hoặc mã quyết định chưa được cung cấp.
- Xử lý nộp lại sau công nhận mà không kế thừa ưu tiên của lần bị từ chối hoặc tự thêm vào danh sách chờ.
- Thiết kế đầu ra và tiêu chí nghiệm thu truy được nguồn, mốc hiệu lực, các kiểm tra còn thiếu và lịch sử từng lần nộp.

## 1. Phạm vi của tình huống

Trong quản lý đào tạo, một điều kiện tiên quyết có thể chưa được đáp ứng khi sinh viên nộp đăng ký nhưng được đáp ứng sau đó nhờ quyết định công nhận tín chỉ. Bài thực hành này tập trung vào câu hỏi: **kết quả học vụ thay đổi thì lần đăng ký cũ có được tự chuyển thành đăng ký hợp lệ không?**

Với ca này, câu trả lời là **không**. Cần phân biệt hiệu lực của quyết định công nhận HP101 với kết quả xử lý một lần đăng ký cụ thể. SV0242 được nộp lại sau khi quyết định có hiệu lực, và lần đăng ký mới phải được xét theo thời điểm nộp mới.

Đây là phân tích nghiệp vụ giáo dục của module **BUSINESS_DOMAIN_EDUCATION**, không phải bài ôn lại các khái niệm BA cơ bản. Các kết luận bên dưới chỉ áp dụng cho cơ sở và chính sách giả lập được nêu trong đề.

## 2. Đề thực hành: nhánh B của ca `hoc-phan-csdl`

### 2.1. Phạm vi và dữ kiện

Trường Minh Sơn áp dụng chính sách học vụ giả lập **HV-2026.1** cho kỳ **2026-1**. Toàn bộ thời điểm trong bài dùng **UTC+7**.

| Dữ kiện | Giá trị dùng trong bài |
|---|---|
| Sinh viên cần xét | SV0242 |
| Chương trình áp dụng | CT2025 |
| Học phần muốn đăng ký | CSDL |
| Lớp học phần | CSDL-261-01 |
| Điều kiện liên quan | HP101; CT2025 chấp nhận HP101 tương đương đã được duyệt |
| Tình trạng học phí đầu ca | SV0242 không nợ |
| Sức chứa lớp | 40 chỗ |
| Số đăng ký đã xác nhận đầu nhánh B | 39 |
| Lần nộp đầu | 08:55 |
| Quyết định công nhận HP101 | Bắt đầu có hiệu lực lúc 09:00 |
| Cách xử lý lần nộp 08:55 | Không giữ chỗ; không tự đưa vào danh sách chờ |
| Cách xử lý sau khi có hiệu lực | Cho SV0242 nộp lại lúc 09:01; xét theo thời điểm nộp lại |

Đề không cung cấp mã quyết định công nhận, thời điểm ký hoặc thời điểm nhập quyết định. Không tự điền các thông tin đó. Mốc chắc chắn để xét ở đây là **hiệu lực 09:00** của quyết định đã được duyệt.

Mỗi nhánh của ca thực hành bắt đầu lại từ 39 đăng ký đã xác nhận. **Không mang kết quả nhận chỗ, thứ tự 501/502 hoặc thời điểm rút của nhánh A sang nhánh B.** Đề nhánh B cũng không cho dữ kiện xác nhận lớp còn đúng một chỗ tại 09:01, nên không được suy ra chắc chắn SV0242 sẽ nhận chỗ cuối.

### 2.2. Yêu cầu người học tự giải

Trước khi đọc phần đối chiếu, hãy lập bảng cho ba mốc 08:55, 09:00 và 09:01:

1. SV0242 đã có bằng chứng HP101 có hiệu lực tại mốc đó chưa?
2. Có một lần đăng ký nào cần được xét ở mốc đó không?
3. Có phát sinh giữ chỗ, xác nhận vào lớp hoặc vị trí trong danh sách chờ không?
4. Lần nộp 09:01 được dùng thời điểm 08:55 hay 09:01 để xét?
5. Nếu điều kiện tiên quyết đạt lúc 09:01, còn phải kiểm tra gì trước khi xác nhận?

Viết thêm một câu giải thích cho sinh viên, sao cho không khiến SV0242 hiểu rằng quyết định công nhận tín chỉ đồng thời là xác nhận đăng ký lớp.

---

## 3. Những đối tượng học vụ không được nhập làm một

| Đối tượng | Ý nghĩa trong ca này | Không được hiểu thành |
|---|---|---|
| Học phần CSDL | Đơn vị học tập thuộc chương trình | Một lịch học hoặc một chỗ cụ thể |
| Lớp học phần CSDL-261-01 | Lần mở lớp cụ thể của CSDL trong kỳ 2026-1, có sức chứa | Toàn bộ học phần CSDL trong mọi kỳ |
| Kỳ học 2026-1 | Phạm vi thời gian tổ chức đào tạo đang xét | Phiên bản chương trình của sinh viên |
| Chương trình CT2025 | Căn cứ xác định điều kiện tiên quyết áp dụng cho SV0242 | Quy định chung cho mọi khóa |
| Quyết định công nhận HP101 | Bằng chứng tương đương đã duyệt, có thời điểm bắt đầu hiệu lực | Điểm thi HP101 do sinh viên tự khai |
| Lần đăng ký | Một lần SV0242 nộp yêu cầu vào lớp; lần 08:55 khác lần 09:01 | Một hồ sơ duy nhất bị ghi đè qua các lần nộp |
| Lần thi | Một cơ hội dự thi được quản lý theo quy định khảo thí | Lần đăng ký vào lớp hoặc quyết định công nhận tín chỉ |

Việc công nhận HP101 không tự tạo một lần thi HP101 và cũng không cho phép tự bịa điểm thi để làm bằng chứng. Trong bài này, bằng chứng thỏa điều kiện là **quyết định công nhận tương đương đã được duyệt và đã đến thời điểm hiệu lực** theo CT2025.

Cũng không được lấy quy tắc của CT2024 áp cho SV0242. Trong bối cảnh thực hành, SV0241 thuộc CT2024 phải đạt HP101, còn SV0242 thuộc CT2025 được chấp nhận bằng chứng tương đương đã duyệt. Chương trình áp dụng cho từng khóa có thể dẫn đến cách chứng minh khác nhau dù cùng đăng ký CSDL.

## 4. Tách hai phép xét: hiệu lực học vụ và phân bổ chỗ

Sơ đồ dưới đây là luồng của nhánh B. Bắt đầu hiệu lực và nộp lại là hai sự kiện khác nhau; kết quả tiên quyết đạt không đi thẳng tới xác nhận vào lớp.

```mermaid
flowchart TD
    A["Nhận một lần nộp đăng ký"] --> B["Gắn SV0242, CT2025, HV-2026.1 và giờ nộp"]
    B --> C["Đối chiếu quyết định HP101 đã duyệt và phạm vi"]
    C --> D{"Đã hiệu lực tại giờ nộp?"}
    D -->|Chưa| E["Ghi lần không đủ; không giữ chỗ, không tự xếp chờ"]
    E --> F["Giữ nguyên kết quả lần cũ"]
    G["Quyết định đến hiệu lực 09:00"] --> H["Cập nhật khả năng dùng bằng chứng cho lần phù hợp"]
    H --> I{"Có lần nộp mới?"}
    I -->|Chưa có| F
    I -->|Có, lúc 09:01| A
    D -->|Đã hiệu lực| J["Ghi tiên quyết đạt cho đúng lần mới"]
    J --> K["Kiểm tra công nợ, lịch, chỗ và thứ tự hợp lệ"]
    K --> L{"Đủ căn cứ và mọi điều kiện đạt?"}
    L -->|Có| M["Phân bổ và xác nhận theo chính sách"]
    L -->|Thiếu dữ kiện hoặc chưa đạt| N["Ghi rõ phần chưa kiểm chứng hoặc hướng xử lý"]
    M --> O["Lưu kết quả lần mới, không đổi giờ lần cũ"]
    N --> O
```

### 4.1. Phép xét điều kiện tiên quyết

Đối với riêng nhánh B, có thể diễn đạt quy tắc như sau:

> Theo Trường Minh Sơn, HV-2026.1 và CT2025, bằng chứng công nhận HP101 của SV0242 chỉ được dùng cho lần đăng ký có thời điểm nộp từ 09:00 trở đi, trong phạm vi công nhận đã được duyệt.

Đây là diễn đạt quy tắc giả lập của bài, không phải quy định học vụ chung cho mọi cơ sở đào tạo.

Tại thời điểm nộp của mỗi lần đăng ký, cần trả lời đủ bốn câu:

1. Sinh viên có đúng là SV0242 và đang được xét theo CT2025 không?
2. Điều kiện tiên quyết của CSDL trong chương trình đó có chấp nhận hình thức công nhận này không?
3. Quyết định đã được duyệt, đúng HP101 và đúng phạm vi áp dụng không?
4. Quyết định đã có hiệu lực tại thời điểm nộp của lần đang xét chưa?

Trong dữ kiện bài, câu 4 tạo ra khác biệt giữa 08:55 và 09:01. Một quyết định sẽ có hiệu lực không đồng nghĩa với một điều kiện đã được đáp ứng ngay từ trước thời điểm đó.

### 4.2. Phép xét đăng ký vào lớp

Sau khi vượt kiểm tra tiên quyết, yêu cầu đăng ký vẫn phải đi qua các điều kiện còn lại của chính sách đang áp dụng, như:

- Tình trạng công nợ tại thời điểm xét.
- Xung đột lịch của lớp học phần với các đăng ký hiện hành.
- Số chỗ còn có thể phân bổ và thứ tự yêu cầu hợp lệ.
- Các điều kiện đăng ký khác nếu chính sách của cơ sở có quy định và hồ sơ thực tế cung cấp.

Không tự bổ sung hạn mức tín chỉ, hạn đăng ký hoặc điều kiện học lại chưa được cho trong đề rồi dùng chúng để từ chối SV0242.

Đầu nhánh B, lớp có **40 − 39 = 1 chỗ chưa xác nhận**. Con số này không tạo ra quyền giữ chỗ cho lần nộp không đủ điều kiện lúc 08:55. Nó cũng không chứng minh chỗ đó còn trống lúc 09:01 nếu chưa kiểm tra lại.

Vì vậy, cần thể hiện hai kết quả riêng:

- **Tiên quyết:** lần 09:01 có thể dùng quyết định HP101 đã có hiệu lực để đáp ứng điều kiện này.
- **Kết quả vào lớp:** chỉ xác nhận khi tất cả điều kiện còn lại và việc phân bổ chỗ đều đạt.

## 5. Sản phẩm mẫu: diễn biến và kết quả đúng của nhánh B

### 5.1. Bảng theo thời gian

| Mốc UTC+7 | Sự kiện | Kết quả đối với tiên quyết | Kết quả đăng ký phải thể hiện |
|---|---|---|---|
| 08:55 | SV0242 nộp lần đầu vào CSDL-261-01 | Chưa thể dùng quyết định bắt đầu hiệu lực lúc 09:00 | Không đủ điều kiện ở lần này; không giữ chỗ; không tự vào danh sách chờ |
| 09:00 | Quyết định công nhận HP101 bắt đầu có hiệu lực | Bằng chứng đã có thể dùng cho lần nộp phù hợp từ mốc này | Không tự mở lại lần 08:55; không tự xác nhận hoặc tự xếp chờ |
| 09:01 | SV0242 chủ động nộp lại | Xét theo CT2025, dùng quyết định đã có hiệu lực | Tạo lần đăng ký mới; kiểm tra các điều kiện còn lại và chỗ theo thời điểm 09:01 |

**Đáp án cốt lõi:** lần 08:55 không được “chữa hợp lệ” bằng một quyết định có hiệu lực từ 09:00. Lần 09:01 mới là yêu cầu đủ căn cứ để xét lại tiên quyết.

### 5.2. Không hồi tố ưu tiên đăng ký

Nếu hệ thống giữ mốc 08:55 cho lần nộp mới, SV0242 sẽ được hưởng ưu tiên từ thời điểm chưa đủ điều kiện. Điều đó làm sai quy tắc phân bổ chỗ và gây bất lợi cho các yêu cầu hợp lệ nộp trong khoảng giữa hai lần.

Cách biểu diễn phù hợp là:

- Lần thứ nhất: nộp 08:55, lưu kết quả không đủ tiên quyết và lý do theo trạng thái lúc 08:55.
- Lần thứ hai: nộp 09:01, là một lần đăng ký riêng, có thể tham chiếu lần thứ nhất để theo dõi nhưng không kế thừa ưu tiên thời gian của lần đó.
- Quyết định HP101: là bằng chứng học vụ dùng để giải thích kết quả của lần thứ hai; không thay thế bản ghi lần đăng ký.

### 5.3. Các kết quả có thể có sau lần 09:01

| Trạng thái được xác minh khi xử lý lần mới | Kết luận |
|---|---|
| Tiên quyết đạt, không nợ, không trùng lịch, có chỗ hợp lệ để phân bổ | Có thể xác nhận đăng ký theo HV-2026.1 |
| Tiên quyết đạt nhưng có trùng lịch | Không được xác nhận chỉ vì HP101 đã được công nhận |
| Tiên quyết đạt nhưng không còn chỗ | Xử lý theo quy tắc hết chỗ/danh sách chờ của chính sách, không mặc nhiên gán một vị trí chờ |
| Chưa kiểm tra được lịch hoặc chỗ hiện tại | Chưa đủ cơ sở kết luận đã được xác nhận |

Đề không cho toàn bộ trạng thái lớp ở 09:01 nên kết luận chắc chắn của bài là **được nộp lại và xét với bằng chứng tiên quyết đã có hiệu lực**, không phải **chắc chắn trúng chỗ thứ 40**.

### 5.4. Phiếu đối chiếu đầu-cuối cho phòng đào tạo

Phiếu **MS-B-0242-01** dưới đây là nhãn minh họa của sản phẩm phân tích, không phải mã quyết định công nhận hay mã đăng ký đã được đề cung cấp. Người lập tiếp nhận lần 08:55, xác định CT2025 và căn cứ hiệu lực 09:00, ghi kết quả không đủ điều kiện, sau đó theo dõi sự kiện hiệu lực và lần nộp mới 09:01. Phiếu hoàn tất phần có thể kết luận từ dữ kiện gốc, đồng thời chỉ rõ đầu vào còn thiếu trước khi phân bổ chỗ.

| Thành phần đầu ra | Kết quả và căn cứ phải bàn giao |
|---|---|
| Phạm vi | Trường Minh Sơn; HV-2026.1; CT2025; SV0242; kỳ 2026-1; CSDL-261-01; giờ UTC+7 |
| Bằng chứng | HP101 tương đương đã duyệt, hiệu lực 09:00; tham chiếu chứng cứ có thật khi vận hành, không tự đặt mã quyết định hoặc thời điểm ký |
| Lần 08:55 | Không đủ tiên quyết tại giờ nộp; không giữ chỗ, không xác nhận và không tự thêm danh sách chờ; nếu không có giao dịch khác thì số xác nhận vẫn 39 |
| Sự kiện 09:00 | Bằng chứng bắt đầu dùng được trong phạm vi áp dụng; không phải một lần đăng ký và không kích hoạt xác nhận cho lần cũ |
| Lần 09:01 | Là lần nộp mới; tiên quyết có thể được kết luận đạt theo CT2025 và bằng chứng đã hiệu lực; giờ ưu tiên của lần mới là 09:01 |
| Kiểm tra còn phải hoàn tất | Xác minh công nợ hiện tại, lịch của các đăng ký hiện hành, số chỗ thực tại lúc phân bổ và thứ tự yêu cầu hợp lệ; đầu ca không nợ không thay cho kiểm tra lại |
| Kết quả vào lớp từ dữ kiện gốc | Chưa đủ cơ sở kết luận đã xác nhận hoặc đã có vị trí chờ; không được hứa chỗ thứ 40 |
| Điều kiện hoàn tất xử lý lần mới | Nếu dữ liệu được xác minh cho thấy tất cả điều kiện đạt và có chỗ hợp lệ thì xác nhận; nếu không, lưu lý do hoặc xử lý theo chính sách đã được cung cấp |
| Dấu vết | Hai lần nộp riêng, các nguồn và mốc đã dùng cho từng phép xét, kết quả từng kiểm tra, tác động chỗ và người/đơn vị xử lý thực tế; không ghi đè kết quả 08:55 |

**Ba lựa chọn thiết kế và lý do:**

1. **Dùng thời điểm nộp của từng yêu cầu để đối chiếu hiệu lực.** Nhờ vậy cùng một quyết định giải thích được tại sao 08:55 chưa đạt còn 09:01 có thể đạt, thay vì biến trạng thái hiện tại thành bằng chứng cho quá khứ.
2. **Tách kết luận tiên quyết khỏi kết luận đăng ký.** Chỉ bước đầu đã đủ căn cứ ở 09:01; giữ riêng lịch, công nợ và phân bổ chỗ ngăn việc trao quyền học chỉ vì một bằng chứng học vụ mới.
3. **Giữ lần nộp cũ và tạo lần nộp mới.** Lịch sử có thể truy vết, người học biết điều gì đã thay đổi, còn thứ tự phân bổ không bị hồi tố về 08:55.

**Nhánh ngoại lệ / biên cần nghiệm thu.** Nếu chỉ đến 09:00 mà SV0242 chưa nộp lại, không phát sinh một lần xét đăng ký mới; lần cũ vẫn giữ kết quả của nó. Nếu khi xử lý 09:01 mới phát hiện lớp hết chỗ, chỉ ghi tiên quyết đã đáp ứng và xử lý hết chỗ theo chính sách, không hứa một vị trí chờ chưa được xác lập. Nếu nguồn quyết định hoặc lịch hiện tại không truy được, ghi rõ phần chưa kiểm chứng và chuyển xác minh, không tự điền mã quyết định, không vay xung đột của nhánh C để kết luận nhánh B.

## 6. Dấu vết cần có để giải thích kết quả

Một hồ sơ có thể trả lời đúng tại thời điểm hiện tại nhưng vẫn không giải thích được vì sao trước đó bị từ chối. Để hỗ trợ phòng đào tạo và sinh viên đối chiếu, cần lưu các thông tin nghiệp vụ sau:

| Nhóm thông tin | Nội dung cần thể hiện |
|---|---|
| Căn cứ áp dụng | Trường Minh Sơn, HV-2026.1, CT2025, kỳ 2026-1 |
| Yêu cầu đăng ký | SV0242, CSDL-261-01, định danh từng lần nộp, thời điểm nộp theo UTC+7 |
| Bằng chứng học vụ | Tham chiếu quyết định công nhận HP101, hình thức tương đương đã duyệt, phạm vi và thời điểm hiệu lực 09:00 |
| Kết quả kiểm tra tiên quyết | Chưa hiệu lực ở 08:55; đã hiệu lực khi xét lần 09:01 |
| Kết quả các kiểm tra khác | Công nợ, lịch, sức chứa và kết quả phân bổ chỗ của lần mới |
| Tác động phát sinh | Có hay không có giữ chỗ, xác nhận vào lớp hoặc vào danh sách chờ |
| Liên kết lịch sử | Hai lần nộp có thể liên quan cùng nhu cầu học nhưng không bị gộp thành một lần |

Không chỉ lưu trạng thái cuối “HP101 đã được công nhận”. Nếu chỉ nhìn trạng thái hiện tại, người xử lý dễ kết luận nhầm rằng lần nộp 08:55 đã đủ điều kiện.

Thời điểm ghi nhận quyết định trong hệ thống cũng không được đánh đồng với thời điểm hiệu lực của quyết định. Bài không cung cấp tình huống nhập chậm hoặc hiệu lực hồi tố; nếu gặp tình huống đó trong thực tế, phải tra chính sách và thẩm quyền xử lý tương ứng, không tự suy từ đáp án của nhánh B.

## 7. Kiểm tra bằng các tình huống chấp nhận

Các kiểm tra dưới đây xác minh cách hiểu nghiệp vụ, không yêu cầu viết mã.

### Kiểm tra 1: Nộp trước khi quyết định có hiệu lực

**Cho trước:** SV0242 thuộc CT2025; quyết định HP101 hiệu lực 09:00; đầu nhánh có 39/40 đăng ký xác nhận.

**Khi:** SV0242 nộp lúc 08:55.

**Thì:** hệ thống trả kết quả chưa đáp ứng tiên quyết tại lần nộp này, không giữ chỗ và không tự thêm vào danh sách chờ. Nếu không có giao dịch nào khác, số đăng ký đã xác nhận vẫn là 39.

### Kiểm tra 2: Quyết định bắt đầu có hiệu lực nhưng chưa nộp lại

**Cho trước:** lần 08:55 đã không đủ điều kiện.

**Khi:** thời gian đến 09:00 và quyết định có hiệu lực.

**Thì:** hồ sơ công nhận có thể được sử dụng cho việc xét phù hợp sau đó, nhưng không tự biến lần 08:55 thành đăng ký xác nhận hay yêu cầu chờ.

### Kiểm tra 3: Nộp lại sau thời điểm hiệu lực

**Khi:** SV0242 nộp lại lúc 09:01.

**Thì:** lần mới dùng CT2025 và quyết định HP101 đã có hiệu lực để kiểm tra tiên quyết; thời điểm nộp của lần mới là 09:01, không phải 08:55.

**Và:** trước khi báo xác nhận, phải kiểm tra lại công nợ, lịch và khả năng phân bổ chỗ theo chính sách.

### Kiểm tra 4: Không suy chắc chắn chỗ từ dữ kiện đầu ca

**Cho trước:** đầu nhánh B còn một chỗ; chưa biết các giao dịch khác trước 09:01.

**Khi:** người xử lý đánh giá khả năng vào lớp của SV0242.

**Thì:** phải kiểm tra trạng thái thực tại lúc xử lý lần mới. Không được dùng con số 39 đầu ca làm bằng chứng duy nhất để cam kết chỗ.

### Kiểm tra 5: Không áp chương trình của sinh viên khác

**Khi:** kiểm tra tiên quyết cho SV0242.

**Thì:** dùng CT2025, không lấy quy tắc CT2024 của SV0241 để bác bỏ hình thức công nhận tương đương đã duyệt.

### Kiểm tra 6: Không nhập xung đột lịch từ nhánh khác

Trong bộ ca `hoc-phan-csdl`, xung đột thực hành thứ Ba 08–10 với môn 09–11 thuộc một nhánh riêng. Nhánh B không tự nhận dữ kiện trùng lịch đó. Tuy nhiên, lần nộp 09:01 vẫn phải kiểm tra lịch thực tế trước khi xác nhận.

**Kết quả cần đạt:** phân biệt “không được đề cung cấp xung đột” với “đã xác minh không có xung đột”.

## 8. Thông báo học vụ nên nói gì?

### Khi xử lý lần 08:55

> Lần đăng ký CSDL-261-01 lúc 08:55 của bạn chưa đáp ứng điều kiện tiên quyết. Quyết định công nhận HP101 bắt đầu có hiệu lực lúc 09:00 theo CT2025 và HV-2026.1. Lần này không giữ chỗ và không tự đưa bạn vào danh sách chờ.

### Khi hướng dẫn nộp lại

> Bạn có thể nộp lại lúc 09:01. Yêu cầu mới được xét theo thời điểm nộp lại; ngoài điều kiện HP101, trường còn kiểm tra lịch học, công nợ và chỗ còn có thể phân bổ trước khi xác nhận.

Không dùng thông báo “HP101 đã được công nhận, bạn đã vào lớp” nếu chưa có kết quả phân bổ chỗ. Cũng không nói “bạn sẽ được ưu tiên từ 08:55” vì ca này không cho phép giữ ưu tiên từ lần nộp không đủ điều kiện.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thấy đã duyệt rồi coi lần 08:55 đã đạt | Bỏ mốc hiệu lực 09:00, làm hồ sơ chưa đủ điều kiện được xử lý như hợp lệ | So hiệu lực với giờ nộp của từng lần; giữ kết quả 08:55 chưa đạt và xét riêng 09:01 |
| Công nhận HP101 là tự mở lại hoặc xác nhận lần cũ | Biến sự kiện học vụ thành yêu cầu đăng ký, có thể cấp chỗ không có lần nộp hợp lệ | Ghi sự kiện hiệu lực riêng; chỉ xét đăng ký khi có lần nộp mới theo nhánh B |
| Xem lần không đủ điều kiện như đã đứng trong danh sách chờ | Trao một quyền ưu tiên mà HV-2026.1 trong đề không cho phép | Không tạo vị trí chờ cho lần 08:55; yêu cầu mới xử lý hết chỗ/chờ chỉ theo quy tắc được xác nhận |
| Dùng 39/40 đầu ca để giữ chỗ hoặc hứa chỗ thứ 40 lúc 09:01 | Một ảnh đầu vào không phản ánh các giao dịch sau đó; có thể xác nhận vượt chỗ | Kiểm chứng chỗ và thứ tự hợp lệ tại bước phân bổ lần mới; thiếu dữ liệu thì chưa kết luận vào lớp |
| Lần 09:01 vẫn giữ giờ ưu tiên 08:55 | Gộp hai lần đăng ký, làm lệch thứ tự so với yêu cầu hợp lệ của người khác | Lưu hai định danh lần nộp; liên kết lịch sử nhưng dùng đúng giờ 09:01 cho lần mới |
| Dùng quy tắc CT2024 hoặc tạo điểm thi để hợp thức HP101 của SV0242 | Chọn sai chương trình hoặc sai loại bằng chứng, làm mất căn cứ công nhận tương đương | Đối chiếu CT2025 và quyết định đã duyệt đúng phạm vi; không bịa điểm/lần thi hoặc nhập quy tắc của SV0241 |
| Tiên quyết đạt thì đánh dấu mọi điều kiện vào lớp đạt | Bỏ kiểm tra công nợ, lịch và sức chứa; có thể cấp quyền học sai hoặc xác nhận lớp trùng lịch | Trả riêng kết quả từng điều kiện; chỉ xác nhận khi dữ liệu đã đủ và toàn bộ điều kiện, phân bổ đều đạt |

## Bài thực hành

Các bài là **các ca độc lập**, không cộng dồn giữ chỗ, mốc nộp, lịch hoặc thứ tự từ ca này sang ca khác. Mã phiếu trong đáp án chỉ là nhãn của sản phẩm phân tích. Dữ liệu gốc lấy từ `hoc-phan-csdl`; Bài 4 nêu riêng giả định bổ sung để thiết kế kiểm thử, không sửa dữ kiện chưa biết của nhánh B gốc.

### Bài 1. Đối chiếu hiệu lực theo ba mốc

Dùng riêng nhánh B tại Minh Sơn: HV-2026.1, CT2025, SV0242, kỳ 2026-1, CSDL-261-01 sức chứa 40 và đầu ca đã xác nhận 39. SV0242 không nợ ở đầu ca; HP101 tương đương đã duyệt chỉ hiệu lực từ 09:00 UTC+7. Lần đầu nộp 08:55 không đủ điều kiện không được giữ chỗ hay tự xếp chờ; được nộp lại 09:01. Không có thông tin về lịch hiện hành hoặc các thay đổi chỗ giữa đầu ca và 09:01.

Lập bảng ba hàng 08:55, 09:00, 09:01 với kết quả tiên quyết, sự tồn tại của lần đăng ký và tác động được phép đối với chỗ/chờ. Nêu giờ ưu tiên của lần nộp lại, đầu vào còn thiếu và một thông báo cho SV0242 không hứa chắc đã vào lớp.

### Bài 2. Không lấy công nhận tín chỉ thay thứ tự phân bổ

Dùng **riêng nhánh A**, bắt đầu lại từ 39/40 xác nhận: SV0241 thuộc CT2024 đã đạt HP101; SV0242 thuộc CT2025 đã có công nhận tương đương được duyệt, có hiệu lực cho lần đăng ký này. Cả hai đủ tiên quyết, không nợ và không trùng lịch; thứ tự tiếp nhận hợp lệ là 501 rồi 502, phân bổ theo thứ tự đó. Không có lần bị từ chối 08:55 trong dữ liệu Bài 2 và đề không gắn số 501 với một sinh viên cụ thể.

Yêu cầu: lập kết quả cho yêu cầu 501 và 502 sau khi phân bổ chỗ cuối, kèm số xác nhận của lớp; giải thích có được cho riêng người có quyết định công nhận vượt thứ tự không. Chỉ kết luận theo số thứ tự đã cho, không cần gắn chúng với một sinh viên cụ thể hoặc dùng sự kiện rút lớp sau đó.

### Bài 3. Đủ tiên quyết nhưng lớp được mời trùng lịch

Dùng **riêng nhánh C**: khi mời SV0242, lịch thực hành thứ Ba 08:00–10:00 trùng môn khác 09:00–11:00; có lớp 02 vào thứ Tư còn hai chỗ. Quy tắc ca yêu cầu xác minh lại và có đồng ý trước khi chuyển. Không gắn thời điểm 09:01 hoặc thứ tự 501/502 cho ca này, cũng không suy SV0242 đã đồng ý.

Lập bảng “đã có căn cứ / còn phải kiểm chứng / hành động chưa được làm” cho lớp đang mời và lớp 02. Viết thông báo đề xuất lựa chọn khác mà không báo đã chuyển. Giải thích vì sao một quyết định công nhận HP101 hợp lệ không giải quyết xung đột lịch.

### Bài 4. Thiết kế nghiệm thu hai thời điểm và kết quả có điều kiện

Đây là **biến thể kiểm thử bổ sung độc lập của nhánh B**, không dùng làm kết luận cho nhánh B gốc. Giữ SV0242, CT2025, HV-2026.1, hiệu lực HP101 09:00, lần bị từ chối 08:55 và lần mới 09:01. Giả định rõ cho bộ kiểm thử này: tại lúc phân bổ lần 09:01, nguồn chính thức xác nhận không nợ, không trùng lịch, lớp vẫn 39/40, không có yêu cầu hợp lệ nào khác tranh chỗ; mọi điều kiện còn lại đã đạt.

Thiết kế ít nhất bốn tiêu chí Given–When–Then kiểm tra: kết quả lần 08:55; sự kiện hiệu lực không có lần nộp mới; xử lý lần 09:01 với bộ nguồn đầy đủ; lịch sử và giờ ưu tiên sau xác nhận. Lập đầu ra gồm tiên quyết, đăng ký, số chỗ xác nhận và dữ liệu tối thiểu phải lưu. Sau đó xét một nhánh biên độc lập: bỏ giả định xác minh được chỗ hiện tại, vẫn giữ các dữ kiện khác; chỉ rõ kết luận nào phải thay đổi.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

1. **Bài 1:** 08:55 có lần nộp nhưng quyết định chưa hiệu lực nên tiên quyết chưa đạt; không giữ chỗ, xác nhận hoặc tự xếp chờ. 09:00 chỉ là sự kiện hiệu lực, không tạo lần nộp mới và không đổi kết quả 08:55. 09:01 là lần đăng ký mới, tiên quyết được xét bằng bằng chứng đã hiệu lực; giờ ưu tiên là 09:01. Cần kiểm chứng lịch hiện hành, công nợ và chỗ/thứ tự hợp lệ ở lần mới; không lấy ảnh 39/40 đầu ca thay cho dữ liệu lúc phân bổ. Thông báo phù hợp: “Bạn có thể nộp lại; HP101 đã đủ căn cứ theo CT2025, còn kết quả vào lớp phụ thuộc các kiểm tra của lần mới.” Dữ kiện gốc không cho phép ghi “đã nhận chỗ thứ 40”.
2. **Bài 2:** Yêu cầu 501 nhận chỗ thứ 40, 502 chờ; lớp có 40 xác nhận, không phải 41. Công nhận HP101 chỉ là loại bằng chứng giúp vượt tiên quyết, không tạo một ưu tiên phân bổ khác. Cả hai đã đủ điều kiện nên căn cứ chọn người nhận chỗ là thứ tự tiếp nhận hợp lệ của HV-2026.1, không phải bằng chứng do đạt học phần hay công nhận tương đương. Hai yêu cầu giữ kết quả riêng; không cần đoán ai mang số 501 hoặc mang giờ 08:55 của nhánh B sang nhánh A.
3. **Bài 3:** Với lớp đang mời, đã có căn cứ trùng lịch; không được xác nhận dù tiên quyết đạt. Lớp 02 là lựa chọn tiềm năng, cần xác minh tình trạng chỗ và lịch phù hợp cùng các điều kiện liên quan, rồi lấy đồng ý chuyển; “còn hai chỗ” trong đầu vào không đồng nghĩa đã phân bổ. Thông báo: “Lớp được mời trùng lịch thực hành; có lựa chọn lớp 02 thứ Tư để bạn xem xét sau khi trường xác minh lại. Chưa có chuyển lớp cho tới khi bạn đồng ý và hồ sơ đạt các kiểm tra.” Công nhận HP101 giải quyết bằng chứng tiên quyết, không đổi giờ học hoặc thay sự đồng ý.
4. **Bài 4:** Bốn tiêu chí mẫu:
   - **Given** hiệu lực HP101 từ 09:00 và yêu cầu nộp 08:55, **When** xét lần này, **Then** tiên quyết chưa đạt, không giữ chỗ hoặc tự xếp chờ; lưu lý do theo chính sách và mốc nộp.
   - **Given** lần 08:55 đã bị từ chối và chưa có lần nộp mới, **When** đến hiệu lực 09:00, **Then** cập nhật khả năng dùng bằng chứng, không xác nhận đăng ký hoặc tự tạo yêu cầu mới.
   - **Given** yêu cầu mới 09:01 và toàn bộ giả định bổ sung đã được xác minh, **When** phân bổ theo HV-2026.1, **Then** tiên quyết đạt, đăng ký được xác nhận và số xác nhận trở thành 40, không vượt sức chứa.
   - **Given** kết quả xác nhận lần 09:01, **When** xem lịch sử, **Then** lần 08:55 vẫn là lần không đủ tiên quyết, lần mới có giờ 09:01; cả hai liên kết đúng SV0242, CT2025, kỳ, lớp, nguồn quyết định và kết quả từng kiểm tra.
   
   Đầu ra cần tách “tiên quyết đạt” và “đăng ký xác nhận”; giữ nguồn/mốc công nợ, lịch, chỗ, thứ tự và bằng chứng hiệu lực đã dùng. Ở nhánh biên không kiểm chứng được chỗ, chỉ kết luận tiên quyết đạt và các điều kiện đã xác minh; chưa có căn cứ xác nhận vào lớp hoặc báo tổng 40. Không dùng kết quả nhánh đầy đủ lấp phần dữ liệu thiếu.

</details>

## Câu hỏi tự kiểm tra

1. Quyết định đã được phê duyệt và quyết định đã có hiệu lực khác nhau ở điểm nào khi xét một lần nộp?
2. Vì sao chỉ lưu trạng thái hiện tại “HP101 đã được công nhận” không giải thích được lịch sử đăng ký?
3. Liên kết hai lần nộp với cùng một nhu cầu học có cho phép dùng chung thời điểm ưu tiên không?
4. Được công nhận tương đương có bắt buộc phải tạo điểm thi hoặc một lần thi HP101 không?
5. Vì sao “đề không cho xung đột lịch” và “đã xác minh không trùng lịch” không tương đương?
6. Thông tin nào cần được chuyển tới sinh viên khi tiên quyết đã đạt nhưng kết quả phân bổ chưa xác định?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Phê duyệt xác nhận căn cứ có thẩm quyền; hiệu lực xác định lúc căn cứ được dùng trong phạm vi quy định. Ca này cho phép dùng từ 09:00, nên sự phê duyệt không làm lần nộp 08:55 đạt tiên quyết.
2. Trạng thái hiện tại không lưu đủ điều đã đúng ở mỗi mốc. Cần giữ hiệu lực, thời điểm nộp, chương trình và nguồn của phép xét; nếu không, người đọc dễ áp ngược bằng chứng 09:00 cho lần 08:55.
3. Không. Liên kết chỉ hỗ trợ theo dõi lịch sử; hai yêu cầu có kết quả và giờ nộp riêng. Kế thừa giờ cũ sẽ trao ưu tiên từ một lần chưa đủ điều kiện, trái quy tắc nhánh B.
4. Không. Quyết định công nhận đã duyệt là loại bằng chứng được CT2025 chấp nhận; tự tạo điểm hoặc lần thi làm sai nguồn gốc học vụ và có thể dẫn đến tính kết quả không có căn cứ.
5. Không có dữ kiện không chứng minh điều kiện đã đạt. Cần đối chiếu lịch của lớp với các đăng ký hiện hành của đúng sinh viên; không tự lấy xung đột của ca khác hoặc coi thiếu thông tin là không trùng.
6. Nêu rõ phần HP101 đã đáp ứng cho lần mới, phần nào đang cần kiểm chứng như lịch/chỗ/công nợ và bước tiếp theo theo chính sách. Không báo đã nhận chỗ hay đã xếp chờ nếu chưa có kết quả đó; cách nói này tránh biến kết luận thành phần thành cam kết vào lớp.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Phạm vi chỉ rõ Minh Sơn, HV-2026.1, CT2025, SV0242, kỳ 2026-1 và CSDL-261-01.
- [ ] Mọi mốc nộp và hiệu lực dùng giờ UTC+7, không đánh đồng với thời điểm nhập hoặc ký chưa được cung cấp.
- [ ] Quyết định tương đương đã duyệt được kiểm đúng HP101 và đúng chương trình, không tự thêm mã hoặc điểm thi.
- [ ] Lần 08:55 giữ kết quả chưa đủ tiên quyết; không giữ chỗ, xác nhận hoặc tự vào danh sách chờ.
- [ ] Sự kiện 09:00 không tự tạo lần đăng ký mới hay làm lại kết quả lần cũ.
- [ ] Lần 09:01 có định danh và giờ ưu tiên riêng; liên kết lịch sử không làm hồi tố ưu tiên.
- [ ] Kết luận tiên quyết tách khỏi công nợ, lịch, chỗ và kết quả đăng ký cuối cùng.
- [ ] Ảnh 39/40 đầu ca không được dùng một mình để cam kết chỗ tại 09:01.
- [ ] Dữ kiện chưa kiểm chứng được ghi rõ, không bị chuyển thành điều kiện đạt hoặc lý do từ chối tự bịa.
- [ ] Ca A, B, C và các biến thể kiểm thử giữ độc lập; không mang thứ tự, lịch hay kết quả nhận chỗ qua ca khác.
- [ ] Đầu ra lưu đủ nguồn, mốc và kết quả từng lần để giải thích cho người học và phòng đào tạo.
- [ ] Thông báo chỉ nêu kết quả đã có bằng chứng; không biến công nhận tín chỉ thành xác nhận vào lớp.

## 10. Kết luận

Mấu chốt của ca không phải chỉ kiểm tra “có HP101 hay chưa”, mà là kiểm tra **bằng chứng nào, theo chương trình nào, có hiệu lực ở thời điểm nào, cho lần đăng ký nào**.

Ở Trường Minh Sơn theo HV-2026.1, SV0242 thuộc CT2025 chưa thể dùng quyết định HP101 ở lần nộp 08:55. Hiệu lực 09:00 không phục hồi lần cũ, không giữ chỗ và không tự tạo vị trí chờ. Khi nộp lại 09:01, SV0242 được xét bằng bằng chứng đã có hiệu lực, với thời điểm nộp mới. Chỉ sau khi các điều kiện còn lại và việc phân bổ chỗ đều đạt mới có thể kết luận đã được xác nhận vào CSDL-261-01.

## Tài liệu tham khảo

Các quy tắc HV-2026.1, CT2024 và CT2025 trong bài là giả lập của Trường Minh Sơn. Các nguồn sau hỗ trợ tra cứu khung đào tạo, công nhận và dấu vết dữ liệu; khi triển khai thật phải kiểm tra hiệu lực, quy định chuyển tiếp và quy chế của đúng cơ sở/khóa. Không suy ra mốc 09:00 hay cách xếp chỗ của ca này từ các nguồn chung.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học.** Tra khung đào tạo và trách nhiệm cụ thể hóa quy định tại cơ sở khi phân tích công nhận kết quả và đăng ký học; đọc phạm vi và điều khoản chuyển tiếp trước khi áp dụng cho khóa cụ thể. [Hồ sơ văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **European Commission, ECTS Users’ Guide 2015.** Tra các nguyên tắc công nhận và tích lũy để phân biệt bằng chứng kết quả được chấp nhận với quyền tham gia một lớp cụ thể; đây là tham khảo minh bạch học vụ, không thay thế chính sách tiên quyết hoặc đơn vị tín chỉ của Việt Nam. [Trang hướng dẫn chính thức](https://education.ec.europa.eu/document/ects-users-guide-2015).
3. **W3C, PROV-DM: The PROV Data Model.** Tra cách mô tả thực thể dữ liệu, hoạt động và trách nhiệm để lưu nguồn quyết định cùng từng lần xét; dùng làm mô hình dấu vết, không quy định thứ tự đăng ký hoặc thẩm quyền công nhận tín chỉ. [Đặc tả W3C](https://www.w3.org/TR/prov-dm/).
