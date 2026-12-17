# Chọn kết quả giữa nhiều lần học theo quy chế

> **Trọng tâm bài học:** Chọn kết quả học phần chính thức giữa nhiều lần đăng ký để phục vụ đúng chỉ số và đúng đợt xét. **Nguyên tắc cốt lõi:** Chỉ so sánh những kết quả đủ điều kiện theo phiên bản quy chế áp dụng cho cơ sở đào tạo, chương trình và khóa của sinh viên; giữ riêng căn cứ công nhận tín chỉ và dấu vết từng lần học.

## Mục tiêu học tập

1. Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, lần thi và bản sửa kết quả trong hồ sơ tích lũy.
2. Đặc tả quy tắc chọn kết quả mà không mặc định luôn lấy cao nhất hoặc luôn lấy mới nhất.
3. Tính và đối chiếu tín chỉ tích lũy, điểm trung bình học kỳ và điểm trung bình tích lũy theo từng mục đích.
4. Giải thích vì sao từng kết quả đủ điều kiện, được chọn hoặc bị loại trong một đợt xét.
5. Xử lý phúc khảo và chuyển phiên bản quy chế mà vẫn tái hiện được kết quả lịch sử.

## 1. Bài toán nghiệp vụ

Một sinh viên có thể đăng ký cùng học phần nhiều lần: học lại sau khi chưa đạt, học cải thiện, đăng ký lại sau khi rút học phần hoặc học theo một học phần thay thế được công nhận. Trong một lần đăng ký, sinh viên cũng có thể có nhiều lần thi. Vì vậy, câu hỏi “điểm của học phần này là bao nhiêu?” chưa đủ rõ để xử lý tích lũy và xếp loại.

Cần xác định đồng thời:

- Đang chọn **kết quả học phần chính thức của lần đăng ký nào**, không phải chọn trực tiếp một điểm thi.
- Chọn để làm gì: ghi nhận tín chỉ tích lũy, tính điểm trung bình học kỳ, tính điểm trung bình tích lũy hay cung cấp kết quả cho một đợt xét học vụ.
- Áp dụng quy chế của cơ sở đào tạo, chương trình, khóa tuyển sinh và phiên bản chính sách nào.
- Đang tính theo dữ liệu được biết tại thời điểm nào; đã có phúc khảo, điều chỉnh hoặc hủy kết quả chưa.

Trong phạm vi **BUSINESS_DOMAIN_EDUCATION**, việc lựa chọn này nối quá trình đăng ký học, đánh giá kết quả với cảnh báo học vụ và xét tốt nghiệp. Bài tập trung vào nghiệp vụ giáo dục, không trình bày lại kiến thức BA cơ bản.

> Tất cả ngưỡng điểm, cách chọn và số liệu dưới đây là tình huống giả định để học nghiệp vụ. Chúng không đại diện cho quy chế hiện hành của một trường hay một hệ đào tạo cụ thể. Khi áp dụng thực tế, phải đối chiếu văn bản và quyết định có thẩm quyền của cơ sở đào tạo.

## 2. Những đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa trong bài toán | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục hoặc chương trình; có mã, số tín chỉ và phiên bản | HP-A, phiên bản chương trình CT-01, 3 tín chỉ |
| Lớp học phần | Đợt tổ chức giảng dạy của một học phần | HP-A-L01 được mở trong kỳ K1 |
| Kỳ học | Khoảng thời gian học vụ để tổ chức học và tổng hợp kết quả | K1, K2, K3 |
| Lần đăng ký | Quan hệ một sinh viên đăng ký học phần/lớp học phần trong một đợt cụ thể | DK-A1 ở K1, DK-A2 ở K2 |
| Lần thi | Một sự kiện đánh giá nằm trong phạm vi một lần đăng ký theo quy chế | THI-A2-1 và THI-A2-2 đều thuộc DK-A2 |
| Kết quả học phần chính thức | Kết quả đã được chốt cho một lần đăng ký sau xử lý các thành phần đánh giá và các lần thi | DK-A2 có kết quả chính thức 7,0 |
| Bản sửa kết quả | Phiên bản điều chỉnh của kết quả thuộc cùng một lần đăng ký | Bản 2 thay bản 1 sau phúc khảo |

### Hai tầng lựa chọn khác nhau

**Tầng 1: xác lập kết quả của một lần đăng ký.** Quy chế đánh giá quyết định dùng lần thi nào, có giới hạn điểm thi lại không, tính lại điểm tổng kết thế nào và ai được chốt kết quả. Bài này nhận đầu vào là kết quả học phần đã được xác lập ở tầng đó.

**Tầng 2: chọn giữa nhiều lần đăng ký.** Quy chế tích lũy và xếp loại quyết định kết quả chính thức của lần đăng ký nào được dùng cho từng mục đích.

Không được đưa hai lần thi của DK-A2 vào cùng danh sách với DK-A1 như ba lần học độc lập. Cũng không được hiểu bản sửa điểm là một lần học mới.

Ví dụ, DK-A2 có thi lần đầu rồi thi lại. Nếu kết quả học phần chính thức cuối cùng là 7,0 thì danh sách ứng viên chỉ có **một kết quả 7,0 của DK-A2**. Không tự chọn điểm thi cao nhất rồi bỏ qua điểm quá trình, trọng số hoặc mức trần do quy chế đánh giá quy định.

## 3. “Kết quả được chọn” phải gắn với mục đích

Không nhất thiết tồn tại một giá trị duy nhất phục vụ mọi báo cáo.

| Mục đích | Câu hỏi phải trả lời |
|---|---|
| Tín chỉ tích lũy | Học phần đã được công nhận hoàn thành chưa? Ghi nhận bao nhiêu tín chỉ và vào thời điểm nào? |
| Điểm trung bình học kỳ | Trong kỳ đang xét, những kết quả nào được đưa vào tổng điểm và mẫu số? |
| Điểm trung bình tích lũy | Khi có nhiều lần học, kết quả nào đại diện hoặc có phải tính nhiều lần theo quy chế? |
| Điều kiện học tiếp | Kết quả nào chứng minh đã đạt học phần tiên quyết ở thời điểm xét đăng ký? |
| Xét học vụ | Điểm trung bình và số tín chỉ liên quan được tính ở kỳ chốt nào? |
| Xét tốt nghiệp | Kết quả nào đáp ứng yêu cầu của đúng phiên bản chương trình đang xét? |

Quy tắc “lấy điểm cao nhất” cho điểm trung bình tích lũy không tự động trả lời cách tính điểm trung bình của kỳ đã học lại. Tương tự, một học phần được công nhận hoàn thành không mặc nhiên có điểm số để đưa vào điểm trung bình.

Trong từng mục đích, cũng cần làm rõ có thực sự chọn **một** kết quả hay không. Nếu quy chế tính tất cả các lần học vào một chỉ số, đó là tập đóng góp có nhiều phần tử, không được ép thành một kết quả đại diện.

### Không cộng lặp tín chỉ vì có nhiều lần học

Khi quy chế công nhận một yêu cầu học phần 3 tín chỉ chỉ một lần, sinh viên học học phần đó ba lần không có nghĩa đã tích lũy 9 tín chỉ cho yêu cầu ấy. Tuy nhiên:

- Khối lượng đăng ký hoặc khối lượng đã tham gia học có thể được báo cáo theo từng lần học.
- Học phí có thể phát sinh ở nhiều lần đăng ký.
- Số lần học lại có thể ảnh hưởng đến một điều kiện xếp loại riêng.
- Điểm trung bình có thể xử lý các lần học theo cách khác quy tắc tích lũy tín chỉ.

Vì vậy, “tín chỉ đăng ký”, “tín chỉ dùng làm trọng số tính điểm” và “tín chỉ được công nhận tích lũy” là các đại lượng khác nhau.

Kết quả chọn còn có thể là đầu vào kiểm tra học phần tiên quyết theo chương trình áp dụng cho khóa. Chẳng hạn, nếu CT-01 quy định học phần C cần đã đạt A, phải kiểm chứng căn cứ đạt A còn hiệu lực tại lúc xét đăng ký C, không chỉ nhìn điểm đại diện tích lũy. Đủ tiên quyết chưa đồng nghĩa đăng ký thành công: vẫn phải kiểm tra trùng lịch, xử lý tranh suất cuối bằng một quyết định cấp suất nhất quán và áp dụng chính sách danh sách chờ. Khi đưa sinh viên từ danh sách chờ vào lớp học phần, phải kiểm tra lại các điều kiện theo quy định, không coi một căn cứ đạt đã lưu từ trước là giấy phép đăng ký vô điều kiện.

## 4. Xác định đúng quy chế trước khi so sánh điểm

### 4.1. Phạm vi áp dụng

Một phiên bản chính sách cần thể hiện được ít nhất:

- Cơ sở đào tạo ban hành; đơn vị hoặc phân hiệu nếu có quy chế riêng.
- Bậc, loại hình và chương trình đào tạo thuộc phạm vi áp dụng.
- Khóa tuyển sinh hoặc nhóm sinh viên được áp dụng.
- Ngày hiệu lực, điều khoản chuyển tiếp và trường hợp ngoại lệ đã được phê duyệt.
- Loại học phần: tính điểm, đạt/không đạt, học phần được miễn hoặc được công nhận.
- Mục đích tính: học kỳ, tích lũy, điều kiện học tiếp hay một đợt xét cụ thể.
- Căn cứ xác định thời điểm áp dụng: khóa tuyển sinh, thời điểm đăng ký, thời điểm có kết quả hoặc thời điểm xét, theo chính văn bản đó.

Không chọn phiên bản mới nhất chỉ vì hôm nay đang vận hành phiên bản ấy. Một quy chế mới có thể chỉ áp dụng cho khóa mới, trong khi sinh viên khóa cũ tiếp tục dùng quy chế trước; cũng có thể có quy định chuyển tiếp khác. Hai trường hợp đều cần được biểu diễn rõ, không tự suy đoán.

Nếu không tìm được chính sách phù hợp hoặc có hai chính sách chồng lấn mà chưa xác định được thứ tự ưu tiên, hồ sơ phải chuyển sang trạng thái cần xác minh. Không lấy điểm cao nhất làm cách “chữa cháy”.

### 4.2. Những nội dung cần được quy định tường minh

| Thành phần quy tắc | Cần làm rõ |
|---|---|
| Đối tượng so sánh | Cùng mã học phần hay cùng nhóm đáp ứng yêu cầu chương trình? |
| Lần học đủ điều kiện | Chỉ đã chốt? Có chấp nhận công nhận chuyển đổi? Xử lý kết quả bị hủy thế nào? |
| Phân loại lần học | Học lại do chưa đạt và học cải thiện có dùng cùng quy tắc không? |
| Nguyên tắc chọn | Cao nhất, gần nhất, chỉ lần đạt, giữ kết quả cũ hay nguyên tắc khác? |
| Nghĩa của “gần nhất” | Theo thứ tự kỳ học, ngày hoàn tất học phần hay mốc được quy chế chỉ rõ? |
| Điểm so sánh | Điểm tổng kết, điểm chữ hay điểm đã quy đổi? Dùng độ chính xác nào? |
| Khi bằng nhau | Có cùng hiệu lực không? Nếu cần một nguồn đại diện thì dùng quy tắc phụ nào? |
| Tín chỉ và trọng số | Theo học phần gốc, học phần thay thế hay giá trị đã được duyệt quy đổi? |
| Hệ quả sau thay đổi | Có tính lại kết quả học vụ đã chốt không? Ai có quyền phê duyệt? |

“Cao nhất” không có nghĩa là lấy giá trị hiển thị có vẻ lớn nhất. Điểm 8/10 và 3,2/4 không so sánh trực tiếp được. Nếu các lần học dùng thang điểm khác nhau, chỉ so sánh sau khi có cách quy đổi được phê duyệt cho đúng mục đích.

## 5. Các kiểu quy tắc thường cần phân biệt trong phân tích

Bảng dưới là các **mẫu lựa chọn để đặt câu hỏi và đặc tả**, không phải danh sách quy tắc mặc nhiên áp dụng.

| Mẫu quy tắc | Cách hiểu | Rủi ro nếu diễn đạt thiếu |
|---|---|---|
| Lấy kết quả cao nhất | Chọn giá trị tốt nhất trong tập kết quả đủ điều kiện | Chưa rõ có nhận kết quả chưa đạt, kết quả công nhận hoặc điểm bị giới hạn hay không |
| Lấy kết quả gần nhất | Chọn lần học đủ điều kiện có thứ tự học vụ gần nhất | Nhầm ngày nhập điểm với thời điểm học; điểm được sửa muộn có thể bị coi là lần học mới |
| Lấy kết quả đạt gần nhất | Chỉ so sánh các lần đạt rồi chọn lần gần nhất | Không rõ xử lý thế nào khi chưa có lần đạt |
| Giữ lần đạt đầu tiên | Không thay đại diện sau lần đã đạt, trừ ngoại lệ được duyệt | Có thể bỏ sót cơ chế cải thiện mà quy chế cho phép |
| Thay kết quả khi cải thiện hợp lệ | Lần học mới chỉ thay kết quả cũ khi đáp ứng điều kiện cải thiện | Chưa rõ “hợp lệ” là được phép đăng ký hay còn phải đạt một ngưỡng |
| Xử lý riêng từng mục đích | Chọn điểm cho chỉ số này, công nhận hoàn thành theo căn cứ khác | Dễ triển khai một điểm chung cho mọi báo cáo và cho ra kết quả sai |

Một lần cải thiện điểm thấp hơn trước không tự động được bỏ qua. Nếu quy chế lấy cao nhất thì có thể giữ điểm cũ; nếu lấy lần gần nhất thì có thể phải dùng điểm thấp hơn. Nếu quy chế không cho phép sinh viên đăng ký cải thiện trong tình huống ấy, cần xem xét tính hợp lệ của lần đăng ký trước, không hợp thức hóa bằng một phép so sánh điểm.

Tương tự, nếu một lần học sau không đạt, cần hỏi riêng:

1. Điểm nào được dùng tính trung bình?
2. Căn cứ công nhận hoàn thành trước đó còn hiệu lực không?
3. Có ảnh hưởng đến điều kiện học tiếp hay một quyết định đã ban hành không?

Không tự kết luận rằng ba câu trả lời phải giống nhau.

