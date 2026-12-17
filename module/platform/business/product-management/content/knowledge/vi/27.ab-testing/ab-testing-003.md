# Lựa chọn đơn vị ngẫu nhiên và phân bổ nhóm thử nghiệm

> **Trọng tâm bài học:** Chọn đúng đối tượng nhận quyết định ngẫu nhiên và giữ phân nhóm nhất quán để phép thử trả lời đúng câu hỏi sản phẩm. **Nguyên tắc cốt lõi:** Ranh giới tác động, khóa định danh, tỷ lệ phân bổ và đơn vị phân tích phải khớp nhau; tăng số sự kiện không bù được một cơ chế chia nhóm sai.

## Mục tiêu học tập

- Phân biệt đơn vị ngẫu nhiên, tiếp xúc, quan sát và phân tích trong một thử nghiệm cụ thể.
- Lựa chọn đơn vị phân nhóm dựa trên danh tính, trạng thái dùng chung và đường lan truyền tác động.
- Tính số đơn vị kỳ vọng trong từng nhóm từ tỷ lệ tham gia và tỷ lệ phân bổ A/B.
- Thiết kế quy tắc phân nhóm ổn định, xử lý thay đổi lưu lượng và danh tính thiếu hoặc thay đổi.
- Kiểm tra dữ liệu phân nhóm, phân biệt dấu hiệu SRM với chênh lệch hành vi do sản phẩm tạo ra.

Một thay đổi có thể được hiển thị đúng, số liệu có thể được thu thập đầy đủ, nhưng thử nghiệm A/B vẫn trả lời sai câu hỏi nếu cùng một người liên tục đổi nhóm hoặc người trong nhóm đối chứng chịu ảnh hưởng từ nhóm thử nghiệm. Trước khi hỏi “biến thể B có tốt hơn A không?”, người quản lý sản phẩm cần xác định **ai hoặc cái gì được bốc thăm vào nhóm, nhóm được giữ ổn định ra sao và tác động được tính cho đối tượng nào**.

Bài học này trình bày cách chọn đơn vị ngẫu nhiên, phân bổ lưu lượng và kiểm tra việc chia nhóm. Các quyết định đó giúp kiểm chứng giả thuyết sản phẩm đáng tin cậy trước khi ưu tiên tính năng, đưa vào lộ trình hoặc triển khai rộng.

## 1. Phân biệt các đơn vị trước khi thiết kế thử nghiệm

### Đơn vị ngẫu nhiên không nhất thiết là một lượt xem

**Đơn vị ngẫu nhiên** là đối tượng nhận quyết định phân vào A hoặc B. Mọi lần tiếp xúc thuộc đối tượng đó phải tuân theo quy tắc phân nhóm đã định.

Cần phân biệt một số khái niệm gần nhau:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ trong ứng dụng quản lý công việc theo nhóm |
|---|---|---|
| Đơn vị ngẫu nhiên | Đối tượng nào được bốc thăm vào A hoặc B? | Không gian làm việc, gọi là workspace |
| Đơn vị tiếp xúc | Ai hoặc cái gì thực sự gặp thay đổi? | Thành viên nhìn thấy hướng dẫn thiết lập mới |
| Đơn vị quan sát | Mỗi bản ghi dữ liệu mô tả điều gì? | Một lần mở ứng dụng, một sự kiện tạo nhiệm vụ |
| Đơn vị phân tích | Kết quả được tổng hợp hoặc xử lý thống kê ở cấp nào? | Một kết quả kích hoạt trong bảy ngày cho mỗi workspace |
| Đối tượng tác động muốn ước lượng | Quyết định sản phẩm hướng tới lợi ích của ai? | Một workspace mới điển hình, không phải một sự kiện điển hình |

Một workspace có thể sinh hàng nghìn sự kiện. Điều đó không biến hàng nghìn sự kiện ấy thành hàng nghìn lần phân nhóm độc lập. Khi ngẫu nhiên theo workspace, cách đơn giản và nhất quán là tổng hợp kết quả theo workspace. Nếu phân tích ở cấp thành viên, phương pháp ước lượng độ bất định phải tính đến sự phụ thuộc giữa những người cùng workspace.

### Bắt đầu từ câu hỏi nhân quả

So sánh hai câu hỏi sau:

- “Hướng dẫn mới có giúp một workspace mới kích hoạt thành công trong bảy ngày không?”
- “Hướng dẫn mới có làm tăng tổng số nhiệm vụ mà thành viên tạo ra không?”

Câu thứ nhất đặt trọng tâm vào workspace; câu thứ hai quan tâm đến tổng hoạt động và có thể bị các workspace lớn chi phối. Cùng một phép phân nhóm vẫn có thể phục vụ các câu hỏi khác nhau, nhưng mẫu số, cách gán trọng số và cách diễn giải không giống nhau.

Trước khi chọn khóa phân nhóm, hãy viết một câu như sau:

> Với các workspace mới đủ điều kiện, chúng ta muốn ước lượng tác động của việc được cung cấp hướng dẫn B thay cho A lên xác suất workspace hoàn thành thiết lập trong bảy ngày.

Câu này làm rõ quần thể, can thiệp, kết quả và khoảng theo dõi. Nó cũng giúp tránh chọn đơn vị chỉ vì hệ thống kỹ thuật đang có sẵn một mã định danh thuận tiện.

## 2. Những lựa chọn đơn vị thường gặp

| Đơn vị | Có thể phù hợp khi | Rủi ro chính cần xử lý |
|---|---|---|
| Yêu cầu hoặc lượt hiển thị | Tác động rất ngắn, không để lại trạng thái và không ảnh hưởng lần sử dụng sau | Cùng người gặp cả A và B; hiệu ứng học hoặc trải nghiệm không nhất quán |
| Phiên sử dụng | Toàn bộ tác động nằm trong một phiên và ít kéo dài sang phiên khác | Người quay lại bị đổi nhóm; phiên không độc lập nếu cùng một người |
| Thiết bị hoặc bản cài đặt | Trải nghiệm chủ yếu diễn ra trên một thiết bị, chưa có tài khoản ổn định | Một người có nhiều thiết bị; cài lại hoặc xóa dữ liệu làm đổi danh tính |
| Người dùng hoặc tài khoản cá nhân | Can thiệp tác động đến hành vi cá nhân qua nhiều phiên | Dùng chung tài khoản, nhiều tài khoản hoặc tương tác giữa người dùng |
| Hộ gia đình, workspace, doanh nghiệp | Người trong cùng tập thể dùng chung tính năng, dữ liệu hoặc quy trình | Ít đơn vị độc lập; kích thước nhóm khác nhau; ảnh hưởng giữa các tập thể |
| Cửa hàng, vùng địa lý hoặc cụm thị trường | Can thiệp làm thay đổi vận hành, nguồn cung hoặc mạng lưới tại địa phương | Chi phí cao, số cụm ít, khách di chuyển hoặc nguồn lực dùng chung |
| Cụm theo khoảng thời gian | Khó tách các nhóm cùng lúc trong một hệ thống dùng chung | Mùa vụ, hiệu ứng tồn dư, tự tương quan theo thời gian |

