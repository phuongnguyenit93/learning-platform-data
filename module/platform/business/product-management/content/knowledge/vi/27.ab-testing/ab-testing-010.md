# Đánh giá tác động theo phân khúc mà không tìm kiếm kết quả có lợi

> **Trọng tâm bài học:** Đánh giá ai được lợi hoặc chịu rủi ro từ B bằng tác động trong nhóm và chênh lệch tác động giữa các nhóm, kèm độ bất định. **Nguyên tắc cốt lõi:** Khóa phân khúc và quy tắc suy luận trước khi xem kết quả; phát hiện sau nhiều lần tìm kiếm phải được ghi là khám phá và xác nhận độc lập trước khi dùng làm bằng chứng triển khai.

## Mục tiêu học tập

- Phân biệt tác động chung, tác động trong phân khúc và tương tác trên cùng một thang đo.
- Thiết kế định nghĩa phân khúc tại thời điểm phân bổ, tránh lọc theo hành vi do biến thể gây ra.
- Tính tác động tuyệt đối và giá trị dự kiến của hai chính sách triển khai khi tỷ trọng người dùng thay đổi.
- Kiểm tra cách điều chỉnh nhiều kiểm định và diễn giải khoảng tin cậy mà không đồng nhất “chưa rõ” với “không gây hại”.
- Lập phiếu quyết định có điều kiện, tách bằng chứng xác nhận, phát hiện khám phá và dữ liệu bảo vệ còn thiếu.

## Bối cảnh và phạm vi

Một thay đổi có thể giúp người mới nhưng gây khó khăn cho người đã quen với sản phẩm. Vì vậy, tác động trung bình của một thử nghiệm A/B chưa trả lời hết câu hỏi triển khai. Tuy nhiên, nếu liên tục chia dữ liệu theo quốc gia, thiết bị, tuổi tài khoản rồi chỉ giữ nhóm có mức tăng đẹp nhất, đội sản phẩm rất dễ biến nhiễu ngẫu nhiên thành câu chuyện chiến thắng.

Mục tiêu của phân tích phân khúc là xác định **đối tượng nào có thể được lợi hoặc chịu rủi ro, với mức độ chắc chắn nào**, để ra quyết định sản phẩm phù hợp. Mục tiêu không phải tìm một lát cắt đủ tích cực để cứu một thử nghiệm không đạt kỳ vọng.

Bài học này tập trung vào việc đặt giả thuyết trước thử nghiệm, so sánh tác động đúng cách, kiểm soát nhiều phép kiểm định và chuyển kết quả thành quyết định triển khai có điều kiện. Các số liệu tình huống trong bài đều là dữ liệu giả định phục vụ học tập.

## Từ tác động trung bình đến câu hỏi quyết định

Giả sử A là trải nghiệm hiện tại, B là trải nghiệm mới. Chỉ số kết quả là tỷ lệ người dùng hoàn thành một hành động có giá trị trong cửa sổ bảy ngày sau phân bổ.

Trong một phân khúc `s`, tác động tuyệt đối được ước lượng bằng:

```text
p_A,s = số người đạt kết quả ở A trong phân khúc s / số người được phân bổ vào A trong s
p_B,s = số người đạt kết quả ở B trong phân khúc s / số người được phân bổ vào B trong s
Δ_s   = p_B,s − p_A,s
```

Nếu A đạt 10% và B đạt 13%, tác động tuyệt đối là **+3 điểm phần trăm**, còn tác động tương đối là **+30%**. Hai con số mô tả cùng dữ liệu nhưng trả lời các câu hỏi khác nhau. Không viết “tăng 3%” khi muốn nói tăng từ 10% lên 13%.

Ba câu hỏi thường bị trộn lẫn:

| Câu hỏi | Đại lượng cần xem | Quyết định có thể hỗ trợ |
|---|---|---|
| B có giúp toàn bộ tập người dùng đủ điều kiện không? | Tác động trung bình trên quần thể thử nghiệm | Cân nhắc triển khai rộng |
| B có giúp người dùng mới không? | Tác động trong nhóm người dùng mới | Cân nhắc một chính sách triển khai cho nhóm này |
| B có giúp người dùng mới nhiều hơn người lâu năm không? | Chênh lệch giữa hai tác động, còn gọi là tương tác | Đánh giá bằng chứng cho cá nhân hóa theo tuổi tài khoản |

Một kết quả trả lời câu hỏi thứ hai không tự động trả lời câu hỏi thứ ba. Tương tự, kết quả chung chưa rõ không có nghĩa mọi phân khúc đều không có tác động. Một lợi ích theo nhóm được dự kiến trước vẫn có thể tồn tại khi kết quả chung chưa rõ; việc kết luận phải tuân theo kế hoạch suy luận đã chọn, không tạo ngoại lệ sau khi xem dữ liệu.

Phân tích cũng cần gắn với một hành động có thật. “Người dùng mới phản ứng khác” hữu ích hơn khi đội có thể xác định người mới trước lúc hiển thị B, duy trì trải nghiệm riêng và đo hiệu quả sau triển khai. Nếu không có hành động khả thi, có thể chỉ cần ghi nhận phát hiện để nghiên cứu tiếp thay vì tăng độ phức tạp sản phẩm.

## Chọn phân khúc trước tác động, không chọn theo hành vi do B tạo ra

### Một định nghĩa dùng được phải ổn định tại thời điểm phân bổ

Ví dụ định nghĩa tốt:

- Người dùng mới: tuổi tài khoản không quá 30 ngày ngay trước lần phân bổ đầu tiên.
- Người dùng lâu năm: tuổi tài khoản trên 30 ngày tại cùng thời điểm đó.
- Nhóm có hoạt động cao: có ít nhất năm phiên trong 28 ngày trước phân bổ, với nguồn sự kiện và múi giờ đã thống nhất.
- Nền tảng: nền tảng ở lần đủ điều kiện đầu tiên, thay vì đổi nhóm mỗi khi người dùng chuyển thiết bị.

Cần lưu giá trị phân khúc tại mốc phân bổ. Một người bắt đầu ở nhóm mới không được tự chuyển sang nhóm lâu năm giữa thử nghiệm chỉ vì đã qua ngày thứ 30. Nếu chính sách sản phẩm thật sự phụ thuộc vào trạng thái thay đổi theo thời gian, đó là một thiết kế chính sách khác, cần xác định lại đơn vị, thời điểm và câu hỏi đánh giá.

Ví dụ dễ gây sai lệch:

- Chỉ xem người đã bấm nút mà B làm nổi bật.
- So sánh người đã hoàn thành onboarding ở A và B.
- Chia nhóm “mua nhiều” bằng doanh thu phát sinh sau khi phân bổ.
- Chỉ giữ người còn hoạt động ở ngày thứ bảy.

B có thể tác động trực tiếp đến việc một người lọt vào các nhóm trên. Khi lọc theo hành vi đó, ta không còn so sánh hai tập người được tạo ra theo cùng điều kiện trước can thiệp. Ví dụ, B kéo thêm người ít kinh nghiệm vào nhóm “đã bấm”; tỷ lệ chuyển đổi của nhóm đã bấm có thể giảm dù tổng số người đạt kết quả tăng.

Đối với phân tích chính, giữ người dùng theo nhánh được phân bổ ban đầu, kể cả người không dùng tính năng. Đây là nguyên tắc **intention-to-treat**, phù hợp với câu hỏi “đưa trải nghiệm B cho nhóm này có tạo giá trị không?”. Phân tích riêng người đã dùng có thể bổ sung hiểu biết về hành vi, nhưng không mặc nhiên là ước lượng nhân quả của việc triển khai B.

### Phân khúc không thay thế đơn vị ngẫu nhiên hóa

