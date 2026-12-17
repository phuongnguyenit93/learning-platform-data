# Kiểm tra điểm tích lũy và các điều kiện xếp loại

> **Trọng tâm bài học:** Tái lập được điểm trung bình tích lũy từ đúng tập kết quả, rồi giải thích riêng điều kiện tốt nghiệp và xếp loại sau điều chỉnh. **Nguyên tắc cốt lõi:** Mỗi phép chọn điểm, đếm tín chỉ và hạ loại phải gắn với chương trình của khóa, phiên bản chính sách và ảnh chụp dữ liệu đã chốt; điểm hiển thị không được thay thế căn cứ xét.

## Mục tiêu học tập

- Phân biệt tập đáp ứng chương trình, tập tính điểm và tập kiểm tra điều chỉnh xếp loại trên cùng hồ sơ.
- Tính tử số, mẫu số và điểm trung bình có trọng số, giải thích được mọi kết quả bị loại.
- Kiểm chứng đầu mút ngưỡng, cách làm tròn và tỷ lệ học lại theo chính sách cụ thể.
- Xử lý công nhận tín chỉ, nhiều lần thi và phúc khảo mà không cộng trùng tín chỉ hoặc sửa lịch sử.
- Thiết kế phiếu đối soát có căn cứ, trạng thái chưa thể kết luận và đường trình phê duyệt riêng.

## 1. Mục tiêu và phạm vi nghiệp vụ

Trong nghiệp vụ xét tốt nghiệp, một điểm trung bình tích lũy cao chưa đủ để kết luận sinh viên được tốt nghiệp hoặc được xếp loại tương ứng. Hệ thống phải xác định đúng các kết quả học tập được sử dụng, kiểm tra chương trình áp dụng cho khóa, rồi áp dụng những điều kiện có thể làm thay đổi xếp loại.

Bài học này thuộc miền **BUSINESS_DOMAIN_EDUCATION**, tập trung vào:

- Xác định tập học phần, tín chỉ và điểm được tính tại một thời điểm xét.
- Phân biệt tích lũy tín chỉ với tính điểm trung bình tích lũy.
- Xử lý học lại, nhiều lần thi, công nhận tín chỉ và phúc khảo.
- Tách xếp loại theo điểm khỏi xếp loại sau các điều kiện điều chỉnh.
- Lưu được căn cứ để phòng đào tạo giải thích, đối soát và tái lập kết quả.

Các ngưỡng, mã chính sách và số liệu trong bài là **giả định học tập của một cơ sở đào tạo hư cấu**. Chúng không đại diện cho quy định chung hoặc quy định hiện hành của bất kỳ trường nào. Khi phân tích hệ thống thực tế, phải thay bằng văn bản được cơ sở đào tạo xác nhận, đúng hệ đào tạo, khóa và phiên bản chính sách.

## 2. Ba kết luận phải được tách riêng

Một hồ sơ xét có ít nhất ba kết luận liên quan nhưng không đồng nhất:

| Kết luận | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Kết quả tích lũy | Sinh viên đã hoàn thành những yêu cầu nào, có bao nhiêu tín chỉ và điểm trung bình bao nhiêu? | Đủ 15 tín chỉ, điểm trung bình 3,50/4 |
| Điều kiện tốt nghiệp | Sinh viên đã thỏa mãn toàn bộ điều kiện để được trình xét chưa? | Đủ học phần nhưng minh chứng chuẩn đầu ra còn chờ xác minh |
| Xếp loại tốt nghiệp | Với chính sách áp dụng, mức xếp loại cuối cùng là gì? | Theo điểm là Giỏi, sau điều kiện học lại là Khá |

Không nên dùng một trường dữ liệu duy nhất như `graduationStatus = GOOD` để biểu diễn cả ba kết luận. “Giỏi” là một mức xếp loại, không phải trạng thái đủ điều kiện tốt nghiệp.

Kết quả tính tự động cũng cần phân biệt với quyết định đã được cấp có thẩm quyền phê duyệt. Một báo cáo tính toán có thể là dự kiến, đang chờ đối soát hoặc đã được dùng làm căn cứ cho một quyết định chính thức.

## 3. Đơn vị dữ liệu nào thực sự được tính?

### 3.1. Phân biệt các đối tượng học vụ

| Đối tượng | Ý nghĩa khi xét tích lũy |
|---|---|
| Học phần | Đơn vị yêu cầu trong chương trình, có số tín chỉ và các thuộc tính tính điểm |
| Lớp học phần | Một lần tổ chức giảng dạy học phần; nhiều lớp có thể cùng phục vụ một học phần |
| Kỳ học | Khoảng thời gian học vụ dùng để tổ chức, ghi nhận và xác định tiến độ |
| Lần đăng ký | Việc một sinh viên đăng ký một lớp học phần; học lại thường tạo một lần đăng ký khác |
| Lần thi | Một lần đánh giá thuộc một lần đăng ký; thi lại không mặc nhiên là đăng ký học lại |
| Phiên bản kết quả | Kết quả đã công bố hoặc được sửa hợp lệ, chẳng hạn sau phúc khảo |
| Quyết định công nhận tín chỉ | Căn cứ công nhận một phần yêu cầu chương trình, có thể có hoặc không có điểm quy đổi |

Ví dụ, sinh viên đăng ký học phần C102 ở kỳ 1, thi hai lần nhưng chưa đạt, rồi đăng ký một lớp C102 ở kỳ 3 và đạt. Dữ liệu có thể có hai lần đăng ký và ba lần thi. Không được suy ra sinh viên đã tích lũy ba lần số tín chỉ của C102.

Một điểm nhập cho lớp học phần cũng không tự động trở thành điểm tính tốt nghiệp. Phải truy được sinh viên, lần đăng ký, học phần, quyết định điểm cuối cùng và chương trình mà kết quả đó được dùng để đáp ứng.

### 3.2. Bốn tập dữ liệu không nhất thiết giống nhau

Nên phân biệt:

1. **Tập kết quả trên bảng điểm:** có thể chứa mọi lần học, thi, hủy và điều chỉnh.
2. **Tập đáp ứng chương trình:** những kết quả được phân bổ vào yêu cầu bắt buộc, tự chọn hoặc tương đương.
3. **Tập tính điểm trung bình:** những kết quả có điểm hợp lệ và được chính sách cho phép tham gia phép tính.
4. **Tập kiểm tra điều kiện điều chỉnh xếp loại:** chẳng hạn các học phần học lại nằm trong phạm vi chính sách.