Không có đơn vị nào luôn đúng. Nguyên tắc hữu ích là chọn **đơn vị nhỏ nhất vẫn giữ được tính nhất quán của can thiệp và hạn chế ảnh hưởng chéo đến mức chấp nhận được**. Chọn quá nhỏ dễ làm lẫn tác động; chọn quá lớn làm giảm số đơn vị độc lập và tăng chi phí học hỏi.

### Vì sao không mặc định chia theo phiên?

Giả sử B rút gọn quy trình tạo hồ sơ. Người dùng đã học cách làm ở phiên B có thể hoàn thành nhanh hơn khi quay lại phiên A. Khi đó, A không còn đại diện cho trải nghiệm “chưa từng được B tác động”. Ngoài sai lệch suy luận, việc đổi quy trình liên tục còn có thể gây khó chịu.

Phân nhóm cố định theo tài khoản thường phù hợp hơn cho onboarding, gói tính năng, thay đổi điều hướng hoặc thói quen sử dụng kéo dài nhiều ngày. Phân nhóm theo phiên chỉ hợp lý khi nhóm có cơ sở rõ ràng rằng tác động không lan sang phiên sau và cách phân tích xử lý đúng việc một người tạo nhiều phiên.

## 3. Chọn đơn vị bằng cách lần theo đường lan truyền tác động

### Bước 1: Xác định nơi can thiệp thực sự có hiệu lực

Một nhãn nút có thể nằm trên màn hình cá nhân, nhưng thao tác sau nút lại sửa bảng công việc chung. Khi đó, tác động không dừng ở người nhìn thấy nhãn.

Hãy mô tả chuỗi:

```text
Người gặp thay đổi
    -> Hành động bị thay đổi
    -> Dữ liệu hoặc nguồn lực bị thay đổi
    -> Những người khác chịu ảnh hưởng
```

Ví dụ: thành viên ở B được gợi ý mời đồng nghiệp sớm hơn. Đồng nghiệp được mời có thể thuộc A nhưng vẫn nhận lợi ích từ quy trình B. Chia theo cá nhân sẽ làm hai nhóm khó tách biệt.

### Bước 2: Tìm ranh giới chia sẻ

Kiểm tra những yếu tố sau:

- Người dùng có dùng chung bảng công việc, giỏ hàng, ngân sách hoặc quyền quản trị không?
- Một người có thể tham gia nhiều workspace hoặc nhiều tổ chức không?
- Can thiệp có làm thay đổi nguồn cung, hàng đợi hay khả năng phục vụ người khác không?
- Người dùng có gửi nội dung, lời mời hoặc hướng dẫn cho nhau không?
- Trạng thái do B tạo ra có tồn tại sau khi người dùng rời màn hình không?

**Ảnh hưởng chéo giữa các đơn vị**, thường gọi là interference, xảy ra khi kết quả của một đơn vị phụ thuộc vào nhóm của đơn vị khác. **Nhiễm chéo trải nghiệm**, hay contamination, xảy ra khi đơn vị không nhận đúng hoặc không chỉ nhận trải nghiệm đã được phân. Hai vấn đề liên quan nhưng không hoàn toàn giống nhau.

Chẳng hạn, người ở A xem màn hình B trên thiết bị khác là nhiễm chéo. Người ở A phải chờ lâu hơn vì B chiếm thêm nguồn lực dùng chung là ảnh hưởng chéo, dù người đó chưa từng thấy giao diện B.

### Bước 3: Chọn ranh giới đủ bao phủ tác động

Với dữ liệu dùng chung trong workspace, có thể phân nhóm theo workspace để tất cả thành viên cùng trải nghiệm một biến thể. Nếu nhiều workspace thuộc một doanh nghiệp dùng chung quản trị và quy trình, đơn vị doanh nghiệp có thể hợp lý hơn.

Tuy nhiên, nâng đơn vị lên cấp lớn hơn không tự động giải quyết mọi vấn đề. Một người có thể cộng tác xuyên doanh nghiệp; khách hàng có thể chuyển cửa hàng; nguồn cung có thể được điều phối giữa các vùng. Cần ghi rõ ảnh hưởng chéo còn lại và tác động của nó đến câu hỏi mà thử nghiệm có thể trả lời.

### Bước 4: Kiểm tra khả năng học được điều gì với số đơn vị còn lại

Giả sử sản phẩm có 100 doanh nghiệp, mỗi doanh nghiệp có trung bình 100 người dùng. Phân nhóm theo doanh nghiệp tạo ra 100 đơn vị ngẫu nhiên, không phải 10.000 đơn vị độc lập.

Khi kết quả của người trong cùng cụm giống nhau, lượng thông tin tăng chậm hơn số người. Một công thức minh họa cho cụm có kích thước gần bằng nhau là:

```text
Hệ số tăng phương sai xấp xỉ = 1 + (m - 1) × ρ
```

Trong đó `m` là số quan sát trung bình trong một cụm, `ρ` là mức tương quan nội cụm của kết quả đang đo. Nếu `m = 20` và `ρ = 0,05`, hệ số này bằng `1,95`. Trong điều kiện của phép xấp xỉ, độ lệch chuẩn của ước lượng tăng khoảng `√1,95`, không phải tăng 1,95 lần.

Đây là minh họa về chi phí của sự phụ thuộc, không phải công thức đủ cho mọi thiết kế. Kích thước cụm không đều, số cụm ít và chỉ số dạng tỷ số cần cách tính phù hợp. Không nên chuyển sang phân nhóm cá nhân chỉ để có kết quả nhanh hơn nếu cách đó phá vỡ ý nghĩa của phép so sánh.

### Trường hợp hệ thống dùng chung mạnh: thử nghiệm luân phiên

Trong một hệ thống có nguồn lực dùng chung, như thị trường ghép cung và cầu, có thể cân nhắc thiết kế luân phiên, thường gọi là switchback: một vùng hoặc hệ thống chuyển giữa A và B theo các khối thời gian được phân bổ ngẫu nhiên.

Thiết kế này không đồng nghĩa với “tuần trước dùng A, tuần sau dùng B”. So sánh trước và sau đơn giản dễ nhầm tác động sản phẩm với biến động theo ngày, thời tiết hoặc nhu cầu. Thiết kế luân phiên cần quy định độ dài khối, cách cân bằng các khung giờ, khoảng loại bỏ ảnh hưởng tồn dư nếu có, và phương pháp phân tích sự phụ thuộc theo thời gian.

Nếu can thiệp tạo thói quen kéo dài nhiều tuần, luân phiên vài giờ khó xóa được tác động cũ. Đây là lựa chọn cần thiết kế chuyên biệt, không phải giải pháp mặc định khi phân nhóm cá nhân gặp khó khăn.

## 4. Phân bổ bao nhiêu vào mỗi nhóm?

### Vì sao thường bắt đầu bằng 50/50?

Với hai nhóm có phương sai kết quả gần nhau, chi phí mỗi đơn vị tương đương và tổng số đơn vị cố định, phân bổ 50/50 thường cho phép so sánh chênh lệch hiệu quả nhất về mặt thống kê.

Ví dụ minh họa với kết quả có cùng phương sai ở hai nhóm:

| Phân bổ trong tổng 20.000 đơn vị | Quy mô A | Quy mô B | Nhận xét |
|---|---:|---:|---|
| 50/50 | 10.000 | 10.000 | Mốc so sánh cân bằng |
| 75/25 | 15.000 | 5.000 | Nhóm nhỏ hạn chế độ chính xác của chênh lệch |

Với các giả định trên, sai số chuẩn của chênh lệch ở cách chia 75/25 lớn khoảng 1,155 lần cách chia 50/50. Số lượng lớn ở A không bù hoàn toàn việc B quá nhỏ.

Những con số này không áp dụng nguyên xi cho mọi chỉ số, phân nhóm cụm hoặc mọi mức rủi ro. Ý chính là: **phân bổ ít người vào B thường giúp hạn chế mức tiếp xúc với rủi ro, nhưng phải trả giá bằng tốc độ học hoặc độ chính xác**.

### Khi phân bổ lệch có lý do

Có thể chọn 90/10, 80/20 hoặc tỷ lệ khác nếu:

- B có rủi ro vận hành hoặc trải nghiệm cần giới hạn trong giai đoạn đầu.
- Mỗi đơn vị ở B phát sinh chi phí phục vụ cao hơn rõ rệt.
- Năng lực triển khai hoặc hỗ trợ không cho phép mở B rộng ngay.
- Thiết kế và phân tích đã tính đến sự khác nhau về phương sai hoặc chi phí giữa các nhóm.

Cần ghi rõ lý do, tỷ lệ dự kiến, thời điểm đánh giá và tiêu chí tăng lưu lượng. “Muốn ít người ở nhóm cũ” là một ưu tiên sản phẩm có thể chấp nhận, nhưng không nên trình bày nó như một lựa chọn miễn phí về mặt thống kê.

### Tách tỷ lệ tham gia khỏi tỷ lệ chia nhóm

Hai quyết định khác nhau thường bị gộp làm một:

1. Bao nhiêu đơn vị đủ điều kiện được đưa vào thử nghiệm?
2. Trong số đã tham gia, bao nhiêu được phân vào A và B?

Ví dụ: chọn 10% số tài khoản đủ điều kiện tham gia, rồi chia 50/50 trong tập đó. Khi ấy khoảng 5% toàn bộ tập đủ điều kiện ở A, 5% ở B và 90% ngoài thử nghiệm. Những người ngoài thử nghiệm không tự động trở thành nhóm đối chứng có thể đem gộp vào A.

Mở thử nghiệm từng bước là cách quản trị rủi ro. Nếu thay tỷ lệ tham gia hoặc phân nhóm theo thời gian, cần lưu lịch sử thay đổi và định trước cách phân tích các giai đoạn. Không đơn giản cộng dồn mọi lượt tiếp xúc rồi bỏ qua thời điểm, cơ cấu đối tượng và xác suất phân nhóm.

### Khi có nhiều biến thể

Một đối chứng dùng chung cho B và C có thể tiết kiệm lưu lượng, nhưng cũng tạo thêm phép so sánh và chia nhỏ số đơn vị. Tỷ lệ 1:1:1 không phải lựa chọn bắt buộc. Cần xác định phép so sánh chính và xử lý rủi ro kết luận sai do kiểm tra nhiều giả thuyết, thay vì thêm biến thể chỉ vì công cụ cho phép.

## 5. Giữ phân nhóm ổn định trong triển khai thực tế

### Chọn khóa định danh theo đúng đơn vị

Nếu quyết định ngẫu nhiên theo workspace, khóa phân nhóm phải là mã workspace ổn định. Dùng mã người dùng rồi cố gắng “đồng bộ giao diện” giữa các thành viên không tạo ra cùng một thiết kế.

Với người dùng chưa đăng nhập, cần quyết định trước:

- Có chỉ tuyển vào thử nghiệm sau khi đăng nhập không?
- Nếu dùng mã thiết bị, có chấp nhận việc một người được coi là nhiều đơn vị không?
- Khi người dùng đăng nhập hoặc hợp nhất tài khoản, phân nhóm cũ được giữ thế nào?

Không có cách nối danh tính nào hoàn hảo cho mọi sản phẩm. Điều quan trọng là quy tắc phải rõ trước khi chạy, được ghi nhận trong dữ liệu và không làm một đơn vị âm thầm đổi biến thể giữa chừng.

### Một cơ chế phân nhóm xác định

Có thể dùng hàm băm để ánh xạ một khóa ổn định vào các khoảng số. Mã giả dưới đây minh họa cơ chế, không phải triển khai sản xuất:

```text
Nếu đã có bản ghi phân nhóm cho đơn vị trong thử nghiệm này:
    Dùng lại bản ghi đó

Nếu đơn vị chưa thỏa điều kiện tham gia tại lần xét tuyển đầu tiên:
    Không tuyển vào thử nghiệm

cohort_bucket = H("tham-gia", experiment_id, stable_unit_id) mod 10000
Nếu cohort_bucket >= 1000:
    Không tuyển vào thử nghiệm

arm_bucket = H("chia-nhom", experiment_id, stable_unit_id) mod 10000
Nếu arm_bucket < 5000:
    Nhóm = A
Ngược lại:
    Nhóm = B

Lưu bản ghi phân nhóm trước khi áp dụng trải nghiệm
```

Điều kiện tuyển là đặc điểm được chụp tại thời điểm gia nhập. Vì vậy, phải tra phân nhóm đã lưu trước khi xét tuyển mới: workspace hết trạng thái “mới” sau vài ngày không vì thế bị gán lại. Quy tắc dừng an toàn hoặc thu hồi tính năng, nếu cần, được ghi nhận riêng như thay đổi cách phục vụ trải nghiệm, không được âm thầm viết lại lịch sử phân nhóm.

Ở đây, mục tiêu là tuyển khoảng 10% và chia 50/50 trong số đã tuyển. `H` cần cho phân bố đủ đều và đầu ra số nguyên không âm; hai phép băm cần được thiết kế để không tạo tương quan không mong muốn. Chuỗi phân biệt mục đích và mã thử nghiệm giúp tách các phép phân bổ.

**Không dùng cùng một bucket rồi vừa lọc `< 1000` để tuyển, vừa dùng `< 5000` để gán A.** Khi đó toàn bộ người được tuyển đều thuộc A. Đây là lỗi có thể xảy ra dù từng điều kiện riêng lẻ trông hợp lý.

Hàm băm tạo sự ổn định, không bảo đảm mỗi đợt nhỏ có đúng số lượng 50/50. Nếu cần cân bằng chặt hơn với số cụm ít, có thể dùng phân nhóm ngẫu nhiên theo khối hoặc theo cặp phù hợp, rồi lưu ánh xạ đã tạo.

```mermaid
flowchart TD
    A["Nhận mã thử nghiệm và khóa đơn vị ổn định"] --> B{"Đã có bản ghi phân nhóm?"}
    B -->|Có| C["Dùng lại nhóm đã lưu"]
    B -->|Chưa| D{"Đủ điều kiện xét tuyển?"}
    D -->|Không| E["Ngoài thử nghiệm; không gộp vào A"]
    D -->|Có| F["Tính bucket tham gia"]
    F --> G{"Bucket nhỏ hơn 1000?"}
    G -->|Không| E
    G -->|Có| H["Tính bucket chia nhóm độc lập"]
    H --> I["Gán A hoặc B; lưu duy nhất theo đơn vị"]
    I --> J["Phục vụ biến thể và ghi nhận tiếp xúc"]
    C --> J
    J --> K["Đối chiếu phân nhóm, tiếp xúc và tỷ lệ mẫu"]
```