Nếu các thành viên cùng một workspace ảnh hưởng lẫn nhau, phân bổ theo workspace có thể phù hợp hơn phân bổ từng người. Khi đó, số workspace và sự phụ thuộc trong workspace phải đi vào cách tính sai số; không được coi hàng nghìn thành viên là hàng nghìn quan sát độc lập.

Nếu thử nghiệm phân bổ theo tài khoản và một tài khoản tạo nhiều phiên, tỷ lệ theo người dùng cần gộp kết quả ở cấp tài khoản. Đếm từng phiên như một người độc lập thường làm khoảng tin cậy hẹp giả tạo.

Việc A/B được ngẫu nhiên hóa cho phép suy luận tác động của B trong các nhóm nền phù hợp. Nó không có nghĩa tuổi tài khoản, quốc gia hay gói cước được ngẫu nhiên hóa. Nếu tác động khác theo tuổi tài khoản, chưa thể kết luận việc làm cho tài khoản “trở nên lâu năm” là nguyên nhân của khác biệt đó; kinh nghiệm và nhiều yếu tố khác có thể đi cùng tuổi tài khoản.

## Khóa kế hoạch phân tích trước khi nhìn kết quả

Một kế hoạch ngắn nhưng cụ thể giúp phân biệt kiểm chứng với khám phá. Không cần biết trước tác động sẽ lớn bao nhiêu, nhưng cần biết trước **đang hỏi điều gì và bằng chứng nào sẽ làm thay đổi quyết định**.

### Chỉ chọn một số ít giả thuyết có cơ chế sản phẩm

Ví dụ: “B thay màn hình trống bằng mẫu gợi ý. Người mới chưa có quy trình riêng nên có thể được lợi nhiều hơn người lâu năm.” Đây là một cơ chế có thể kiểm tra. “Hãy xem nhóm nào tăng nhiều nhất” chưa phải giả thuyết kiểm chứng.

Với mỗi giả thuyết, ghi:

| Thành phần | Nội dung phải làm rõ |
|---|---|
| Đối tượng | Tập người đủ điều kiện; quy tắc loại trừ có trước tác động |
| Phân khúc | Biến, nguồn, mốc chụp, ngưỡng, quy tắc cho dữ liệu thiếu |
| Can thiệp | A và B khác nhau thế nào; đơn vị phân bổ |
| Kết quả | Chỉ số chính, mẫu số, cửa sổ đo và thời điểm dữ liệu đủ chín |
| Thang tác động | Chênh lệch tuyệt đối, tương đối hoặc đại lượng khác |
| Phép so sánh | Tác động nhóm nào; tương tác nào; kiểm định hai phía hay một phía |
| Ngưỡng quyết định | Lợi ích tối thiểu đáng triển khai, rủi ro chấp nhận được, chỉ số bảo vệ |
| Suy luận | Họ giả thuyết, cách kiểm soát nhiều kiểm định, cách đọc khoảng tin cậy |
| Độ nhạy | Cỡ mẫu và khả năng phát hiện cho nhóm nhỏ cũng như tương tác |
| Kết thúc | Thời lượng, quy tắc dừng, xử lý lỗi dữ liệu và phân tích khám phá |

“MDE” là mức tác động dùng khi thiết kế khả năng phát hiện, không tự động là ngưỡng lợi ích tối thiểu để kinh doanh chấp nhận triển khai. Có thể chọn chúng liên quan với nhau, nhưng phải ghi rõ vai trò từng ngưỡng.

### Đếm cả những lựa chọn dễ bị quên

Nhiều phép thử không chỉ đến từ số phân khúc cuối cùng xuất hiện trên báo cáo. Nó còn đến từ:

- Nhiều chỉ số kết quả, nhiều biến thể B/C/D.
- Nhiều ngưỡng chia tuổi tài khoản: 7, 14, 30 hoặc 60 ngày.
- Các tổ hợp quốc gia × thiết bị × kênh thu hút.
- Nhiều cửa sổ đo: ngày 1, ngày 3, ngày 7.
- Lặp lại việc đọc và dừng khi thấy kết quả thuận lợi.

Không được thử hàng chục cách rồi ghi cách chiến thắng thành “giả thuyết ban đầu”. Nếu có thay đổi kế hoạch sau khi xem tác động, ghi thời điểm thay đổi và đánh dấu phần mới là khám phá. Kế hoạch xem dữ liệu tuần tự cũng cần cách suy luận tuần tự phù hợp; một phép điều chỉnh theo số phân khúc không tự giải quyết việc xem liên tục.

Với biến liên tục như tuổi tài khoản hay mức chi tiêu nền, tránh dò ngưỡng tạo p-value nhỏ nhất. Có thể định trước các khoảng có ý nghĩa sản phẩm, hoặc mô hình hóa biến liên tục với dạng hàm đã chọn. Mô hình linh hoạt hơn vẫn cần kiểm soát độ phức tạp và kiểm chứng độc lập.

## Kiểm tra tương tác thay vì so hai nhãn “có ý nghĩa”

Giả sử người mới có `Δ_mới = +3 điểm phần trăm`, người lâu năm có `Δ_cũ = −1 điểm phần trăm`. Đại lượng so sánh tác động là:

`D = Δ_mới − Δ_cũ = +4 điểm phần trăm`.

Giả thuyết không cho tương tác trên thang chênh lệch tỷ lệ là `D = 0`. Phân tích cần ước lượng D cùng sai số hoặc khoảng tin cậy, thay vì chỉ so p-value riêng của từng nhóm.

### Lỗi suy luận phổ biến

> “Nhóm mới có p < 0,05, nhóm lâu năm có p > 0,05, vậy B chỉ có tác dụng với người mới.”