Một học phần được công nhận theo dạng đạt/không đạt có thể nằm trong tập đáp ứng chương trình nhưng không nằm trong tập tính điểm. Một lần học không đạt có thể còn hiển thị trên bảng điểm nhưng bị loại khỏi phép tính điểm cuối cùng theo chính sách cụ thể.

Ngược lại, có cơ sở đào tạo quy định một số kết quả không đạt vẫn tham gia điểm trung bình. Người phân tích không được mặc định “không tích lũy tín chỉ” đồng nghĩa với “không tính điểm”.

## 4. Gắn việc tính toán với chương trình và phiên bản chính sách

### 4.1. Khóa ngữ cảnh xét

Trước khi tính, hồ sơ phải xác định được tối thiểu:

| Nhóm | Thông tin cần chốt |
|---|---|
| Cơ sở đào tạo | Đơn vị ban hành và áp dụng quy định |
| Đối tượng đào tạo | Hệ đào tạo, trình độ, ngành hoặc chương trình liên quan |
| Khóa và sinh viên | Khóa tuyển sinh, quyết định chuyển khóa/chuyển ngành nếu có |
| Chương trình áp dụng | Mã, phiên bản và quyết định gán chương trình cho sinh viên |
| Chính sách tính | Phiên bản quy tắc tích lũy, điểm trung bình và xếp loại |
| Đợt xét | Mã đợt, thời điểm chốt dữ liệu và phạm vi hồ sơ |
| Bằng chứng | Phiên bản điểm, quyết định công nhận, trạng thái phúc khảo và các xác nhận liên quan |

Không chọn chương trình chỉ bằng tên ngành hiện tại. Sinh viên cùng ngành nhưng thuộc hai khóa khác nhau có thể phải hoàn thành hai cấu trúc chương trình khác nhau. Trường hợp chuyển ngành hoặc bảo lưu phải có căn cứ xác định chương trình đang áp dụng.

### 4.2. Những câu hỏi phải có câu trả lời trong chính sách

- Tín chỉ nào được tính vào yêu cầu tốt nghiệp? Tín chỉ học ngoài chương trình được xử lý thế nào?
- Điểm trung bình dùng thang nào? Bảng chuyển đổi điểm thuộc phiên bản nào?
- Học phần không đạt, đạt/không đạt, được miễn hoặc được công nhận có tham gia tính điểm không?
- Khi có nhiều lần học, chọn điểm cao nhất, điểm lần sau, hay dùng cách khác?
- Quy tắc chọn điểm để tính trung bình có giống quy tắc xác định đã hoàn thành học phần không?
- Điều kiện học lại tính theo tín chỉ, số học phần, số lần đăng ký hay số lần thi?
- Mẫu số của tỷ lệ học lại là tín chỉ yêu cầu của chương trình hay một đại lượng khác?
- Ngưỡng xếp loại so sánh với điểm chưa làm tròn hay điểm đã làm tròn?
- Có điều kiện điều chỉnh xếp loại vì học lại, thời gian hoàn thành hoặc kỷ luật không?
- Nếu nhiều điều kiện cùng xuất hiện, điều chỉnh một lần hay nhiều lần? Mức thấp nhất là gì?
- Phúc khảo đang xử lý có ngăn chốt kết quả hay chỉ ngăn chốt phần bị ảnh hưởng?
- Quy định chuyển tiếp hoặc hồi tố được áp dụng theo tiêu chí nào?

Không điền giá trị mặc định để che việc thiếu quy tắc. Nếu chưa xác định được mẫu số tỷ lệ học lại, kết quả xếp loại phải thể hiện cần bổ sung căn cứ thay vì tự chọn một mẫu số thuận tiện.

### 4.3. Hiệu lực và thời điểm ghi nhận

Cần lưu cả thời điểm một quy định hoặc kết quả có hiệu lực và thời điểm hệ thống ghi nhận nó. Hai thời điểm có thể khác nhau.

Ví dụ, quyết định sửa điểm được ký sau ngày chốt đợt xét nhưng có hiệu lực đối với kết quả của kỳ trước. Việc đợt xét có phải mở lại hay không phải theo quy trình điều chỉnh của cơ sở đào tạo, không phải do hệ thống âm thầm thay số trong báo cáo cũ.

Mỗi lần tính phải lưu định danh phiên bản đã dùng. Đọc lại hồ sơ cũ bằng “chính sách mới nhất” có thể tạo ra một kết quả khác mà không ai giải thích được.

## 5. Lập tập tích lũy trước khi tính điểm

### 5.1. Đối chiếu yêu cầu chương trình

Đối với mỗi yêu cầu trong chương trình áp dụng, cần xác định:

- Học phần bắt buộc đã được đáp ứng bằng kết quả nào.
- Nhóm tự chọn đã đủ số tín chỉ và đúng nhóm hay chưa.
- Học phần thay thế hoặc tương đương có quyết định hợp lệ không.
- Một kết quả có đang bị dùng để đáp ứng hai yêu cầu theo cách không được phép không.
- Kết quả công nhận có đúng nội dung, mức tín chỉ và phạm vi chương trình được phê duyệt không.

Đủ tổng số tín chỉ chưa chắc đủ chương trình. Sinh viên có thể học thừa tự chọn nhưng còn thiếu học phần bắt buộc. Một bảng tổng hợp chỉ có `earnedCredits >= requiredCredits` sẽ bỏ sót trường hợp này.

Nếu được phép dùng một học phần đáp ứng nhiều yêu cầu, phải tách việc “đáp ứng yêu cầu” khỏi việc “cộng tín chỉ”: cách phân bổ có thể được phép nhưng không có nghĩa được cộng tín chỉ hai lần.

### 5.2. Xử lý học lại và nhiều lần thi

Cần thực hiện theo hai tầng:

1. **Trong một lần đăng ký:** xác định kết quả cuối cùng từ các lần thi, điểm thành phần và các quyết định điều chỉnh.
2. **Giữa các lần đăng ký của cùng học phần hoặc nhóm tương đương:** áp dụng quy tắc chọn kết quả cho mục đích tích lũy và tính điểm.