Sơ đồ giả định khóa đơn vị đã hợp lệ và cấu hình tuyển 10%, chia 50/50. Nếu khóa bị thiếu, dừng xét tuyển thay vì dùng chung một mã mặc định cho mọi đơn vị; lỗi danh tính cần được ghi nhận để khắc phục.

### Không để chỉnh cấu hình làm đổi nhóm ngoài ý muốn

Nếu đang chia A/B bằng ngưỡng 50/50 rồi đổi thành 20/80 và tính lại trực tiếp từ ngưỡng mới, một số đơn vị cũ sẽ chuyển từ A sang B. Thử nghiệm không còn là so sánh hai nhóm giữ nguyên trải nghiệm từ đầu.

Cần chọn trước một chính sách, chẳng hạn giữ nguyên phân nhóm của đơn vị đã tuyển và áp dụng tỷ lệ mới chỉ cho đơn vị mới. Khi đó tỷ lệ tổng lũy kế có thể khác tỷ lệ tuyển mới. Hệ thống kiểm tra tỷ lệ mẫu phải hiểu các giai đoạn này, còn kế hoạch phân tích phải phản ánh việc xác suất phân nhóm đã thay đổi.

### Quản lý thử nghiệm chạy đồng thời

Mỗi thử nghiệm nên có mã và cơ chế phân nhóm riêng để tránh mọi người ở A trong thử nghiệm này đều vào A trong thử nghiệm khác chỉ vì tái sử dụng khóa chia nhóm thiếu thành phần định danh thử nghiệm.

Tuy vậy, chia nhóm độc lập không xóa tương tác giữa các can thiệp. Hai thử nghiệm cùng sửa bước thanh toán có thể cần loại trừ lẫn nhau, xếp lịch hoặc một thiết kế đa yếu tố có chủ đích. Không tự loại người dùng sau phân nhóm chỉ vì họ có kết quả bất lợi hoặc đã gặp một biến thể khác.

## 6. Cân bằng đặc điểm nền mà không làm mất tính ngẫu nhiên

Ngẫu nhiên làm các nhóm có khả năng tương đương về đặc điểm nền trong kỳ vọng; nó không hứa rằng mọi đặc điểm đều bằng nhau trong mẫu thực tế.

Khi một vài yếu tố trước can thiệp ảnh hưởng mạnh đến kết quả, có thể **phân tầng**. Ví dụ, chia workspace mới thành các tầng theo gói miễn phí/trả phí và quy mô nhóm tại thời điểm tuyển, rồi ngẫu nhiên A/B trong từng tầng.

Lợi ích là giảm nguy cơ một nhóm chứa quá nhiều workspace lớn hoặc khách hàng trả phí, đặc biệt khi số đơn vị không nhiều. Nhưng cần thận trọng:

- Chỉ dùng đặc điểm có trước can thiệp, không phân tầng theo hành vi do B tạo ra.
- Giữ số tầng đủ gọn; quá nhiều tổ hợp làm nhiều tầng rất ít đơn vị.
- Với phân tích gộp, dùng cách tổng hợp phù hợp với thiết kế và quần thể mục tiêu.
- Không liên tục bốc thăm lại cho đến khi thấy nhóm “đẹp” theo kết quả sản phẩm. Nếu dùng cơ chế tái ngẫu nhiên hóa hoặc ghép cặp, tiêu chí phải được định trước và phương pháp phân tích phải tương thích.

Nếu phân nhóm theo workspace, các thành viên vẫn đi cùng workspace. Không tách thành viên chỉ để đạt cân bằng nhân khẩu học ở cấp cá nhân.

Cũng cần chốt cách gán trọng số. Trung bình tỷ lệ kích hoạt của từng workspace cho mỗi workspace trọng số như nhau. Tỷ lệ kích hoạt tính trên toàn bộ thành viên đặt nhiều trọng số hơn lên workspace lớn. Hai đại lượng trả lời hai câu hỏi khác nhau; không nên chọn đại lượng nào cho B đẹp hơn sau khi đã xem kết quả.

## 7. Ghi nhận và kiểm tra trước khi tin kết quả

### Dữ liệu tối thiểu để truy lại phép phân nhóm

Bản ghi phân nhóm nên cho phép xác định:

- Mã thử nghiệm và phiên bản cấu hình.
- Khóa đơn vị ngẫu nhiên theo chính sách bảo vệ dữ liệu của sản phẩm.
- Nhóm được gán và thời điểm tuyển.
- Tầng phân nhóm, giai đoạn lưu lượng hoặc xác suất phân nhóm nếu có.
- Điều kiện đủ để tham gia tại thời điểm tuyển.

Bản ghi tiếp xúc trả lời câu hỏi khác: đơn vị đã thực sự gặp trải nghiệm nào, vào lúc nào? Cần liên kết được hai loại bản ghi, tránh đếm một người mở màn hình mười lần thành mười người được phân nhóm. Cũng cần phát hiện trường hợp dữ liệu nói đã gán B nhưng ứng dụng lại phục vụ A.

### Kiểm tra chênh lệch tỷ lệ mẫu

**Sample Ratio Mismatch**, viết tắt SRM, là dấu hiệu tỷ lệ nhóm quan sát không phù hợp với tỷ lệ phân bổ kỳ vọng vượt quá mức có thể giải thích hợp lý bằng ngẫu nhiên theo thiết kế.

Ví dụ, dự kiến chia 50/50 nhưng trong 10.000 đơn vị được tuyển lại ghi nhận A có 7.000 và B có 3.000. Đây là dấu hiệu mạnh cần điều tra. Ngược lại, 5.020 và 4.980 không tự nó chứng minh có lỗi; phân nhóm ngẫu nhiên không đòi hỏi đếm bằng nhau tuyệt đối.

Kiểm tra phải được thực hiện trên **đơn vị ngẫu nhiên duy nhất**, tại điểm tuyển/phân nhóm thích hợp, với tỷ lệ kỳ vọng đúng cho từng tầng và giai đoạn. Nếu ngẫu nhiên theo doanh nghiệp, số sự kiện giữa A và B không cần tuân theo 50/50.

Khi phát hiện bất thường, kiểm tra:

1. Điều kiện đủ tham gia có giống nhau và được xét trước can thiệp không?
2. Khóa định danh có thiếu, thay đổi hoặc bị trùng ở một nhóm không?
3. Ứng dụng cũ, nền tảng khác hoặc lỗi cấu hình có bỏ qua một biến thể không?
4. Sự kiện có bị mất do lỗi tải trang, chặn theo dõi hoặc ghi log sau một bước chỉ B dễ thất bại không?
5. Có thay tỷ lệ giữa chừng nhưng phép kiểm tra vẫn dùng một tỷ lệ cố định không?

