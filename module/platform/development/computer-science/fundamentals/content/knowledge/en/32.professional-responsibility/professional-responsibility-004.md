# Khả năng giải thích, minh bạch và truy nguyên quyết định

Một chương trình không chỉ tính toán và trả về kết quả; nhiều chương trình còn đưa ra **quyết định**: chọn bài học tiếp theo, từ chối một yêu cầu đăng nhập, xếp thứ tự kết quả tìm kiếm, đánh dấu giao dịch bất thường hoặc cấp quyền truy cập. Khi quyết định ảnh hưởng đến con người, việc chương trình “chạy đúng” về mặt cú pháp hoặc vượt qua bộ kiểm thử chưa đủ để chứng minh quyết định đó phù hợp và có trách nhiệm.

Trong học phần **COMPUTER_SCIENCE_FUNDAMENTALS**, chúng ta xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp, đồng thời kết nối với cách chương trình hoạt động trên hệ điều hành, mạng và cơ sở dữ liệu. Những kiến thức đó là nền tảng để trả lời ba câu hỏi quan trọng của **Trách nhiệm nghề nghiệp**:

1. **Giải thích:** Vì sao hệ thống đưa ra kết quả này?
2. **Minh bạch:** Người sử dụng và người chịu trách nhiệm biết được gì về cách hệ thống hoạt động, dữ liệu được dùng và giới hạn của nó?
3. **Truy nguyên:** Có thể lần ngược từ một quyết định cụ thể về dữ liệu đầu vào, quy tắc, phiên bản phần mềm và các bước xử lý đã tạo ra nó không?

Bài học trình bày khái niệm, kiến trúc và kỹ thuật cần thiết để xây dựng các quyết định **có thể hiểu, có thể kiểm chứng và có người chịu trách nhiệm**, từ thuật toán có quy tắc rõ ràng đến các hệ thống sử dụng mô hình thống kê hoặc trí tuệ nhân tạo.

## 1. Quyết định của chương trình là gì?

Một quyết định có thể xem như kết quả của hàm:

\[
y = f(x, r, c, s)
\]

Trong đó:

- **x**: dữ liệu đầu vào, chẳng hạn kết quả bài kiểm tra hoặc yêu cầu truy cập.
- **r**: quy tắc, thuật toán hoặc mô hình được dùng.
- **c**: cấu hình, ngưỡng, danh mục điều kiện và chính sách.
- **s**: trạng thái hệ thống và bối cảnh tại thời điểm ra quyết định, ví dụ thời gian, dữ liệu đã cập nhật, quyền của người dùng.
- **y**: kết quả, chẳng hạn “đề xuất ôn tập đệ quy” hoặc “yêu cầu bị từ chối”.

Công thức trên là mô hình khái niệm. Hệ thống thực tế có thể còn sử dụng dịch vụ từ xa, dữ liệu ngẫu nhiên, xử lý bất đồng bộ và mô hình học máy. Vì vậy, muốn giải thích một quyết định cụ thể, phải biết **đầu vào và điều kiện thực sự đã được sử dụng tại thời điểm quyết định**, không chỉ đọc mã nguồn hiện tại.

**Ví dụ:** Người học chưa được mở bài “Đồ thị” vì chưa hoàn thành “Cấu trúc dữ liệu cơ bản”. Một câu trả lời hữu ích phải nêu điều kiện tiên quyết nào chưa đạt và người học có thể làm gì tiếp theo. Một thông báo chung như “Lỗi hệ thống” không giúp hiểu hoặc sửa vấn đề.

### 1.1. Phân biệt các khái niệm gần nhau

| Khái niệm | Câu hỏi trọng tâm | Sản phẩm hoặc bằng chứng |
| --- | --- | --- |
| **Khả năng giải thích (explainability)** | Vì sao kết quả này xuất hiện, yếu tố nào ảnh hưởng? | Lý do, quy tắc kích hoạt, mức đóng góp hoặc diễn giải dễ hiểu. |
| **Khả năng diễn giải (interpretability)** | Con người có thể hiểu trực tiếp cơ chế hoặc cấu trúc đưa ra kết quả đến mức nào? | Quy tắc đơn giản, cây quyết định nhỏ, công thức và ý nghĩa tham số. |
| **Minh bạch (transparency)** | Người liên quan được biết gì về mục đích, dữ liệu, cách vận hành và giới hạn? | Tài liệu, thông báo, phạm vi sử dụng, vai trò và quy trình giải quyết khiếu nại. |
| **Truy nguyên (traceability)** | Quyết định cụ thể xuất phát từ đâu và đi qua những bước nào? | Mã quyết định, phiên bản, dấu thời gian, tham chiếu dữ liệu, vết xử lý. |
| **Khả năng tái lập (reproducibility)** | Có thể tạo lại cùng kết quả trong điều kiện đã ghi nhận không? | Phiên bản mã, cấu hình, dữ liệu, thư viện, hạt giống ngẫu nhiên khi cần. |
| **Khả năng kiểm toán (auditability)** | Người có thẩm quyền có thể kiểm tra quy trình và bằng chứng ra quyết định không? | Bản ghi đủ tin cậy, chính sách lưu giữ, phân quyền, kết quả kiểm tra. |
| **Trách nhiệm giải trình (accountability)** | Ai chịu trách nhiệm khi quyết định sai hoặc gây hại; cách khắc phục là gì? | Người phụ trách, cơ chế phản hồi, đánh giá, sửa lỗi và giám sát. |

Các khái niệm hỗ trợ lẫn nhau nhưng không tương đương. Hệ thống có thể lưu đầy đủ lịch sử kỹ thuật nhưng thông báo cho người dùng một câu khó hiểu. Ngược lại, giao diện có thể đưa ra lời giải thích nghe hợp lý nhưng thiếu dấu vết để kiểm chứng lời giải thích đó có khớp với quyết định thực tế hay không.

### 1.2. Một lời giải thích tốt cần những gì?

Một lời giải thích có ích thường đáp ứng bốn tiêu chí:

- **Trung thực với cơ chế:** phản ánh dữ liệu, quy tắc hoặc mô hình thực sự tham gia vào quyết định; tránh sáng tác lý do hợp lý sau khi có kết quả.
- **Đúng đối tượng:** dùng khái niệm người nhận hiểu được. Người học cần hướng dẫn hành động; kỹ sư cần phiên bản quy tắc và dấu vết.
- **Đủ cụ thể:** nói được yếu tố liên quan đến **quyết định này**, thay vì chép nguyên chính sách chung.
- **Có thể kiểm chứng và sửa sai:** khi có sai sót ở dữ liệu hoặc quy tắc, tồn tại con đường xác định và xử lý.

