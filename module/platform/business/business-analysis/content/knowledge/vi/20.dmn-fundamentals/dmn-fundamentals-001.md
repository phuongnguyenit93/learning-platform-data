# Vai trò của DMN trong mô hình hóa và quản lý quyết định nghiệp vụ

Một quy trình có ô “xử lý phiếu” rồi tách sang hai người duyệt. Nhóm biết phiếu dưới 20 triệu đồng thuộc trưởng bộ phận và từ 20 triệu đồng thuộc giám đốc, nhưng mỗi kênh tiếp nhận lại có một cách kiểm tra khác. Một nơi chọn cấp trước khi xem chứng từ, một nơi bỏ sót đúng 20 triệu đồng, nơi khác chỉ ghi kết quả hiện tại sau khi sửa. Sơ đồ luồng công việc chưa làm rõ toàn bộ logic quyết định.

DMN giúp BA đưa các câu hỏi quyết định, dữ liệu cần dùng, nguồn quy tắc và logic kết luận thành mô hình rõ để trao đổi, kiểm chứng và quản lý thay đổi. Giá trị của DMN xuất hiện khi mô hình gắn với nhu cầu, phạm vi, quyền và dữ liệu có nghĩa; việc vẽ thêm một bảng không tự làm quyết định đúng.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Giải thích DMN giúp gì cho mô hình hóa và quản lý quyết định nghiệp vụ.
- Phân biệt quyết định, quy tắc, đầu vào, kết luận và hành động thực hiện sau kết luận.
- Nhận biết hai lớp mô hình: yêu cầu quyết định và logic quyết định.
- Phân biệt nhiệm vụ của DMN với nhiệm vụ của BPMN hoặc mô tả quy trình.
- Xác định một quyết định có phạm vi, đầu vào, đầu ra, nguồn và điều kiện áp dụng rõ.
- Nêu được những việc còn cần ngoài mô hình: xác nhận nghiệp vụ, kiểm chứng, phiên bản, vận hành và đo lường.

Bài sử dụng dữ liệu giả lập về phiếu cần duyệt. Những tên quyết định, cấu trúc đầu ra, vai trò, dấu vết và phép đo được đề xuất để thực hành; chúng chưa phải thiết kế hệ thống hoặc chính sách đã được triển khai. Không cần cài công cụ DMN để làm bài tập khái niệm này.

## 2. DMN là gì và giải quyết vấn đề nào?