## 6. Quy trình lựa chọn một kết quả có thể giải thích được

```mermaid
flowchart TD
    A["Hồ sơ sinh viên, chương trình theo khóa và mốc xét"] --> B["Xác định chính sách và mục đích tính"]
    B --> C{"Chính sách áp dụng duy nhất?"}
    C -->|Không| D["Chờ xác minh phạm vi hoặc quy tắc ưu tiên"]
    C -->|Có| E["Xác định yêu cầu và nhóm học phần được công nhận"]
    E --> F["Lấy một bản kết quả hiệu lực cho mỗi lần đăng ký"]
    F --> G["Lọc trạng thái, thang điểm và mốc dữ liệu"]
    G --> H{"Có ứng viên đủ điều kiện cho mục đích đang xét?"}
    H -->|Không| I["Ghi không có kết quả và lý do, không gán điểm 0"]
    H -->|Có| J["Chọn theo quy tắc chính và quy tắc phụ"]
    J --> K["Tách đóng góp điểm và căn cứ công nhận tín chỉ"]
    I --> K
    K --> L["Lưu nguồn, phiên bản và dấu vết đợt xét"]
```

### Bước 1. Chốt hồ sơ và mốc tính

Xác định sinh viên, chương trình/khóa, mục đích, kỳ hoặc đợt xét, thời điểm chốt dữ liệu. Nếu là tính lại, xác định đây là tái hiện kết quả đã chốt hay cập nhật theo dữ liệu mới.

### Bước 2. Xác định yêu cầu học phần đang được đáp ứng

Gom đúng các lần học của học phần hoặc nhóm được công nhận tương đương. Không gom chỉ vì tên gần giống. Phải có căn cứ về:

- Phiên bản chương trình và mã yêu cầu cần hoàn thành.
- Hiệu lực của quan hệ thay thế/tương đương.
- Quyết định chuyển đổi khi số tín chỉ hoặc nội dung khác nhau.
- Ràng buộc không dùng một kết quả để đáp ứng lặp hai yêu cầu không được phép.

Nếu một học phần 4 tín chỉ thay cho học phần 3 tín chỉ, không mặc định tích lũy 4 tín chỉ cho yêu cầu cũ, cũng không mặc định dùng 3 làm trọng số tính điểm. Hai giá trị phải đi theo quy tắc được duyệt.

### Bước 3. Lấy kết quả chính thức của từng lần đăng ký

Với mỗi lần đăng ký, chỉ dùng bản kết quả đang có hiệu lực tại mốc xét. Giữ liên kết đến lịch sử lần thi và bản sửa, nhưng không thêm chúng thành các ứng viên độc lập.

Một bản điều chỉnh đã có hiệu lực thay thế bản trước trong lần tính hiện tại. Bản cũ vẫn cần được lưu để giải thích kết quả lịch sử.

### Bước 4. Lọc điều kiện

Các lý do có thể khiến một bản ghi chưa được đưa vào so sánh:

- Đăng ký đã hủy hoặc rút học phần theo trạng thái không được tính.
- Kết quả bị hủy theo quyết định có hiệu lực.
- Chưa chốt, đang thiếu thành phần hoặc chưa hoàn thành đánh giá.
- Không thuộc chương trình/nhóm tương đương được phép.
- Loại kết quả không tham gia mục đích tính đang xét.
- Hoàn tất sau mốc dữ liệu của đợt xét.
- Không đáp ứng điều kiện khác mà chính sách áp dụng đã quy định.

Không biến mọi trạng thái không có điểm thành 0. Cần phân biệt **chưa có kết quả**, **không tham gia chỉ số**, **không đạt** và **bị loại vì không hợp lệ**. Nếu quy chế quy định một trường hợp vắng thi được nhận điểm 0 chính thức thì xử lý kết quả đó theo quy chế, không coi nó là dữ liệu thiếu.

### Bước 5. Áp dụng quy tắc chọn và quy tắc phụ

Chọn theo chính sách đã xác định. Khi hai ứng viên bằng điểm, quy tắc phụ có thể chọn nguồn đại diện để truy vết, nhưng không được thay đổi kết quả học thuật ngoài quy định.

Ví dụ, nếu chính sách cao nhất cho cùng giá trị ở hai lần học và cho phép chọn lần đạt trước làm nguồn đại diện, hệ thống phải ghi lý do này. Không dùng mã bản ghi nhỏ nhất làm ý nghĩa học thuật nếu chưa được thống nhất.

Nếu không có ứng viên đủ điều kiện cho mục đích đang xét, trả về **không có kết quả được chọn cho mục đích đó** cùng lý do. Không tạo một lần học giả, không cấp tín chỉ từ sự vắng mặt của kết quả và không đưa số 0 vào mẫu số chỉ để lấp chỗ trống. Nếu có quyết định công nhận hợp lệ nhưng không có điểm số, vẫn xét căn cứ hoàn thành riêng: thiếu ứng viên điểm không đồng nghĩa mất tín chỉ đã được công nhận.

### Bước 6. Tính đóng góp theo từng mục đích

Kết quả lựa chọn phải đi kèm:

- Lần đăng ký và bản kết quả nguồn.
- Kết quả đạt/không đạt hoặc giá trị điểm được sử dụng.
- Số tín chỉ được công nhận, nếu có.
- Trọng số và điểm quy đổi tham gia chỉ số, nếu có.
- Các lần học không được chọn và lý do.
- Chính sách, phạm vi và mốc dữ liệu đã sử dụng.

Việc được chọn không tự động đồng nghĩa được tích lũy. Ví dụ, khi chỉ có một lần chưa đạt và chính sách vẫn đưa điểm ấy vào điểm trung bình, lần đó có thể được chọn cho phép tính nhưng chưa tạo tín chỉ hoàn thành.

### Bước 7. Chốt và lưu dấu vết

Lưu kết quả theo đợt tính hoặc đợt xét. Tách người nhập điểm, người phê duyệt kết quả và người có quyền xử lý ngoại lệ theo phân quyền của cơ sở đào tạo. Không sửa thẳng điểm đại diện mà không sửa hoặc dẫn chiếu căn cứ nguồn.

## Sản phẩm mẫu: cùng lịch sử học, hai quy chế khác nhau

### 7.1. Dữ kiện chung

Sinh viên SV-01 thuộc cơ sở đào tạo giả định X, khóa X1, chương trình CT-01 phiên bản 1 áp dụng cho khóa này. Xét tại đợt DOT-K3, cuối kỳ K3, sau khi mọi kết quả dưới đây đã chốt. Học phần A có 3 tín chỉ; học phần B có 2 tín chỉ. P-CAO-01 phiên bản 1 và P-GAN-01 phiên bản 1 là hai phương án giả lập độc lập của X cho cùng phạm vi CT-01/khóa X1/K1–K3; mỗi lần chạy chỉ chọn một phương án, không áp cả hai đồng thời.

| Học phần | Lần đăng ký | Kỳ học | Kết quả chính thức thang 10 | Tình trạng |
|---|---|---|---:|---|
| A | DK-A1 | K1 | 4,0 | Chưa đạt |
| A | DK-A2 | K2 | 7,0 | Đạt |
| A | DK-A3 | K3 | 6,0 | Đạt |
| B | DK-B1 | K3 | 8,0 | Đạt |