Không “sửa” SRM bằng cách xóa bớt ngẫu nhiên dữ liệu nhóm lớn cho đủ 50/50. Cách đó không khôi phục cơ chế phân nhóm hoặc dữ liệu bị mất.

### Tách lỗi thu thập khỏi tác động sản phẩm

Nếu B làm người dùng quay lại nhiều hơn, số phiên B lớn hơn A có thể chính là tác động cần đo. Đó không tự động là lỗi phân nhóm.

Tương tự, chỉ phân tích những người đã nhấp vào nút mới có thể tạo chọn mẫu sau can thiệp: B làm thay đổi ai nhấp, nên hai tập người nhấp không còn tương đương ban đầu. Phân tích theo nhóm được gán, thường gọi là intention-to-treat, giúp giữ ý nghĩa của phép ngẫu nhiên khi đo kết quả cho toàn bộ tập đã tuyển theo quy tắc định trước.

Có thể giới hạn phân tích ở một điểm kích hoạt chung xảy ra trước mọi tác động của biến thể nếu thiết kế và cách ghi nhận bảo đảm điều đó. Không nên dùng nhãn “đã tiếp xúc” như một lý do đủ để loại người sau khi phân nhóm.

## 8. Sản phẩm mẫu: hướng dẫn thiết lập workspace

Đây là tình huống minh họa, không phải dữ liệu thực tế.

Một sản phẩm quản lý công việc muốn kiểm chứng giả thuyết: danh sách hướng dẫn thiết lập dùng chung giúp workspace mới nhanh đạt giá trị đầu tiên hơn. B hiển thị danh sách có bước mời đồng nghiệp và tạo bảng công việc. A giữ hướng dẫn hiện tại.

### Quyết định thiết kế

| Thành phần | Lựa chọn | Lý do |
|---|---|---|
| Quần thể | Workspace mới thỏa điều kiện định trước, chưa được tiếp xúc với hướng dẫn thử nghiệm | Tránh trộn trải nghiệm cũ và mới |
| Đơn vị ngẫu nhiên | Workspace | Danh sách và kết quả thiết lập được chia sẻ giữa thành viên |
| Khóa phân nhóm | Mã workspace ổn định | Mọi thành viên của workspace nhận cùng một biến thể |
| Tỷ lệ A/B | 50/50 trong tập được tuyển | Hai trải nghiệm có chi phí gần nhau; mục tiêu chính là học |
| Chỉ số chính | Tỷ lệ workspace đạt định nghĩa kích hoạt trong bảy ngày từ thời điểm tuyển | Khớp câu hỏi về giá trị đầu tiên của workspace |
| Đơn vị phân tích chính | Workspace | Không coi thành viên hoặc sự kiện trong cùng workspace là độc lập |
| Phân tầng có thể dùng | Loại gói tại thời điểm tuyển | Giảm chênh lệch nền nếu yếu tố này quan trọng |
| Cửa sổ theo dõi | Đủ bảy ngày cho mỗi workspace được đưa vào kết quả chính | Không so workspace B mới tuyển với workspace A đã có đủ thời gian |

Trước khi chạy, nhóm cần định nghĩa “kích hoạt” bằng sự kiện cụ thể và đóng băng định nghĩa đó. Ví dụ có thể là workspace vừa tạo bảng công việc vừa có ít nhất hai thành viên thực hiện hành động hợp lệ trong bảy ngày. Định nghĩa phải phù hợp giả thuyết về giá trị người dùng, không chỉ thuận tiện vì B có một nút mới dễ đếm.

### Điểm cần giải quyết thêm

Một người có thể tham gia nhiều workspace, nên phân nhóm theo workspace vẫn chưa loại bỏ hoàn toàn ảnh hưởng chéo. Họ có thể học ở B rồi áp dụng ở A. Nhóm cần đánh giá quy mô hiện tượng này từ cấu trúc sản phẩm, có thể giới hạn quần thể theo quy tắc trước phân nhóm hoặc cân nhắc ranh giới lớn hơn nếu ảnh hưởng đáng kể. Không đợi thấy kết quả rồi loại riêng các workspace làm chỉ số xấu đi.

Nếu một workspace có 200 thành viên còn workspace khác chỉ có 3, cả hai vẫn đóng góp một kết quả nhị phân cho chỉ số chính đã chọn. Có thể báo cáo thêm mức sử dụng theo thành viên như chỉ số phụ, nhưng không âm thầm đổi câu hỏi từ “workspace có kích hoạt không?” sang “tổng số thao tác là bao nhiêu?”.

### Bản quyết định ngắn để cả nhóm cùng hiểu

```text
Giả thuyết: hướng dẫn dùng chung giúp workspace mới đạt giá trị đầu tiên.
Đơn vị ngẫu nhiên: workspace; giữ nguyên biến thể trong suốt thử nghiệm.
Phân bổ: 50/50 trong tập tham gia; lưu phân nhóm trước khi phục vụ trải nghiệm.
Phân tích chính: theo nhóm được gán, một kết quả kích hoạt bảy ngày/workspace.
Kiểm tra: khóa ổn định, thành viên cùng nhóm, tỷ lệ tuyển đúng, log không bị mất.
Giới hạn: người tham gia nhiều workspace có thể gây ảnh hưởng chéo còn lại.
```

Bản quyết định này giúp PM, thiết kế, kỹ thuật và phân tích dữ liệu cùng làm một thử nghiệm, thay vì mỗi bên dùng một định nghĩa “người dùng ở B” khác nhau.

### Đầu vào và bộ quy tắc có thể bàn giao

Để biến bản quyết định thành sản phẩm đầu ra dùng được, nhóm chốt đặc tả minh họa sau **trước khi nhận kết quả**:

- Mã thử nghiệm `workspace-setup-v1`, cấu hình `v1`; xét tuyển khi workspace mở hướng dẫn lần đầu trong 24 giờ từ lúc tạo, chưa tiếp xúc thử nghiệm này. Workspace nội bộ và kiểm thử được loại theo cờ có sẵn trước tuyển.
- Khóa là `workspace_id` ổn định; hai phép băm riêng cho tham gia và chia nhóm. Tuyển 10% bằng bucket tham gia từ 0 đến 999; trong tập này, bucket chia nhóm từ 0 đến 4999 nhận A, từ 5000 đến 9999 nhận B. Đây là xác suất thiết kế, không phải cam kết số lượng bằng nhau trong một mẫu nhỏ.
- Lưu một bản ghi duy nhất cho mỗi cặp mã thử nghiệm và workspace, gồm nhóm, thời điểm tuyển, phiên bản cấu hình và loại gói lúc tuyển. Việc tạo bản ghi phải chống ghi trùng khi hai thành viên truy cập cùng lúc; mọi lần tiếp theo đọc bản ghi đã chốt.
- Kích hoạt bằng 1 nếu trong bảy ngày từ tuyển workspace tạo ít nhất một bảng và ít nhất hai tài khoản thành viên khác nhau tạo nhiệm vụ hợp lệ; nếu đã đủ bảy ngày, dữ liệu thu thập đầy đủ mà không đạt thì bằng 0. Mỗi workspace có trọng số như nhau; chưa đủ cửa sổ thì chờ, không gán 0 sớm. Nếu xác nhận mất log, gắn cờ thiếu dữ liệu và hoãn diễn giải để điều tra; không tự coi mất log là không kích hoạt hay loại riêng các hàng bất lợi cho B.
- Khi đánh giá, đếm workspace duy nhất để kiểm tra phân bổ; giữ workspace theo nhóm được gán kể cả chưa mở lại hướng dẫn. Log tiếp xúc tách riêng giúp phát hiện phục vụ sai biến thể, không dùng làm điều kiện loại khỏi tập chính.