Kết luận này chưa được chứng minh. Hai nhóm có thể có tác động ước lượng gần nhau nhưng cỡ mẫu rất khác nhau. “Có bằng chứng trong nhóm thứ nhất” và “chưa đủ bằng chứng trong nhóm thứ hai” không tương đương “hai tác động khác nhau”. Nghiên cứu mô phỏng của Brookes và cộng sự phân tích trực tiếp rủi ro dùng kiểm định riêng từng nhóm thay cho kiểm định tương tác, đồng thời cho thấy thử nghiệm có đủ lực cho tác động chung vẫn có thể thiếu lực cho tương tác. [Nghiên cứu gốc về kiểm định tương tác](https://pubmed.ncbi.nlm.nih.gov/15066682/).

Cũng không dùng quy tắc “hai khoảng tin cậy chồng nhau hay không” làm phép kiểm định chính. Cần tính khoảng cho chênh lệch tác động theo đúng quan hệ phụ thuộc của các ước lượng.

### Một mô hình tương tác đơn giản

Với kết quả nhị phân Y, nhánh `T = 1` cho B, `T = 0` cho A; `S = 1` cho người mới, `S = 0` cho người lâu năm, có thể biểu diễn mô hình trung bình tuyến tính:

```text
E[Y | T, S] = β0 + βT × T + βS × S + βTS × T × S

Tác động trong nhóm lâu năm: βT
Tác động trong nhóm mới:     βT + βTS
Chênh lệch hai tác động:     βTS
```

Với mô hình này, hệ số tương tác nằm trên thang chênh lệch xác suất. Khi dùng hồi quy cần chọn sai số chuẩn phù hợp, chẳng hạn sai số vững hoặc theo cụm theo thiết kế. Đây là cách diễn giải, không phải khuyến nghị dùng cùng một mô hình cho mọi chỉ số.

Trong hồi quy logistic, hệ số tương tác trực tiếp nằm trên thang log-odds, không phải điểm phần trăm. Muốn báo cáo chênh lệch xác suất, cần chuyển sang xác suất dự đoán và tính tương phản cùng khoảng tin cậy phù hợp. Một tương tác có thể rõ trên thang tuyệt đối nhưng không rõ trên thang tương đối, hoặc ngược lại. Vì vậy phải chọn thang chính trước khi phân tích; không đổi thang chỉ vì một thang cho kết quả thuận lợi hơn.

Tương tác có ý nghĩa thống kê chưa chắc đủ lớn để trả chi phí duy trì hai trải nghiệm. Ngược lại, tương tác chưa rõ cũng chưa chứng minh các nhóm phản ứng giống nhau. Muốn kết luận khác biệt nhỏ đến mức có thể bỏ qua, cần xác định biên tương đương và có thiết kế đủ chính xác để đánh giá biên đó.

## Quản lý nhiều phép kiểm định và độ bất định

### Vì sao càng chia nhỏ càng dễ thấy một “người thắng”?

Nếu thực hiện 20 kiểm định độc lập, mỗi kiểm định có mức sai lầm loại I là 5%, và tất cả giả thuyết không đều đúng, xác suất có ít nhất một kết quả dương tính giả là:

`1 − (1 − 0,05)^20 ≈ 64%`.

Giả định độc lập chỉ phục vụ minh họa. Các phân khúc thực tế có thể chồng lấp và tương quan, nên không dùng 64% như xác suất chính xác cho mọi bảng phân khúc. Điểm quan trọng là việc mở rộng không gian tìm kiếm làm tăng cơ hội thấy một tín hiệu tình cờ.

### Chọn cách kiểm soát theo mục tiêu quyết định

- **Bonferroni:** với m giả thuyết trong một họ và mức sai lầm gia đình α, kiểm định mỗi giả thuyết ở mức `α/m`. Cách này đơn giản, có thể bảo thủ và không đòi hỏi các phép thử độc lập để có bảo đảm kiểm soát sai lầm gia đình, nếu từng phép thử hợp lệ.
- **Holm:** một lựa chọn kiểm soát sai lầm gia đình theo thứ tự p-value; phù hợp khi đã xác định họ giả thuyết và quy trình phân tích. Nếu báo cáo khoảng tin cậy, cần dùng cách suy luận tương thích, không tự gắn mức khoảng như trong Bonferroni.
- **Kiểm soát FDR:** hữu ích cho một số bài toán sàng lọc nhiều ứng viên. FDR hướng đến tỷ lệ phát hiện sai kỳ vọng trong các phát hiện được chọn, không phải xác suất có bất kỳ kết luận sai nào. Không diễn giải “FDR 5%” là “mỗi phân khúc có 95% xác suất đúng”.

Không chọn phương pháp sau khi biết phương pháp nào giữ được kết quả đẹp. Với quyết định triển khai tốn kém hoặc gây hại khó đảo ngược, cần mức kiểm soát sai lầm phù hợp với rủi ro đó.

Nếu dùng Bonferroni cho m khoảng hai phía, mỗi khoảng ở mức `1 − α/m` cho bảo đảm phủ đồng thời ít nhất `1 − α` đối với họ khoảng đã xác định, với điều kiện các khoảng riêng hợp lệ. Khoảng sẽ rộng hơn khoảng 95% thông thường. [Giải thích chính thức của NIST về phương pháp Bonferroni](https://www.itl.nist.gov/div898/handbook/prc/section4/prc473.htm).

Việc định trước phân khúc giúp tăng tính minh bạch nhưng **không tự loại bỏ vấn đề nhiều kiểm định**. Cần ghi rõ họ gồm tác động chung, tác động từng nhóm, tương tác hay tổ hợp nào. Nếu một chỉ số bảo vệ có quy trình suy luận hoặc mức sai lầm riêng, quy định điều đó từ trước; không loại nó khỏi báo cáo khi kết quả bất lợi.

### Sơ đồ ra quyết định không chọn riêng kết quả thuận lợi

```mermaid
flowchart TD
    A["Câu hỏi sản phẩm và cơ chế khác biệt dự kiến"] --> B["Khóa phân khúc nền, chỉ số, họ kiểm định và quy tắc dừng"]
    B --> C["Phân bổ ngẫu nhiên và chờ đủ cửa sổ quan sát"]
    C --> D{"Dữ liệu và phân bổ hợp lệ?"}
    D -->|Không| E["Điều tra lỗi; chưa kết luận về tác động"]
    D -->|Có| F["Ước lượng tác động nhóm, tương tác và khoảng điều chỉnh"]
    F --> G{"Giả thuyết đã định trước?"}
    G -->|Không| H["Gắn nhãn khám phá; khóa giả thuyết cho dữ liệu mới"]
    G -->|Có| I{"Lợi ích, chỉ số bảo vệ và vận hành đạt?"}
    I -->|Chưa đạt hoặc chưa biết| J["Giữ A; ghi rõ điều kiện còn thiếu"]
    I -->|Đạt theo kế hoạch| K["Phê duyệt chính sách phục vụ đúng nhóm"]
    K --> L["Theo dõi sau ra mắt và thực hiện quy tắc dừng an toàn"]
```

Nhánh khám phá không quay lại sửa kế hoạch của chính thử nghiệm vừa đọc. Dữ liệu mới phải độc lập với quá trình chọn giả thuyết; nhánh điều tra dữ liệu cũng không cho phép xóa nhóm bất lợi để làm đẹp kết quả.

### Nhóm nhỏ cần khoảng tin cậy, không chỉ một con số tăng trưởng

Một nhóm 40 người tăng từ hai lên bốn người thành công có mức tăng tương đối rất lớn nhưng độ bất định cũng lớn. Khi dữ liệu thưa, xấp xỉ chuẩn có thể không phù hợp; cần phương pháp cho tỷ lệ hoặc mô hình thích hợp với cỡ mẫu và thiết kế.

Một cỡ mẫu đủ cho kết quả chung không đảm bảo đủ cho nhóm chiếm 3% lưu lượng, càng không đảm bảo đủ để so sánh tác động giữa các nhóm. Nếu quyết định triển khai riêng là mục tiêu chính, phải thiết kế khả năng phát hiện cho quyết định đó. Không lấy việc khoảng tin cậy rộng làm lý do bỏ qua khả năng gây hại.

## Ví dụ hoàn chỉnh: mẫu gợi ý cho tính năng lập kế hoạch

### Thiết kế và giả thuyết

Một sản phẩm quản lý công việc thử nghiệm B: hiển thị mẫu kế hoạch gợi ý, thay cho màn hình trống A. Chỉ số kết quả là **tỷ lệ tài khoản tạo và chia sẻ ít nhất một bảng công việc trong bảy ngày sau phân bổ**. Một tài khoản được tính thành công tối đa một lần trong cửa sổ đó.

Để đơn giản hóa phép tính, tình huống giả định tài khoản độc lập, không có lan truyền trải nghiệm giữa tài khoản, dữ liệu đầy đủ và mọi tài khoản đã có đủ bảy ngày quan sát. Nếu thực tế có cộng tác giữa các tài khoản, phải xem xét lại đơn vị ngẫu nhiên hóa và cách tính sai số.

Trước khi chạy, đội đã khóa:

- Phân khúc mới và lâu năm theo tuổi tài khoản tại phân bổ, ngưỡng 30 ngày.
- Thang chính: chênh lệch tỷ lệ tuyệt đối.
- Ba giả thuyết xác nhận hai phía trong cùng một họ: tác động chung bằng 0; tác động ở người mới bằng 0; chênh lệch tác động mới trừ lâu năm bằng 0.
- Bonferroni với `α = 0,05`, nên ngưỡng từng kiểm định là khoảng `0,0167`.
- Không có quy tắc bắt buộc kết quả chung phải đạt ý nghĩa trước khi kiểm tra giả thuyết người mới. Nếu đội chọn một quy trình phân cấp khác từ trước thì phải tuân theo quy trình đó.
- Lợi ích tối thiểu đáng triển khai cho người mới là +1 điểm phần trăm, đi kèm yêu cầu về chỉ số bảo vệ và chi phí vận hành.

Cỡ mẫu dưới đây phục vụ tính toán minh họa, không phải khuyến nghị cỡ mẫu cho một thử nghiệm thực tế.

### Dữ liệu quan sát

| Phân khúc | Tài khoản A | Thành công A | Tỷ lệ A | Tài khoản B | Thành công B | Tỷ lệ B |
|---|---:|---:|---:|---:|---:|---:|
| Mới | 5.000 | 500 | 10,0% | 5.000 | 650 | 13,0% |
| Lâu năm | 5.000 | 1.500 | 30,0% | 5.000 | 1.450 | 29,0% |
| Toàn bộ | 10.000 | 2.000 | 20,0% | 10.000 | 2.100 | 21,0% |

Dùng xấp xỉ chuẩn cho chênh lệch hai tỷ lệ với các mẫu độc lập:

```text
SE(Δ_s) ≈ sqrt[p_B,s × (1 − p_B,s) / n_B,s
               + p_A,s × (1 − p_A,s) / n_A,s]

Vì hai phân khúc trong ví dụ không chồng lấp và độc lập:
SE(D) ≈ sqrt[SE(Δ_mới)^2 + SE(Δ_lâu_năm)^2]

Khoảng 95% riêng lẻ ≈ ước lượng ± 1,96 × SE
```

Điều kiện độc lập trong công thức D rất quan trọng. Không cộng phương sai theo cách này nếu so hai nhóm chồng lấp, hoặc so một nhóm với toàn bộ tập có chứa chính nhóm đó; khi ấy phải tính cả hiệp phương sai bằng phương pháp phù hợp.

### Ước lượng và các khoảng riêng lẻ

| Đại lượng | Ước lượng | Khoảng tin cậy 95% riêng lẻ, xấp xỉ |
|---|---:|---:|
| Tác động chung | +1,00 điểm phần trăm | [−0,12; +2,12] |
| Tác động ở người mới | +3,00 điểm phần trăm | [+1,75; +4,25] |
| Tác động ở người lâu năm | −1,00 điểm phần trăm | [−2,79; +0,79] |
| Tương tác: mới trừ lâu năm | +4,00 điểm phần trăm | [+1,82; +6,18] |

Các khoảng 95% trên giúp hiểu độ lớn và độ bất định, nhưng **không phải các khoảng đã điều chỉnh cho toàn bộ họ kiểm định**. Dòng người lâu năm là ước lượng mô tả, không phải một giả thuyết xác nhận riêng trong kế hoạch ví dụ.

Với ba giả thuyết đã khóa, mỗi khoảng Bonferroni có mức khoảng 98,33%, dùng hệ số chuẩn xấp xỉ 2,394:

| Giả thuyết xác nhận | p-value hai phía chưa điều chỉnh, xấp xỉ | Khoảng Bonferroni 98,33% |
|---|---:|---:|
| Tác động chung | 0,080 | [−0,37; +2,37] điểm phần trăm |
| Tác động ở người mới | < 0,00001 | [+1,47; +4,53] điểm phần trăm |
| Tương tác mới trừ lâu năm | 0,00033 | [+1,34; +6,66] điểm phần trăm |

Ba khoảng điều chỉnh cùng thuộc họ đã nêu. Dù các phép so sánh có dùng chung dữ liệu, Bonferroni vẫn cho bảo đảm phủ đồng thời theo điều kiện đã trình bày. Khi kiểm định bằng p-value trong bảng, so p-value chưa điều chỉnh với `0,0167`; không vừa nhân p-value với ba vừa so với ngưỡng đã chia ba.

### Kết luận nào được phép rút ra?

1. **Chưa có bằng chứng đủ theo kế hoạch cho tác động chung khác 0.** Không diễn đạt thành “B chắc chắn không có giá trị”. Khoảng điều chỉnh vẫn chứa cả giảm nhẹ và tăng đáng kể.
2. **Có bằng chứng B tăng chỉ số ở người mới.** Cận dưới của khoảng điều chỉnh còn cao hơn ngưỡng lợi ích +1 điểm phần trăm đã nêu. Đây là bằng chứng cho lợi ích trên chỉ số này trong quần thể và thời gian đã thử nghiệm.
3. **Có bằng chứng hai tác động khác nhau trên thang điểm phần trăm.** Kết luận dựa trên tương tác đã định trước, không chỉ dựa trên một nhóm có ý nghĩa còn nhóm kia không.
4. **Chưa thể kết luận B không gây hại cho người lâu năm.** Ước lượng của nhóm này âm và khoảng 95% riêng lẻ chứa mức giảm tới khoảng 2,79 điểm phần trăm. Nếu cần chứng minh mức giảm không vượt một biên cho phép, phải có phân tích không thua kém phù hợp và kế hoạch sai lầm tương ứng; p > 0,05 cho kiểm định bằng 0 không thực hiện việc đó.
5. **Chưa đủ dữ liệu để tuyên bố sẵn sàng ra mắt.** Ví dụ chưa có kết quả về lỗi, khiếu nại, chất lượng bảng được tạo, mức sử dụng dài hạn hoặc chi phí. Không được giả định các chỉ số bảo vệ đều đạt.

Hướng hành động hợp lý là tiếp tục đánh giá phương án chỉ phục vụ B cho người mới, trong khi giữ A cho người lâu năm, với điều kiện các chỉ số bảo vệ và điều kiện vận hành đạt. Nếu đây là kết quả khám phá chứ không phải ba giả thuyết đã khóa, mức kết luận phải hạ xuống thành ứng viên cần xác nhận bằng dữ liệu mới.

### Tỷ trọng phân khúc thay đổi thì tác động chung cũng thay đổi

Trong ví dụ, hai nhóm có trọng số 50% nên tác động chuẩn hóa là:

`0,5 × (+3) + 0,5 × (−1) = +1 điểm phần trăm`.

Nếu quần thể triển khai toàn bộ B có 20% người mới và 80% người lâu năm, ước lượng theo cùng các tác động nhóm là:

`0,2 × (+3) + 0,8 × (−1) = −0,2 điểm phần trăm`.

Đây là phép dự báo có điều kiện: tác động nhóm phải vận chuyển được sang quần thể mới, các nhóm phải bao phủ đúng quần thể, và cần đưa độ bất định vào kết quả. Không thể lấy một cơ cấu người dùng khác làm kết luận chắc chắn mà bỏ qua các giả định này.

Nếu chỉ đưa B cho người mới và giữ A cho người lâu năm, tác động dự kiến của **chính sách đó** so với A cho tất cả, ở tỷ trọng 20% người mới, là `0,2 × 3 = +0,6 điểm phần trăm`, trước chi phí và các thay đổi hành vi khác. Đây là chính sách khác với triển khai B cho tất cả.

Không lấy trung bình đơn giản của các phần trăm tăng tương đối để suy ra tác động toàn sản phẩm. Với nhiều chiều phân khúc chồng lấp, cũng không cộng “số người được lợi” của từng chiều vì một người có thể xuất hiện nhiều lần.

### Sản phẩm đầu ra: phiếu quyết định triển khai có điều kiện

Đây là phiếu đã điền theo đúng dữ kiện tình huống, dùng để bàn giao từ người phân tích cho PM và đội vận hành. “Chưa biết” là một trạng thái quyết định hợp lệ, không phải một ô được mặc định là đạt.

| Trường quyết định | Nội dung bàn giao |
|---|---|
| Quyết định hiện tại | **Chưa phát hành B.** Đánh giá tiếp phương án B cho người mới, A cho người lâu năm; không phê duyệt B cho tất cả |
| Chính sách được đánh giá | Mới = tuổi tài khoản không quá 30 ngày tại mốc phân bổ; giữ nhãn đó trong toàn cửa sổ đo. Chỉ dùng thông tin có trước can thiệp |
| Bằng chứng xác nhận | Họ ba giả thuyết, Bonferroni α = 0,05; khoảng tác động người mới [+1,47; +4,53] và tương tác [+1,34; +6,66] điểm phần trăm đều không chứa 0 |
| Mức giá trị có thể nói | Người mới có cận dưới tác động vượt ngưỡng +1 điểm phần trăm; chính sách chỉ phục vụ B cho người mới có ước lượng +0,6 điểm phần trăm khi nhóm này chiếm 20%, với các giả định vận chuyển đã nêu |
| Điều chưa được chứng minh | Lợi ích chung; không gây hại cho người lâu năm; các chỉ số lỗi, khiếu nại, chất lượng và chi phí đã đạt yêu cầu |
| Bằng chứng cần bổ sung | Kết quả chỉ số bảo vệ theo quy tắc đã khóa; đánh giá chi phí duy trì hai trải nghiệm; kiểm tra khả năng xác định nhóm và quay về A khi có lỗi |
| Trách nhiệm chốt | Người phân tích xác nhận dữ liệu và khoảng suy luận; kỹ thuật xác nhận phân nhóm, cờ bật/tắt và giám sát; PM ghi quyết định sau khi đủ các điều kiện |
| Theo dõi khi được phê duyệt | Theo dõi chỉ số chính và bảo vệ theo nhóm; áp dụng quy tắc giảm phơi nhiễm/dừng đã định. Không coi so sánh trước–sau đơn thuần là xác nhận nhân quả mới |

Các quy tắc nghiệm thu cho chính sách đề xuất:

| Given — Điều kiện có trước | When — Sự kiện | Then — Kết quả bắt buộc |
|---|---|---|
| Bằng chứng lợi ích người mới đạt nhưng kết quả bảo vệ còn thiếu, như dữ kiện hiện tại | Xét yêu cầu phát hành | Giữ trạng thái chưa phê duyệt; ghi dữ liệu còn thiếu, không tự đánh dấu an toàn |
| Tất cả điều kiện lợi ích, bảo vệ và vận hành đã đạt, được ghi nhận trong quyết định mới | Một tài khoản thuộc nhóm mới bắt đầu nhận chính sách | Có thể phục vụ B theo phạm vi đã duyệt; lưu nhãn nhóm và phiên bản chính sách để kiểm tra |
| Tài khoản thuộc nhóm lâu năm hoặc thiếu nhãn tuổi tài khoản đáng tin cậy | Chọn trải nghiệm phục vụ | Dùng A theo chính sách đề xuất; nhóm thiếu nhãn được báo cáo riêng, không bị xóa khỏi báo cáo |
| Một tài khoản ở nhóm mới khi phân bổ nhưng vượt 30 ngày tuổi trong cửa sổ bảy ngày | Tổng hợp kết quả thử nghiệm | Giữ nguyên nhóm mới và nhánh ban đầu để tránh đổi câu hỏi đánh giá giữa chừng |
| Có tín hiệu rủi ro nghiêm trọng theo quy tắc an toàn | B đang được phục vụ trong phạm vi đã duyệt | Giảm phơi nhiễm hoặc quay về A theo quy tắc; ghi sự cố và điều tra, không chờ p-value tương tác có ý nghĩa |

Ba điểm thiết kế cần giải thích khi bàn giao:

1. **Tách bằng chứng khỏi quyền phát hành:** tác động người mới đã đạt chưa đủ bù cho dữ liệu bảo vệ vắng mặt. Phiếu vẫn hoàn chỉnh khi quyết định là chưa phát hành, vì nêu rõ điều kiện để đổi quyết định.
2. **Giữ định nghĩa nhóm có thể vận hành:** ngưỡng 30 ngày được chốt trước và lưu tại mốc phân bổ; quy tắc cho người vượt ngưỡng hoặc thiếu nhãn ngăn việc âm thầm đổi quần thể phân tích.
3. **Đánh giá đúng chính sách:** +0,6 điểm phần trăm là dự báo có điều kiện cho B chỉ ở người mới khi tỷ trọng là 20%; không dùng +1 điểm phần trăm của mẫu 50/50 để hứa lợi ích toàn sản phẩm.

## Giữ phần khám phá hữu ích mà không biến nó thành bằng chứng xác nhận

Khám phá không phải hành vi sai. Sau thử nghiệm, đội có thể muốn hiểu vì sao một kết quả khác kỳ vọng. Vấn đề nằm ở việc giấu quá trình tìm kiếm hoặc trình bày phát hiện sau dữ liệu như một kiểm chứng độc lập.

Một quy trình khám phá có trách nhiệm gồm:

1. Ghi rõ “phân tích khám phá sau khi xem kết quả”, cùng danh sách biến, ngưỡng và chỉ số đã thử.
2. Hiển thị cả các lát cắt không thuận lợi; tránh chỉ đưa phân khúc tăng mạnh lên bản tóm tắt.
3. Kiểm tra cơ chế sản phẩm và chất lượng dữ liệu: khác nền tảng có thể đến từ lỗi ghi sự kiện hoặc bản ứng dụng, không nhất thiết từ nhu cầu khác nhau.
4. Chọn một số ít ứng viên có giá trị quyết định, không chọn riêng theo p-value nhỏ nhất.
5. Khóa định nghĩa và chạy xác nhận bằng dữ liệu độc lập với quy trình lựa chọn.

Nếu dùng tập khám phá và tập xác nhận, phải tách theo đúng đơn vị ngẫu nhiên hóa; không để phiên của cùng người hoặc thành viên cùng cụm rơi vào hai phía theo cách tạo rò rỉ. Kích thước tập xác nhận phải đủ cho giả thuyết đã chọn. Một tập giữ lại nhưng đã được mở để thử nhiều phương án không còn là tập xác nhận nguyên vẹn.

Nếu dùng mô hình tìm tác động không đồng nhất như cây nhân quả, mô hình phân cấp hoặc ước lượng tác động có điều kiện, cần phân biệt dự đoán kết quả với dự đoán **chênh lệch do can thiệp**. Người có tỷ lệ mua cao không nhất thiết là người được B giúp nhiều nhất. Co rút ước lượng theo mô hình phân cấp có thể giảm các giá trị cực đoan ở nhóm nhỏ, nhưng không làm mất nhu cầu đánh giá ngoài mẫu, kiểm tra giả định và kiểm chứng chính sách triển khai.

Nhóm được chọn vì có ước lượng cao nhất thường có phần may mắn dương trong chính ước lượng đó, còn gọi là hiệu ứng “người thắng bị phóng đại”. Dùng ngay mức tăng cao nhất làm đầu vào chắc chắn cho dự báo doanh thu có thể làm lộ trình quá lạc quan. Cần ước lượng xác nhận và trình bày kịch bản theo độ bất định.

Một tổng quan nghiên cứu gốc về các tuyên bố tác động phân nhóm cho thấy nhiều tuyên bố không kèm kiểm định tương tác hoặc các yếu tố hỗ trợ độ tin cậy. Bài học phương pháp là cần nhìn toàn bộ quy trình hình thành tuyên bố, không chỉ một p-value ở cuối. [Nghiên cứu của Sun và cộng sự](https://www.bmj.com/content/344/bmj.e1553). Nguồn này nghiên cứu thử nghiệm trong y học; ví dụ sản phẩm và quy trình triển khai trong bài học là diễn giải cho bối cảnh quản lý sản phẩm, không phải kết quả trực tiếp của nghiên cứu đó.

## Quy trình đọc kết quả để đưa vào lộ trình sản phẩm

### Kiểm tra độ tin cậy dữ liệu trước câu chuyện phân khúc

Trước khi diễn giải tác động, xác minh:

- Phân bổ đúng tỷ lệ dự kiến ở tổng thể; trong phân khúc kiểm tra theo kỳ vọng của thiết kế, không mặc định mọi nhóm nhỏ phải đúng 50/50 tuyệt đối.
- Không có lỗi tạo phân khúc sau khi biết biến thể, trùng tài khoản hoặc đổi nhánh ngoài thiết kế.
- Các sự kiện kết quả được ghi tương đương ở A và B; bản thân B không chỉ làm tăng khả năng ghi log.
- Cửa sổ bảy ngày đã đủ cho những tài khoản đưa vào phân tích; không so nhóm có bảy ngày theo dõi với nhóm mới có một ngày.
- Tỷ lệ thiếu nhãn phân khúc và thiếu kết quả được báo cáo theo nhánh. Giữ nhóm “chưa rõ” theo quy tắc có trước thay vì âm thầm loại bỏ.
- Thời gian ngừng dịch vụ, thay đổi chiến dịch hoặc thử nghiệm chồng lấp được ghi nhận và xử lý theo thiết kế.

Sai lệch tỷ lệ phân bổ bất thường là tín hiệu cần điều tra, không phải bằng chứng B thắng hay thua. Ngược lại, kiểm tra phân bổ không phát hiện lỗi cũng không chứng minh mọi khía cạnh dữ liệu đã đúng. Không chữa lỗi bằng cách xóa vài nhóm xấu cho đến khi kiểm định trở nên đẹp.

### Đọc lợi ích và tác hại cùng nhau

Báo cáo cần có cả chỉ số chính lẫn chỉ số bảo vệ theo các nhóm quan trọng. “Kết quả chung tăng” không đủ để bỏ qua tác hại lớn ở một nhóm, nhất là khi lỗi khiến người dùng mất khả năng hoàn thành tác vụ.

Nếu có tín hiệu rủi ro nghiêm trọng, có thể giảm phơi nhiễm hoặc dừng theo quy tắc an toàn đã định, ngay cả khi chưa thể đưa ra kết luận xác nhận về tương tác. Quyết định phòng ngừa rủi ro và tuyên bố khoa học “đã chứng minh có khác biệt” là hai mức khẳng định khác nhau; ghi rõ mức nào đang được dùng.

Các phân khúc nhạy cảm cần mục đích chính đáng, quyền truy cập phù hợp và hạn chế công bố ô quá nhỏ có thể nhận diện cá nhân. Tín hiệu “hiệu quả hơn” không tự động cho phép một chính sách đối xử khác biệt. Đội vẫn phải đánh giá tính phù hợp, trải nghiệm công bằng và ràng buộc của sản phẩm trước khi cá nhân hóa.

### Chuyển bằng chứng thành một lựa chọn cụ thể

| Tình trạng bằng chứng | Cách hành động phù hợp |
|---|---|
| Có lợi ích chung; chưa có khác biệt nhóm đáng tin; không có tín hiệu rủi ro vượt ngưỡng | Cân nhắc triển khai rộng theo kế hoạch, tiếp tục theo dõi các nhóm quan trọng |
| Có lợi ích theo nhóm và tương tác được kiểm chứng; định nghĩa nhóm dùng được khi phục vụ | Cân nhắc triển khai có mục tiêu; tính lại giá trị, chi phí duy trì và điều kiện bảo vệ |
| Tín hiệu đẹp chỉ xuất hiện sau nhiều lát cắt khám phá | Lưu giả thuyết và thiết kế xác nhận, không quảng bá như kết quả chắc chắn |
| Khoảng tin cậy quá rộng để loại trừ tác hại đáng kể | Chưa tuyên bố an toàn; cân nhắc thêm dữ liệu hoặc thiết kế khác theo kế hoạch |
| Có rủi ro nghiêm trọng hoặc lỗi đo lường | Xử lý rủi ro hay sửa đo lường trước; không tối ưu câu chuyện tăng trưởng |

Phân tích phân khúc giúp ưu tiên lộ trình bằng cách chỉ ra ai cần cải tiến, ai có thể dùng phiên bản hiện tại và giả thuyết nào đáng đầu tư tiếp. Nó không thay thế đánh giá chi phí xây dựng, chi phí hỗ trợ, tính nhất quán trải nghiệm và khả năng vận hành.

Sau khi triển khai theo phân khúc, tiếp tục quan sát chất lượng phục vụ và chỉ số bảo vệ. Một đường tăng trưởng sau ra mắt không có đối chứng chưa phải bằng chứng tái xác nhận quan hệ nhân quả, vì cơ cấu người dùng và môi trường có thể đã đổi. Nếu cần đánh giá chính sách lâu dài, thiết kế đối chứng hoặc thử nghiệm tiếp phù hợp thay vì chỉ so trước và sau.

## Ghi kết luận sao cho người ra quyết định không hiểu quá mức

Một đoạn kết luận tốt nêu đồng thời đối tượng, độ lớn tác động, độ bất định, trạng thái giả thuyết và hành động còn phụ thuộc điều kiện nào.

Ví dụ kết luận cho tình huống đã tính:

> Với nhóm tài khoản không quá 30 ngày tuổi tại phân bổ, B tăng tỷ lệ tạo và chia sẻ bảng trong bảy ngày khoảng 3 điểm phần trăm. Khoảng Bonferroni của giả thuyết này là từ +1,47 đến +4,53 điểm phần trăm trong họ ba giả thuyết đã định trước. Phân tích tương tác cũng hỗ trợ khác biệt so với nhóm lâu năm trên thang tuyệt đối. Chưa có bằng chứng đủ cho lợi ích chung; chưa chứng minh không có hại ở người lâu năm. Đề xuất đánh giá triển khai B cho người mới, giữ A cho người lâu năm, sau khi kiểm tra chỉ số bảo vệ, chi phí và khả năng xác định nhóm tại thời điểm phục vụ.

Không viết:

> B thất bại tổng thể nhưng thắng chắc ở người mới, người lâu năm không bị ảnh hưởng, nên ra mắt ngay.

Câu thứ hai vừa biến “chưa rõ” thành “không có tác động”, vừa bỏ qua độ bất định và điều kiện triển khai.

Một báo cáo đủ để người khác kiểm tra nên lưu lại: kế hoạch có mốc thời gian; các phân khúc đã xét; số lượng và số thành công theo nhánh; định nghĩa chỉ số; tác động tuyệt đối cùng tương đối nếu có ích; khoảng tin cậy và trạng thái điều chỉnh; kiểm định tương tác; vấn đề dữ liệu; phần khám phá; quyết định, người chịu trách nhiệm và câu hỏi cần kiểm chứng tiếp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ phân tích người đã bấm nút hoặc hoàn tất onboarding sau phân bổ | B thay đổi thành phần người được giữ lại; hai nhánh không còn tương đương trong lát cắt đó | Sai: nhóm “đã hoàn tất onboarding”. Đúng: nhóm theo hoạt động trước phân bổ, giữ mọi tài khoản theo nhánh ban đầu trong phân tích chính |
| Thấy iOS có ý nghĩa còn Android không, rồi tuyên bố hai nhóm khác tác động | p-value khác nhau có thể chỉ do độ chính xác khác nhau; dễ tạo chính sách phân biệt không có căn cứ | Ước lượng trực tiếp `Δ_iOS − Δ_Android` và khoảng của tương tác trên thang đã chọn, rồi áp dụng kế hoạch nhiều kiểm định |
| Dò nhiều ngưỡng rồi chỉ báo cáo tổ hợp có p nhỏ nhất | Bỏ qua quá trình lựa chọn làm bằng chứng bị phóng đại và dự báo giá trị quá lạc quan | Ghi toàn bộ không gian tìm kiếm, gắn nhãn khám phá và khóa giả thuyết xác nhận trên dữ liệu mới; không viết lại kế hoạch ban đầu |
| Vừa nhân p-value với ba, vừa so với α chia ba | Điều chỉnh hai lần làm ngưỡng khắt khe hơn kế hoạch và có thể bỏ lỡ bằng chứng hợp lệ | Chọn một cách tương đương: so p thô với `0,05/3`, hoặc so p đã điều chỉnh `min(3p, 1)` với `0,05` |
| Dùng số phiên làm cỡ mẫu dù phân bổ theo tài khoản hoặc workspace | Các quan sát phụ thuộc bị coi là độc lập, làm sai số nhỏ và khoảng tin cậy hẹp giả | Gộp kết quả ở cấp tài khoản khi chỉ số theo tài khoản; với phân bổ cụm, dùng phương pháp sai số theo cụm đúng thiết kế |
| Ghi “không hại” vì tác động âm có p > 0,05 | Không bác bỏ tác động bằng 0 không loại trừ thiệt hại lớn; nhóm nhỏ có thể thiếu lực | So độ bất định với biên rủi ro định trước bằng phân tích phù hợp; ghi “chưa đủ bằng chứng an toàn” nếu vẫn chứa mức hại không chấp nhận được |

## Bài thực hành

Các bài dùng dữ liệu giả định độc lập; không cộng dồn người dùng hoặc kết quả giữa các bài.

### Bài 1 — Tính giá trị của hai chính sách

**Đầu vào:** Tác động B so với A ở người mới là +3 điểm phần trăm; ở người lâu năm là −1 điểm phần trăm. Quần thể mục tiêu có 40% người mới và 60% người lâu năm; các nhóm không chồng lấp và bao phủ toàn bộ quần thể.

**Yêu cầu đầu ra:** Tính tác động tuyệt đối dự kiến khi a) đưa B cho tất cả; b) chỉ đưa B cho người mới, giữ A cho người lâu năm, cùng so với A cho tất cả. Nêu giả định chính và một lý do chưa thể quyết định chỉ từ hai ước lượng điểm.

### Bài 2 — Đọc đúng khác biệt giữa hai nhóm

**Đầu vào:** iOS có tác động ước lượng +2 điểm phần trăm, p = 0,03; Android có tác động +1,8 điểm phần trăm, p = 0,18. Các p-value là hai phía, chưa điều chỉnh. Chưa có khoảng cho tương tác hay dữ liệu bảo vệ. Đội kết luận “chỉ triển khai cho iOS vì Android không hiệu quả”.

**Yêu cầu đầu ra:** Viết hai điểm phản biện kết luận; tính ước lượng chênh lệch hai tác động; liệt kê thông tin còn thiếu để đánh giá chênh lệch đó. Không suy ra sai số của tương tác bằng phép trừ hai p-value.

### Bài 3 — Xử lý trường hợp chưa loại trừ tác hại

**Đầu vào:** Một nhóm có khoảng tin cậy 95% cho tác động là [−4; +2] điểm phần trăm. Ngưỡng tổn thất không thể chấp nhận là −1 điểm phần trăm. p-value cho kiểm định tác động bằng 0 lớn hơn 0,05; chưa có phân tích không thua kém theo biên này. Đội muốn đánh dấu “đạt an toàn”.

**Yêu cầu đầu ra:** Ghi trạng thái phù hợp; giải thích bằng vị trí của khoảng so với biên −1; nêu cách đánh giá tiếp và giới hạn kết luận hiện tại. Không diễn giải khoảng là xác suất 95% tác động nằm bên trong.

### Bài 4 — Thiết kế xác nhận sau khám phá

**Đầu vào:** Sau khi kết quả chung chưa rõ, PM thử bốn ngưỡng tuổi tài khoản, ba nền tảng và năm chỉ số, rồi chọn tổ hợp tuổi tài khoản không quá 14 ngày, Android, chỉ số tạo và chia sẻ bảng trong bảy ngày, có p = 0,02. Chưa công bố kế hoạch phân khúc trước; chưa có dữ liệu bảo vệ. Không biết số phép thử thực tế hay quan hệ phụ thuộc của chúng.

**Yêu cầu đầu ra:** Viết nhãn báo cáo cho phát hiện và một kế hoạch xác nhận sáu trường: giả thuyết/cơ chế; định nghĩa nhóm và đơn vị phân bổ; chỉ số/cửa sổ; họ kiểm định/phương pháp; cỡ mẫu/quy tắc kết thúc; điều kiện triển khai. Phân biệt thông tin đã có với lựa chọn phải khóa trước lần thử mới; không bịa cỡ mẫu hay mức rủi ro chung từ p = 0,02.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài 1–4</summary>

**Bài 1.** a) `0,4 × 3 + 0,6 × (−1) = +0,6 điểm phần trăm`. b) `0,4 × 3 + 0,6 × 0 = +1,2 điểm phần trăm` so với A cho tất cả. Chính sách thứ hai không cho B tác động lên nhóm lâu năm nên hạng tử của nhóm đó bằng 0. Giả định tác động nhóm giữ nguyên ở quần thể mục tiêu và không có ảnh hưởng lan truyền làm thay đổi tác động chính sách. Các con số là ước lượng điểm; còn phải tính độ bất định, chỉ số bảo vệ và chi phí duy trì chính sách.