Không chọn điểm cao nhất bằng cách quét tất cả các lần thi nếu chính sách quy định dùng kết quả cuối cùng của lần đăng ký. Cũng không suy ra “đã học lại” chỉ từ việc có hai lần thi.

Một học phần học lại có thể đồng thời:

- Được tính tín chỉ tích lũy đúng một lần.
- Có một điểm được chọn để tính trung bình.
- Vẫn thuộc tập kiểm tra tỷ lệ học lại.

Việc điểm cũ không tham gia trung bình không tự động xóa lịch sử học lại.

### 5.3. Công nhận tín chỉ và phúc khảo

Đối với công nhận tín chỉ, nên lưu riêng:

- Quyết định công nhận và trạng thái hiệu lực.
- Học phần hoặc yêu cầu đích được đáp ứng.
- Tín chỉ được công nhận, không chỉ số tín chỉ ghi ở nơi học trước.
- Điểm quy đổi nếu có, thang điểm và quy tắc chuyển đổi.
- Cờ tham gia tính điểm trung bình.

Không có điểm quy đổi không có nghĩa điểm bằng 0. Nếu chính sách loại kết quả đạt/không đạt khỏi phép tính, phải loại khỏi cả tử số và mẫu số.

Đối với phúc khảo, cần biết kết quả nào đang có hiệu lực và hồ sơ nào chưa được giải quyết. Không dùng điểm đề nghị trong đơn phúc khảo như một điểm chính thức. Khi có kết quả phúc khảo được phê duyệt, tạo phiên bản tính mới và lưu liên hệ với phiên bản trước.

## 6. Tính điểm trung bình tích lũy đúng phạm vi

Giả sử chính sách đã xác định tập kết quả tính điểm là G. Với mỗi kết quả i:

- cᵢ là số tín chỉ được dùng làm trọng số.
- gᵢ là điểm đã quy về đúng thang áp dụng.
- Mỗi kết quả trong G đã qua quy tắc lựa chọn lần học và phiên bản điểm.

Khi chính sách dùng trung bình có trọng số theo tín chỉ:

```text
Tử số N = tổng(cᵢ × gᵢ), với i thuộc G
Mẫu số D = tổng(cᵢ), với i thuộc G
Điểm trung bình tích lũy = N / D, khi D > 0
```

Đây là mô hình tính cho trường hợp chính sách dùng công thức trên, không phải quy định cho mọi loại chương trình.

### 6.1. Không dùng sai mẫu số

Mẫu số không mặc nhiên là:

- Tổng tín chỉ yêu cầu tốt nghiệp.
- Tổng tín chỉ tích lũy.
- Tổng tín chỉ của mọi lần đăng ký.
- Tổng số học phần.

Các đại lượng này có thể khác D vì kết quả công nhận, học phần không tính điểm, lần học bị thay thế hoặc học phần ngoài phạm vi.

Nếu D bằng 0, kết quả phải là “không tính được theo tập dữ liệu hiện có”, không tự trả về 0,00 hay một mức xếp loại.

### 6.2. Làm tròn và so sánh ngưỡng

Tách ba quy tắc:

1. Độ chính xác khi lưu hoặc tính điểm.
2. Quy tắc làm tròn để hiển thị.
3. Giá trị dùng để so sánh ngưỡng xếp loại.

Ví dụ, chính sách giả định dùng điểm chưa làm tròn để so ngưỡng 3,20 và hiển thị hai chữ số thập phân. Một kết quả chính xác 3,195 có thể hiển thị 3,20 nhưng vẫn chưa đạt ngưỡng 3,20. Báo cáo phải giải thích được điều này.

Ngược lại, nếu chính sách yêu cầu dùng điểm đã làm tròn, phải thực hiện đúng cách làm tròn được quy định. Không để hai màn hình tự làm tròn khác nhau rồi cho hai kết luận khác nhau.

Với các ngưỡng cần so sánh chính xác, có thể kiểm tra trực tiếp N với ngưỡng nhân D, thay vì cắt bớt số lẻ của N/D rồi mới so sánh. Cách thực hiện vẫn phải tuân thủ độ chính xác và quy tắc số của chính sách.

## 7. Từ điểm trung bình đến xếp loại cuối cùng

Quy trình nghiệp vụ nên diễn đạt thành các bước có căn cứ riêng:

```mermaid
flowchart TD
    A["Chốt chương trình, chính sách và ảnh chụp dữ liệu"] --> B["Chọn kết quả hợp lệ theo từng mục đích"]
    B --> C{"Đủ căn cứ tính và xét?"}
    C -->|Không| H["Ghi thiếu dữ liệu hoặc xung đột; chờ xác minh"]
    C -->|Có| D["Tính tín chỉ, tử số, mẫu số và điểm"]
    D --> E{"Đạt mọi điều kiện tốt nghiệp?"}
    E -->|Không| I["Lập phiếu chưa đủ điều kiện; không chốt xếp loại"]
    E -->|Có| F["Xác định xếp loại theo điểm và điều chỉnh"]
    F --> G["Đối soát phiếu có căn cứ và trình phê duyệt"]
    H -->|Có dữ liệu hợp lệ mới| A
```

Nếu có bước chưa đủ dữ liệu, có thể tính một số chỉ tiêu dự kiến để phục vụ đối soát, nhưng không được biến kết quả dự kiến thành xếp loại chính thức.

### 7.1. Bảng xếp loại theo điểm

Bảng phải quy định rõ đầu mút:

| Khoảng điểm giả định trên thang 4 | Mức theo điểm |
|---|---|
| 3,60 ≤ điểm ≤ 4,00 | Xuất sắc |
| 3,20 ≤ điểm < 3,60 | Giỏi |
| 2,50 ≤ điểm < 3,20 | Khá |
| 2,00 ≤ điểm < 2,50 | Trung bình |
| Dưới 2,00 | Không đạt ngưỡng điểm tốt nghiệp của ví dụ |

Đây chỉ là bảng của ví dụ học tập. Không suy rộng các tên mức hoặc ngưỡng này sang trường khác.

Điểm ngoài miền hợp lệ như 4,10/4 phải được coi là lỗi dữ liệu hoặc lỗi quy đổi, không phải một trường hợp xuất sắc hơn.

### 7.2. Điều kiện điều chỉnh

Một quy tắc điều chỉnh phải nói rõ:

- Điều kiện kích hoạt và phạm vi dữ liệu.
- Mức xếp loại nào chịu tác động.
- Hạ một mức, giới hạn mức cao nhất hay dùng phương thức khác.
- Cách kết hợp nếu nhiều điều kiện cùng đúng.
- Điều gì xảy ra khi thiếu dữ liệu cần để đánh giá.

Ví dụ giả định: chỉ hai mức Xuất sắc và Giỏi bị hạ một mức nếu tỷ lệ tín chỉ học lại vượt 15%; một hồ sơ chỉ bị hạ một lần theo quy tắc này. Hệ thống phải lưu được mức ban đầu, tỷ lệ thực tế, ngưỡng so sánh và mức sau điều chỉnh.

Không được tự bổ sung điều kiện kỷ luật hoặc thời gian hoàn thành vào thuật toán nếu phiên bản chính sách không quy định. Ngược lại, nếu có điều kiện đó nhưng chưa có xác nhận, không được xem “chưa thấy dữ liệu” là “không vi phạm”.

## 8. Sản phẩm mẫu: hồ sơ đủ tín chỉ nhưng bị điều chỉnh xếp loại

### 8.1. Ngữ cảnh và chính sách giả định

Cơ sở hư cấu EDU-A xét sinh viên SV023, khóa K2023, theo:

- Chương trình thu gọn dùng riêng cho bài tập: CT-K2023-v2.
- Chính sách xét: GRAD-K2023-v3.
- Đợt xét: DOT-01; ảnh chụp dữ liệu có mã SNAP-023-01.
- Chương trình gồm đúng năm học phần dưới đây, tổng cộng 15 tín chỉ, đều là bắt buộc.
- Mọi điều kiện ngoài điểm và học phần trong ví dụ đã được xác nhận đạt.
- Điểm của từng dòng là điểm cuối cùng đã quy đổi hợp lệ sang thang 4.

GRAD-K2023-v3 quy định cho bài tập:

1. Điểm từ 2,00 trở lên được coi là đạt học phần.
2. Khi đăng ký học lại, dùng điểm của lần đăng ký hoàn tất sau cùng để tính điểm trung bình; các lần trước không tham gia phép tính.
3. Tín chỉ của một học phần được tích lũy tối đa một lần.
4. Công nhận tín chỉ dạng đạt/không đạt được đáp ứng yêu cầu chương trình nhưng không tham gia tính điểm.
5. Ngưỡng điểm tốt nghiệp là 2,00; xếp loại theo bảng ở mục 7.1, so sánh bằng điểm chưa làm tròn.
6. Tỷ lệ học lại bằng tín chỉ của các học phần trong chương trình đã có đăng ký học lại chia cho 15 tín chỉ yêu cầu. Mỗi học phần chỉ xuất hiện một lần ở tử số này.
7. Chỉ các mức Xuất sắc và Giỏi bị hạ một mức nếu tỷ lệ trên **lớn hơn 15%**. Không có điều kiện hạ loại khác trong bài tập.

Đây là chương trình thu gọn để kiểm tra phép tính, không phải mô hình số tín chỉ của một văn bằng thực tế.

### 8.2. Dữ liệu nguồn

| Học phần | Tín chỉ | Lần đăng ký/kết quả | Căn cứ chọn |
|---|---:|---|---|
| C101 | 3 | DK101-1: 3,00 | Kết quả đạt, đã chốt |
| C102 | 3 | DK102-1: 0,00; DK102-2: 3,50 | DK102-2 là lần học lại hoàn tất sau cùng |
| C201 | 4 | DK201-1: 3,50 | Kết quả đạt, đã chốt |
| C202 | 2 | CN202-1: công nhận dạng đạt | Quyết định công nhận có hiệu lực, không có điểm quy đổi |
| CAP301 | 3 | DK301-1: 4,00 | Kết quả đạt, đã chốt |

Giả sử DK102-1 có hai lần thi. Điều này không làm tử số tín chỉ học lại thành 6 hoặc 9. Theo chính sách bài tập, học phần C102 đã có đăng ký học lại và đóng góp đúng 3 tín chỉ vào tử số tỷ lệ.

Không có đơn phúc khảo đang xử lý tại SNAP-023-01.

### 8.3. Tính tín chỉ và điểm

Năm yêu cầu bắt buộc đều được đáp ứng:

```text
Tín chỉ tích lũy = 3 + 3 + 4 + 2 + 3 = 15
Tín chỉ yêu cầu = 15
```

Tập tính điểm không bao gồm DK102-1 và CN202-1:

| Kết quả được tính | Tín chỉ | Điểm | Tích số |
|---|---:|---:|---:|
| DK101-1 | 3 | 3,00 | 9,00 |
| DK102-2 | 3 | 3,50 | 10,50 |
| DK201-1 | 4 | 3,50 | 14,00 |
| DK301-1 | 3 | 4,00 | 12,00 |
| Tổng | 13 | | 45,50 |

```text
Điểm trung bình = 45,50 / 13 = 3,50
Xếp loại theo điểm = Giỏi
```

C202 không có điểm quy đổi và bị loại khỏi cả tử số lẫn mẫu số. Nếu coi điểm công nhận là 0 và chia cho 15 thì kết quả sai thành 3,0333… Nếu cộng thêm lần đăng ký không đạt DK102-1 vào mẫu số thì kết quả sai thành 45,50/16 = 2,84375.

### 8.4. Kiểm tra điều kiện điều chỉnh

```text
Tín chỉ học lại trong phạm vi = 3
Tỷ lệ học lại = 3 / 15 = 20%
20% > 15% → kích hoạt điều kiện hạ một mức
Xếp loại theo điểm: Giỏi
Xếp loại sau điều chỉnh: Khá
```

Kết luận của hồ sơ giả định:

- Đã đáp ứng cả năm học phần và đủ 15 tín chỉ.
- Điểm trung bình 3,50/4, đạt ngưỡng điểm.
- Các điều kiện khác đã có xác nhận đạt theo dữ kiện bài tập.
- Xếp loại dự kiến trình phê duyệt là **Khá**, không phải Giỏi.
- Quyết định phê duyệt chính thức là một bước riêng, chưa được suy ra chỉ từ phép tính.

### 8.5. Nếu xuất hiện phúc khảo sau khi đã tính