Các bucket dưới đây là **đầu vào giả định để nghiệm thu quy tắc**, không phải kết quả chạy một hàm băm thực tế:

| Đầu vào tại lần xét tuyển | Bucket tham gia | Bucket chia nhóm | Đầu ra phân nhóm | Kết quả theo dõi minh họa |
|---|---:|---:|---|---|
| `ws-101`, đủ điều kiện | 199 | 1200 | A; lưu bản ghi `v1` | Đủ bảy ngày, có bảng nhưng chỉ một người tạo nhiệm vụ: 0 |
| `ws-102`, đủ điều kiện | 999 | 9200 | B; lưu bản ghi `v1` | Đủ bảy ngày, có bảng và hai người tạo nhiệm vụ: 1 |
| `ws-103`, đủ điều kiện | 1000 | 2400 | Ngoài thử nghiệm; không thêm vào A | Không có kết quả trong phân tích chính |
| `ws-104`, đủ điều kiện | 123 | 5000 | B; lưu bản ghi `v1` | Mới theo dõi ba ngày: đang chờ đủ cửa sổ |
| Thiếu `workspace_id` | Không tính | Không tính | Chưa tuyển; ghi lỗi danh tính | Không tạo hàng phân nhóm dùng khóa rỗng |
| Thành viên khác mở lại `ws-102` | Không tính lại | Không tính lại | Đọc lại B từ bản ghi đã có | Vẫn chỉ một workspace trong mẫu |

**Tiêu chí nghiệm thu Given–When–Then:**

| Given — điều kiện | When — hành động | Then — kết quả phải đạt |
|---|---|---|
| `ws-102` đã được lưu ở B | Một thành viên đăng nhập trên thiết bị khác | Vẫn nhận B theo workspace, không theo thiết bị hay tài khoản cá nhân |
| `ws-103` có bucket tham gia đúng 1000 | Xét điều kiện `< 1000` | Không tuyển; biên trên không thuộc tập tham gia |
| Hai thành viên cùng mở `ws-104` lần đầu | Hai yêu cầu tạo phân nhóm đồng thời | Chỉ một bản ghi có hiệu lực và cả hai nhận cùng B |
| `ws-104` mới được tuyển ba ngày | Tạo báo cáo chính hôm nay | Giữ phân nhóm B nhưng chưa đưa vào mẫu đã đủ bảy ngày |
| Dữ liệu ghi gán B nhưng phục vụ A | Đối chiếu phân nhóm với log tiếp xúc | Gắn cờ lỗi phục vụ, điều tra và nêu giới hạn; không sửa nhãn thành A cho đẹp dữ liệu |

**Ba điểm phân tích thiết kế:** (1) workspace là đơn vị vì lời mời và bảng công việc tạo lợi ích chung, nên chia theo thành viên sẽ làm lẫn can thiệp; (2) lưu phân nhóm trước khi phục vụ giúp giữ trải nghiệm qua nhiều thiết bị và truy lại lỗi; (3) một kết quả bảy ngày cho mỗi workspace giữ đúng câu hỏi kích hoạt, tránh để workspace lớn hoặc mới tuyển chi phối sai mẫu số. Tách bucket tham gia và chia nhóm còn ngăn lỗi tuyển được toàn bộ vào một nhánh.

**Nhánh ngoại lệ và quyết định đầu-cuối:** Không có khóa ổn định thì chưa tuyển, không thay bằng một khóa chung. Nếu cấu hình sau này tăng tuyển lên 20%, phải có phiên bản mới và kế hoạch phân tích theo giai đoạn; workspace đã tuyển vẫn giữ nhóm cũ. Nếu nghi ngờ ảnh hưởng lớn từ người tham gia nhiều workspace, chưa dùng chênh lệch thô để quyết định ra mắt mà đánh giá lại ranh giới can thiệp. Từ sáu hàng minh họa chỉ có ba workspace được tuyển và hai đã đủ cửa sổ, nên không được tuyên bố B thắng; đầu ra nghiệm thu ở đây là quy tắc phân nhóm và tập phân tích đúng, không phải một kết luận hiệu quả giả tạo.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao nguy hiểm | Cách xử lý đúng hướng |
|---|---|---|
| Đổi nhóm ở mỗi lần mở ứng dụng | Trải nghiệm và tác động tích lũy bị trộn | Lưu nhóm theo khóa ổn định của tài khoản hoặc cụm phù hợp; kiểm tra mở lại trên thiết bị khác vẫn cùng nhóm |
| Chia cá nhân khi tính năng tác động dữ liệu nhóm | A có thể hưởng hoặc chịu tác động từ B | Chuyển ranh giới ngẫu nhiên sang cụm chia sẻ như workspace; nghiệm thu mọi thành viên nhận cùng biến thể |
| Đếm mọi sự kiện là mẫu độc lập | Phóng đại lượng thông tin và độ chắc chắn | Tổng hợp một kết quả/workspace hoặc dùng phương pháp xử lý phụ thuộc trong cụm; đếm lại số workspace độc lập |
| Dùng ID chẵn/lẻ mà không đánh giá cơ chế sinh ID | Có thể gắn nhóm với thời điểm, nguồn đăng ký hoặc cách cấp ID | Dùng hàm băm đủ đều có mã thử nghiệm và khóa đơn vị, kiểm tra phân bố theo nguồn đăng ký trước khi chạy |
| Thay ngưỡng lưu lượng rồi gán lại toàn bộ | Đơn vị cũ đổi nhóm, khó diễn giải lịch sử tiếp xúc | Đọc lại nhóm đã lưu; áp tỷ lệ mới cho đơn vị mới và ghi phiên bản, thời điểm, xác suất của từng giai đoạn |
| Chỉ giữ người dùng đã hoàn tất bước mới | Điều kiện chọn mẫu bị chính can thiệp chi phối | Chốt tập phân tích trước và giữ so sánh theo nhóm được gán, kể cả người chưa hoàn tất bước mới |
| Coi mọi mất cân bằng đặc điểm là lỗi | Tốn công sửa một dao động ngẫu nhiên bình thường | Đánh giá đặc điểm trước can thiệp theo thiết kế và mức độ ảnh hưởng; không bốc thăm lại theo kết quả, định trước phân tầng nếu cần |
| Gộp người ngoài thử nghiệm vào đối chứng | Khác điều kiện tuyển, thời điểm hoặc đặc điểm nền | Đánh dấu riêng ngoài thử nghiệm; mẫu số A chỉ chứa đơn vị thực sự được gán A theo cùng thiết kế |

## Bài thực hành