Các giả định riêng của bài tập:

- Đạt học phần khi điểm chính thức từ 5,0 trở lên.
- DK-A2 có hai lần thi; 7,0 là **điểm tổng kết học phần đã chốt**, không phải điểm thi thô đem so với các lần học khác.
- DK-A3 là lần đăng ký cải thiện đã được phép; cả ba lần học A đều hợp lệ.
- Điểm trung bình tích lũy giả định dùng trực tiếp thang 10, theo trọng số tín chỉ, không làm tròn trung gian.
- Mỗi học phần chỉ được tính một lần vào điểm trung bình tích lũy và chỉ công nhận tín chỉ hoàn thành một lần.
- Quy tắc công nhận hoàn thành ở cả hai phương án: có ít nhất một kết quả đạt còn hiệu lực.
- Không có quy đổi, học phần thay thế hoặc ngoại lệ khác.

### 7.2. Phương án P-CAO-01: chọn điểm cao nhất

Đối với điểm trung bình tích lũy, chọn điểm cao nhất trong các kết quả chính thức hợp lệ của từng học phần.

- A chọn DK-A2, điểm 7,0.
- B chọn DK-B1, điểm 8,0.
- Tín chỉ tích lũy: A được 3, B được 2, tổng 5; không phải 11 tín chỉ từ tổng bốn lần đăng ký.
- Điểm trung bình tích lũy: `(7,0 × 3 + 8,0 × 2) / (3 + 2) = 7,4`.

DK-A3 vẫn nằm trong lịch sử học và trong dữ liệu của K3. Nó không được dùng làm đại diện tích lũy ở phương án này vì 6,0 thấp hơn 7,0. Điều đó không tự xóa kết quả DK-A3 khỏi mọi báo cáo học kỳ.

### 7.3. Phương án P-GAN-01: chọn lần học gần nhất

Đối với điểm trung bình tích lũy, chọn lần học hợp lệ gần nhất theo thứ tự kỳ học; không dùng thời gian nhập điểm làm tiêu chí.

- A chọn DK-A3 ở K3, điểm 6,0.
- B chọn DK-B1, điểm 8,0.
- Tín chỉ tích lũy vẫn là 5 vì cả A và B đã có kết quả đạt còn hiệu lực.
- Điểm trung bình tích lũy: `(6,0 × 3 + 8,0 × 2) / (3 + 2) = 6,8`.

Hai kết quả 7,4 và 6,8 khác nhau nhưng đều đúng **trong hai bộ giả định tương ứng**. Không thể kết luận phần mềm sai chỉ vì nó không chọn 7,0; phải kiểm tra đúng quy chế được gắn cho sinh viên và chỉ số đang tính.

### 7.4. Tách riêng điểm trung bình học kỳ K3

Giả sử thêm rằng quy tắc điểm trung bình học kỳ của tình huống này tính mọi lần đăng ký đã chốt trong chính kỳ đó. K3 có DK-A3 và DK-B1, nên điểm trung bình K3 bằng:

`(6,0 × 3 + 8,0 × 2) / 5 = 6,8`.

Ở P-CAO-01, điểm trung bình K3 là 6,8 nhưng điểm trung bình tích lũy là 7,4. Đây không phải mâu thuẫn; hai chỉ số có phạm vi và cách chọn khác nhau.

Không dùng các số trên để suy ra ngay sinh viên bị cảnh báo hay được xếp loại nào. Các kết luận ấy còn phụ thuộc ngưỡng, kỳ xét và điều kiện học vụ của đúng phiên bản chính sách.

### 7.5. Sản phẩm đầu ra để nghiệm thu

Đầu vào là toàn bộ hồ sơ và giả định ở 7.1, không phải chỉ danh sách các điểm số. Phiếu quyết định cho DOT-K3 phải hoàn chỉnh như sau:

| Trường đầu ra | Chạy với P-CAO-01 phiên bản 1 | Chạy với P-GAN-01 phiên bản 1 |
|---|---|---|
| Phạm vi | X / SV-01 / khóa X1 / CT-01 phiên bản 1 / DOT-K3 | Cùng phạm vi, chạy độc lập |
| Mục đích | Điểm trung bình tích lũy và căn cứ tín chỉ | Cùng mục đích |
| Ứng viên hợp lệ | A: DK-A1 4,0; DK-A2 7,0; DK-A3 6,0. B: DK-B1 8,0 | Cùng tập ứng viên |
| Nguồn điểm A được chọn | DK-A2, bản kết quả chính thức hiệu lực tại DOT-K3 | DK-A3, bản kết quả chính thức hiệu lực tại DOT-K3 |
| Lý do A không chọn các nguồn khác | DK-A1 và DK-A3 thấp hơn 7,0 | DK-A1 và DK-A2 thuộc các kỳ trước K3 |
| Nguồn điểm B được chọn | DK-B1, ứng viên duy nhất | DK-B1, ứng viên duy nhất |
| Căn cứ hoàn thành | A có DK-A2 đạt; B có DK-B1 đạt | A có DK-A2 và DK-A3 đạt, chỉ công nhận một lần; B có DK-B1 đạt |
| Tín chỉ tích lũy | A: 3; B: 2; tổng 5 | A: 3; B: 2; tổng 5 |
| Đóng góp điểm / mẫu số | A: 21,0 / 3; B: 16,0 / 2; tổng 37,0 / 5 | A: 18,0 / 3; B: 16,0 / 2; tổng 34,0 / 5 |
| Điểm trung bình tích lũy | 7,4 | 6,8 |
| Điểm trung bình K3 theo quy tắc 7.4 | 6,8 từ DK-A3 và DK-B1 | 6,8 từ DK-A3 và DK-B1 |

Tiêu chí chấp nhận cho hai lần chạy và nhánh ngoại lệ:

| Mã | Given | When | Then |
|---|---|---|---|
| AC-01 | Hồ sơ 7.1, áp dụng P-CAO-01 phiên bản 1 | Chốt phiếu DOT-K3 | A chọn DK-A2, B chọn DK-B1; tổng tín chỉ 5; điểm tích lũy 7,4; giữ DK-A1 và DK-A3 trong lịch sử |
| AC-02 | Cùng hồ sơ, áp dụng độc lập P-GAN-01 phiên bản 1 | Chốt phiếu DOT-K3 | A chọn DK-A3 theo K3, không theo ngày nhập; điểm tích lũy 6,8; không đổi quy tắc hoàn thành |
| AC-03 | Biến thể độc lập: DK-A3 chưa chốt, các dữ kiện khác như 7.1 | Tính theo P-GAN-01 phiên bản 1 ở mốc đang xét | Loại DK-A3 khỏi tập ứng viên, chọn DK-A2; tích lũy 7,4 và 5 tín chỉ; ghi chưa bao gồm kết quả K3 của A, không coi điểm học kỳ K3 là đã đầy đủ |
| AC-04 | Không xác định được quy chế phù hợp CT-01/khóa X1 | Yêu cầu chọn kết quả | Chuyển cần xác minh chính sách, không tự dùng phương án cao nhất và không phát hành kết luận xét học vụ |

Ba quyết định thiết kế quan trọng:

1. **Gắn khóa, chương trình, chính sách và mốc xét vào phiếu:** cùng dữ liệu có thể cho 7,4 hoặc 6,8; lưu đủ phạm vi mới phân biệt được thay quy chế với sai tính toán.
2. **Dùng kết quả chính thức theo lần đăng ký làm ứng viên:** DK-A2 có hai lần thi nhưng chỉ một đầu vào 7,0; cách này tránh cộng đôi trọng số và bỏ qua quy tắc đánh giá thành phần.
3. **Tách nguồn điểm khỏi căn cứ hoàn thành và báo cáo kỳ:** DK-A3 không được chọn ở P-CAO-01 nhưng vẫn thuộc K3; tín chỉ A chỉ cộng một lần, còn học phí các lần đăng ký không bị xóa chỉ vì một lần không được dùng tính tích lũy.

## 8. Những tình huống biên làm thay đổi kết quả lựa chọn

### 8.1. Lần học mới đang chờ chốt

A đã có điểm 7,0 ở K2; lần học cải thiện K3 chưa chốt. Nếu chính sách chỉ nhận kết quả đã chốt, K3 chưa phải ứng viên. Kết quả 7,0 có thể tiếp tục được chọn, nhưng phải chỉ rõ đợt tính chưa bao gồm kết quả chính thức của K3.

“Đang học cải thiện” không đồng nghĩa xóa điểm cũ ngay khi đăng ký.

### 8.2. Lần học sau không đạt

A có điểm 8,0 rồi học cải thiện được 3,0. Với chính sách lấy cao nhất, điểm đại diện có thể vẫn là 8,0. Với chính sách lấy gần nhất, điểm đại diện có thể là 3,0.

Tuy nhiên, việc A còn được công nhận hoàn thành hay không phải có quy tắc riêng. Nếu chính sách thu hồi căn cứ hoàn thành khi dùng kết quả mới thì áp dụng điều đó; nếu vẫn giữ căn cứ đạt trước thì ghi rõ. Không tự áp một quy tắc bảo lưu mà cơ sở đào tạo chưa quy định.

### 8.3. Phúc khảo làm đổi thứ tự cao nhất

A có hai lần chính thức lần lượt 6,0 và 7,0. Sau phúc khảo được duyệt, bản kết quả của lần đầu đổi thành 8,0. Theo chính sách cao nhất, lần đầu có thể trở thành nguồn được chọn khi tính lại theo dữ liệu mới.

Đây là thay đổi bản kết quả của lần học cũ, không phải một lần học mới. Với chính sách gần nhất theo kỳ học, việc nhập bản sửa hôm nay không làm lần học cũ trở thành gần nhất.

### 8.4. Hủy kết quả từng được chọn

Kết quả 8,0 từng là cao nhất nhưng sau đó bị hủy bởi quyết định có hiệu lực. Khi tính lại trong phạm vi quyết định, phải loại nó rồi chọn lại trong tập hợp còn hợp lệ. Nếu không còn kết quả đạt nào thì cả căn cứ tích lũy và các xét duyệt phụ thuộc có thể bị ảnh hưởng.

Không thay điểm 8,0 bằng 0 nếu quyết định chỉ nói hủy kết quả. Hủy và nhận điểm 0 là hai ý nghĩa khác nhau.

### 8.5. Đổi mã hoặc thay học phần trong chương trình

HP-A cũ và HP-A-MOI có tên gần nhau nhưng không mặc nhiên là cùng một nhóm chọn. Chỉ gộp khi có căn cứ tương đương/thay thế cho CT-01 và sinh viên đang xét.

Một kết quả có thể đáp ứng yêu cầu chương trình cũ nhưng không đáp ứng chương trình mới. Vì vậy, quyết định chọn cần lưu cả yêu cầu chương trình đích, không chỉ mã học phần đã học.

### 8.6. Công nhận, miễn học và thang đạt/không đạt

Một quyết định công nhận có thể cấp căn cứ hoàn thành nhưng không cung cấp điểm để tính trung bình. Học phần chỉ đánh giá đạt/không đạt cũng không tự có giá trị số.

Không tự gán điểm 10 hoặc 4,0 cho “đạt”. Phải xác định quyết định đó có tham gia tập ứng viên điểm hay chỉ tham gia công nhận tín chỉ. Đồng thời kiểm soát không cộng lặp tín chỉ giữa kết quả công nhận và lần học tại trường.

### 8.7. Quy chế mới và đợt xét đã chốt

Sinh viên đã được xét học vụ theo P-01. Sau đó P-02 có hiệu lực hoặc có điểm mới. Cần phân biệt:

- **Tái hiện lịch sử:** tính lại theo chính sách và dữ liệu đã dùng tại đợt chốt cũ.
- **Tính hiện tại:** dùng dữ liệu và chính sách có hiệu lực cho mục đích hiện tại.
- **Điều chỉnh quyết định cũ:** thực hiện theo thẩm quyền và phạm vi được phê duyệt.

Không âm thầm thay kết quả đợt cũ bằng một giá trị mới rồi coi như chưa từng có thay đổi.

## 9. Thông tin tối thiểu để giải thích một quyết định

Ví dụ một bản giải thích nghiệp vụ có thể có dạng:

| Thông tin | Giá trị minh họa |
|---|---|
| Sinh viên / chương trình | SV-01 / CT-01 |
| Mục đích | Điểm trung bình tích lũy cuối K3 |
| Yêu cầu chương trình | Hoàn thành học phần A, 3 tín chỉ |
| Chính sách | P-CAO-01, phiên bản 1 |
| Mốc dữ liệu | Đợt chốt cuối K3 |
| Nguồn được chọn | DK-A2, bản kết quả đang có hiệu lực |
| Giá trị dùng tính | 7,0 với trọng số 3 |
| Căn cứ hoàn thành | DK-A2 đạt; tín chỉ A chỉ được công nhận một lần |
| Không chọn DK-A1 | 4,0 thấp hơn kết quả được chọn |
| Không chọn DK-A3 | 6,0 thấp hơn kết quả được chọn |
| Kết quả xử lý | A đóng góp 21,0 điểm trọng số và 3 tín chỉ trong mẫu số |

Bản giải thích cần phân biệt **không đủ điều kiện tham gia** và **đủ điều kiện nhưng không được chọn**. DK-A3 trong ví dụ vẫn hợp lệ; việc không được chọn không biến nó thành đăng ký bị hủy.