Ví dụ, “Bài Đồ thị hiện bị khóa vì chưa hoàn thành Bài Cấu trúc dữ liệu cơ bản” cụ thể và có thể hành động hơn “Bạn không đủ điều kiện”. Tuy nhiên, nếu bài tiên quyết thực tế đã hoàn thành mà hệ thống đồng bộ chậm, lời giải thích đó chỉ mô tả trạng thái hệ thống đang sử dụng; người học vẫn cần cách báo lỗi để sửa dữ liệu.

## 2. Ai cần lời giải thích và minh bạch đến mức nào?

Không phải mọi người cần xem mã nguồn, trọng số mô hình hay thông tin nội bộ của hệ thống. Một phần của trách nhiệm nghề nghiệp là đưa thông tin **đúng mức, đúng ngữ cảnh và không làm lộ dữ liệu của người khác**.

| Đối tượng | Cần biết | Hình thức phù hợp |
| --- | --- | --- |
| Người dùng cuối | Quyết định ảnh hưởng đến mình ra sao, lý do chính, cách sửa hoặc phản hồi | Thông báo ngắn, dễ hiểu; đường dẫn tới tiêu chí và kênh hỗ trợ |
| Lập trình viên | Nhánh logic, đầu vào, cấu hình, phiên bản, lỗi tích hợp | Log có cấu trúc, mã quyết định, truy vết yêu cầu, bài kiểm thử |
| Kiểm thử viên | Điều kiện nào tạo kết quả, trường hợp biên, khả năng lặp lại | Kịch bản kiểm thử, bảng quyết định, bản ghi đầu vào và đầu ra mẫu |
| Nhóm vận hành | Hệ thống nào tác động, thời điểm lỗi, thay đổi cấu hình | Dấu thời gian, mã phiên bản, correlation ID, biểu đồ và cảnh báo |
| Người phụ trách sản phẩm | Mục tiêu, phạm vi áp dụng, chất lượng và giới hạn của thuật toán | Tài liệu yêu cầu, tiêu chí đánh giá, thống kê sai sót và phản hồi |
| Người kiểm toán hoặc giám sát được ủy quyền | Chính sách nào áp dụng, có bằng chứng đầy đủ và đáng tin không | Hồ sơ phiên bản, nguồn dữ liệu, lịch sử phê duyệt và kiểm tra |

**Tính minh bạch không đồng nghĩa công khai mọi dữ liệu.** Không nên tiết lộ token xác thực, dữ liệu cá nhân của người khác hoặc chi tiết có thể giúp vượt qua cơ chế an ninh. Tuy nhiên, việc bảo vệ bí mật kỹ thuật không phải lý do để che giấu những thông tin cần thiết cho người bị ảnh hưởng hiểu, kiểm tra và khiếu nại quyết định.

## 3. Giải thích quyết định bằng logic và thuật toán

Với thuật toán dựa trên quy tắc, thường có thể tạo lời giải thích ngay trong lúc tính toán. Đây là cách đáng tin hơn việc chỉ xem đầu ra và đoán nguyên nhân.

### 3.1. Bảng quyết định và điều kiện rõ ràng

Giả sử bài học có điều kiện mở khóa là **đã hoàn thành bài tiên quyết**. Một bảng quyết định đơn giản:

| Đã hoàn thành tiên quyết? | Bài đang mở theo lịch? | Kết quả | Mã lý do |
| --- | --- | --- | --- |
| Không | Có hoặc không | Chưa mở khóa | PREREQUISITE_UNMET |
| Có | Không | Chưa mở khóa | NOT_RELEASED |
| Có | Có | Cho phép truy cập | ELIGIBLE |

Nếu có nhiều điều kiện không đạt, hệ thống phải quyết định sẽ hiển thị **một lý do ưu tiên** hay **danh sách đầy đủ các lý do**; thứ tự kiểm tra và quy tắc ưu tiên cần được ghi rõ. Không được nói rằng thiếu tiên quyết là lý do duy nhất nếu hệ thống đồng thời khóa bài vì chưa đến lịch công bố.

Việc tách **mã lý do** khỏi thông báo giúp vừa có tính ổn định kỹ thuật, vừa có thể dịch sang nhiều ngôn ngữ:

~~~json
{
  "decision_id": "demo-lesson-access-17",
  "outcome": "denied",
  "reason_codes": ["PREREQUISITE_UNMET"],
  "message_vi": "Hãy hoàn thành Cấu trúc dữ liệu cơ bản trước khi học Đồ thị."
}
~~~

Mã lý do là kết quả của logic quyết định, không phải câu giải thích được tự động bịa sau đó. Bản ghi này chỉ là ví dụ minh họa; một hệ thống thực tế phải giới hạn quyền xem và bảo vệ các trường định danh nếu có.

### 3.2. Các loại câu hỏi giải thích

| Câu hỏi | Minh họa | Kỹ thuật hỗ trợ |
| --- | --- | --- |
| **Vì sao?** | Vì sao đề xuất bài Đệ quy? | Ghi quy tắc hoặc yếu tố ảnh hưởng và trọng số được áp dụng. |
| **Vì sao không?** | Vì sao không đề xuất bài Đồ thị? | Lưu lý do loại trừ hoặc điều kiện tiên quyết chưa đạt. |
| **Nếu thay đổi thì sao?** | Nếu hoàn thành bài tiên quyết, gợi ý có đổi không? | Chạy thử trên bản sao đầu vào với thay đổi được kiểm soát. |
| **Điều gì đã xảy ra?** | Yêu cầu đã qua những dịch vụ nào? | Tracing phân tán và nhật ký sự kiện có liên kết. |
| **Có ai can thiệp?** | Ai đã duyệt ngoại lệ mở bài? | Nhật ký phê duyệt, người chịu trách nhiệm và lý do can thiệp. |

Câu trả lời “nếu thay đổi thì sao” là **phân tích giả định** dựa trên mô hình hiện tại; nó không tự động chứng minh mối quan hệ nhân quả ngoài đời thực. Thay một đặc trưng trong dữ liệu có thể tạo ra tổ hợp không hợp lý hoặc không thể thực hiện.

### 3.3. Từ điều kiện logic đến cấu trúc dữ liệu

Khả năng giải thích phụ thuộc vào cách biểu diễn quyết định. Một chuỗi điều kiện phức tạp với nhiều nhánh ẩn khó kiểm tra hơn cấu trúc quy tắc có tên, độ ưu tiên và mã lý do.