**Bài 2.** Chênh lệch ước lượng là `2 − 1,8 = +0,2 điểm phần trăm`, không phải chênh lệch p-value. Hai phản biện: không có ý nghĩa ở Android không chứng minh không có tác động; hai nhãn ý nghĩa khác nhau không chứng minh hai tác động khác nhau. Cần sai số/khoảng của tương tác theo thiết kế, trạng thái định trước của giả thuyết và quy tắc nhiều kiểm định. Hai ước lượng khá gần nhau; muốn quyết định chính sách còn cần lợi ích tối thiểu, chỉ số bảo vệ và chi phí tách trải nghiệm.

**Bài 3.** Ghi **chưa đủ bằng chứng để xác nhận an toàn theo biên −1**, không ghi đạt. Khoảng vẫn chứa mức thiệt hại vượt ngưỡng −1 điểm phần trăm. Kiểm định “khác 0” không chứng minh “không giảm quá 1 điểm phần trăm”. Cần thiết kế và phân tích không thua kém theo biên rủi ro đã định, với khả năng phát hiện và kiểm soát sai lầm thích hợp; nếu cần dữ liệu mới, khóa kế hoạch trước khi thu thập. Quyết định phòng ngừa có thể giữ A, nhưng chưa được tuyên bố B chắc chắn gây hại từ khoảng này.