1. **Cơ bản — chọn ranh giới tác động.** Ba tình huống độc lập: ứng dụng đọc sách đổi cách sắp xếp thư viện cá nhân trong nhiều tuần; công cụ cộng tác đổi quyền chỉnh sửa bảng dùng chung; dịch vụ điều phối đổi thuật toán phân chia nguồn lực mà mọi khách hàng tại một vùng cùng dùng. Với mỗi tình huống, xuất một dòng gồm đơn vị ngẫu nhiên đề xuất, khóa định danh và một điều kiện khiến lựa chọn đó không còn phù hợp.
2. **Tính phân bổ hai tầng.** Có 40.000 tài khoản đủ điều kiện, tuyển 10%, trong tập được tuyển chia A/B là 25/75. Tính số kỳ vọng ở A, B và ngoài thử nghiệm; xác định có được gộp người ngoài vào A hay không. Sau đó nêu một lợi ích và một chi phí của việc chuyển từ 50/50 sang 25/75 khi phương sai và chi phí mỗi đơn vị tương đương.
3. **Xử lý lỗi bucket và đổi cấu hình.** Hệ thống dùng duy nhất `b` từ 0 đến 9999, tuyển nếu `b < 1000`, rồi gán A nếu `b < 5000`, còn lại B. Đã có 300 workspace được tuyển; ngày mai nhóm muốn chia 80/20 cho người mới. Xuất bản chẩn đoán nhóm mà 300 workspace đã nhận, quy tắc sửa cho lượt tuyển mới và quy tắc bảo toàn/ghi nhận lịch sử của 300 workspace cũ. Không đề xuất gán lại như thể lỗi chưa xảy ra.
4. **Chẩn đoán phân bổ nhiều giai đoạn.** Giai đoạn 1 có 1.000 workspace, thiết kế 50/50 và quan sát A/B là 500/500. Giai đoạn 2 có 2.000 workspace mới, thiết kế 80/20 và quan sát 1.610/390. B sinh 12.000 sự kiện, A sinh 9.000 sự kiện. Tính số kỳ vọng theo nhóm cho mỗi giai đoạn và toàn kỳ; chỉ ra hai phép kiểm tra sai nếu dùng 50/50 cho toàn kỳ hoặc dùng số sự kiện để kiểm SRM. Nêu dữ liệu cần kiểm tiếp trước khi kết luận tỷ lệ phân nhóm có lỗi.
5. **Tổng hợp — đặc tả cho dữ liệu dùng chung.** Một ứng dụng ngân sách có 600 hộ mới đủ điều kiện; mỗi hộ có từ hai thành viên dùng chung sổ chi tiêu. B thay cách nhắc giới hạn chi tiêu, có thể hình thành thói quen trong 30 ngày. Giai đoạn đầu chỉ tuyển 20% hộ, chia A/B là 80/20 để giới hạn tiếp xúc B; một số khách chưa được gắn mã hộ ổn định. Viết đặc tả ngắn gồm quần thể, đơn vị/khóa, hai tỷ lệ và số kỳ vọng, cách giữ nhóm khi đăng nhập, chỉ số chính 30 ngày, ba trường log bắt buộc, một xử lý thiếu danh tính và hai tiêu chí nghiệm thu. Giải thích vì sao không thể mặc định mẫu này đủ lực thống kê.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Chọn ranh giới:** Thư viện cá nhân thường hướng đến tài khoản và mã tài khoản để giữ trải nghiệm qua nhiều phiên và thiết bị; không còn phù hợp nếu thư viện thực ra dùng chung trong gia đình. Quyền chỉnh sửa hướng đến bảng hoặc workspace và mã tương ứng, tùy nơi quyền và tác động thực sự lan tới; nếu quyền áp dụng chung toàn doanh nghiệp thì ranh giới đó còn quá nhỏ. Dịch vụ điều phối cần xem xét cụm thị trường/vùng hoặc vùng–khối thời gian có lịch ngẫu nhiên; khách di chuyển và nguồn lực điều phối liên vùng có thể phá ranh giới vùng. Không mặc định chia từng yêu cầu độc lập. Tên tính năng không đủ quyết định đáp án: cần lần theo tác động, danh tính và nguồn lực dùng chung.
2. **Phân bổ:** Tuyển kỳ vọng `40.000 × 10% = 4.000`; A là `4.000 × 25% = 1.000`, B là `3.000`, ngoài thử nghiệm là `36.000`. Không gộp 36.000 vào A vì họ không thuộc phép phân nhóm đối chứng này. Phân bổ 25/75 cho nhiều đơn vị tiếp xúc B hơn nhưng làm nhóm A nhỏ hơn, giảm độ chính xác so với 50/50 khi giữ các giả định và tổng mẫu như đề. Đây là số kỳ vọng chứ không đòi đếm thực tế đúng từng con số.
3. **Bucket và lịch sử:** Cả 300 đều vào A vì mọi `b < 1000` cũng nhỏ hơn 5000; chưa hình thành được hai nhóm như dự kiến. Cần tạm dừng diễn giải hiệu quả, ghi nhận giai đoạn lỗi và kiểm tra phạm vi dữ liệu. Tách bucket tham gia và chia nhóm bằng hai phép phân bổ đủ độc lập; với người mới đủ điều kiện, bucket chia nhóm `< 8000` nhận A, còn lại B. Giữ bản ghi cũ, không xóa hay bịa B cho 300 workspace. Quyết định thử nghiệm lại phải dùng kế hoạch và mã/giai đoạn mới rõ ràng, đánh giá ảnh hưởng tiếp xúc trước đó; không gộp giai đoạn chỉ có A với giai đoạn sửa như một phép thử 80/20 từ đầu. Thay đổi tỷ lệ tuyển mới không cho phép viết lại lịch sử.
4. **Kiểm tra theo thiết kế:** Kỳ vọng giai đoạn 1 là 500/500; giai đoạn 2 là 1.600/400; toàn kỳ là 2.100/900, không phải 1.500/1.500. Quan sát toàn kỳ là 2.110/890. Cần kiểm SRM bằng workspace duy nhất theo tỷ lệ đúng từng giai đoạn, không suy ra lỗi chỉ vì tổng lệch 50/50. Số sự kiện B cao hơn có thể là tác động sản phẩm hoặc khác số lần hoạt động, không phải số đơn vị ngẫu nhiên. Kiểm bản ghi trùng, thời điểm/giai đoạn tuyển, cấu hình thực tế, thiếu khóa, mất log và phép kiểm định/ngưỡng cảnh báo đã định trước. Không khẳng định “đạt” hay “lỗi” chỉ từ hai tỷ lệ nhìn gần nhau mà bỏ qua kiểm tra dữ liệu và phương pháp.
5. **Đặc tả hộ gia đình:** Xét các hộ mới chưa tiếp xúc theo tiêu chí đầu vào cố định, phân nhóm theo mã hộ ổn định vì các thành viên dùng chung sổ và ảnh hưởng lẫn nhau. Tuyển kỳ vọng `600 × 20% = 120` hộ, gồm 96 A và 24 B; 480 hộ ngoài thử nghiệm không là đối chứng bổ sung. Mỗi thành viên đăng nhập đọc cùng bản ghi của hộ; chưa gắn được hộ thì hoãn tuyển, không dùng mã rỗng hay chia theo thiết bị. Có thể chọn tỷ lệ hộ tuân thủ giới hạn chi tiêu đã chốt trước tuyển trong 30 ngày làm chỉ số chính, một kết quả/hộ khi đủ cửa sổ; phải định nghĩa rõ cách tính chi tiêu và xử lý thiếu dữ liệu trước khi chạy. Log tối thiểu gồm mã hộ đã bảo vệ phù hợp, nhóm được gán, thời điểm tuyển; thêm mã thử nghiệm và phiên bản cấu hình để truy vết giai đoạn. Tiêu chí nghiệm thu: hai thành viên cùng hộ luôn nhận cùng nhóm; hộ thiếu mã không có bản ghi phân nhóm. Chỉ 24 hộ kỳ vọng ở B không chứng minh đủ lực: cần mức nền, tác động tối thiểu muốn phát hiện, mức sai số, phương sai và tính phụ thuộc giữa các hộ. Không chia theo phiên để tăng mẫu vì thói quen tồn tại qua 30 ngày.