Giả sử trước khi phê duyệt, sinh viên có đơn phúc khảo hợp lệ đối với DK102-2:

- Khi chưa có kết luận: giữ 3,50 là điểm đang có hiệu lực để hiển thị kết quả hiện tại, nhưng đánh dấu hồ sơ chờ xử lý theo quy tắc chốt của đợt xét.
- Không thay điểm bằng mức 4,00 mà sinh viên đề nghị.
- Khi quyết định phúc khảo chính thức nâng điểm lên 4,00: tạo SNAP-023-02, không ghi đè SNAP-023-01.

Theo dữ liệu mới:

```text
Tử số mới = 45,50 + 3 × (4,00 − 3,50) = 47,00
Mẫu số = 13
Điểm trung bình mới = 47,00 / 13 = 3,615384…
Xếp loại theo điểm mới = Xuất sắc
Tỷ lệ học lại vẫn là 20%
Xếp loại sau điều chỉnh mới = Giỏi
```

Điểm cao hơn không xóa lịch sử đăng ký học lại. Kết quả phúc khảo làm thay đổi căn cứ điểm, không làm thay đổi định nghĩa tử số tỷ lệ học lại.

### 8.6. Phiếu đối soát đầu ra và căn cứ thiết kế

Phiếu hoàn chỉnh sau đối soát SNAP-023-01, trước phê duyệt chính thức:

| Trường | Giá trị của hồ sơ SV023 |
|---|---|
| Cơ sở / khóa / chương trình | EDU-A / K2023 / CT-K2023-v2 |
| Đợt / ảnh chụp / chính sách | DOT-01 / SNAP-023-01 / GRAD-K2023-v3 |
| Yêu cầu học phần | C101, C102, C201, C202, CAP301: đều đã đáp ứng; không phân bổ trùng |
| Tín chỉ đáp ứng / yêu cầu | 15 / 15; không có học phần bắt buộc còn thiếu |
| Kết quả tham gia điểm | DK101-1, DK102-2, DK201-1, DK301-1 |
| Kết quả loại khỏi điểm | DK102-1 được thay bởi DK102-2; CN202-1 chỉ công nhận tín chỉ, không có điểm quy đổi |
| Tử số / mẫu số / điểm | 45,50 / 13 / 3,50; hiển thị 3,50 |
| Điều kiện ngoài điểm | Đã xác nhận đạt theo dữ kiện của tình huống |
| Xếp loại theo điểm | Giỏi |
| Căn cứ điều chỉnh | 3/15 = 20%, lớn hơn 15%; quy tắc hạ một mức áp dụng cho Giỏi |
| Xếp loại sau điều chỉnh | Khá, dự kiến trình phê duyệt |
| Trạng thái xử lý | Đã đối soát, chờ phê duyệt; chưa có quyết định tốt nghiệp chính thức |

Ba lựa chọn thiết kế cần bảo vệ khi nghiệm thu:

1. **Tách tín chỉ đáp ứng và mẫu số điểm:** giữ CN202-1 trong 15 tín chỉ đáp ứng nhưng không trong 13 tín chỉ tính điểm, vì công nhận không có điểm quy đổi không phải là điểm 0. Nhờ đó người kiểm tra truy lại được cả hai tổng.
2. **Lưu xếp loại trước và sau điều chỉnh:** giữ Giỏi cùng quy tắc dẫn đến Khá, thay vì chỉ ghi Khá. Điều này phân biệt sai số tính điểm với tác động hợp lệ của chính sách học lại.
3. **Khóa ảnh chụp và trạng thái quyết định:** phiếu gắn SNAP-023-01 và chỉ là dự kiến, vì phúc khảo ở mục 8.5 có thể tạo SNAP-023-02. Không dùng kết quả mới để âm thầm sửa căn cứ của lần đối soát cũ.

Tiêu chí chấp nhận đầu-cuối: **Given** đúng CT-K2023-v2, GRAD-K2023-v3 và toàn bộ dữ liệu SNAP-023-01; **When** cán bộ đối soát yêu cầu tính lại; **Then** hệ thống trả đúng phiếu trên, cho phép mở từng kết quả nguồn và không tự tạo quyết định tốt nghiệp. Với nhánh phúc khảo chưa giải quyết, phiếu vẫn giữ điểm hiện hành nhưng chuyển sang chờ xử lý theo quy tắc chốt; khi quyết định mới có hiệu lực, tạo phiếu cho SNAP-023-02 với 47/13, mức theo điểm Xuất sắc và sau điều chỉnh Giỏi.

## 9. Biểu diễn kết quả để giải thích được cho người học

### 9.1. Nội dung của một phiếu kết quả

Một phiếu đối soát nên hiển thị hoặc truy xuất được:

| Nội dung | Ý nghĩa |
|---|---|
| Mã sinh viên, chương trình áp dụng | Xác định đúng đối tượng và yêu cầu |
| Đợt xét, thời điểm chốt, mã ảnh chụp | Xác định bộ dữ liệu được sử dụng |
| Phiên bản chính sách | Giải thích vì sao dùng quy tắc đó |
| Tín chỉ yêu cầu/đã đáp ứng/còn thiếu | Thể hiện tiến độ, kèm phân rã theo yêu cầu |
| Tập tính điểm và tập bị loại | Cho phép kiểm tra từng kết quả, kèm lý do |
| Tử số, mẫu số, điểm chưa làm tròn và điểm hiển thị | Tái lập phép tính |
| Xếp loại theo điểm | Kết quả trước điều kiện điều chỉnh |
| Chỉ số và căn cứ điều chỉnh | Ví dụ 3/15 tín chỉ học lại, vượt ngưỡng 15% |
| Xếp loại sau điều chỉnh | Kết quả dự kiến hoặc đã được phê duyệt |
| Điều kiện chưa hoàn thành/chưa xác nhận | Phân biệt không đạt với chưa đủ dữ liệu |
| Người kiểm tra, người phê duyệt, quyết định liên quan | Theo dõi trách nhiệm và tính chính thức |

Mỗi dòng học phần nên có lý do rõ ràng như “loại khỏi trung bình vì được thay bằng DK102-2” hoặc “công nhận dạng đạt, chỉ tính tín chỉ”. Không chỉ gắn nhãn chung chung “không tính”.

### 9.2. Phân biệt ba trạng thái đánh giá