**Bài 4.** Nhãn phù hợp: “Phát hiện khám phá sau khi tìm nhiều lát cắt; chưa xác nhận”. Công khai các ngưỡng, nền tảng, chỉ số và lựa chọn thực tế đã thử; không thể biết mức sai lầm chung chỉ từ p-value của tổ hợp được chọn, cũng không mặc định có 60 phép thử độc lập. Một kế hoạch xác nhận khả thi:

| Trường | Nội dung gợi ý cần khóa trước lần thử mới |
|---|---|
| Giả thuyết / cơ chế | Ứng viên: mẫu gợi ý giúp tài khoản Android mới bắt đầu công việc vì chưa có quy trình riêng. Kiểm tra cơ chế và chất lượng log, không lấy p nhỏ làm lý do duy nhất |
| Nhóm / phân bổ | Quần thể là tài khoản Android không quá 14 ngày tuổi tại lần đủ điều kiện; lưu nhãn và xử lý thiếu theo quy tắc có trước. Đề xuất ngẫu nhiên A/B theo tài khoản nếu đã kiểm tra không có lan truyền; nếu có cộng tác, phải xem lại thiết kế cụm |
| Chỉ số / cửa sổ | Tỷ lệ tài khoản tạo và chia sẻ ít nhất một bảng trong bảy ngày sau phân bổ; mỗi tài khoản thành công tối đa một lần; chỉ phân tích khi đủ cửa sổ theo kế hoạch |
| Họ / phương pháp | Nếu chỉ xác nhận tác động trong quần thể này, định trước một giả thuyết chính và mức sai lầm. Nếu tuyên bố “tốt hơn nhóm còn lại”, phải có nhóm đối chiếu nền, tương tác và kế hoạch nhiều kiểm định; thử chỉ riêng nhóm mục tiêu không xác nhận được tương tác |
| Cỡ mẫu / kết thúc | Tính trước theo tỷ lệ nền từ nguồn độc lập, mức tác động thiết kế, lực kiểm định và đơn vị phân bổ; hiện chưa đủ dữ kiện để ghi con số. Khóa thời lượng hoặc số đơn vị và quy tắc dừng, dùng dữ liệu độc lập với quá trình lựa chọn |
| Triển khai | Khóa ngưỡng lợi ích, biên chỉ số bảo vệ, khả năng xác định nhóm và chi phí chấp nhận được trước lần thử mới; giữ A nếu thiếu kết quả bảo vệ hoặc chưa đạt điều kiện |