Ví dụ, mỗi quy tắc có thể được biểu diễn bằng:

- **rule_id:** định danh ổn định của quy tắc.
- **version:** phiên bản quy tắc đang áp dụng.
- **condition:** điều kiện kiểm tra trên dữ liệu đã chuẩn hóa.
- **outcome:** hành động hoặc trạng thái khi điều kiện đúng.
- **reason_code:** lý do dùng cho truy nguyên và giải thích.
- **priority:** mức ưu tiên khi nhiều quy tắc cùng khớp.

Không nhất thiết xây dựng một “rule engine” riêng cho chương trình nhỏ. Một hàm đơn giản vẫn có thể dễ giải thích nếu điều kiện, tham số, thứ tự xử lý và kết quả trung gian được đặt tên rõ ràng.

## 4. Thuật toán chấm điểm và mô hình học máy khó giải thích hơn ở đâu?

Với một hệ thống xếp hạng, người dùng thường nhìn thấy **kết quả cuối**, trong khi nhiều yếu tố đóng góp vào điểm số. Với mô hình học máy, quan hệ giữa đầu vào và đầu ra có thể được học từ dữ liệu, không nằm trong danh sách quy tắc bằng ngôn ngữ tự nhiên.

Cần phân biệt hai hướng tiếp cận:

1. **Giải thích được ngay theo thiết kế (intrinsic interpretability):** dùng mô hình hoặc quy tắc mà cơ chế tương đối dễ hiểu, như công thức chấm điểm tuyến tính nhỏ, cây quyết định gọn hay danh sách quy tắc rõ ràng.
2. **Giải thích sau quyết định (post-hoc explanation):** dùng một phương pháp bổ trợ để ước lượng hoặc mô tả hành vi của mô hình khó hiểu hơn, chẳng hạn độ quan trọng của đặc trưng, ví dụ tương tự hoặc phân tích giả định.

| Cách tiếp cận | Có thể giúp trả lời | Giới hạn cần nói rõ |
| --- | --- | --- |
| Quy tắc và lý do được sinh trực tiếp | Nhánh logic nào quyết định kết quả | Dễ khó hiểu khi luật quá nhiều, chồng chéo hoặc phụ thuộc trạng thái. |
| Công thức cộng điểm với thành phần rõ ràng | Thành phần nào cộng bao nhiêu điểm | Trọng số là lựa chọn thiết kế, không mặc nhiên phản ánh công bằng hoặc quan hệ nhân quả. |
| Feature importance | Biến nào có liên hệ lớn với dự đoán theo phương pháp đo | Độ quan trọng tổng thể không nhất thiết giải thích chính xác một trường hợp. |
| Phương pháp như SHAP hoặc LIME | Ước lượng đóng góp cục bộ quanh một dự đoán | Phụ thuộc giả định, dữ liệu nền và cách lấy mẫu; không chứng minh nguyên nhân thực tế. |
| Counterfactual explanation | Trong mô hình, thay đổi đầu vào nào có thể đổi kết quả? | Thay đổi đề xuất có thể không khả thi hoặc không được phép, và không bảo đảm kết quả ngoài đời. |
| Diễn giải bằng mô hình ngôn ngữ | Chuyển dữ liệu, lý do đã kiểm chứng thành ngôn ngữ dễ đọc | Mô hình ngôn ngữ có thể tạo lý do nghe hợp lý nhưng không đúng với thuật toán ra quyết định. |

**Ví dụ:** một mô hình dự đoán nguy cơ bỏ học cho điểm rủi ro cao. Không thể suy ra từ đó rằng người học “không có động lực” nếu mô hình không đo trực tiếp yếu tố này. Đặc biệt, các đặc trưng tương quan với hoàn cảnh cá nhân có thể dẫn tới kết luận không công bằng khi bị hiểu nhầm thành nguyên nhân.

Muốn trung thực, hệ thống phải nêu rõ **đâu là quy tắc thật, đâu là ước lượng giải thích, mức chắc chắn và giới hạn áp dụng**. Một bản tóm tắt do AI tạo cần được ràng buộc với bằng chứng thực tế của quyết định và được kiểm tra trước khi trình bày như lý do chính thức.

## 5. Truy nguyên quyết định qua toàn bộ hệ thống

Một kết quả đôi khi được tạo bởi chuỗi dịch vụ và bản dữ liệu khác nhau. Truy nguyên là khả năng nối các thành phần để trả lời: **“Với quyết định D, dữ liệu và quy tắc nào đã thực sự được dùng, ở phiên bản nào, do thành phần nào xử lý?”**

~~~mermaid
flowchart LR
    A["Nguồn: kết quả học tập"] --> B["Chuẩn hóa / tạo đặc trưng"]
    C["Nguồn: bài học và tiên quyết"] --> B
    B --> S["Ảnh chụp đặc trưng có phiên bản"]
    S --> E["Bộ quyết định"]
    V["Phiên bản thuật toán và cấu hình"] --> E
    E --> O["Kết quả và mã lý do"]
    O --> UI["Thông báo cho người học"]
    S --> T["Hồ sơ truy nguyên được bảo vệ"]
    V --> T
    O --> T
    T --> R["Kiểm tra / xử lý phản hồi"]
~~~

Một sơ đồ như trên giúp chia trách nhiệm theo nguồn dữ liệu, tính toán và cách sử dụng kết quả. Nếu có sự cố, kỹ sư cần biết lỗi xảy ra ở **đầu vào**, **biến đổi dữ liệu**, **quy tắc**, **cấu hình**, **dịch vụ gọi sang** hay **cách hiển thị thông báo**.

### 5.1. Dấu vết nên ghi nhận những gì?

Một quyết định có thể cần các thành phần sau; mức độ chi tiết phải theo rủi ro và mục đích thực tế:

| Thành phần | Vai trò | Lưu ý |
| --- | --- | --- |
| decision_id | Định danh duy nhất để tìm đúng quyết định | Không suy ra danh tính người dùng từ ID nếu không cần. |
| occurred_at | Xác định thời điểm ra quyết định | Ghi thời gian có múi giờ hoặc chuẩn UTC; đồng bộ đồng hồ. |
| correlation_id / trace_id | Liên kết nhiều sự kiện, dịch vụ, yêu cầu | Không dùng mã truy vết như bằng chứng duy nhất cho tính đúng. |
| decision_type và outcome | Biết đã quyết định điều gì và kết quả là gì | Quy ước tên kết quả nhất quán. |
| algorithm_version | Xác định mã hoặc mô hình xử lý | Tránh phiên bản mơ hồ như “latest”. |
| ruleset / config_version | Xác định ngưỡng, quy tắc, cấu hình được áp dụng | Một thay đổi cấu hình có thể đổi kết quả dù mã nguồn giữ nguyên. |
| feature_snapshot_ref | Tham chiếu tới giá trị đầu vào **đã sử dụng** | Chỉ lưu dữ liệu cần thiết và giới hạn thời hạn, quyền truy cập. |
| reason_codes | Các lý do được sinh trong lúc quyết định | Cần có tài liệu ánh xạ mã sang diễn giải. |
| reviewer / override, nếu có | Truy nguồn can thiệp hoặc quyết định thủ công | Ghi quyền hạn, lý do và kết quả điều chỉnh. |

Không nên ghi toàn bộ mật khẩu, token, dữ liệu cá nhân nhạy cảm, HTTP body hoặc mọi đặc trưng vào log chỉ vì “cần truy nguyên”. Có thể lưu **tham chiếu đến ảnh chụp đầu vào được kiểm soát**, mã phiên bản, mã lý do và dữ liệu tổng hợp đủ để phân tích. Nếu phải giữ dữ liệu đầu vào để xử lý khiếu nại, cần có mục đích, quyền truy cập và quy tắc lưu giữ rõ ràng.

### 5.2. Dữ liệu có nguồn gốc và lịch sử biến đổi

**Data lineage (dòng nguồn gốc dữ liệu)** mô tả thông tin được lấy từ nguồn nào và trải qua phép biến đổi nào. Ví dụ:

- Bảng bài làm ghi điểm từng lần luyện tập.
- Một tác vụ tổng hợp tính tỷ lệ trả lời đúng theo chủ đề.
- Hàm gợi ý dùng tỷ lệ đó, trạng thái tiên quyết và mục tiêu học tập.
- Giao diện hiển thị bài được đề xuất.

Nếu tỷ lệ tổng hợp sai vì bỏ sót bài làm, lỗi không nhất thiết nằm ở hàm gợi ý. Dòng nguồn gốc giúp điều tra lỗi **ngược từ đầu ra đến nguồn**. Với hệ thống phân tán, có thể kết hợp correlation ID, tracing và phiên bản dữ liệu để theo dõi nhiều bước bất đồng bộ.

Đừng đồng nhất **nhật ký** với **sự thật tuyệt đối**: log có thể thiếu sự kiện, bị ghi trễ, sai múi giờ, trùng sự kiện hoặc bị sửa bởi người có quyền. Các quyết định quan trọng cần cơ chế ghi nhận đáng tin cậy, phân quyền, giám sát thay đổi và kiểm tra nhất quán.

### 5.3. Truy nguyên, tái lập và kiểm toán khác nhau

- **Truy nguyên:** tìm được đầu vào, phiên bản, đường đi và kết quả đã ghi nhận.
- **Tái lập:** chạy lại với điều kiện tương ứng và nhận cùng đầu ra. Có thể cần dữ liệu tại thời điểm đó, phiên bản mô hình, thư viện, cấu hình, seed, cách sắp xếp, thời gian và trạng thái dịch vụ.
- **Kiểm toán:** đối chiếu quyết định và quy trình với tiêu chí chính sách, yêu cầu kỹ thuật hoặc quy định áp dụng.

Một quyết định dùng dữ liệu thời gian thực có thể truy nguyên được nhưng khó tái lập chính xác nếu nguồn bên ngoài đã thay đổi. Kết quả của mô hình ngẫu nhiên hoặc chạy trên phần cứng khác cũng có thể chênh lệch do tính không xác định. Vì vậy, cần ghi rõ **mức tái lập cam kết được** và điều kiện để đạt mức đó.

## 6. Ví dụ xuyên suốt: thuật toán đề xuất bài học có lý do

Giả sử nền tảng học khoa học máy tính có ba chủ đề: **Mảng**, **Đệ quy** và **Đồ thị**. Bộ gợi ý muốn ưu tiên chủ đề người học còn cần luyện tập, có liên quan mục tiêu và đã đủ điều kiện tiên quyết.

Một thuật toán minh họa, dễ giải thích, dùng hai đại lượng:

- **mastery**: mức thành thạo đã chuẩn hóa trong khoảng 0–100.
- **aligns_with_goal**: bằng 1 khi chủ đề phù hợp mục tiêu người học đang chọn, ngược lại bằng 0.

Bài nào **chưa đạt tiên quyết** bị loại trước bước xếp hạng. Với bài đủ điều kiện, đặt:

\[
\text{gap} = 100 - \text{mastery}
\]

\[
\text{score} = \text{gap} + 15\times\text{aligns\_with\_goal}
\]

Hệ thống chọn bài có **score lớn nhất**; nếu bằng điểm thì so sánh mã bài theo thứ tự từ điển để có quy tắc hòa điểm xác định. Score là **điểm ưu tiên**, không phải xác suất thành công, xác suất bỏ học hay phán đoán về phẩm chất người học.

Giả sử dữ liệu đầu vào là:

| Chủ đề | mastery | Hợp mục tiêu? | Đã đạt tiên quyết? | gap | score hoặc lý do |
| --- | ---: | --- | --- | ---: | --- |
| Mảng | 65 | Không | Có | 35 | 35 |
| Đệ quy | 40 | Có | Có | 60 | 75 |
| Đồ thị | 10 | Có | Không | — | Loại: PREREQUISITE_UNMET |

Kết quả: **đề xuất Đệ quy**. Lời giải thích hữu ích: “Đệ quy được ưu tiên vì mức thành thạo hiện tại là 40/100 và chủ đề khớp mục tiêu học; Đồ thị chưa được xét vì thiếu điều kiện tiên quyết”. Dữ liệu của người học có thể sai hoặc cũ, nên ứng dụng cần cho phép xem tiến độ, báo lỗi và cập nhật lại.

### 6.1. Mã Python tạo đồng thời kết quả và bằng chứng lý do

~~~python
# Minh họa thuật toán dựa trên quy tắc, không phải mô hình dự đoán.
ALGORITHM_VERSION = "recommendation-rules-v1.0"