</details>

## Câu hỏi tự kiểm tra

1. Đơn vị tiếp xúc có bắt buộc trùng đơn vị ngẫu nhiên không? Cho một ví dụ ngắn.
2. Vì sao hàm băm ổn định không bảo đảm một mẫu nhỏ có đúng số A bằng số B?
3. Trong điều kiện nào 50/50 thường có lợi về độ chính xác, và tại sao đây không phải quy tắc tuyệt đối?
4. B có nhiều phiên quay lại hơn A có tự động chứng minh SRM không? Cần đếm đối tượng nào?
5. Phân nhóm theo workspace có loại bỏ hoàn toàn ảnh hưởng chéo không? Nêu một đường ảnh hưởng còn lại.
6. Vì sao không nên chọn trọng số theo workspace hay theo thành viên sau khi xem cách nào giúp B đẹp hơn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Workspace có thể là đơn vị ngẫu nhiên, còn từng thành viên là người tiếp xúc. Mọi thành viên vẫn phải nhận biến thể theo workspace vì họ dùng chung trạng thái và kết quả.
2. Bucket ổn định giúp cùng khóa trở lại cùng nhóm; nếu ánh xạ đủ đều, số lượng giữa hai nhóm chỉ cân bằng trong kỳ vọng. Dao động mẫu nhỏ vẫn có thể xảy ra, khác với một cơ chế cưỡng chế đủ số theo khối.
3. Khi hai nhóm có phương sai gần nhau, chi phí tương đương và tổng mẫu cố định, chia đều thường giảm phương sai của chênh lệch. Chi phí, rủi ro tiếp xúc hoặc phương sai khác nhau có thể khiến tỷ lệ lệch hợp lý; phải tính và ghi rõ đánh đổi.
4. Không. Số phiên là hành vi có thể bị B tác động. Kiểm SRM phải đếm đơn vị ngẫu nhiên duy nhất tại điểm tuyển thích hợp và so với tỷ lệ kỳ vọng đúng của thiết kế.
5. Không. Một người có thể ở nhiều workspace, học cách làm ở B rồi mang sang A. Cần đánh giá ảnh hưởng còn lại và ranh giới lớn hơn nếu cần, thay vì coi tên đơn vị là bảo đảm tuyệt đối.
6. Hai cách gán trọng số trả lời câu hỏi về hai đối tượng khác nhau: workspace điển hình hay thành viên điển hình. Chọn sau khi xem kết quả vừa thay câu hỏi vừa tạo lựa chọn có lợi cho B; cần chốt đại lượng chính trước và ghi rõ phân tích phụ.

</details>

## Checklist nghiệm thu

- [ ] Câu hỏi nhân quả ghi rõ quần thể, can thiệp, kết quả và cửa sổ theo dõi.
- [ ] Đơn vị ngẫu nhiên được chọn sau khi rà dữ liệu/nguồn lực dùng chung và ảnh hưởng chéo còn lại.
- [ ] Khóa định danh ổn định khớp đơn vị; có quy tắc cho thiếu khóa, nhiều thiết bị và đăng nhập.
- [ ] Tỷ lệ tham gia và tỷ lệ A/B được ghi tách biệt; có số lượng kỳ vọng theo từng tầng/giai đoạn.
- [ ] Cơ chế chọn tập tham gia không làm bucket chia nhóm bị lệch; đã kiểm tra các giá trị đúng tại ngưỡng.
- [ ] Một bản ghi duy nhất được lưu trước khi phục vụ; hai yêu cầu đồng thời không tạo hai nhóm cho một đơn vị.
- [ ] Chính sách thay cấu hình giữ lịch sử và phân nhóm cũ, lưu phiên bản, thời điểm và xác suất tuyển mới.
- [ ] Log phân nhóm liên kết được với log tiếp xúc để phát hiện biến thể phục vụ sai mà không viết lại nhóm gốc.
- [ ] Kiểm SRM dùng đơn vị duy nhất và tỷ lệ thiết kế từng giai đoạn, không dùng số sự kiện hoặc xóa bớt nhóm lớn.
- [ ] Chỉ số, mẫu số, trọng số và cách xử lý chưa đủ cửa sổ/thiếu dữ liệu được chốt trước khi xem kết quả.
- [ ] Phương pháp phân tích và kế hoạch cỡ mẫu xét đúng cấp ngẫu nhiên, sự phụ thuộc và số cụm độc lập.
- [ ] Nhóm có điều kiện dừng an toàn và điều tra lỗi dữ liệu; chưa dùng kết quả lỗi để quyết định ra mắt.

## Kết luận

Lựa chọn đơn vị ngẫu nhiên là lựa chọn ranh giới mà trong đó can thiệp được giữ nhất quán. Phân bổ nhóm là lựa chọn cách đánh đổi giữa độ chính xác, tốc độ học, chi phí và rủi ro tiếp xúc.

Một thiết kế đáng tin cậy phải nối được bốn điều: **câu hỏi sản phẩm, đơn vị phân nhóm, cách phục vụ trải nghiệm và cách phân tích kết quả**. Khi bốn điều này thống nhất, kết quả A/B mới có thể làm căn cứ để ưu tiên tính năng, quyết định ra mắt và điều chỉnh hướng phát triển sản phẩm.

## Tài liệu tham khảo

- [NIST/SEMATECH — Choosing an experimental design](https://www.itl.nist.gov/div898/handbook/pri/section3/pri3.htm): Tra các mục thiết kế hoàn toàn ngẫu nhiên và phân khối, cùng cách chọn thiết kế theo mục tiêu thử nghiệm.
- [Microsoft Research — Diagnosing Sample Ratio Mismatch in A/B Testing](https://www.microsoft.com/en-us/research/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/): Tra cách phát hiện SRM, lần theo lỗi phân nhóm, thực thi, xử lý log và chọn tập phân tích; không chỉ nhìn tổng tỷ lệ.
- [Firebase — About Firebase A/B Testing](https://firebase.google.com/docs/ab-testing/ab-concepts): Tra phần *Remote Config variant assignment logic* và *Variant weights* về khóa Firebase installation ID, phân nhóm bền vững và trọng số biến thể. Khi áp dụng phải kiểm lại đơn vị nền tảng hỗ trợ, không mặc định phân bổ theo bản cài đặt thay thế được thiết kế theo workspace.