- **Đạt:** có đủ dữ liệu hợp lệ và điều kiện được thỏa mãn.
- **Không đạt:** có đủ dữ liệu hợp lệ để kết luận điều kiện chưa được thỏa mãn.
- **Chưa thể kết luận:** còn thiếu dữ liệu, có xung đột hoặc có hồ sơ đang xử lý.

Ví dụ, quyết định công nhận C202 bị thu hồi chính thức và không có kết quả thay thế thì sinh viên còn 13/15 tín chỉ, chưa đủ chương trình. Nhưng nếu chỉ chưa nhận được xác nhận quyết định còn hiệu lực hay không, cần trạng thái chờ xác minh, không tự kết luận bị thu hồi.

Một kết quả đủ điểm nhưng chờ xác nhận điều kiện khác có thể hiển thị xếp loại theo điểm để đối soát, song phải ghi rõ chưa phải xếp loại tốt nghiệp chính thức.

## 10. Các tình huống biên phải kiểm chứng

Bảng sau tiếp tục dùng chính sách giả định; mỗi dòng độc lập nếu không nói khác.

| Tình huống | Kết quả cần kiểm chứng |
|---|---|
| Điểm chính xác bằng 3,20 | Thuộc mức Giỏi trước điều chỉnh |
| Điểm chính xác bằng 3,60 | Thuộc mức Xuất sắc trước điều chỉnh |
| Điểm chính xác 3,195, hiển thị 3,20 | Vẫn dưới ngưỡng Giỏi vì dùng điểm chưa làm tròn |
| Tỷ lệ học lại đúng 15% | Không kích hoạt điều kiện “lớn hơn 15%” |
| Tỷ lệ học lại 20%, điểm thuộc Giỏi | Hạ đúng một mức thành Khá |
| Tỷ lệ học lại 20%, điểm thuộc Khá | Không tự hạ thêm vì quy tắc chỉ áp dụng cho Xuất sắc và Giỏi |
| Một học phần thi nhiều lần trong một đăng ký | Không tự coi là có đăng ký học lại |
| Hai đăng ký của cùng học phần | Tín chỉ tích lũy không được cộng trùng; chọn điểm theo chính sách |
| Điểm học lại sau cùng thấp hơn điểm cũ nhưng vẫn đạt | Dùng điểm sau cùng theo chính sách ví dụ, không tự chọn điểm cao nhất |
| Kết quả công nhận không có điểm quy đổi | Tính tín chỉ nếu hợp lệ, loại khỏi cả tử và mẫu tính điểm |
| Quyết định công nhận bị thu hồi chính thức | Tính lại yêu cầu bị ảnh hưởng; không giữ tín chỉ theo ảnh chụp mới |
| Tổng tín chỉ đủ nhưng thiếu một học phần bắt buộc | Chưa đủ yêu cầu chương trình |
| Một kết quả được gán vào hai yêu cầu không được phép | Phát hiện phân bổ sai; không chốt kết quả |
| Phúc khảo chưa có quyết định | Không dùng điểm đề nghị; giữ trạng thái chờ theo quy tắc chốt |
| Mẫu số tính điểm bằng 0 | Không tính được, không trả điểm trung bình bằng 0 |
| Điểm ngoài miền thang điểm | Báo lỗi dữ liệu/quy đổi trước khi xếp loại |
| Cùng hồ sơ nhưng dùng chương trình của khóa khác | Bị chặn hoặc yêu cầu chọn đúng quyết định áp dụng |
| Điểm được sửa sau khi có quyết định tốt nghiệp | Tạo hồ sơ điều chỉnh có căn cứ, không âm thầm sửa quyết định cũ |

Ngoài kiểm tra số học, phải kiểm chứng khả năng tái lập: cùng ảnh chụp dữ liệu và cùng phiên bản chính sách phải cho cùng tập kết quả được chọn, cùng chỉ số và cùng lý do kết luận.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cộng mọi lần đăng ký của C102 vào tín chỉ và mẫu số điểm | Nhầm lịch sử đăng ký với tập được lựa chọn, làm tăng tín chỉ và kéo lệch điểm | Chọn kết quả theo GRAD-K2023-v3; chỉ DK102-2 tham gia điểm, C102 đáp ứng 3 tín chỉ đúng một lần |
| Gán điểm 0 cho CN202-1 vì không có điểm quy đổi | Nhầm thiếu điểm với kết quả không đạt; 45,50/15 sai thay cho 45,50/13 | Dùng cờ tính điểm và căn cứ công nhận; loại CN202-1 khỏi cả tử lẫn mẫu nhưng vẫn tính tín chỉ hợp lệ |
| Dùng 3,20 hiển thị để xếp Giỏi khi điểm chính xác là 3,195 | Trộn làm tròn hiển thị với phép so ngưỡng; sinh viên được xếp sai mức | Lưu giá trị chính xác và quy tắc so sánh; theo ví dụ phải so 3,195 với 3,20 trước khi hiển thị |
| Đếm hai lần thi của DK102-1 thành hai lượt học lại | Nhầm lần thi với lần đăng ký, khiến tỷ lệ học lại tăng sai | Truy quan hệ lần thi → lần đăng ký → học phần; theo chính sách này C102 đóng góp đúng 3 tín chỉ vào tử số học lại |
| Chỉ kiểm tra tổng đủ 15 tín chỉ mà không kiểm tra từng yêu cầu | Tín chỉ tự chọn thừa có thể che thiếu học phần bắt buộc | Lập bảng đáp ứng CT-K2023-v2 theo từng yêu cầu trước khi kết luận, chặn phân bổ trùng không được phép |
| Ghi “Khá” như quyết định đã duyệt ngay sau phép tính | Đồng nhất kết quả máy tính với thẩm quyền quyết định; khó xử lý phúc khảo | Tách xếp loại theo điểm, sau điều chỉnh và trạng thái phê duyệt; chỉ gắn quyết định khi có căn cứ chính thức |

## Bài thực hành

Các bài dưới đây **độc lập**, dữ kiện chỉ thuộc cơ sở hư cấu EDU-A và phiên bản ghi trong từng bài. Không mang kết quả bài trước sang bài sau; các phép tính đều dùng điểm chính xác chưa làm tròn để so ngưỡng.

### Bài 1. Tách tín chỉ đáp ứng khỏi tín chỉ tính điểm