def recommend_topic(topic_rows):
    evaluations = []
    eligible = []

    for row in topic_rows:
        # Kiểm tra dữ liệu trước khi gọi hàm: mastery thuộc [0, 100].
        topic_id = row["topic_id"]

        if not row["prerequisites_met"]:
            evaluations.append({
                "topic_id": topic_id,
                "status": "excluded",
                "reason_codes": ["PREREQUISITE_UNMET"],
            })
            continue

        gap = 100 - row["mastery"]
        goal_boost = 15 if row["aligns_with_goal"] else 0
        score = gap + goal_boost

        evaluations.append({
            "topic_id": topic_id,
            "status": "eligible",
            "gap": gap,
            "goal_boost": goal_boost,
            "score": score,
            "reason_codes": ["MASTERY_GAP"]
                + (["GOAL_MATCH"] if goal_boost else []),
        })
        eligible.append((score, topic_id))

    if not eligible:
        return {
            "algorithm_version": ALGORITHM_VERSION,
            "selected_topic_id": None,
            "reason_codes": ["NO_ELIGIBLE_TOPIC"],
            "evaluations": evaluations,
        }

    # Điểm giảm dần; nếu bằng điểm, mã chủ đề tăng dần.
    selected = sorted(eligible, key=lambda p: (-p[0], p[1]))[0][1]

    return {
        "algorithm_version": ALGORITHM_VERSION,
        "selected_topic_id": selected,
        "reason_codes": ["HIGHEST_ELIGIBLE_SCORE"],
        "evaluations": evaluations,
    }


sample = [
    {"topic_id": "arrays", "mastery": 65,
     "aligns_with_goal": False, "prerequisites_met": True},
    {"topic_id": "recursion", "mastery": 40,
     "aligns_with_goal": True, "prerequisites_met": True},
    {"topic_id": "graphs", "mastery": 10,
     "aligns_with_goal": True, "prerequisites_met": False},
]
result = recommend_topic(sample)
assert result["selected_topic_id"] == "recursion"
~~~

Trong ví dụ, **evaluations** là dữ liệu trung gian giúp xây dựng lời giải thích và kiểm thử. Không nhất thiết lưu vĩnh viễn toàn bộ danh sách này. Khi dùng thật, phải kiểm tra giá trị đầu vào, phân quyền đọc tiến độ, bảo vệ dữ liệu cá nhân, xác định thời gian giữ vết và làm rõ ai được phép xem lý do chi tiết.

Ưu điểm của cách viết này là **kết quả và lý do được sinh từ cùng một lần tính**, hạn chế tình trạng một hàm chọn bài rồi hàm khác đoán lý do. Tuy nhiên, phép cộng điểm vẫn là quy tắc thiết kế cần được đánh giá: trọng số 15 có hợp lý không, chỉ số mastery có đáng tin không, có làm bất lợi nhóm người học nào không?

### 6.2. Từ kết quả kỹ thuật đến lời giải thích cho người học

Ví dụ đối tượng kết quả rút gọn:

~~~json
{
  "decision_id": "demo-recommendation-42",
  "algorithm_version": "recommendation-rules-v1.0",
  "selected_topic_id": "recursion",
  "reason_codes": ["HIGHEST_ELIGIBLE_SCORE"],
  "selected_factors": {
    "mastery_gap": 60,
    "goal_boost": 15,
    "score": 75
  },
  "other_candidate": {
    "topic_id": "arrays",
    "score": 35
  },
  "excluded": [
    {
      "topic_id": "graphs",
      "reason_code": "PREREQUISITE_UNMET"
    }
  ]
}
~~~

Giao diện không cần hiển thị toàn bộ JSON. Có thể trình bày:

> **Gợi ý: Ôn tập Đệ quy.** Mức thành thạo hiện tại là 40/100, chủ đề phù hợp mục tiêu học và đủ điều kiện tiên quyết. Đồ thị chưa được gợi ý vì còn bài tiên quyết chưa hoàn thành.

Khi người học chọn “Vì sao?”, có thể mở thông tin về cách tính, ngày cập nhật tiến độ và cách sửa dữ liệu sai. Lời giải thích phải bám đúng các trường **đã tạo ra kết quả**. Nếu công thức hoặc phiên bản thay đổi, nội dung giải thích cũng phải được cập nhật và gắn phiên bản tương ứng.

### 6.3. Kiểm thử cả thuật toán lẫn lời giải thích

Đối với ví dụ trên, kiểm thử có thể bao gồm:

| Kịch bản | Kết quả mong đợi | Điều phải kiểm tra trong lý do |
| --- | --- | --- |
| Đệ quy 75 điểm, Mảng 35 điểm | Chọn Đệ quy | Ghi đúng các thành phần 60 và 15. |
| Đồ thị chưa đủ tiên quyết dù có điểm tiềm năng cao | Không chọn Đồ thị | Có mã PREREQUISITE_UNMET. |
| Hai bài cùng điểm | Chọn bài có mã đứng trước theo quy tắc | Lý do không tự nhận có bài “điểm cao hơn”. |
| Không bài nào đủ tiên quyết | Không có gợi ý | Có NO_ELIGIBLE_TOPIC; tránh trả về kết quả rỗng khó hiểu. |
| mastery âm, lớn hơn 100 hoặc bị thiếu | Báo lỗi hoặc xử lý hợp lệ tại bước xác thực dữ liệu | Không giải thích dựa trên điểm không hợp lệ. |
| Dữ liệu tiến độ cập nhật trong lúc tính | Có quy ước đọc ảnh chụp nhất quán hoặc xử lý đồng bộ | Có thể truy nguyên phiên bản dữ liệu đã dùng. |

Một bài kiểm thử chỉ so sánh **selected_topic_id** chưa đủ để chứng minh lời giải thích đúng. Nên kiểm tra các **reason_codes**, điểm thành phần, quy tắc loại trừ và sự nhất quán giữa thông báo với quyết định.

## 7. Thiết kế hồ sơ truy nguyên và nhật ký kiểm toán

Trong hệ thống thực, cần lưu đủ thông tin để điều tra khi người học phản hồi: “Hôm qua tôi thấy hệ thống gợi ý Đệ quy, hôm nay lại gợi ý Mảng, vì sao?”. Một bản ghi tối thiểu có thể giữ tham chiếu tới **ảnh chụp dữ liệu đặc trưng**, phiên bản thuật toán, đầu ra và mã lý do.

Ví dụ lược đồ PostgreSQL minh họa:

~~~sql
CREATE TABLE recommendation_decision_audit (
    decision_id UUID PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL,
    learner_key UUID NOT NULL,
    algorithm_version TEXT NOT NULL,
    feature_snapshot_ref UUID NOT NULL,
    selected_topic_id TEXT,
    reason_codes TEXT[] NOT NULL,
    correlation_id TEXT
);
~~~