Kế hoạch phân biệt giả thuyết mới với kết quả cũ, nên không viết lại lịch sử thành “đã định trước”. Tác động được xác nhận trong một nhóm cũng chưa tự chứng minh nhóm đó được lợi nhiều hơn các nhóm khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nên chụp tuổi tài khoản tại phân bổ thay vì đổi nhãn phân khúc khi tài khoản qua ngày thứ 30?
2. “B giúp người mới” và “B giúp người mới nhiều hơn người lâu năm” tương ứng với hai đại lượng nào?
3. Bonferroni có đòi hỏi các phép kiểm định độc lập không? Điều kiện nào vẫn phải có để bảo đảm kiểm soát sai lầm?
4. FDR 5% có nghĩa mỗi phân khúc được chọn có 95% xác suất kết luận đúng không? Vì sao?
5. Cỡ mẫu đủ phát hiện tác động chung có luôn đủ phát hiện tương tác không? Nhóm nhỏ làm thay đổi điều gì?
6. Vì sao dữ liệu sau ra mắt tăng so với trước ra mắt chưa tái xác nhận tác động nhân quả của chính sách phân khúc?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án câu 1–6</summary>

1. **Để giữ cố định câu hỏi và thành phần nhóm.** Mốc chụp dùng thông tin trước can thiệp; đổi nhãn giữa cửa sổ làm thay quần thể so sánh. Chính sách có nhóm động cần được thiết kế và đánh giá riêng.
2. **Lần lượt là `Δ_mới` và `Δ_mới − Δ_lâu_năm`.** Đại lượng thứ hai là tương tác trên thang đã chọn; kiểm định một tác động nhóm không thay thế kiểm định chênh lệch hai tác động.
3. **Không cần độc lập để có bảo đảm Bonferroni.** Vẫn phải xác định họ giả thuyết đúng phạm vi, từng phép kiểm định/khoảng riêng phải hợp lệ và áp dụng mức điều chỉnh đúng kế hoạch. Điều chỉnh này không chữa lỗi dữ liệu, chọn nhóm hậu nghiệm hoặc xem liên tục ngoài thiết kế.
4. **Không.** FDR kiểm soát kỳ vọng của tỷ lệ phát hiện sai trong tập phát hiện theo thủ tục và giả định của nó, không gán xác suất đúng 95% cho từng phân khúc. Nó cũng không đồng nghĩa xác suất có bất kỳ phát hiện sai nào chỉ là 5%.
5. **Không luôn đủ.** Tương tác là chênh lệch các tác động nên có độ bất định riêng; nhóm ít lưu lượng thường có ít thông tin và khoảng rộng. Phải thiết kế khả năng phát hiện cho quyết định phân khúc, không suy từ tổng cỡ mẫu.
6. **Vì thiếu đối chứng đồng thời phù hợp.** Cơ cấu người dùng, chiến dịch hoặc môi trường có thể thay đổi cùng lúc; so trước–sau không tách được chúng khỏi chính sách. Cần thiết kế đối chứng/thử nghiệm tiếp nếu muốn kết luận nhân quả mới.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa nhóm bằng dữ liệu trước can thiệp; lưu nguồn, mốc chụp và quy tắc cho nhãn thiếu.
- [ ] Đơn vị phân bổ khớp đơn vị phân tích; sự phụ thuộc theo tài khoản/workspace đã được xử lý.
- [ ] Chỉ số, mẫu số và cửa sổ theo dõi được khóa; mọi đơn vị phân tích đã đủ cửa sổ theo quy tắc.
- [ ] Phân bổ, sự kiện trùng/thiếu và tính tương đương của ghi log A/B đã được kiểm tra trước diễn giải.
- [ ] Báo cáo tác động chung, tác động nhóm và tương tác đúng thang; không suy tương tác từ hai nhãn p-value.
- [ ] Họ giả thuyết, mức sai lầm, phương pháp điều chỉnh và quy tắc dừng đã được ghi trước; không điều chỉnh hai lần.
- [ ] Mỗi ước lượng có độ bất định và nhãn khoảng riêng lẻ/đồng thời; nhóm nhỏ không bị tuyên bố an toàn chỉ vì p > 0,05.
- [ ] Tách phần khám phá và xác nhận; lưu cả lát cắt bất lợi, không mở lại tập giữ lại để tiếp tục chọn giả thuyết.
- [ ] Phiếu quyết định ghi rõ chính sách, tỷ trọng quần thể, chỉ số bảo vệ còn thiếu, chi phí và người chốt; chưa đủ dữ kiện thì chưa phê duyệt.
- [ ] Quy tắc phục vụ cho nhóm thiếu nhãn, đổi tuổi và sự cố đã xác định; quyền truy cập dữ liệu nhạy cảm, giám sát và quay về A đã được kiểm tra.