**DMN — Decision Model and Notation** là ngôn ngữ và ký pháp mô hình hóa quyết định nghiệp vụ do OMG công bố. OMG xác định DMN có thể dùng cùng BPMN và CMMN; các ký pháp hỗ trợ những góc nhìn khác nhau và có thể bổ sung cho nhau. [OMG — Decision Model and Notation](https://www.omg.org/dmn/).

Trong công việc BA, DMN tạo một cách diễn đạt có cấu trúc cho các câu hỏi như:

- Cần kết luận điều gì để quy trình tiếp tục?
- Kết luận đó dựa trên thông tin nào và quy tắc từ đâu?
- Có cần kết quả của quyết định khác không?
- Với từng tổ hợp đầu vào, kết quả mong đợi là gì?
- Khi chính sách hoặc dữ liệu thay đổi, những phần nào bị ảnh hưởng?

Ví dụ câu hỏi **“Cấp mục tiêu của phiếu đủ điều kiện là gì?”** khác hoạt động **“gửi phiếu tới người duyệt”**. Câu hỏi đầu cần logic chọn cấp; hoạt động sau cần người nhận, quyền, hàng chờ, thông báo và xử lý khi chưa nhận được. DMN làm rõ phần quyết định, còn quy trình và giải pháp thực hiện hành động cần được đặc tả tương ứng.

### 2.1. Quyết định không chỉ là một nút rẽ nhánh

Một quyết định tạo ra kết quả từ những đầu vào trong phạm vi đã xác định. Kết quả có thể là loại, cấp, giá trị, danh sách hoặc một cấu trúc nhiều thuộc tính. Không nhất thiết chỉ có “có/không”.

Với bài phiếu, các câu hỏi có thể tách thành:

| Câu hỏi | Kết quả cần làm rõ | Giới hạn |
|---|---|---|
| Tiền có đáp ứng nguyên dương không? | Hợp lệ/không hợp lệ; cách xử lý đầu vào chưa diễn giải được | Tiền hợp lệ chưa nói chứng từ đủ |
| Kết quả chứng từ dẫn tới hướng xử lý nào? | Bổ sung, đủ để tiếp tục hoặc cần xác minh thêm | Đọc một nhãn không tự xác minh tính đầy đủ nội dung |
| Phiếu đủ điều kiện thuộc cấp nào? | Trưởng bộ phận hoặc giám đốc | Cấp mục tiêu chưa phải cá nhân nhận hay chấp thuận cuối |
| Lần định tuyến thực tế có đúng cấp không? | Đúng/sai/chưa đủ dữ liệu đối chiếu | Cần kết quả thực tế lần đầu, không chỉ trạng thái hiện tại |

Tách quyết định giúp biết mỗi câu hỏi cần gì và không được kết luận gì. Tuy nhiên, không phải mọi ô công việc đều cần biến thành một quyết định DMN. “Tải tài liệu”, “gọi điện” hoặc “ghi nhận bắt đầu xử lý” là hoạt động; có thể có quyết định hỗ trợ nhưng hoạt động vẫn cần mô hình riêng.

### 2.2. Phân biệt các nội dung liên quan

| Nội dung | Vai trò | Ví dụ |
|---|---|---|
| Nhu cầu | Lý do phải thay đổi | Muốn giảm chuyển vòng và sai cấp trong phạm vi cần khảo sát |
| Chính sách | Định hướng/nguồn điều hành | Chính sách phân cấp được người có thẩm quyền xác nhận |
| Quy tắc | Điều kiện hoặc logic cụ thể | Đủ điều kiện và từ 20 triệu thì cấp giám đốc |
| Quyết định | Câu hỏi cần trả lời bằng các quy tắc/logic | Cấp mục tiêu là gì? |
| Dữ kiện | Thông tin của một trường hợp | Phiếu P-02 có tiền 20.000.000 đồng và chứng từ đã xác nhận đủ |
| Kết quả quyết định | Kết luận cho trường hợp đó | Cấp mục tiêu = giám đốc |
| Hành động | Việc tổ chức/hệ thống làm sau kết luận | Phân công phiếu vào hàng chờ người có thẩm quyền |
| Bằng chứng | Thông tin để kiểm tra/giải thích | Phiên bản đầu vào, quy tắc đã dùng, cấp thực tế lần đầu |

Một câu “DMN duyệt phiếu” dễ khiến nhiều vai trò bị gộp. Cần nói rõ mô hình **xác định cấp**, **đánh giá điều kiện** hay **tạo một khuyến nghị**. Nếu dự án muốn hệ thống chấp thuận cuối, phải có nguồn chính sách, quyền và phạm vi riêng; không suy từ việc dùng DMN.

## 3. Hai lớp mô hình cần hiểu

### 3.1. Lớp yêu cầu quyết định: cần biết gì để quyết định?

DMN dùng **Decision Requirements Graph — DRG** để mô tả miền quyết định và các phụ thuộc; một hoặc nhiều **Decision Requirements Diagram — DRD** thể hiện các góc nhìn của đồ thị đó. DRD giúp thấy cấu trúc trước khi đi sâu vào từng điều kiện. [OMG — DMN 1.5, mục 6.1](https://www.omg.org/spec/DMN/1.5/PDF).

Những thành phần thường gặp:

| Thành phần | Ý nghĩa ngắn | Ví dụ phân tích |
|---|---|---|
| Decision | Quyết định cần cho ra kết quả | Xác định cấp mục tiêu |
| Input Data | Thông tin đầu vào | Tiền, kết quả xác nhận chứng từ |
| Business Knowledge Model — BKM | Logic có thể được gọi/tái sử dụng | Hàm xác định cấp theo tham số |
| Knowledge Source | Nguồn làm căn cứ cho logic | Chính sách phân cấp, chủ chính sách |
| Decision Service | Nhóm quyết định được đóng gói để sử dụng lại | Phần cung cấp kết quả cấp cho nơi gọi |

Các thành phần này được tài liệu triển khai DMN của Red Hat giới thiệu như những phần khác nhau trong mô hình. Không cần ép một ví dụ nhỏ phải có đủ mọi thành phần; BKM chỉ có ích khi cần đóng gói logic để gọi/tái sử dụng. [Red Hat — DMN elements](https://docs.redhat.com/en/documentation/red_hat_decision_manager/7.1/html/designing_a_decision_service_using_dmn_models/dmn-con_dmn-models#dmn-elements-con_dmn-models).

Một đường phụ thuộc thông tin đi về quyết định cần thông tin đó. Nguồn chính sách được liên kết để biết logic căn cứ vào đâu; nó không tự trở thành dữ liệu của từng phiếu.

### 3.2. Lớp logic quyết định: từ đầu vào tới kết luận thế nào?

Sau khi biết quyết định phụ thuộc gì, cần diễn đạt logic cụ thể. Có thể dùng bảng quyết định hoặc biểu thức phù hợp. FEEL, viết đầy đủ là *Friendly Enough Expression Language*, là ngôn ngữ biểu thức thuộc DMN để diễn đạt logic có ngữ nghĩa rõ; không cần học hết cú pháp FEEL ở bài nhập môn này. [Red Hat — Rule expressions in FEEL](https://docs.redhat.com/en/documentation/red_hat_decision_manager/7.1/html/designing_a_decision_service_using_dmn_models/dmn-con_dmn-models#dmn-feel-con_dmn-models).

Với quy tắc cấp, bảng hai dòng có thể đủ trong miền đầu vào đã được xác nhận. Với một công thức tính, biểu thức có thể dễ hiểu hơn bảng rất nhiều dòng. Không coi DMN chỉ là một loại bảng tính, cũng không coi vẽ DRD là đã xác định xong logic chi tiết.

| Chỉ có cấu trúc phụ thuộc | Chỉ có bảng logic không có ngữ cảnh |
|---|---|
| Biết quyết định cần tiền nhưng chưa rõ đúng 20 triệu thuộc nhánh nào | Biết bảng trả giám đốc nhưng không rõ chỉ áp dụng cho phiếu đã đủ điều kiện |
| Biết có nguồn chính sách nhưng chưa biết điều kiện cụ thể | Biết kết quả nhưng không biết nguồn, phạm vi hoặc phiên bản |

Hai lớp cần khớp nhau. Một đầu vào xuất hiện trong logic phải có nghĩa và nguồn trong phạm vi; một kết quả trung gian được dùng ở nơi khác phải giữ đúng ý nghĩa.

### 3.3. Phụ thuộc dữ liệu không thay luồng công việc

Tài liệu Camunda mô tả DRG/DRD như cách thể hiện các quyết định, đầu vào và phụ thuộc; Knowledge Source không có ngữ nghĩa thực thi tự động trong cơ chế đánh giá đó. Bài học dùng điểm này để nhấn mạnh rằng vẽ nguồn chính sách hoặc mũi tên không tự làm công cụ kiểm tra quyền và dữ liệu. [Camunda — Decision requirements graph](https://docs.camunda.io/docs/8.9/components/modeler/dmn/decision-requirements-graph/).

Ví dụ, một quyết định cần tiền hợp lệ và kết quả chứng từ. Mũi tên vào quyết định cho thấy nhu cầu thông tin, không tự bảo đảm hoạt động xác minh chứng từ chỉ được thực hiện sau kiểm tra tiền. Nếu nghiệp vụ yêu cầu thứ tự, cần mô hình quy trình và điều kiện gọi tương ứng.

Việc một công cụ có thể tính các phụ thuộc không có nghĩa nó tự cung cấp hồ sơ còn thiếu, xác nhận chứng từ thật hoặc được quyền chấp thuận. Những việc đó cần nguồn, hành động và trách nhiệm đã được thiết kế.

## 4. DMN và BPMN bổ sung cho nhau thế nào?

| Câu hỏi công việc | Góc nhìn phù hợp | Ví dụ trong bài |
|---|---|---|
| Ai làm bước gì, lúc nào và bàn giao cho ai? | Quy trình/BPMN | Người gửi bổ sung rồi nộp lại; người có thẩm quyền bắt đầu xử lý |
| Điều kiện nào cho kết luận nào? | Quyết định/DMN | Dưới 20 triệu hay từ 20 triệu thì cấp mục tiêu nào |
| Dữ liệu/quyết định nào cần cho kết luận? | Yêu cầu quyết định/DRD | Tiền và kết quả chứng từ đã xác nhận |
| Kết quả quyết định được dùng để đi nhánh nào? | Kết nối quy trình với quyết định | Kết quả thiếu chứng từ đưa sang trả bổ sung |
| Mạng lỗi, gửi lại hoặc không tìm được người nhận thì ai xử lý? | Quy trình, tích hợp và vận hành | Chủ tiếp nhận ngoại lệ tra cứu, phân công theo quyền |
| Quy tắc dựa trên nguồn nào, thay đổi ai xác nhận? | Quản lý quyết định và nguồn chính sách | Chủ chính sách phân cấp và phiên bản bộ quy tắc |

Một gateway trên sơ đồ quy trình có thể dùng kết quả DMN, nhưng gateway không tự chứa đủ nguồn và toàn bộ logic quyết định. Ngược lại, bảng trả “trả bổ sung” chưa mô tả cách thông báo, ai nhận bổ sung và khi nào kiểm tra lại.

Có thể hình dung một điểm tích hợp như sau:

```text
Quy trình chuẩn bị/kiểm tra đầu vào phù hợp
          ↓
Gọi quyết định với dữ liệu và phiên bản đã xác định
          ↓
Nhận kết quả có nghĩa rõ
          ↓
Quy trình thực hiện hành động đúng quyền và theo dõi kết quả
```

Đây là cách tổ chức đề xuất cho bài, không phải cam kết mọi công cụ đều gọi DMN cùng giao thức. Nơi gọi cần xử lý được trường hợp kết quả chưa xác định hoặc lỗi đánh giá; không coi “không có kết quả” là được chấp thuận.

## 5. Khi nào DMN có ích và khi nào cần thận trọng?

### 5.1. Những dấu hiệu nên xem xét

- Cùng một logic đang được chép ở nhiều màn hình, kênh hoặc ứng dụng.
- Quyết định có nhiều điều kiện, ranh giới hoặc kết quả cần giải thích.
- Người nghiệp vụ và kỹ thuật đang hiểu khác nhau về cùng quy tắc.
- Cần thay đổi, kiểm chứng và theo dõi phiên bản logic độc lập với nhiều bước quy trình.
- Cần biết dữ liệu và kết luận trung gian nào ảnh hưởng một kết quả.

Trong bài phiếu, chỉ có hai cấp nhưng vẫn đáng mô hình hóa rõ vì đúng 20 triệu là điểm ranh giới, điều kiện tiền/chứng từ rất quan trọng và logic có thể bị thực thi khác giữa các kênh. Giá trị không chỉ nằm ở số lượng dòng trong bảng.

### 5.2. Những điều DMN không tự giải quyết

DMN không tự sửa chính sách đang mâu thuẫn, làm dữ liệu đầu vào đáng tin hoặc trao quyền cho một hệ thống. Một bảng không thể tự xác nhận nội dung chứng từ đủ nếu chưa có tiêu chuẩn và cơ chế xác minh. Một mô hình đúng cũng có thể được gọi sai thời điểm hoặc nhận sai kiểu dữ liệu.

Nếu một quyết định phụ thuộc nhiều phán đoán chưa được diễn đạt rõ, có thể dùng mô hình để làm rõ câu hỏi và thông tin trước, giữ phần cần người có thẩm quyền đánh giá. Không ép mọi phán đoán thành một công thức giả chính xác. Cũng không cần biến một việc đơn giản, chỉ dùng một lần và không có nhu cầu quản lý riêng thành một dịch vụ phức tạp.

### 5.3. Mô hình để trao đổi khác mô hình thực thi

Một tài liệu có DRD và bảng bằng lời có thể giúp BA trao đổi mà chưa chạy tự động. Để thực thi, còn cần biểu thức/kiểu dữ liệu chính xác, cấu trúc mô hình phù hợp, công cụ hỗ trợ và cách tích hợp được kiểm chứng. Không phải mọi hình vẽ hoặc bảng Markdown đều là tệp DMN hợp lệ.

Chuẩn hỗ trợ diễn đạt và trao đổi, nhưng khi chuyển giữa công cụ vẫn cần kiểm tra phiên bản, phần ngôn ngữ, kiểu dữ liệu và tính năng được hỗ trợ. Không suy khả năng tương thích tuyệt đối chỉ vì hai sản phẩm đều dùng tên DMN. Bài học không lựa chọn hoặc triển khai một sản phẩm cụ thể.

## 6. Tình huống xuyên suốt: chọn đúng cấp cho phiếu

### 6.1. Giữ nguyên nguồn quy tắc

Dữ kiện giả lập bắt buộc:

1. **Trước tiên kiểm tra tiền là số nguyên dương.**
2. Tiền hợp lệ nhưng **thiếu chứng từ phải trả bổ sung trước khi chọn cấp**.
3. Phiếu hợp lệ và đủ chứng từ: **trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng**.
4. Đo thời gian chờ và tỷ lệ sai cấp.

DMN không làm thay đổi các điều kiện này. Cần dùng cùng cách hiểu ở mô hình, quy trình và nơi gọi. Đúng 20 triệu đồng thuộc giám đốc; tiền có phần lẻ không được làm tròn để coi là hợp lệ; chứng từ chưa rõ không mặc định đủ.

Phạm vi ví dụ là tiếp nhận, xác định điều kiện, chọn cấp và theo dõi việc chờ/bắt đầu xử lý. Chưa có chính sách đầy đủ cho chấp thuận/từ chối cuối, hủy, thanh toán hoặc ủy quyền khi người có thẩm quyền vắng. Không tạo các chính sách đó trong lúc minh họa DMN.

### 6.2. Danh mục ba quyết định đề xuất

Cách phân rã sau phục vụ bài học, không phải cách duy nhất:

| Mã/tên | Câu hỏi | Đầu vào chính | Đầu ra đề xuất | Điều kiện/phạm vi |
|---|---|---|---|---|
| D-01 — Tính hợp lệ của tiền | Giá trị có là số nguyên dương theo đơn vị đồng không? | Giá trị tiền đã diễn giải theo quy ước nhập | Hợp lệ/không hợp lệ; chưa xác định nếu chưa có giá trị dùng được | Thực hiện trước xét chứng từ/chọn cấp |
| D-02 — Hướng xử lý kết quả chứng từ | Kết quả xác minh cho phép tiếp tục hay cần bổ sung/làm rõ? | Tiền đã hợp lệ; kết quả xác minh chứng từ trên phiên bản phiếu | Tiếp tục/trả bổ sung/cần xác minh thêm | Chỉ dùng sau D-01 hợp lệ; không tự đọc tệp để chứng minh đủ |
| D-03 — Cấp mục tiêu | Phiếu đủ điều kiện thuộc cấp nào? | Tiền hợp lệ và chứng từ đã xác nhận đủ, cùng phiên bản | Trưởng bộ phận/giám đốc | Chỉ gọi ở bước chọn cấp sau khi đủ điều kiện |

“Chưa xác định”, “cần xác minh thêm” và tên đầu ra là đề xuất để biểu diễn giới hạn thông tin. Chúng không phải quyền bỏ qua kiểm tra hoặc tự từ chối vĩnh viễn. Cơ chế xác minh, chủ nhận và cách xử lý khi không có dữ liệu cần được xác nhận tiếp.

### 6.3. Quy trình giữ thứ tự, quyết định làm rõ logic

Một luồng minh họa có thể là:

```mermaid
flowchart TD
    A[Tiếp nhận thông tin phiếu] --> B[D-01: kết luận tiền]
    B --> C{Tiền hợp lệ?}
    C -- Không hoặc chưa xác định --> X[Xử lý dữ liệu tiền; chưa xét chứng từ/chọn cấp]
    C -- Có --> D[Thực hiện xác minh chứng từ theo cơ chế được chốt]
    D --> E[D-02: hướng xử lý từ kết quả xác minh]
    E --> F{Kết quả}
    F -- Thiếu --> Y[Trả bổ sung; chưa chọn cấp]
    F -- Chưa rõ --> Z[Người/nhóm được giao làm rõ]
    Z --> D
    F -- Đủ --> G[D-03: xác định cấp mục tiêu]
    G --> H[Phân công người nhận đúng cấp theo chính sách]
    H --> I[Theo dõi hàng chờ và bắt đầu xử lý]
```

Đây là sơ đồ logic quy trình để học, không phải mô hình BPMN hoặc DRD chuẩn. Nó cho thấy hoạt động xác minh chứng từ xảy ra sau tiền hợp lệ và việc chọn cấp xảy ra sau kết quả đủ. Nếu nộp lại có thay đổi dữ liệu, cần chốt cách kiểm tra lại từ điểm phù hợp; không tự dùng kết quả cũ cho phiên bản mới.

D-02 không tự xác minh nội dung chứng từ chỉ vì có tên “quyết định”. Người hoặc cơ chế được giao phải tạo được kết quả theo tiêu chuẩn đã thống nhất. DMN có thể diễn đạt tiêu chuẩn khi đủ rõ, nhưng không thay thế bằng chứng thực tế. Tệp được tải lên, tệp đọc được và bộ chứng từ đủ nội dung là những khái niệm khác nhau.

Nếu không tìm được cá nhân nhận đúng cấp, đây là phần phân công/vận hành cần chủ tiếp nhận và quyền phù hợp. Không tự hạ cấp để tránh chờ. Quy tắc cấp không tự cung cấp danh sách người đang có thẩm quyền.

### 6.4. Không ghép mọi thứ thành một lần gọi thiếu điều kiện

Một sai lầm là gửi toàn bộ hồ sơ vào một dịch vụ rồi cho các bước kiểm tra chạy tùy ý, trong khi nghiệp vụ yêu cầu tiền trước. Vẽ D-01 và D-02 cùng hướng tới D-03 không tự ngăn việc kiểm tra chứng từ quá sớm hoặc gọi chọn cấp khi chưa đủ.

Trong phương án minh họa, quy trình gọi các quyết định tại những điểm đã nêu. Nếu muốn đóng gói thành một dịch vụ lớn hơn, cần chứng minh logic và cách thực thi của dịch vụ vẫn giữ đúng điều kiện/thứ tự; không suy rằng một đồ thị phụ thuộc đã bảo đảm điều đó. Chỉ phần “xác định cấp” đã đủ đầu vào mới được dùng để chọn cấp.

## 7. Nhìn D-03 bằng hai lớp DMN

### 7.1. Lớp yêu cầu của quyết định

D-03 cần biết số tiền, kết quả kiểm tra tiền và kết quả xác nhận chứng từ trên cùng phiên bản. Nguồn cho logic là các quy tắc phân cấp được cung cấp trong tình huống.

```mermaid
flowchart BT
    A([Số tiền theo đồng và phiên bản]) --> D[Xác định cấp mục tiêu D-03]
    B([Kết quả tiền đã hợp lệ]) --> D
    C([Kết quả chứng từ đã đủ]) --> D
    S[Quy tắc phân cấp của tình huống] -. căn cứ chính sách .-> D
```

Sơ đồ chỉ minh họa ý nghĩa phụ thuộc, không dùng đầy đủ ký hiệu chuẩn DRD. Ba đầu vào là thông tin do những bước trước cung cấp trong phạm vi D-03. Đường nét đứt thể hiện căn cứ giải thích trong sơ đồ minh họa, không phải lời gọi thực thi hoặc quyền tự động.

Ở một mô hình lớn hơn có thể liên kết quyết định tạo kết quả trung gian. Tuy nhiên, nếu đầu vào là kết quả từ một hoạt động bên ngoài phạm vi mô hình này, cần ghi nó như dữ liệu cung cấp và xác định nơi chịu trách nhiệm. Không vẽ một quyết định chỉ để tạo cảm giác rằng việc xác minh đã được thực hiện.

Chưa cần BKM nếu logic hai dòng chỉ nằm ở một nơi và chưa có nhu cầu đóng gói riêng. Nếu nhiều quyết định cần cùng hàm phân cấp với tham số rõ, có thể xem xét BKM; lợi ích cần gắn với tái sử dụng thật, không chỉ đủ biểu tượng trên sơ đồ.

### 7.2. Hợp đồng đầu vào/đầu ra đề xuất

```text
Quyết định: D-03 — Xác định cấp mục tiêu.
Đơn vị tiền: đồng; giá trị số nguyên dương đã kiểm tra.
Điều kiện trước khi gọi ở quy trình:
  - Kết quả tiền hợp lệ trên phiên bản đang xét.
  - Chứng từ đã được xác nhận đủ trên phiên bản đó.
Đầu vào dùng chọn cấp: số tiền của phiên bản đã xác nhận.
Đầu ra: một cấp mục tiêu thuộc {trưởng bộ phận, giám đốc}.
Không có nghĩa: đã phân công cá nhân, đã nhận việc, đã chấp thuận cuối.
Ngoài hợp đồng/thiếu đầu vào:
  - Không suy ra một cấp mặc định.
  - Nơi gọi phải nhận biết và xử lý điều kiện chưa đạt/lỗi dữ liệu
    theo cơ chế được chốt; chưa coi là kết quả chọn cấp hợp lệ.
Nguồn: quy tắc tiền/chứng từ/cấp của tình huống.
```

Hợp đồng là đề xuất phân tích, chưa quy định giao thức API hay mã lỗi cụ thể. Nơi triển khai cần kiểm soát để một đường gọi trực tiếp không bỏ điều kiện đầu vào; chỉ viết “người gọi phải đúng” mà không có cách phát hiện/kiểm chứng có thể để lọt lỗi tích hợp.

Một chuỗi “20000000” cần được diễn giải/kiểm tra theo quy ước trước khi dùng như số. Một cờ `đủ = true` do nơi gọi tự điền không có nguồn/phiên bản chưa phải bằng chứng chứng từ đã đủ. Cần cả nghĩa dữ liệu và trách nhiệm nguồn, không chỉ kiểu trường.

### 7.3. Bảng logic nhỏ, nhưng miền áp dụng phải rõ

Trong miền **tiền đã nguyên dương, chứng từ đủ cùng phiên bản**, bảng của D-03 là:

| Tiền (đồng) | Cấp mục tiêu |
|---|---|
| < 20.000.000 | Trưởng bộ phận |
| ≥ 20.000.000 | Giám đốc |

Đây là bảng bằng ngôn ngữ nghiệp vụ trong Markdown, chưa phải tệp DMN thực thi. Hai điều kiện không chồng lấn và bao phủ miền đã nêu. Có thể dùng ngữ nghĩa **Unique** khi đặc tả bảng DMN tương ứng: tại một đầu vào hợp lệ chỉ một dòng được phép phù hợp. Unique không tự chứng minh mọi đầu vào đều có dòng khớp; cần kiểm tra tính đầy đủ theo miền riêng. [OMG — DMN 1.5, mục 8.2.11](https://www.omg.org/spec/DMN/1.5/PDF).

Không cần học toàn bộ chính sách nhiều dòng phù hợp ở bài này. Điều cần nhớ là bảng phải nói rõ cách hiểu khi không có dòng hoặc có nhiều dòng khớp; thứ tự dòng không tự là chính sách giải quyết mâu thuẫn.

Bảng sau là **các lỗi cần nhận ra**, không phải lựa chọn hợp lệ:

| Cách viết sai | Vấn đề |
|---|---|
| ≤ 20 triệu → trưởng bộ phận; ≥ 20 triệu → giám đốc | Chồng lấn đúng ngưỡng và quy tắc đầu sai dữ kiện |
| < 20 triệu → trưởng bộ phận; > 20 triệu → giám đốc | Bỏ trống đúng 20 triệu |
| < 20 triệu → trưởng bộ phận; còn lại → giám đốc | Nếu không giữ miền/điều kiện, tiền sai và chứng từ chưa rõ có thể bị định tuyến |
| Cấp mục tiêu = giám đốc nên tự chấp thuận | Trộn kết luận phân cấp với hành động cần thẩm quyền khác |

### 7.4. Tập ca giúp người nghiệp vụ hiểu mô hình

| Ca | Tiền | Chứng từ | Kết quả trong luồng đề xuất |
|---|---:|---|---|
| P-01 | 0 | Chưa xét | D-01 không hợp lệ; không đi sang xét chứng từ/chọn cấp |
| P-02 | 1.000,5 | Chưa xét | Không nguyên; không làm tròn để cho qua |
| P-03 | 12.000.000 | Thiếu | Sau tiền hợp lệ, trả bổ sung; chưa gọi chọn cấp |
| P-04 | 19.999.999 | Đã xác nhận đủ | D-03 trả trưởng bộ phận |
| P-05 | 20.000.000 | Đã xác nhận đủ | D-03 trả giám đốc |
| P-06 | 25.000.000 | Thiếu | Trả bổ sung trước chọn cấp; không dùng tiền lớn để chuyển thẳng giám đốc |
| P-07 | 10.000.000 | Chưa rõ | Chưa đủ căn cứ chọn cấp; có chủ xác minh theo cơ chế cần chốt |

Các ca không chỉ kiểm tra hai nhánh số tiền. Chúng làm rõ điều kiện gọi, giá trị chưa biết và tác động của kết quả lên quy trình. Bảng ca cũng giúp chỉ ra phần còn thiếu trong nguồn chính sách; ví dụ ai xác minh P-07 chưa được cung cấp cụ thể.

Nếu P-05 thực tế được chọn trưởng bộ phận rồi sửa, mô hình D-03 đúng chưa chứng minh tích hợp đúng. Cần giữ cấp mục tiêu, cấp thực tế lần đầu và phiên bản để đối chiếu nơi sai nằm ở logic, dữ liệu, ánh xạ hay hành động sau kết quả.

## 8. Vai trò của DMN trong quản lý quyết định

### 8.1. Làm quyết định thành một đối tượng có thể quản lý

Thay vì chỉ có một đoạn điều kiện ẩn trong quy trình, có thể quản lý D-03 bằng tên, mã, mục đích, hợp đồng dữ liệu, nguồn, chủ quy tắc, phiên bản, ca và nơi sử dụng.

| Nội dung quản lý đề xuất | Vì sao cần |
|---|---|
| Chủ chính sách và nguồn | Biết ai xác nhận ý nghĩa, không lấy cấu hình làm chính sách |
| Phạm vi và từ điển đầu vào/đầu ra | Tránh gọi sai miền hoặc hiểu nhầm kết quả |
| Mã, phiên bản và hiệu lực | Biết logic nào áp dụng cho trường hợp nào |
| Ca kiểm chứng và kết quả | Có bằng chứng thay vì chỉ tin bảng trông hợp lý |
| Nơi gọi và người tiêu thụ kết quả | Biết các kênh/ứng dụng chịu tác động khi thay đổi |
| Dấu vết từng lần quyết định | Giải thích kết quả và đối chiếu thực thi |
| Chỉ số/giám sát và chủ theo dõi | Biết logic có được áp dụng đúng và tạo giá trị trong vận hành không |

DMN là một phần của cách quản lý đó. Nó không tự thay quy trình xác nhận thay đổi, giao quyền, lưu lịch sử hoặc giám sát. Tổ chức phải bố trí trách nhiệm và cơ chế tương ứng.

### 8.2. Quản lý thay đổi theo tác động, không chỉ sửa ô

Giả sử phát hiện một đường thực thi dùng ≤ thay vì < cho cấp trưởng bộ phận. Theo dữ kiện bài, đây là sai so với chính sách đã cho, không phải đề nghị tăng hoặc giảm ngưỡng. Cần sửa cơ chế sai, thử ranh giới, xem các nơi dùng cùng logic và xác định hồ sơ bị ảnh hưởng trong quyền phù hợp.

Không sửa cấp lần đầu trong lịch sử để mọi phiếu nhìn như ngay từ đầu đã đúng. Nếu có hiệu chỉnh, giữ liên kết và lý do. Nếu trong tương lai chính sách thật sự thay đổi, cần nguồn quyền, hiệu lực và quy tắc chuyển tiếp; không tự áp phiên bản mới cho mọi phiếu cũ.

Một lần thay logic có thể ảnh hưởng đầu vào, kết quả trung gian, biểu thức, nơi gọi, thông báo, phép đo và hướng dẫn vận hành. DRD giúp xem phụ thuộc quyết định, nhưng vẫn cần liên kết tới quy trình/hệ thống nằm ngoài mô hình.

### 8.3. Tái sử dụng để nhất quán, nhưng không gộp mọi bối cảnh

Nếu kênh web và tích hợp cần cùng quy tắc cấp, có thể dùng cùng thành phần quyết định sau khi chuẩn hóa hợp đồng dữ liệu. Tuy nhiên, cần xác nhận phạm vi thực sự giống nhau. Một nhãn dữ liệu tương tự chưa bảo đảm cùng ý nghĩa.

Không lấy ngưỡng duyệt phiếu để suy quyền hoàn tiền hoặc chấp nhận rủi ro của tổ chức. Đó là các quyết định khác với nguồn và điều kiện riêng. Tái sử dụng đúng logic làm giảm bản sao; tái sử dụng sai phạm vi tạo chính sách ẩn.

### 8.4. Giải thích kết quả cần cả nguồn lẫn dữ kiện

Một hồ sơ áp dụng đề xuất có thể gồm:

```text
Mã phiếu và mã lần quyết định:
Phiên bản thông tin/nguồn kết quả kiểm tra tiền và chứng từ:
Số tiền được dùng, đơn vị và mốc liên quan:
Mã/phiên bản mô hình hoặc bộ quy tắc, căn cứ hiệu lực:
Dòng/logic phù hợp và cấp mục tiêu trả về:
Trạng thái đánh giá nếu không có kết quả hợp lệ:
Cấp thực tế lần đầu, hành động theo sau và các lần sửa:
Thời điểm đánh giá, nơi gọi và liên kết sự kiện quy trình:
```

Đây là yêu cầu thông tin để thảo luận, không phải khuyến nghị ghi mọi nội dung chứng từ vào nhật ký. Cần quyền truy cập và cách bảo vệ/lưu giữ phù hợp với mục đích.

Biết “dòng 2 khớp” chưa đủ nếu dòng 2 đã thay nội dung mà không giữ phiên bản. Biết “giám đốc” cũng chưa đủ nếu không biết tiền và trạng thái chứng từ lúc đó. Một liên kết Knowledge Source giúp lần tới căn cứ, nhưng không tự chứng minh người có quyền đã xác nhận phiên bản đang chạy.

## 9. Những ranh giới phải giữ khi tự động hóa quyết định

### 9.1. Dữ liệu hợp lệ về kiểu chưa chắc đúng về nghiệp vụ

Một trường số có giá trị 1.000,5 vẫn là số nhưng không đáp ứng tiền nguyên dương. Một cờ chứng từ có giá trị đúng vẫn cần nguồn xác nhận và phiên bản phù hợp. Một mã người dùng có thật chưa chứng minh người đó có quyền nhận hoặc duyệt phiếu này.

Nơi tích hợp cần thống nhất ánh xạ từ dữ liệu nguồn sang đầu vào mô hình, đơn vị, thời điểm và cách xử lý thiếu. Không dùng 0 cho dữ liệu tiền chưa biết rồi giải thích như người dùng đã nhập 0; không dùng “đủ” làm giá trị mặc định khi một nguồn không trả kết quả.

### 9.2. Kết quả quyết định khác tác động nghiệp vụ

D-03 trả giám đốc chưa tạo ra việc nhận hàng chờ. Để kết luận đã chuyển đúng, cần hành động thực tế, người nhận đúng quyền và bằng chứng bàn giao. Nếu mất phản hồi sau khi gửi, chưa biết hành động đã xảy ra hay chưa.

Có thể thử tính lại quyết định để đối chiếu, nhưng **thử lại hành động sau quyết định** có thể tạo thêm phiếu/hàng chờ nếu thiếu cơ chế nhận diện. Cần phân biệt cùng yêu cầu gửi lại với quyết định mới sau thay đổi đầu vào. Mã, phạm vi nhận diện, thời hạn, tra cứu và cách xử lý cùng mã khác nội dung phải được chốt trong giải pháp.

Đó là trách nhiệm tích hợp và vận hành liên quan; chỉ có mô hình DMN không tự bảo đảm mọi tác động bên ngoài xảy ra đúng một lần. Không coi thêm một lần nhận thông điệp là thêm một quyết định nghiệp vụ độc lập mà chưa xem ý định.

### 9.3. Kết quả mô hình không thay quyền quyết định của tổ chức

Knowledge Source có thể ghi căn cứ và chủ chính sách, nhưng không phải một cơ chế xác thực hay chữ ký. Quyền duyệt của trưởng bộ phận/giám đốc không tự biến thành quyền thay quy tắc, nhận mọi rủi ro hoặc cho phép hệ thống chấp thuận thay.

Nếu mô hình chỉ đưa khuyến nghị, cần ghi rõ người có quyền xác nhận/khác khuyến nghị và dấu vết. Nếu mô hình được phép tự kết luận trong một phạm vi, cần nguồn quyền và điều kiện áp dụng tương ứng. Bài này chỉ tự động hóa đề xuất phần kiểm tra/logic cấp theo điều kiện, không tự trao quyền duyệt cuối cho hệ thống.

### 9.4. Ngoài phạm vi hoặc chưa đủ kết quả phải được nhìn thấy

Khi dữ liệu thiếu, quy tắc mâu thuẫn, nhiều dòng không được phép cùng khớp hoặc không có kết quả trong miền cần bao phủ, phải có cách nhận biết. Không gán cấp thấp nhất hoặc tự chấp thuận chỉ để quy trình không dừng.

Cần phân biệt lỗi dữ liệu, trường hợp nghiệp vụ thiếu chứng từ, kết quả chưa xác định và lỗi kỹ thuật. Người tiếp nhận cần lý do, phiên bản, thông tin đã biết và quyền hành động. Một nhánh “xử lý thủ công” không có chủ và đầu ra cần có sẽ thành khoảng trống vận hành.

## 10. Quy trình làm việc đề xuất cho BA

### Bước 1 — Chọn một câu hỏi quyết định có giá trị

Bắt đầu từ vấn đề và kết quả cần đạt. Với bài này: “cấp mục tiêu của phiếu đủ điều kiện là gì?” cụ thể hơn “tự động hóa duyệt”. Xác định phần nào muốn làm rõ hoặc giảm lỗi, chưa khẳng định mức giảm chờ nếu chưa có bằng chứng.

Ghi phạm vi tổ chức, loại phiếu, điểm gọi và điều không quyết định. Quyết định càng được đặt tên rõ càng dễ nhận biết khi người khác đang dùng kết quả ngoài phạm vi.

### Bước 2 — Thu nguồn và chuẩn hóa từ vựng

Làm rõ tiền nguyên dương, chứng từ đủ, cấp mục tiêu, người nhận, lần định tuyến đầu và bắt đầu xử lý. Ghi nguồn, trạng thái xác nhận và câu hỏi còn mở.

Dữ kiện bài đã cho ngưỡng và thứ tự; không cần bịa thêm chính sách để bảng có nhiều dòng. Cách kiểm tra nội dung chứng từ, ánh xạ người và chuyển tiếp khi sửa phiếu là các nội dung phải làm rõ nếu phạm vi yêu cầu.

### Bước 3 — Vẽ phụ thuộc ở mức vừa đủ

Xác định quyết định cần dữ liệu nào, kết luận nào từ quyết định khác và nguồn nào. Chỉ ra thông tin nào phải được cung cấp từ ngoài mô hình. Chưa cần điền tất cả biểu tượng nếu không phục vụ câu hỏi.

Không dùng DRD như sơ đồ thứ tự hoạt động. Đồng thời liên kết điểm gọi trong quy trình để chứng minh điều kiện tiền/chứng từ trước chọn cấp được giữ.

### Bước 4 — Đặc tả logic và hợp đồng

Viết bảng hoặc biểu thức theo miền đã định. Chốt đầu ra, kiểu/đơn vị, cách hiểu không có kết quả, nhiều kết quả và đầu vào chưa biết. Phân biệt kết luận với hành động theo sau.

Đối chiếu D-03 bằng < 20 triệu và ≥ 20 triệu, trong miền tiền nguyên dương/chứng từ đủ. Không sửa quy tắc gốc thành ≤ hoặc dùng nhánh còn lại cho mọi trường hợp không hợp lệ.

### Bước 5 — Kiểm chứng bằng ca có ý nghĩa

Tập ca tối thiểu trong phạm vi bài gồm tiền không hợp lệ, thiếu/chưa rõ chứng từ, 19.999.999 và 20.000.000 đồng, đường gọi trực tiếp thiếu điều kiện, dữ liệu đổi phiên bản và kết quả thực tế khác cấp mục tiêu. Khi đặc tả thực thi, còn cần kiểm tra đúng công cụ, cấu trúc và kiểu dữ liệu đã chọn.

Người nghiệp vụ xác nhận kết quả mong đợi. Kỹ thuật và vận hành cung cấp bằng chứng phần thực thi/gọi/hành động. Một tập ca đúng không chứng minh mọi trường hợp ngoài phạm vi đều đúng; ghi rõ giới hạn.

### Bước 6 — Quản lý phiên bản, áp dụng và đo lường

Ghi ai được thay đổi, hiệu lực và mốc dùng phiên bản, nơi gọi, bằng chứng, cách giữ lịch sử và phương án cho công việc dở. Xác nhận dữ liệu giám sát và chủ theo dõi trước khi khẳng định có thể đánh giá hiệu quả.

Trình tự này là hướng làm việc đề xuất. Bài học không thực hiện bước triển khai hoặc nghiệm thu ở một tổ chức; đầu ra hiện là nội dung mô hình hóa để người đọc luyện tập.

## 11. Đánh giá giá trị của mô hình bằng dữ liệu đúng nghĩa

### 11.1. Tốc độ tính không phải thời gian chờ nghiệp vụ

Một bộ xử lý có thể trả D-03 rất nhanh nhưng phiếu vẫn chờ nhiều giờ vì chưa phân công được hoặc người có thẩm quyền chưa bắt đầu. Đo thời gian đánh giá mô hình có thể hữu ích về kỹ thuật, nhưng không được gọi là thời gian chờ duyệt.

Các định nghĩa **đề xuất** để đo trong bài:

```text
Chờ của một lượt đã bắt đầu xử lý
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tuổi chờ của lượt còn mở
= Mốc báo cáo − Thời điểm vào hàng chờ duyệt
```

Cần thống nhất thời gian lịch/làm việc, múi giờ, mã lượt, sự kiện và kỳ. Nếu tạo sự kiện “bắt đầu xử lý” ngay khi máy tính ra cấp, phép đo sẽ không phản ánh việc người có thẩm quyền bắt đầu.

Ví dụ cùng ngày/múi giờ, theo thời gian lịch: lượt vào 09:00 và bắt đầu 09:30 có chờ 30 phút. Lượt vào 09:10, vẫn chưa bắt đầu ở mốc 12:00, có tuổi chờ 170 phút; chưa có thời gian chờ đã kết thúc, không ghi bằng 0. Thời điểm quyết định cuối không thay được bắt đầu xử lý.

### 11.2. Đo sai cấp cần kết quả thực tế và cấp đúng

Định nghĩa **đề xuất**:

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Mô hình D-03 giúp mô tả cấp đúng trong miền và phiên bản đã xác nhận. Nhưng tỷ lệ cần cấp **thực tế lần đầu**. Nếu bốn phiếu đủ điều kiện có một phiếu đúng 20 triệu chọn trưởng bộ phận, tỷ lệ trên tập đó là 25%. Sửa thành giám đốc sau đó không xóa lần sai đầu.

Một phiếu thiếu chứng từ vẫn bị định tuyến là vi phạm điều kiện đầu vào, báo riêng. Nó không nằm trong mẫu số đủ điều kiện theo công thức trên; không thêm nó vào để làm tỷ lệ thấp đi. Mẫu số bằng 0 là chưa đánh giá được, không tự báo 0%.

Nếu mô hình đúng nhưng hành động sai, cần phân tích dữ liệu truyền vào, phiên bản được gọi, đầu ra, ánh xạ và bước thực hiện. Không mặc định lỗi nằm ở người duyệt hoặc DMN; bằng chứng từng lớp mới giúp xác định.

### 11.3. Không tuyên bố cải thiện trước khi có nền so sánh

Bài chưa có đường cơ sở vận hành. Không thể khẳng định “dùng DMN giảm chờ 50%” hoặc “không còn sai cấp” chỉ từ bảng hai dòng. Cần phạm vi, định nghĩa chỉ số, dữ liệu và giới hạn so sánh trước/sau.

Có thể theo dõi thêm số lần gọi ngoài hợp đồng, kết quả chưa xác định, lỗi đầu vào, mức sửa kết quả và tải ngoại lệ. Cũng cần giữ công việc còn mở, không chỉ tính phiếu dễ đã xong. Nếu thay mô hình đồng thời đổi nguồn lực hoặc cơ cấu phiếu, nêu giới hạn quy kết nguyên nhân.

Giá trị có thể là ít bản sao logic, dễ giải thích và thay đổi có kiểm soát, ngay cả trước khi tự động hóa toàn bộ. Những lợi ích này cũng cần bằng chứng phù hợp, chẳng hạn đối chiếu các nơi sử dụng hoặc thử tác động một thay đổi, thay vì chỉ đếm số biểu tượng DMN.

## 12. Hồ sơ tối thiểu cho một quyết định nghiệp vụ

Một mẫu để luyện tập:

```text
Mã/tên quyết định và câu hỏi:
Mục đích, người dùng kết quả, phạm vi và phần không quyết định:
Điểm gọi trong quy trình, điều kiện tiên quyết:
Đầu vào, nguồn, đơn vị, trạng thái và phiên bản:
Đầu ra, nghĩa và tập giá trị:
Quyết định phụ thuộc/BKM nếu thực sự cần:
Nguồn quy tắc, chủ chính sách, trạng thái xác nhận:
Logic/bảng/biểu thức và cách xử lý thiếu hoặc nhiều kết quả:
Phiên bản, hiệu lực và điều kiện chuyển tiếp:
Ca kiểm chứng, kết quả mong đợi, bằng chứng và giới hạn:
Dấu vết áp dụng, nơi gọi, hành động theo sau:
Chỉ số, chủ theo dõi và điểm còn mở:
```

Bản mô tả tốt không cần dài ở mọi mục, nhưng không được giấu câu hỏi chưa có dữ kiện. “Chưa xác nhận tiêu chuẩn chứng từ” là một thông tin quan trọng; điền một cờ đủ do hệ thống tự đặt không giải quyết được khoảng trống đó.

Khi dùng mô hình để trao đổi, có thể bắt đầu bằng câu hỏi/đầu ra và vài ca mẫu, sau đó bổ sung cấu trúc phụ thuộc và logic. Khi chuyển tới mô hình thực thi, phải bảo đảm các phần đã xác nhận cùng khớp; không dùng hình thức chuẩn để làm một chính sách chưa rõ trông như đã hoàn tất.

## 13. Bài tập thực hành

Hãy làm bài trước khi đọc phần tự đối chiếu. Dữ kiện giả lập của bài không trao quyền tự chấp thuận cuối cho hệ thống.

### Bài 1 — Phân biệt quyết định và hoạt động

Phân loại các nội dung sau và nêu DMN có thể đóng vai trò gì:

1. “Cấp mục tiêu của phiếu đủ điều kiện là giám đốc.”
2. “Gửi phiếu vào hàng chờ người có thẩm quyền.”
3. “Số tiền phiếu là 20.000.000 đồng.”
4. “Phiếu đủ điều kiện từ 20 triệu đồng thuộc cấp giám đốc.”
5. “Người nhận đã bắt đầu xử lý lúc 09:30.”
6. “Bảng có hai dòng nên hệ thống đã tự có quyền duyệt.”

Nêu vì sao việc một mũi tên đi từ kết quả chứng từ tới D-03 chưa tự bảo đảm hoạt động kiểm tra chứng từ được thực hiện sau kiểm tra tiền.

### Bài 2 — Thiết kế quyết định có ranh giới

Viết hồ sơ ngắn cho D-03 gồm câu hỏi, điều kiện trước khi gọi, đầu vào, đầu ra, nguồn và phần không quyết định. Viết bảng logic hai dòng.

Dùng các ca:

| Ca | Tiền (đồng) | Chứng từ |
|---|---:|---|
| A | 0 | Chưa xét |
| B | 1.000,5 | Chưa xét |
| C | 10.000.000 | Thiếu |
| D | 19.999.999 | Đã xác nhận đủ |
| E | 20.000.000 | Đã xác nhận đủ |
| F | 25.000.000 | Chưa rõ |

Xác định kết quả/giới hạn của từng ca trong quy trình, chỉ rõ ca nào được gọi D-03. Nếu đã chọn cấp giám đốc nhưng chưa tìm được cá nhân nhận, DMN có tự cho hạ cấp không?

### Bài 3 — Đọc và sửa mô hình sai nghĩa

Một nhóm vẽ ba đầu vào tiền, tệp đính kèm và danh sách người nhận cùng đi vào ô “DMN duyệt”. Logic là:

> “Nếu tiền ≤ 20 triệu thì trưởng bộ phận, còn lại giám đốc. Không thấy lỗi dữ liệu thì coi đủ chứng từ. Có kết quả cấp thì đánh dấu đã chấp thuận.”

Yêu cầu:

- Chỉ ra ít nhất năm điểm sai hoặc chưa có cơ sở.
- Đề xuất cách tách câu hỏi quyết định, hoạt động xác minh và hành động sau kết quả.
- Nêu hai nguồn thông tin/chính sách còn phải xác nhận.
- Nêu một ca cho thấy bảng nhìn có vẻ đủ nhưng vi phạm thứ tự bắt buộc.

### Bài 4 — Quản lý quyết định và đánh giá kết quả

Trong một tập bốn phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu, có một phiếu đúng 20 triệu chọn trưởng bộ phận rồi được sửa. Có thêm một phiếu 12 triệu thiếu chứng từ vẫn bị chọn cấp.

Dữ liệu chờ cùng ngày/múi giờ, theo thời gian lịch: Q1 vào 08:00, bắt đầu 08:30; Q2 vào 08:10, chưa bắt đầu ở mốc 11:00. Mô hình D-03 đang dùng cho ra cấp đúng với đầu vào đã xác nhận, nhưng bảng báo cáo chỉ giữ cấp hiện tại.

Yêu cầu:

1. Tính tỷ lệ sai cấp lần đầu theo định nghĩa bài và báo vi phạm khác.
2. Tính chờ Q1 và tuổi chờ Q2.
3. Vì sao mô hình đúng và báo cáo cấp hiện tại đúng chưa chứng minh mọi lần định tuyến đúng?
4. Nêu ít nhất bốn trường/quan hệ dấu vết cần có để đối chiếu lỗi.
5. Nếu sửa cấu hình rồi báo “DMN đã giảm chờ 50%”, còn thiếu những cơ sở nào?

## 14. Gợi ý tự đối chiếu

### Bài 1

1 là một kết quả quyết định cho trường hợp đã xác định. 2 là hành động quy trình dùng kết quả và còn cần người nhận/quyền/bàn giao. 3 là dữ kiện đầu vào. 4 là quy tắc hỗ trợ quyết định cấp trong miền. 5 là sự kiện thực tế dùng cho đo lường. 6 là kết luận sai: số dòng hoặc việc dùng DMN không trao quyền nghiệp vụ.

Mũi tên thể hiện phụ thuộc thông tin, không thay mô hình hoạt động và điều kiện gọi. Cần giữ quy trình kiểm tra tiền trước, sau đó xác minh chứng từ, đủ mới chọn cấp. Một mô hình phụ thuộc không tự tạo dữ liệu hoặc bằng chứng xác minh.

### Bài 2

Hồ sơ phù hợp nêu D-03 hỏi cấp mục tiêu, chỉ được dùng ở bước chọn cấp sau khi tiền nguyên dương và chứng từ đủ cùng phiên bản. Đầu ra là trưởng bộ phận/giám đốc, không phải đã phân công hoặc đã chấp thuận. Nguồn là quy tắc bài; đầu vào ngoài hợp đồng không dẫn tới cấp mặc định.

Bảng đúng: tiền < 20.000.000 đồng → trưởng bộ phận; tiền ≥ 20.000.000 đồng → giám đốc, trong miền đã nêu.

A và B không hợp lệ về tiền, không đi tiếp xét chứng từ/chọn cấp; B không được làm tròn. C trả bổ sung trước chọn cấp. D được gọi D-03 và trả trưởng bộ phận; E được gọi và trả giám đốc. F chưa có chứng từ đủ nên chưa được chọn cấp; cơ chế xác minh cần chủ tiếp nhận.

Không tìm được cá nhân nhận không cho phép hạ cấp. Cần cơ chế phân công/ngoại lệ và thẩm quyền được xác nhận; D-03 chưa giải quyết chính sách đó.

### Bài 3

Những vấn đề cần nhận ra:

- Tên “DMN duyệt” không rõ đang chọn cấp hay chấp thuận.
- Chưa bảo đảm tiền nguyên dương trước bước tiếp; số 0, âm, phần lẻ có thể vào nhánh ≤.
- Đúng 20 triệu thuộc giám đốc, nên điều kiện ≤ cho trưởng bộ phận sai.
- “Còn lại” quá rộng nếu bao gồm đầu vào không hợp lệ hoặc chứng từ chưa rõ.
- Có tệp hoặc không thấy lỗi chưa chứng minh đủ chứng từ.
- Có kết quả cấp không đồng nghĩa chấp thuận cuối.
- Danh sách người nhận không tự xác nhận ai có thẩm quyền hoặc cho phép hạ cấp khi thiếu người.
- Sơ đồ đầu vào chung chưa bảo đảm thứ tự nghiệp vụ.

Có thể tách kiểm tra tiền, hướng xử lý kết quả chứng từ và xác định cấp; hoạt động tạo kết quả xác minh nằm đúng điểm quy trình; sau cấp mới phân công theo chính sách, giữ việc duyệt của người có thẩm quyền. Cần xác nhận tiêu chuẩn/cơ chế chứng từ, ánh xạ người/ủy quyền, dữ liệu/phiên bản và cách xử lý thiếu kết quả tùy phạm vi.

Ca 25 triệu đồng nhưng thiếu chứng từ làm lộ lỗi: bảng có thể trả giám đốc, trong khi quy tắc yêu cầu trả bổ sung trước khi chọn cấp. Ca 20 triệu đủ chứng từ làm lộ lỗi ngưỡng.

### Bài 4

Tỷ lệ sai cấp lần đầu là `1/4 × 100% = 25%` trên tập bốn phiếu đủ điều kiện. Sửa sau không xóa sai đầu. Phiếu thiếu chứng từ bị chọn cấp là vi phạm đầu vào báo riêng; không đưa vào mẫu số đủ điều kiện để làm tỷ lệ thấp hơn.

Q1 chờ 30 phút. Q2 còn mở, tuổi chờ tại 11:00 là 170 phút; chưa có chờ đã kết thúc và không ghi 0.

Mô hình đang đúng chỉ chứng minh logic được xem xét ở phiên bản/phạm vi đó. Trước đây có thể gọi phiên bản khác, truyền sai dữ liệu, dùng sai kết quả hoặc hành động khác cấp mục tiêu. Cấp hiện tại sau sửa che mất lần đầu, nên báo cáo đó chưa chứng minh lịch sử đúng.

Dấu vết có thể gồm mã phiếu/lần quyết định, phiên bản tiền và kết quả chứng từ, nguồn xác nhận, mô hình/bộ quy tắc đã gọi, thời điểm và căn cứ hiệu lực, đầu ra cấp mục tiêu, cấp thực tế lần đầu, nơi gọi/hành động, các lần sửa và mã lượt hàng chờ. Cần chọn đủ thông tin theo mục đích và quyền truy cập.

Muốn khẳng định giảm chờ cần định nghĩa chung, đường cơ sở, kỳ và tập phiếu tương thích, dữ liệu sự kiện đúng, công việc còn mở, khối lượng/cơ cấu/nguồn lực và những thay đổi đồng thời. Sửa biểu thức hoặc tính ra cấp nhanh chưa tự chứng minh giảm chờ đầu cuối 50%.

## 15. Những lỗi nhập môn cần tránh

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| DMN chỉ là bảng tính | Thiếu câu hỏi, phạm vi và nguồn quyết định | Liên kết yêu cầu quyết định với logic |
| Vẽ DRD là đủ để chạy | Thiếu logic và hợp đồng dữ liệu | Đặc tả biểu thức/bảng và kiểm chứng công cụ khi cần thực thi |
| Mũi tên DMN là luồng việc | Bỏ thứ tự kiểm tra/bàn giao | Giữ mô hình quy trình và điều kiện gọi riêng |
| Đầu vào có kiểu đúng là đáng tin | Nhãn đủ chứng từ không có nguồn vẫn được dùng | Chốt nghĩa, nguồn, phiên bản và trách nhiệm |
| Kết quả cấp là chấp thuận | Hệ thống hành động vượt phạm vi | Tách kết luận, hành động và quyền |
| Unique nghĩa mọi đầu vào có kết quả | Khoảng trống và dữ liệu sai bị bỏ qua | Kiểm tra miền, đầy đủ và nhiều dòng phù hợp riêng |
| Mô hình đúng nghĩa tích hợp đúng | Sai ánh xạ hoặc thực hiện không được phát hiện | Đối chiếu từ đầu vào tới hành động thực tế |
| Quy tắc mới làm lịch sử tự đúng | Mất sai cấp lần đầu và căn cứ giải thích | Giữ phiên bản, đầu vào và dấu vết sửa |
| Dùng DMN là đã có lợi ích đo được | Tuyên bố giảm chờ thiếu nền | Đo chỉ số đúng nghĩa và nêu giới hạn |

DMN có vai trò làm rõ và quản lý logic quyết định trong bối cảnh nghiệp vụ. Khi câu hỏi, đầu vào, nguồn, logic và nơi sử dụng kết quả cùng được xác định, mô hình giúp các bên giải thích, kiểm chứng và thay đổi nhất quán. Quy trình, dữ liệu và thẩm quyền vẫn cần được thiết kế để kết luận đó dẫn tới hành động đúng trong thực tế.