Lược đồ trên chỉ minh họa cấu trúc **truy nguyên**, chưa phải toàn bộ thiết kế bảo mật. Các trường learner_key, feature_snapshot_ref và correlation_id có thể liên kết với dữ liệu cá nhân. Cần xác định căn cứ xử lý, quyền truy cập, thời gian lưu, bảo vệ dữ liệu, quy trình xóa và kiểm soát truy vấn. Tham chiếu đến snapshot chỉ có ích khi snapshot được quản lý và có thể truy xuất **trong thời hạn cần thiết**.

Nếu yêu cầu tái lập chính xác cao hơn, có thể cần phiên bản mã nguồn/commit, quy tắc làm tròn số, phiên bản thư viện, trạng thái hoặc bản chụp cơ sở dữ liệu, seed ngẫu nhiên và kết quả gọi dịch vụ phụ thuộc. **Ghi một mã hash** có thể giúp đối chiếu tính toàn vẹn của dữ liệu đã biết, nhưng hash đơn lẻ không chứng minh dữ liệu đầu vào đúng, sự kiện đã thực sự xảy ra hoặc log không thể bị chỉnh sửa.

### 7.1. Quy trình ghi dấu vết an toàn

1. Khi bắt đầu xử lý, tạo **decision_id** và liên kết với yêu cầu qua **correlation_id** khi cần.
2. Lấy dữ liệu từ các nguồn được phép, ghi nhận **phiên bản hoặc tham chiếu snapshot** theo chính sách.
3. Chạy thuật toán với mã và cấu hình có phiên bản rõ ràng.
4. Tạo **outcome** và **reason_codes** ngay tại các bước quyết định.
5. Ghi bản ghi truy nguyên theo nguyên tắc **tối thiểu**, bảo đảm không log bí mật hoặc dữ liệu người khác một cách không cần thiết.
6. Hiển thị lời giải thích phù hợp cho người dùng và cung cấp kênh phản hồi.
7. Dùng dấu vết để điều tra, sửa dữ liệu hoặc quy tắc khi có lỗi; ghi lại việc can thiệp có thẩm quyền.

Khi nhiều dịch vụ tham gia, các sự kiện cần đủ thông tin để nối lại. Trong xử lý bất đồng bộ, thứ tự **nhận log** không nhất thiết trùng với thứ tự **xảy ra sự kiện**. Hệ thống phải cân nhắc dấu thời gian, định danh sự kiện, quan hệ nhân quả và cơ chế chống trùng, thay vì chỉ sắp xếp theo thời điểm bản ghi đến kho log.

### 7.2. Nguồn sự thật của một quyết định

Một nguyên tắc thiết kế hữu ích là phân biệt:

- **Dữ liệu nghiệp vụ:** tiến độ thực tế, bài học, điều kiện tiên quyết.
- **Bản ghi quyết định:** kết quả đã được trả, lý do, phiên bản và tham chiếu điều kiện lúc đó.
- **Log quan sát:** thông tin giúp vận hành và chẩn đoán lỗi.
- **Hồ sơ phê duyệt hoặc khiếu nại:** can thiệp có thẩm quyền và kết quả khắc phục.

Đọc log hiện tại **không thay thế** được bằng chứng về trạng thái nguồn ở thời điểm cũ. Nếu người học hoàn thành tiên quyết lúc 10:00 và quyết định tại 09:55, truy vấn trạng thái mới lúc 10:05 sẽ không tái hiện được lý do khóa bài ban đầu.

Không nên coi mọi log là hồ sơ kiểm toán. Log ứng dụng có thể bị tắt, lấy mẫu, mất do sự cố hoặc ghi thiếu. Hệ thống cần xác định rõ những sự kiện nào phải ghi tin cậy, cách phát hiện khoảng trống và phân quyền kiểm tra hoặc sửa dữ liệu.

## 8. Minh bạch về khả năng, giới hạn và thay đổi

Minh bạch có thể được triển khai theo nhiều lớp:

**Minh bạch về chức năng:** người dùng được biết hệ thống đề xuất hoặc phân loại theo mục đích nào, có tự động quyết định hay không và tác động thực tế của kết quả.

**Minh bạch về dữ liệu:** nguồn thông tin được dùng, mức cập nhật, khả năng sai lệch và cách người dùng xem hoặc chỉnh sửa dữ liệu của chính họ. Không nhất thiết lộ thông tin riêng của người khác.

**Minh bạch về phương pháp:** quy tắc hoặc nhóm yếu tố chính, cách diễn giải kết quả, giới hạn và trường hợp thuật toán có thể không phù hợp. Với hệ thống điểm số, cần nêu score là chỉ số xếp hạng hay xác suất đã hiệu chỉnh; hai thứ khác nhau.

**Minh bạch về trách nhiệm:** ai chịu trách nhiệm thiết kế và giám sát; khi có kết quả sai, người dùng liên hệ ở đâu, ai có thể xem xét và sửa.

**Minh bạch về thay đổi:** khi ngưỡng, mô hình, tập dữ liệu hoặc chính sách cập nhật, cần quản lý phiên bản và đánh giá xem lời giải thích cũ có còn đúng không. Một quyết định lịch sử phải được giải thích dựa trên **quy tắc lịch sử**, không dùng công thức mới để diễn giải một cách tùy tiện.

### 8.1. Giải thích phải nói được điều không chắc chắn

Đối với dự đoán thống kê, “nguy cơ cao” có thể chỉ là phân loại theo ngưỡng đã chọn; không phải kết luận chắc chắn rằng sự kiện sẽ xảy ra. Cần phân biệt:

- **Điểm xếp hạng** dùng so sánh các lựa chọn.
- **Xác suất dự đoán** nếu mô hình thực sự được xây dựng và hiệu chuẩn cho mục đích đó.
- **Ngưỡng quyết định** do sản phẩm hoặc chính sách lựa chọn.
- **Độ tin cậy của dữ liệu** và khả năng phân phối dữ liệu thực tế đã khác lúc xây dựng mô hình.

Người dùng nên được biết những giới hạn có ảnh hưởng đáng kể đến cách họ hiểu và sử dụng kết quả. Việc thêm nhiều chữ số thập phân vào một điểm số không tự động làm quyết định đáng tin hơn.

### 8.2. Minh bạch với quyết định có ảnh hưởng lớn