CT-B1-v1 yêu cầu đúng ba học phần: A (3 tín chỉ), B (2), C (1). GRAD-B1-v1 quy định A có điểm 3,00, B có điểm 4,00; C được công nhận hợp lệ dạng đạt, không có điểm quy đổi và không tính điểm. Cả ba yêu cầu và mọi điều kiện khác đã đạt, không có điều chỉnh xếp loại. Dùng bảng ngưỡng ở mục 7.1. **Đầu ra:** bảng tập tính điểm, tổng tín chỉ đáp ứng, N, D, điểm chính xác và mức theo điểm; giải thích vì sao mẫu số khác tổng tín chỉ.

### Bài 2. Kiểm chứng hai ranh giới dễ sai

GRAD-B2-v1 dùng bảng ngưỡng mục 7.1, chỉ hạ Xuất sắc hoặc Giỏi một mức khi tỷ lệ học lại **lớn hơn 15%**, không có quy tắc hạ loại khác. Điểm hiển thị làm tròn gần nhất đến hai chữ số thập phân, đúng nửa thì làm tròn lên; phép so ngưỡng vẫn dùng điểm chính xác. Mọi điều kiện tốt nghiệp khác đã đạt. Hai hồ sơ độc lập: H1 có N=63,90, D=20, tín chỉ học lại/yêu cầu=3/20; H2 có N=64,00, D=20, tỷ lệ=4/20. **Đầu ra:** với mỗi hồ sơ, điểm chính xác, điểm hiển thị hai chữ số, mức trước/sau điều chỉnh và lý do xét từng đầu mút. Đưa ra ít nhất một điều kiện chấp nhận bảo vệ chống dùng điểm hiển thị sai mục đích.

### Bài 3. Phân biệt thi lại với đăng ký học lại

CT-B3-v1 yêu cầu X (4 tín chỉ) và Y (6). GRAD-B3-v1 chọn kết quả của lần đăng ký hoàn tất sau cùng, chỉ đếm tín chỉ mỗi học phần có đăng ký học lại một lần ở tử số, chia cho 10 tín chỉ yêu cầu; dùng ngưỡng mục 7.1. Chỉ Xuất sắc hoặc Giỏi bị hạ một mức nếu tỷ lệ này lớn hơn 15%, không có điều chỉnh khác. X có DK-X1 với hai lần thi, điểm chính thức 2,00, rồi DK-X2 học lại với điểm chính thức 3,00. Y có DK-Y1, hai lần thi nhưng không đăng ký mới, điểm chính thức 4,00. Mọi kết quả đã chốt, học phần đều đạt và các điều kiện khác đủ. **Đầu ra:** chọn tập điểm, tính N/D, tín chỉ đáp ứng, tỷ lệ học lại và xếp loại trước/sau điều chỉnh; chỉ ra vì sao số lần thi của Y không đổi tử số tỷ lệ.

### Bài 4. Thiết kế hồ sơ phúc khảo không xóa lịch sử

CT-B4-v1 yêu cầu M và N, mỗi học phần 3 tín chỉ. GRAD-B4-v1 không có học lại, dùng bảng ngưỡng mục 7.1; mọi điều kiện khác đã đạt, nhưng hồ sơ phải chờ khi có phúc khảo chưa kết luận. Ảnh chụp S1 có M=3,00, N=3,00; đơn đề nghị nâng N lên 4,00 đang xử lý. Sau đó có quyết định hợp lệ chỉ nâng N lên 3,50, tạo S2. **Đầu ra:** hai phiếu S1/S2 gồm N, D, điểm, mức theo điểm, trạng thái xử lý và căn cứ; ba tiêu chí Given–When–Then cho lúc chờ, lúc có quyết định và lúc xem lại S1. Không coi kết quả tính S2 là quyết định tốt nghiệp đã duyệt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Tập tính điểm gồm A và B: 3×3,00 + 2×4,00 = 17,00, D=5 nên điểm 3,40, mức Giỏi. Tín chỉ đáp ứng là 3+2+1=6; C đáp ứng yêu cầu nhờ công nhận hợp lệ nhưng không có điểm quy đổi, nên không đóng góp vào cả N lẫn D. Không được chia 17 cho 6.
2. H1: 63,90/20=3,195, hiển thị 3,20 nhưng mức theo điểm là Khá; 3/20=15% không lớn hơn 15%, không hạ loại. H2: 64/20=3,20, mức Giỏi; 4/20=20% kích hoạt hạ một mức thành Khá. Tiêu chí: Given H1 và chính sách so điểm chưa làm tròn, When hiển thị 3,20, Then mức theo điểm vẫn là Khá và giữ 3,195 làm căn cứ. Hai hồ sơ cùng mức cuối nhưng có lý do khác nhau.
3. Chọn DK-X2 và DK-Y1, không chọn DK-X1. N=4×3,00+6×4,00=36, D=10, điểm=3,60; tín chỉ đáp ứng=10. Chỉ X có đăng ký học lại nên tỷ lệ=4/10=40%; mức theo điểm Xuất sắc bị hạ một mức thành Giỏi. Y có hai lần thi trong cùng đăng ký, không thỏa định nghĩa học lại của GRAD-B3-v1, nên không cộng 6 tín chỉ của Y vào tử số.
4. Phiếu S1: N=18, D=6, điểm=3,00, mức theo điểm Khá, trạng thái chờ phúc khảo; không dùng mức 4,00 đề nghị. Phiếu S2: N=3×3,00+3×3,50=19,50, D=6, điểm=3,25, mức Giỏi, đủ căn cứ trình xét nhưng chưa có phê duyệt. Ba tiêu chí: (a) Given đơn chưa kết luận, When tính trên S1, Then giữ N=3,00 và chờ; (b) Given quyết định nâng N lên 3,50, When tạo S2, Then dùng 3,50 cùng mã quyết định, không dùng 4,00; (c) Given S2 đã tạo, When mở S1, Then vẫn thấy N=3,00, điểm 3,00 và lý do chờ của S1, không trả dữ liệu S2 thay thế. Cách lưu này giữ được căn cứ của mỗi lần đối soát.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Dùng đúng dữ liệu và chính sách của SNAP-023-01 ở mục 8, trả lời:

1. Vì sao sinh viên có 15 tín chỉ tích lũy nhưng mẫu số tính điểm chỉ là 13?
2. Nếu một báo cáo cho điểm 2,84375, báo cáo có khả năng đã xử lý sai dữ liệu nào?
3. Vì sao xếp loại cuối cùng trong hồ sơ dự kiến là Khá?
4. Nếu DK102-1 có thêm một lần thi nữa nhưng không có đăng ký học mới, tỷ lệ học lại có tăng không?
5. Nếu C202 chỉ là đề nghị công nhận chưa được phê duyệt, có được kết luận đủ 15 tín chỉ không?
6. Nếu chỉ biết “phải hạ loại khi học lại nhiều” mà chưa biết cách xác định mẫu số, hệ thống có được tự dùng 15 không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Hai tín chỉ C202 đáp ứng chương trình theo quyết định công nhận, nhưng chính sách loại kết quả này khỏi tính điểm.
2. Báo cáo có thể đã cộng cả DK102-1 vào mẫu số, làm mẫu số thành 16 thay vì 13.
3. Điểm 3,50 thuộc Giỏi; tỷ lệ học lại 3/15 = 20% vượt 15%, nên Giỏi bị hạ một mức thành Khá.
4. Không. Chính sách đang đếm tín chỉ học phần có đăng ký học lại, không đếm số lần thi.
5. Không. Chưa có căn cứ công nhận hợp lệ thì không được cộng hai tín chỉ đó như đã tích lũy.
6. Không. Phải làm rõ quy tắc trong phiên bản chính sách áp dụng và thể hiện chưa thể kết luận phần xếp loại bị ảnh hưởng.

</details>

## 12. Những điểm cần chốt khi bàn giao yêu cầu

Một yêu cầu nghiệp vụ về điểm tích lũy và xếp loại chỉ đủ rõ khi trả lời được:

- Hồ sơ này thuộc chương trình và chính sách nào, vì sao chúng được áp dụng?
- Mỗi yêu cầu chương trình được đáp ứng bằng kết quả hoặc quyết định nào?
- Tập tính điểm gồm gì, loại gì và chọn lần học theo quy tắc nào?
- Tử số, mẫu số, thang điểm và cách xử lý làm tròn có tái lập được không?
- Học lại và nhiều lần thi đã được phân biệt đúng chưa?
- Công nhận tín chỉ và phúc khảo có trạng thái, căn cứ và phiên bản rõ ràng không?
- Xếp loại theo điểm và sau điều chỉnh có được lưu riêng không?
- Thiếu điều kiện và thiếu dữ liệu có được phân biệt không?
- Kết quả đang là dự kiến, đã đối soát hay đã được phê duyệt?
- Khi dữ liệu thay đổi, có thể tạo kết quả mới mà vẫn giải thích được kết quả cũ không?

Trọng tâm không nằm ở một phép chia trung bình. Đó là chuỗi quyết định học vụ có thể kiểm chứng: đúng chương trình của khóa, đúng kết quả được chọn, đúng chính sách có hiệu lực và đúng căn cứ cho từng điều kiện xếp loại.

## Checklist nghiệm thu

- [ ] Hồ sơ khóa đúng cơ sở, khóa sinh viên, chương trình và phiên bản chính sách, có căn cứ áp dụng.
- [ ] Mỗi yêu cầu bắt buộc/tự chọn có kết quả đáp ứng hợp lệ; không chỉ so tổng tín chỉ.
- [ ] Bảng chọn kết quả truy được lần đăng ký và lần thi, không cộng trùng một học phần.
- [ ] Mọi dòng bị loại khỏi điểm có lý do; công nhận không điểm không bị biến thành điểm 0.
- [ ] Tái lập được N, D và điểm từ từng dòng nguồn; D=0 trả trạng thái không tính được.
- [ ] Kiểm thử đúng 3,20 và 3,60, ngay dưới ngưỡng và trường hợp điểm hiển thị bằng ngưỡng nhưng điểm chính xác thấp hơn.
- [ ] Tỷ lệ học lại có định nghĩa tử/mẫu rõ; thử đúng 15% và lớn hơn 15% theo chính sách ví dụ.
- [ ] Xếp loại theo điểm và sau điều chỉnh được lưu riêng với căn cứ, không hạ thêm mức ngoài quy tắc.
- [ ] Hồ sơ thiếu dữ liệu hoặc phúc khảo chưa xong được phân biệt với hồ sơ đủ căn cứ nhưng không đạt.
- [ ] Cùng ảnh chụp và chính sách tái lập cùng kết quả; dữ liệu mới tạo phiên bản mới, không ghi đè lịch sử.
- [ ] Phiếu trình xét không được gắn quyết định tốt nghiệp nếu chưa có phê duyệt hợp lệ.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Quy chế đào tạo trình độ đại học** — [Bản ký trên Cổng Thông tin điện tử Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/56-bgddt.signed.pdf). Tra cứu quy chế, căn cứ đánh giá và trách nhiệm quản lý dữ liệu đào tạo; phải kiểm tra phạm vi, hiệu lực và chuyển tiếp đối với hồ sơ thực tế, không thay bằng chính sách giả định EDU-A.
2. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT, bản Công báo** — [Văn bản trên Công báo Chính phủ](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2021/3/33673/35678-1-2021569-57008-2021-tt-bgddt.pdf). Dùng đối chiếu lịch sử các khái niệm kết quả học tập, công nhận tín chỉ và xếp loại; không mặc định văn bản lịch sử này là quy tắc hiện hành cho mọi khóa hay đợt xét.
3. **European Commission, ECTS Users' Guide 2015** — [Publications Office of the European Union](https://op.europa.eu/en/publication-detail/-/publication/da7467e6-8450-11e5-b8b7-01aa75ed71a1). Tra cứu nguyên tắc tích lũy/công nhận tín chỉ, kết quả học tập và hồ sơ chuyển đổi; không suy ra công thức đổi ECTS sang tín chỉ EDU-A hay ngưỡng xếp loại Việt Nam.
4. **1EdTech, Comprehensive Learner Record Standard** — [Trang tiêu chuẩn CLR chính thức](https://www.1edtech.org/standards/clr). Tham khảo cách biểu diễn hồ sơ thành tích có thể kiểm chứng khi thiết kế đầu ra và liên kết căn cứ; CLR không quyết định học phần nào tính điểm hoặc ai được tốt nghiệp.