Nếu toàn bộ kết quả đều chưa đạt, có thể vẫn chọn một điểm theo chính sách để tính trung bình, nhưng phần căn cứ hoàn thành phải thể hiện chưa đạt. Không dùng một nhãn “đã chọn” để suy ra đã tích lũy.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy MAX trên toàn bộ điểm thi của sinh viên | Nhập lần thi vào tập lần đăng ký, bỏ trọng số đánh giá; điểm đại diện không còn là điểm tổng kết học phần | Sai: lấy điểm thi 9 của DK-A2. Đúng: lấy kết quả chính thức 7,0 của DK-A2 sau quy tắc đánh giá |
| Cộng 3 tín chỉ cho mỗi lần học A | Nhầm khối lượng đăng ký với hoàn thành; học A ba lần thành 9 tín chỉ | Gom theo yêu cầu CT-01 và căn cứ đạt còn hiệu lực; A chỉ đóng góp 3 tín chỉ hoàn thành trong ví dụ |
| Áp phiên bản quy chế mới nhất cho mọi khóa | Không kiểm tra phạm vi và chuyển tiếp; quyết định cũ thay đổi sai căn cứ | Chọn bằng cơ sở đào tạo, chương trình, khóa, mục đích và điều khoản hiệu lực; nếu chồng lấn thì chờ xác minh, không tự chọn |
| Xóa điểm thấp sau khi đã chọn điểm cao | Coi nguồn không chọn là dữ liệu thừa; mất lịch sử học lại, học phí và giải trình | Giữ tất cả lần đăng ký; đánh dấu đủ điều kiện nhưng không chọn kèm lý do theo từng đợt |
| Sắp lần gần nhất theo ngày nhập hoặc ngày phúc khảo | Lẫn thời gian cập nhật với thứ tự học vụ; bản sửa của K1 lấn lần học K3 | Dùng mốc gần nhất mà quy chế định nghĩa, chẳng hạn thứ tự kỳ; bản sửa vẫn thuộc lần đăng ký K1 |
| Đổi bị hủy hoặc chưa chốt thành điểm 0 | Gộp trạng thái dữ liệu với kết quả học thuật; sai mẫu số và có thể cảnh báo nhầm | Loại khỏi ứng viên nếu chính sách yêu cầu và lưu lý do; chỉ dùng 0 khi đó là điểm chính thức hợp lệ theo quy chế |
| Sửa trực tiếp điểm trung bình sau phúc khảo | Không liên kết kết quả nguồn và đợt xét; mất khả năng tái hiện quyết định | Phê duyệt bản sửa cùng lần đăng ký, tính lại trong phạm vi được phép, lưu phiếu mới và giữ phiếu lịch sử |
| Tự đổi công nhận tín chỉ thành điểm 10 | Nhầm căn cứ hoàn thành với ứng viên điểm; nâng điểm trung bình không có căn cứ | Giữ quyết định công nhận trong luồng tín chỉ; chỉ đưa vào chỉ số khi có điểm và quy tắc quy đổi được duyệt |

## Checklist nghiệm thu

Các kiểm tra dưới đây tập trung vào tính nhất quán của kết quả chọn, chưa thay cho quy trình kiểm tra học vụ đầy đủ:

- [ ] Mỗi ứng viên truy được về đúng sinh viên và một lần đăng ký cụ thể.
- [ ] Mỗi lần đăng ký chỉ có một bản kết quả hiệu lực tại mốc xét; bản sửa không tạo thêm lần học.
- [ ] Các lần thi không xuất hiện như những lần đăng ký độc lập trong tập ứng viên.
- [ ] Mọi điểm so sánh dùng cùng thang hoặc có căn cứ quy đổi được phê duyệt.
- [ ] Phiếu xét ghi cơ sở đào tạo, chương trình theo khóa, phiên bản chính sách và căn cứ chuyển tiếp phù hợp.
- [ ] Khi quy tắc yêu cầu một đại diện, mỗi yêu cầu và mục đích chỉ có tối đa một nguồn được chọn, kể cả khi bằng điểm.
- [ ] Khi chỉ số tính nhiều lần học, phiếu lưu đủ tập đóng góp, không tự đổi thành chọn một lần.
- [ ] Đối chiếu tổng tín chỉ hoàn thành theo yêu cầu chương trình, không cộng lặp do học lại hoặc công nhận tín chỉ.
- [ ] Tử số điểm trọng số và mẫu số tín chỉ lấy từ cùng quy tắc; mọi loại trừ có lý do.
- [ ] Không có ứng viên thì phiếu ghi lý do, không tự sinh điểm 0 hoặc chia cho mẫu số 0.
- [ ] Ca phúc khảo xác nhận ngày sửa không làm đổi thứ tự học vụ khi quy chế nói gần nhất theo kỳ học.
- [ ] Khi nguồn điểm hoặc chính sách đổi, xác định được chỉ số và đợt xét cần xem lại; tái hiện phiếu cũ không ghi đè bằng dữ liệu hiện tại.

## Bài thực hành

Các bài sau độc lập, không gộp sinh viên, điểm hoặc quy chế giữa các bài. Tất cả dữ kiện và chính sách đều giả định; thứ tự từ tính trên hồ sơ cụ thể đến thiết kế nghiệm thu thay đổi lịch sử.

### Bài 1. Lọc ứng viên và tính lại sau bản sửa

Cơ sở đào tạo giả định X đang xét sinh viên SV-02 thuộc khóa X2, CT-02 phiên bản 1 tại cuối K4. Quy chế P-X-02 phiên bản 1 của X áp dụng cho khóa X2 và các kỳ K1–K4 trong tình huống này:

- Chỉ dùng kết quả học phần chính thức đã chốt và còn hiệu lực.
- Điểm trung bình tích lũy chọn kết quả cao nhất trong các lần học hợp lệ của cùng yêu cầu.
- Học phần đạt từ 5,0; một yêu cầu chỉ công nhận tín chỉ một lần khi có kết quả đạt còn hiệu lực.
- Dùng thang 10 và trọng số tín chỉ như bảng, không làm tròn trung gian.
- Bản sửa được duyệt thay thế bản trước của cùng lần đăng ký khi tính hiện tại.

| Học phần | Tín chỉ | Lần đăng ký | Kỳ | Dữ liệu |
|---|---:|---|---|---|
| C | 3 | DK-C1 | K1 | Bản cũ 4,0; bản sửa đã duyệt thành 6,5 |
| C | 3 | DK-C2 | K2 | 6,0, đã chốt |
| C | 3 | DK-C3 | K4 | Dự kiến 8,0 nhưng chưa chốt |
| D | 2 | DK-D1 | K2 | 7,0, đã chốt |
| D | 2 | DK-D2 | K3 | 9,0 từng đã chốt nhưng đã bị hủy bằng quyết định có hiệu lực |

Không có trường hợp chuyển đổi hoặc công nhận khác.

Hãy xác định:

1. Ứng viên nào được tham gia, bản nào bị loại và vì sao?
2. Nguồn được chọn cho C, D là gì?
3. Tổng tín chỉ tích lũy và điểm trung bình tích lũy là bao nhiêu?
4. Nếu xem lại đợt chốt lịch sử trước khi bản sửa của DK-C1 được phê duyệt, có được dùng ngay 6,5 không?

### Bài 2. Lần cải thiện gần nhất không đạt

Cơ sở X xét SV-03 thuộc khóa X3, CT-03 phiên bản 1 vào cuối K4. Theo P-X-GAN phiên bản 1 áp dụng cho khóa X3: điểm tích lũy lấy lần đăng ký chính thức hợp lệ gần nhất theo thứ tự kỳ, kể cả chưa đạt; căn cứ hoàn thành giữ khi có ít nhất một lần đạt còn hiệu lực. Điểm đạt từ 5,0, thang 10, trọng số tín chỉ, không làm tròn trung gian. Chỉ có học phần E, 2 tín chỉ:

| Lần đăng ký | Kỳ học | Điểm tổng kết chính thức | Hiệu lực |
|---|---|---:|---|
| DK-E1 | K2 | 8,0 | Còn hiệu lực |
| DK-E2 | K4 | 3,0 | Còn hiệu lực; đã được phép đăng ký cải thiện |

Yêu cầu: lập một dòng kết quả nêu nguồn điểm, điểm trung bình tích lũy, tín chỉ hoàn thành và căn cứ. Sau đó xử lý biến thể độc lập: DK-E2 bị hủy theo quyết định có hiệu lực trước mốc xét. Không thay hủy kết quả bằng điểm 0.

### Bài 3. Công nhận tín chỉ không có điểm số

Cơ sở Y xét SV-04 thuộc khóa Y2025, CT-Y phiên bản 1 tại DOT-Y2. Chính sách P-Y phiên bản 1 áp dụng cho khóa này: mỗi yêu cầu công nhận tín chỉ một lần; điểm tích lũy chỉ nhận kết quả số chính thức, chọn cao nhất cho mỗi yêu cầu; thang 10, đạt từ 5,0, trọng số theo tín chỉ đích đã duyệt, không làm tròn trung gian. Không có giới hạn dùng kết quả học tại trường sau công nhận trong tình huống này.

| Yêu cầu chương trình | Nguồn còn hiệu lực tại DOT-Y2 | Tham gia hoàn thành | Tham gia điểm trung bình |
|---|---|---|---|
| R-F, 3 tín chỉ | QD-CN-77 công nhận F-OLD 4 tín chỉ từ nơi khác, được duyệt đáp ứng R-F với 3 tín chỉ đích, không cấp điểm quy đổi | Có | Không |
| R-F, 3 tín chỉ | DK-F1 tại trường, học phần F-NEW thuộc R-F, kết quả 6,0 đã chốt; trọng số đích 3 tín chỉ | Có | Có |
| R-G, 2 tín chỉ | DK-G1 tại trường, kết quả 8,0 đã chốt; trọng số 2 tín chỉ | Có | Có |

Yêu cầu: lập bảng nguồn điểm theo từng yêu cầu, số tín chỉ hoàn thành và tử số/mẫu số tính điểm. Tính điểm trung bình tích lũy; giải thích vì sao không cộng thêm 4 tín chỉ của F-OLD hoặc đổi quyết định công nhận thành điểm 10.

### Bài 4. Thiết kế nghiệm thu cho bằng điểm và phúc khảo

Cơ sở Z có SV-05 thuộc khóa Z2026, CT-Z phiên bản 1. Chính sách P-Z1 phiên bản 1 áp dụng cho khóa Z2026: điểm tích lũy chọn cao nhất; nếu bằng nhau chọn lần có thứ tự kỳ học sớm hơn làm nguồn đại diện. Hoàn thành khi có ít nhất một kết quả đạt từ 5,0 còn hiệu lực. Chỉ có yêu cầu R-H, 3 tín chỉ, thang 10, trọng số 3.

- Tại đợt chốt DOT-Z2: DK-H1 ở K1 có bản v1 điểm 7,0; DK-H2 ở K2 có bản v1 điểm 7,0. Cả hai đã chốt và hợp lệ.
- Sau DOT-Z2: quyết định phúc khảo QD-66 có hiệu lực, sửa DK-H1 thành bản v2 điểm 6,0, thay bản v1 cho tính hiện tại; không tạo lần đăng ký mới.
- Tại đợt mới DOT-Z3, P-Z2 phiên bản 1 đã có hiệu lực nhưng ghi rõ chỉ áp dụng khóa Z2027; không có điều khoản chuyển tiếp sang Z2026. P-Z1 vẫn có hiệu lực cho Z2026.
- Chưa có quyết định cho phép điều chỉnh DOT-Z2. Tính lại hiện tại lần thứ hai dùng cùng bộ đầu vào và cùng mốc dữ liệu DOT-Z3.

Yêu cầu: lập bảng so sánh tái hiện DOT-Z2 với tính hiện tại DOT-Z3 gồm chính sách, bản nguồn được chọn, lý do, điểm và tín chỉ. Viết bốn tiêu chí Given–When–Then kiểm tra bằng điểm, phúc khảo, phạm vi quy chế và chạy lại cùng đầu vào; chỉ rõ dữ liệu nào không được ghi đè.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

- C có ứng viên DK-C1 bản sửa 6,5 và DK-C2 6,0. Không đưa bản cũ 4,0 thành một ứng viên thứ ba. DK-C3 chưa chốt nên không dùng 8,0 dự kiến.
- D chỉ còn DK-D1 7,0 trong tập hợp đủ điều kiện; DK-D2 bị loại do kết quả đã bị hủy.
- Chọn DK-C1 bản sửa cho C và DK-D1 cho D.
- C tích lũy 3 tín chỉ, D tích lũy 2 tín chỉ, tổng 5.
- Điểm trung bình tích lũy là `(6,5 × 3 + 7,0 × 2) / 5 = 33,5 / 5 = 6,7`.
- Không tự dùng 6,5 để tái hiện đợt cũ. Trước hết xác định đang tái hiện theo dữ liệu đã chốt hay đang điều chỉnh quyết định cũ; trường hợp điều chỉnh cần căn cứ và thẩm quyền tương ứng.

### Đáp án bài 2

| Biến thể | Nguồn điểm được chọn | Điểm tích lũy | Tín chỉ hoàn thành | Giải thích |
|---|---|---:|---:|---|
| Hai lần đều còn hiệu lực | DK-E2, điểm 3,0 | `(3,0 × 2) / 2 = 3,0` | 2 | P-X-GAN chọn K4 gần nhất dù chưa đạt; DK-E1 đạt và còn hiệu lực nên vẫn là căn cứ hoàn thành |
| DK-E2 đã bị hủy | DK-E1, điểm 8,0 | `(8,0 × 2) / 2 = 8,0` | 2 | DK-E2 không còn là ứng viên; chọn DK-E1 và lưu lý do loại DK-E2, không sinh điểm 0 |

Điểm dùng tính trung bình không chứng minh trực tiếp đã hoàn thành. Chính quy tắc hoàn thành riêng của P-X-GAN làm cho dòng đầu có 2 tín chỉ dù điểm đại diện là 3,0; không được suy rộng cách giữ căn cứ này sang trường khác.

### Đáp án bài 3

| Yêu cầu | Nguồn điểm | Tín chỉ hoàn thành | Điểm trọng số | Tín chỉ mẫu số |
|---|---|---:|---:|---:|
| R-F | DK-F1, 6,0 | 3 | 18,0 | 3 |
| R-G | DK-G1, 8,0 | 2 | 16,0 | 2 |
| Tổng | Hai kết quả số được chọn | 5 | 34,0 | 5 |

Điểm tích lũy là `34,0 / 5 = 6,8`. R-F có hai căn cứ hoàn thành nhưng chỉ một yêu cầu 3 tín chỉ; QD-CN-77 vẫn được lưu là căn cứ công nhận, không trở thành lần đăng ký hoặc ứng viên số. Bốn tín chỉ nơi học cũ là khối lượng nguồn, còn quyết định đã duyệt quy đổi về 3 tín chỉ đích. Gán điểm 10 sẽ tạo dữ liệu không được chính sách cấp và làm sai chỉ số.