Khi quyết định ảnh hưởng đáng kể đến việc học, công việc, cơ hội tài chính hoặc quyền lợi, cần xem xét chặt chẽ hơn về chất lượng dữ liệu, sai lệch giữa các nhóm, khả năng kiểm tra và cơ chế con người xem xét. Quyền cụ thể của cá nhân và nghĩa vụ của tổ chức phụ thuộc quy định pháp luật và bối cảnh triển khai.

Ví dụ, nếu hệ thống dùng mô hình để đề xuất người học được tham gia một chương trình hỗ trợ giới hạn suất, đội ngũ xây dựng cần kiểm tra xem điểm số có bỏ sót người phù hợp vì dữ liệu thiếu, tiêu chí thiếu minh bạch hoặc đặc trưng gián tiếp liên quan đến hoàn cảnh cá nhân hay không. Một lời giải thích dễ đọc chỉ là **một phần**; vẫn cần cơ chế phát hiện và sửa sai thực tế.

## 9. Những lỗi thường gặp và hậu quả

| Lỗi thiết kế | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| Sinh câu giải thích từ đầu ra mà không tham chiếu logic thật | Lý do có thể nghe thuyết phục nhưng sai | Sinh reason code trong khi quyết định; đối chiếu với trace. |
| Log chỉ ghi kết quả, thiếu phiên bản và cấu hình | Không biết vì sao hôm qua và hôm nay khác nhau | Phiên bản hóa thuật toán, quy tắc và các đầu vào quan trọng. |
| Chỉ dùng dữ liệu mới nhất để giải thích quyết định cũ | Truy nguyên sai thời điểm | Lưu snapshot hoặc tham chiếu phiên bản có kiểm soát. |
| Công bố công thức nhưng không giải thích dữ liệu vào hoặc ngưỡng | Người dùng vẫn không hiểu tình huống của mình | Cung cấp lý do cụ thể, trường hợp loại trừ và cách khắc phục. |
| Diễn giải feature importance thành quan hệ nhân quả | Đổ lỗi sai cho một đặc điểm | Nêu phương pháp, giả định và mức giới hạn kết luận. |
| Giữ mọi dữ liệu gốc vĩnh viễn “để kiểm toán” | Tăng rủi ro rò rỉ và vi phạm cam kết riêng tư | Lưu tối thiểu, phân quyền, có lịch xóa và cân nhắc ẩn danh hóa. |
| Không ghi dấu vết can thiệp thủ công | Không biết ai thay đổi kết quả hoặc vì sao | Quản lý quyền phê duyệt, lý do và lịch sử thay đổi. |
| Để quyết định bất đồng bộ sử dụng trạng thái không nhất quán | Cùng yêu cầu có thể cho kết quả khó giải thích | Thiết kế snapshot, kiểm soát phiên bản hoặc nhất quán đọc phù hợp. |
| Đồng nhất “có giải thích” với “quyết định công bằng” | Bỏ qua lỗi dữ liệu hoặc tác động bất lợi | Đánh giá sai lệch, độ chính xác, phản hồi và cơ chế sửa sai. |

Đôi khi minh bạch quá chi tiết về cơ chế chống gian lận có thể khiến hệ thống dễ bị lách. Khi đó, cần cân nhắc cách giải thích **kết quả, tiêu chí chung, quy trình xem xét và kênh khiếu nại** mà không công bố những tín hiệu bảo mật có thể bị khai thác. Quyết định hạn chế chi tiết phải có lý do và người chịu trách nhiệm.

## 10. Đánh đổi khi thiết kế hệ thống có khả năng giải thích

**Đơn giản và độ chính xác.** Một công thức nhỏ dễ giải thích nhưng có thể bỏ qua tín hiệu quan trọng; mô hình phức tạp có thể dự đoán tốt hơn trong một số điều kiện nhưng khó diễn giải. Không có giải pháp mặc định đúng cho mọi hệ thống. Cần chọn theo mức rủi ro, hiệu quả thực tế và yêu cầu kiểm tra.

**Quan sát đầy đủ và quyền riêng tư.** Ghi càng nhiều đầu vào, càng dễ tái lập nhưng càng tăng chi phí, rủi ro lộ lọt và thời hạn xử lý thông tin cá nhân. Thiết kế cần phân tầng: log vận hành tối thiểu, hồ sơ quyết định theo mục đích, quyền truy cập riêng cho điều tra hợp lệ và thời hạn lưu xác định.

**Giải thích chi tiết và khả năng hiểu.** Đưa cho người học hàng trăm tham số khó giúp họ hành động. Có thể dùng nhiều lớp: một câu giải thích chính, phần “xem chi tiết”, sau đó là bản ghi kỹ thuật cho người có thẩm quyền.

**Ổn định và khả năng cập nhật.** Đổi phiên bản mô hình có thể cải thiện chất lượng nhưng gây khác biệt giữa các quyết định gần nhau. Giải pháp là ghi phiên bản, kiểm tra tác động khi triển khai, theo dõi hành vi và giữ cách giải thích quyết định lịch sử nhất quán.

**Tự động hóa và giám sát con người.** Thuật toán giúp xử lý nhanh và nhất quán, nhưng khó thay thế trách nhiệm xem xét ngoại lệ hoặc dữ liệu sai. Cần xác định khi nào người dùng được phản hồi, ai được phép quyết định lại và cách ghi nhận ngoại lệ.

## 11. Tình huống thực hành: vì sao bị từ chối dù đã đủ điều kiện?

Một người học báo rằng mình đã hoàn thành bài tiên quyết nhưng ứng dụng vẫn khóa bài “Đồ thị”. Log chỉ có dòng:

~~~text
Access denied for lesson=graphs
~~~

Thông báo này chưa đủ để giải thích hoặc truy nguyên.

**Giả thiết điều tra:** máy chủ A đã cập nhật tiến độ thành “đã hoàn thành”, nhưng bộ nhớ đệm mà dịch vụ kiểm tra tiên quyết đọc vẫn giữ trạng thái cũ. Hãy xem đây là một **giả thuyết cần kiểm chứng**, không phải kết luận từ dòng log.

### Cách điều tra có trách nhiệm