## Ghi nhớ

Điểm cần giữ lại khi làm sản phẩm: **đặt câu hỏi phân khúc trước, so sánh tác động trực tiếp, báo cáo cả độ bất định và quá trình tìm kiếm, rồi chỉ hành động ở mức bằng chứng thực sự hỗ trợ**.

## Tài liệu tham khảo

1. [NIST/SEMATECH e-Handbook — Bonferroni’s method](https://www.itl.nist.gov/div898/handbook/prc/section4/prc473.htm). Tra cứu bất đẳng thức Bonferroni và cách xây dựng khoảng đồng thời cho một tập so sánh đã chọn trước; dùng để đọc trạng thái điều chỉnh của khoảng trong bài.
2. [Brookes và cộng sự — Subgroup analyses in randomized trials: risks of subgroup-specific analyses; power and sample size for the interaction test](https://pubmed.ncbi.nlm.nih.gov/15066682/). Nghiên cứu mô phỏng gốc về rủi ro kiểm định riêng từng nhóm và khả năng phát hiện tương tác; bản ghi và tóm tắt tại NLM/PubMed.
3. [Sun và cộng sự — Credibility of claims of subgroup effects in randomised controlled trials: systematic review](https://www.bmj.com/content/344/bmj.e1553). Tra cứu cách đánh giá độ tin cậy của tuyên bố phân nhóm, gồm giả thuyết định trước và kiểm định tương tác. Nghiên cứu ở bối cảnh y học; phiếu quyết định sản phẩm trong bài là ví dụ chuyển dụng phương pháp, không phải kết quả trực tiếp của nghiên cứu.