### Đáp án bài 4

| Chế độ | Chính sách | Nguồn được chọn | Điểm tích lũy | Tín chỉ hoàn thành | Lý do |
|---|---|---|---:|---:|---|
| Tái hiện DOT-Z2 | P-Z1 phiên bản 1 | DK-H1 bản v1, 7,0 | 7,0 | 3 | Cả hai cùng 7,0 tại mốc cũ; K1 sớm hơn K2 |
| Tính hiện tại DOT-Z3 | P-Z1 phiên bản 1 | DK-H2 bản v1, 7,0 | 7,0 | 3 | DK-H1 bản v2 hiện chỉ 6,0; DK-H2 cao hơn; P-Z2 không áp dụng khóa Z2026 |

Mỗi dòng có 21,0 điểm trọng số và mẫu số 3. Kết quả số bằng nhau không có nghĩa nguồn và lý do bằng nhau. Bản v1 của DK-H1 phải được giữ để tái hiện DOT-Z2, còn bản v2 được dùng khi xác lập ứng viên hiện tại của cùng lần đăng ký.

| Mã | Given | When | Then |
|---|---|---|---|
| BT4-01 | Hai kết quả 7,0 trong dữ liệu đã chốt DOT-Z2 | Tái hiện DOT-Z2 | Chọn DK-H1 bản v1 theo quy tắc bằng điểm và giữ nguyên phiếu cũ |
| BT4-02 | QD-66 đã có hiệu lực trước mốc DOT-Z3 | Tính hiện tại | DK-H1 chỉ có bản v2 là ứng viên hiệu lực; chọn DK-H2, lưu liên kết QD-66 và đề xuất xem xét các quyết định phụ thuộc, không tự sửa DOT-Z2 |
| BT4-03 | SV-05 thuộc Z2026, P-Z2 chỉ dành Z2027 | Xác định chính sách DOT-Z3 | Dùng P-Z1 phiên bản 1, không lấy P-Z2 chỉ vì mới hơn |
| BT4-04 | Cùng sinh viên, mục đích, chính sách, mốc và dữ liệu DOT-Z3 | Chạy lại tính hiện tại | Vẫn chọn DK-H2, 3 tín chỉ, điểm 7,0; không tạo thêm lần học hoặc cộng thêm 3 tín chỉ |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một kết quả hợp lệ nhưng không được chọn vẫn phải giữ trong hồ sơ học tập?
2. Vì sao không nên dùng một trường “điểm học phần cuối cùng” làm nguồn chung cho mọi báo cáo?
3. Một lần đăng ký được chọn tính điểm trung bình có luôn tạo tín chỉ hoàn thành không?
4. Ngày phê duyệt phúc khảo có thể tự biến lần học K1 thành lần học gần nhất không?
5. Nếu không có ứng viên đủ điều kiện hoặc tổng trọng số bằng 0, hệ thống nên biểu diễn kết quả như thế nào?
6. Có căn cứ đạt học phần tiên quyết thì sinh viên đã chắc chắn được nhận vào lớp học phần tiếp theo chưa?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Phải giữ để giải thích và dùng đúng mục đích khác.** Không được chọn tích lũy chỉ là kết luận của một quy tắc tại một mốc xét; lần học vẫn có thể thuộc điểm học kỳ, học phí, thống kê học lại hoặc dữ liệu tái hiện lịch sử.
2. **Mỗi báo cáo có tập ứng viên và mục đích riêng.** Điểm học kỳ có thể dùng lần đăng ký trong kỳ, tích lũy dùng nguồn cao nhất, còn tín chỉ dựa trên căn cứ hoàn thành; một trường chung sẽ ghi đè khác biệt này.
3. **Không.** Chính sách có thể đưa một điểm chưa đạt vào trung bình. Phải kiểm tra riêng ngưỡng đạt, hiệu lực căn cứ và quy tắc công nhận của chương trình trước khi cấp tín chỉ.
4. **Không tự động.** Bản phúc khảo sửa kết quả của lần đăng ký K1; mốc gần nhất phải theo định nghĩa của quy chế, không theo ngày cập nhật dữ liệu.
5. **Ghi không có kết quả cho chỉ số điểm hoặc chưa xác định kèm lý do và không thực hiện phép chia cho 0.** Cần phân biệt thiếu dữ liệu, không tham gia chỉ số và chưa đạt; không tự tạo điểm 0 vì nó sẽ bị hiểu thành kết quả học thuật thật. Căn cứ công nhận tín chỉ không có điểm vẫn được xét riêng, không bị hủy chỉ vì chỉ số điểm không xác định.
6. **Chưa.** Căn cứ tiên quyết phải đúng chương trình theo khóa và còn hiệu lực; lớp vẫn có thể trùng lịch hoặc hết suất. Việc cấp suất cuối và chuyển danh sách chờ phải theo quy định riêng, không được bỏ qua chỉ vì điểm đã đạt.

</details>

## 12. Kết luận

Chọn kết quả giữa nhiều lần học là một quyết định học vụ theo quy chế, không phải phép lấy điểm lớn nhất trong hồ sơ. Chuỗi lập luận đúng là:

**Yêu cầu chương trình → phạm vi và phiên bản chính sách → kết quả chính thức từng lần đăng ký → tập đủ điều kiện → lựa chọn theo mục đích → tín chỉ và chỉ số đóng góp → dấu vết đợt xét.**

Khi phân biệt rõ học phần, lớp học phần, kỳ học, lần đăng ký và lần thi, cơ sở đào tạo mới tránh được tính trùng tín chỉ, chọn nhầm điểm và thay đổi lịch sử không có căn cứ. Một kết quả tốt phải vừa tính đúng, vừa trả lời được câu hỏi: **“Tại sao lần học này được dùng cho chỉ số này ở đợt xét này?”**

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu quy định về đánh giá kết quả học tập, học lại/cải thiện và công nhận kết quả học tập, cùng văn bản sửa đổi hoặc thay thế có hiệu lực đối với đối tượng thực tế. Tra theo số hiệu tại [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/); không coi các phương án giả lập trong bài là nội dung của Thông tư.
2. **European Commission, ECTS Users' Guide 2015**. Dùng đối chiếu cách mô tả tích lũy, chuyển đổi và công nhận tín chỉ, kết quả học tập và hồ sơ điểm; không lấy hướng dẫn ECTS làm quy tắc mặc định chọn điểm học lại của một trường Việt Nam. Tra tên tài liệu tại [European Education Area](https://education.ec.europa.eu/).
3. **1EdTech, Comprehensive Learner Record Standard (CLR)**. Dùng tham khảo cách biểu diễn thành tích học tập, đơn vị cấp và chứng cứ để thiết kế dấu vết bản ghi kết quả; chuẩn bản ghi không quyết định hộ cơ sở đào tạo phải lấy điểm cao nhất hay gần nhất. Tra mục Standards và CLR tại [1EdTech](https://www.1edtech.org/).

Khi triển khai, bộ căn cứ còn phải có quy chế học vụ và các quyết định công nhận/chuyển tiếp do chính cơ sở đào tạo ban hành, kèm phiên bản, phạm vi khóa và mốc hiệu lực. Không thay chúng bằng tài liệu tham khảo chung hoặc số liệu giả định của bài.