1. Tìm **decision_id**, thời điểm và yêu cầu cụ thể cần kiểm tra.
2. Xác định điều kiện tiên quyết được áp dụng và **phiên bản quy tắc** tại thời điểm quyết định.
3. Kiểm tra nguồn dữ liệu thực sự được đọc, phiên bản bản ghi hoặc thời điểm cập nhật của cache; đối chiếu với dữ liệu nguồn theo quyền được cấp.
4. Xem mã lý do thực tế: PREREQUISITE_UNMET hay lỗi truy xuất dữ liệu? Không đoán lý do dựa vào thông báo chung.
5. Tái hiện trên môi trường kiểm thử với trạng thái cũ và mới, kiểm tra tính nhất quán giữa các dịch vụ.
6. Sửa cơ chế làm mới dữ liệu, đồng bộ hoặc quy tắc đọc; bổ sung kiểm thử và giám sát cần thiết.
7. Cập nhật kết quả và giải thích cho người học theo mức độ phù hợp, ghi nhận việc sửa và tránh tiết lộ dữ liệu không liên quan.

**Yêu cầu nâng cấp thiết kế:** mỗi lần từ chối mở bài cần tạo mã lý do, phiên bản điều kiện và tham chiếu trạng thái đã kiểm tra. Các dữ liệu này giúp đội ngũ xác nhận liệu lỗi nằm ở dữ liệu nguồn, cache, thuật toán hay giao diện. Cần giữ chúng theo chính sách truy nguyên có thời hạn.

### Bài tập mở rộng

Hãy thiết kế chức năng truy nguyên cho một trong hai tình huống:

- Một bộ lọc thư rác đánh dấu email thông báo học tập là spam.
- Một API từ chối thao tác do thiếu quyền truy cập tài nguyên.

Yêu cầu trình bày: **đầu vào tối thiểu**, điều kiện quyết định, mã lý do, dấu vết cần giữ, thông báo cho người dùng, giới hạn thông tin không được tiết lộ và cách kiểm thử một quyết định lịch sử. Với bộ lọc thư rác, cần chỉ rõ lý do nào có thể giải thích bằng chứng trực tiếp và lý do nào là diễn giải xấp xỉ của mô hình.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Hệ thống lưu chính xác thời điểm và kết quả quyết định, vậy đã đủ khả năng truy nguyên chưa?

**Đáp án:** Chưa chắc. Có thể còn thiếu dữ liệu đầu vào đã dùng, phiên bản thuật toán, cấu hình, bước xử lý và nguồn thông tin. Ghi thời gian và đầu ra là bước đầu, chưa đủ để giải thích nguyên nhân.

**Câu 2.** Đã công bố toàn bộ mã nguồn thì quyết định tự động trở nên minh bạch và công bằng chưa?

**Đáp án:** Không. Người dùng vẫn có thể không hiểu dữ liệu nào được dùng, kết quả ảnh hưởng gì hoặc khiếu nại ở đâu. Công bằng cần được đánh giá bằng chất lượng dữ liệu, tiêu chí và tác động thực tế, không chỉ việc công khai mã.

**Câu 3.** Một hệ thống AI viết “Vì bạn ít cố gắng nên được xếp hạng thấp”. Có thể coi đây là nguyên nhân đáng tin không?

**Đáp án:** Không nếu không có bằng chứng từ cơ chế quyết định và dữ liệu phù hợp. Mô hình ngôn ngữ có thể diễn giải sai hoặc thêm nhận xét chủ quan; phải đối chiếu với quy tắc và dữ liệu thực sự tạo ra kết quả.

**Câu 4.** Vì sao nên sinh mã lý do cùng lúc với kết quả?

**Đáp án:** Để mã lý do phản ánh các điều kiện và nhánh logic thật sự đã chạy, giảm khả năng lời giải thích sau đó đoán sai. Dù vậy, vẫn cần kiểm thử tính khớp giữa mã lý do, dữ liệu và thông báo hiển thị.

**Câu 5.** Vì sao hệ thống lưu đủ log vẫn có thể không tái lập chính xác quyết định cũ?

**Đáp án:** Log có thể không chứa trạng thái dữ liệu lúc đó, phiên bản môi trường, cấu hình, kết quả dịch vụ ngoài hoặc yếu tố ngẫu nhiên; thậm chí log có thể bị thiếu. Khả năng tái lập cần tập điều kiện cụ thể, không chỉ có bản ghi thời gian.

**Câu 6.** Có nên giữ nguyên mọi dữ liệu đầu vào của tất cả quyết định mãi mãi để dễ kiểm toán?

**Đáp án:** Không. Phải cân đối nhu cầu truy nguyên với mục đích xử lý, quyền riêng tư, mức rủi ro, nghĩa vụ lưu giữ và thời hạn phù hợp. Ưu tiên tham chiếu có quản lý, dữ liệu tối thiểu và quyền truy cập chặt chẽ.

## 13. Checklist khi thiết kế hoặc review tính năng ra quyết định

- [ ] Có mô tả rõ đầu vào, đầu ra, mục đích và tác động của quyết định.
- [ ] Mã nguồn, quy tắc, tham số hoặc mô hình có phiên bản truy xuất được.
- [ ] Kết quả có **mã lý do** gắn với điều kiện thực sự đã chạy.
- [ ] Lời giải thích cho người dùng nhất quán với kết quả, không tự suy đoán nguyên nhân.
- [ ] Trường hợp “vì sao không”, kết quả rỗng, điều kiện hòa điểm và ngoại lệ được xử lý rõ.
- [ ] Có **decision_id**, thời điểm và tham chiếu dữ liệu đầu vào đủ để điều tra trong phạm vi cần thiết.
- [ ] Những dịch vụ và nguồn dữ liệu liên quan có thể liên kết bằng dấu vết phù hợp.
- [ ] Bản ghi truy nguyên có phân quyền, giới hạn lưu giữ và bảo vệ dữ liệu cá nhân.
- [ ] Có kiểm thử kết quả và **kiểm thử tính đúng của lời giải thích** trên các trường hợp biên.
- [ ] Giới hạn mô hình, yếu tố không chắc chắn và mức tái lập được nêu rõ khi cần.
- [ ] Có người chịu trách nhiệm, đường tiếp nhận phản hồi và cơ chế sửa dữ liệu hoặc kết quả sai.
- [ ] Các thay đổi thuật toán, cấu hình, nguồn dữ liệu và can thiệp thủ công có dấu vết rõ.

**Ghi nhớ:** Khả năng giải thích giúp con người hiểu *vì sao*, minh bạch giúp họ biết *hệ thống đang làm gì và giới hạn ra sao*, còn truy nguyên giúp kiểm chứng *quyết định cụ thể được tạo ra bằng gì, ở thời điểm nào*. Ba năng lực này chỉ thực sự có giá trị khi được xây dựng vào dữ liệu, thuật toán, hệ thống vận hành và quy trình chịu trách nhiệm ngay từ thiết kế.
