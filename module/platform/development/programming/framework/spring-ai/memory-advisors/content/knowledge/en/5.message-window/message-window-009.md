# Chọn kích thước cửa sổ bằng các cuộc hội thoại đại diện

> **Chương:** Cửa sổ thông điệp  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — quản lý ngữ cảnh hội thoại trong Spring AI bằng `ChatMemory`, `ChatMemoryRepository`, Advisor với `ChatClient` và bộ nhớ ngữ nghĩa bằng Vector Store; đồng thời kiểm soát tính chính xác, quyền riêng tư, chi phí và tính nhất quán.

## 1. Mục tiêu bài học

Sau khi hoàn thành, bạn có thể:

1. Giải thích vai trò của `maxMessages` trong `MessageWindowChatMemory` và phân biệt **số thông điệp**, **số lượt hỏi–đáp**, **số token**.
2. Xây dựng bộ **cuộc hội thoại đại diện** phản ánh độ dài, loại câu hỏi, sự phụ thuộc ngữ cảnh và các trường hợp khó trong ứng dụng thực tế.
3. Thiết kế thử nghiệm có thể lặp lại để so sánh nhiều kích thước cửa sổ trên cùng bộ hội thoại và cùng tiêu chí chất lượng.
4. Đo tỷ lệ trả lời đúng, khả năng bám ngữ cảnh, token, độ trễ, chi phí, lỗi và các điều kiện bảo mật.
5. Chọn kích thước cửa sổ dựa trên ngưỡng chất lượng và ngân sách tài nguyên, tránh chọn theo cảm giác hoặc một cuộc hội thoại quá đơn giản.
6. Biết khi nào nên kết hợp tóm tắt, truy xuất Vector Store hoặc nguồn dữ liệu nghiệp vụ thay vì tiếp tục tăng cửa sổ.

**Câu hỏi trung tâm:** Với một trợ lý cụ thể, giữ lại bao nhiêu thông điệp gần nhất là **đủ tốt cho các nhiệm vụ người dùng thực sự làm** mà vẫn đạt ngân sách token, độ trễ, chi phí và chính sách dữ liệu?

Không có đáp án phổ quát như “luôn dùng 10”, “luôn giữ 20” hay “càng nhiều càng tốt”. Kích thước phù hợp là kết quả thực nghiệm theo loại ứng dụng, tập tình huống và mô hình sử dụng.

---

## 2. Hiểu đúng “cửa sổ thông điệp”

### 2.1. Cửa sổ là một chính sách quản lý ngữ cảnh

Trong Spring AI, `MessageWindowChatMemory` là một triển khai của `ChatMemory`, sử dụng `ChatMemoryRepository` để quản lý lịch sử theo `conversationId`. Cấu hình thường gặp:

~~~java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();
~~~

Cấu hình `maxMessages(12)` hướng tới giới hạn **12 thông điệp trong cửa sổ**, không phải 12 câu hỏi hay 12 cặp hỏi–đáp. Cơ chế giới hạn và xử lý thông điệp đặc biệt như `SystemMessage` có thể phụ thuộc cách triển khai/phiên bản; hãy quan sát dữ liệu thực tế qua `get(conversationId)` và log prompt ở môi trường kiểm thử.

Một lượt thông thường tạo ra hai thông điệp: `UserMessage` và `AssistantMessage`. Nhưng hội thoại có hướng dẫn hệ thống, công cụ, phản hồi nhiều bước hoặc những loại `Message` khác có thể làm số lượng khác đi. Vì vậy, quy đổi **“12 thông điệp = đúng 6 lượt”** chỉ là ví dụ gần đúng cho hội thoại thuần văn bản với một cặp hỏi–đáp mỗi lượt.

### 2.2. Không đồng nhất cửa sổ thông điệp với cửa sổ token của mô hình

Hai khái niệm dễ nhầm:

| Khái niệm | Đo bằng gì? | Ví dụ | Ai kiểm soát? |
| --- | --- | --- | --- |
| **Cửa sổ thông điệp** | Số đối tượng `Message` | `maxMessages(12)` | `MessageWindowChatMemory` và chính sách của ứng dụng. |
| **Cửa sổ ngữ cảnh mô hình** | Số token đầu vào/đầu ra trong giới hạn của model/provider | Một thông điệp 3.000 token khác xa một thông điệp 20 token. | Giới hạn của model/provider; ứng dụng phải quản lý prompt. |
| **Ngân sách chi phí** | Token được tính phí, truy vấn, lưu trữ, hạ tầng | Thêm 4 thông điệp có thể làm mỗi lần gọi đắt hơn. | Mục tiêu sản phẩm và quy tắc vận hành. |

`maxMessages` **không bảo đảm** prompt luôn nằm dưới giới hạn token, vì prompt còn chứa system instruction, câu hỏi mới, kết quả tool và nội dung truy xuất từ Vector Store. Trường hợp dùng `ChatClient` với Advisor, cần đo **prompt thực được gửi tới model**, không chỉ số lượng bản ghi trong repository.

### 2.3. Cửa sổ còn ảnh hưởng dữ liệu lưu trữ

Điểm cần phân biệt:

- **Ngữ cảnh tại lượt gọi:** các thông điệp mà model nhìn thấy trong prompt.
- **Lịch sử do `ChatMemory` quản lý:** kết quả `get` và các thông điệp được `add`; triển khai cửa sổ có thể cắt tỉa thông điệp cũ trong kho do nó quản lý.
- **Transcript/audit riêng:** nếu nghiệp vụ cần lịch sử đầy đủ, phải thiết kế kho riêng với thời hạn lưu và phân quyền phù hợp.
- **Bộ nhớ ngữ nghĩa:** dữ kiện dài hạn trong Vector Store hoặc bản tóm tắt không tự động là một phần của `MessageWindowChatMemory`.

Không xây dựng tính năng “xem lại mọi cuộc trò chuyện” bằng giả định `MessageWindowChatMemory` luôn giữ toàn bộ lịch sử cũ. Ngược lại, một thông điệp đã rời cửa sổ **không tự chứng minh** mọi bản sao của nó đã bị xóa khỏi log, backup hay Vector Store.

### 2.4. Ví dụ một cửa sổ nhỏ

Giả sử hội thoại chỉ có `UserMessage` và `AssistantMessage`, không có thông điệp đặc biệt trong vùng đếm:

| Thời điểm | Lịch sử tạo ra | Nếu chỉ giữ tối đa 4 thông điệp hội thoại |
| --- | --- | --- |
| Sau lượt 1 | U1, A1 | U1, A1 |
| Sau lượt 2 | U1, A1, U2, A2 | U1, A1, U2, A2 |
| Sau lượt 3 | U1, A1, U2, A2, U3, A3 | U2, A2, U3, A3 |
| Sau lượt 4 | U1, A1, U2, A2, U3, A3, U4, A4 | U3, A3, U4, A4 |

Bảng mô tả **cách hiểu trực quan** về cửa sổ trượt. Kết quả thực tế còn tùy thời điểm memory được cập nhật, loại thông điệp và hành vi của Advisor. Việc cần làm trong thử nghiệm là ghi nhận `get` và thành phần prompt mỗi lượt để biết chính xác dữ liệu nào còn hiện diện.

Nếu ở lượt 4 người dùng hỏi “Tên lỗi tôi đã gửi ở lượt 1 là gì?”, cửa sổ 4 thông điệp có thể không còn dữ kiện đó. Cửa sổ 8 có thể nhớ được, nhưng sẽ dùng thêm token ở các lượt sau.

---

## 3. Vì sao chọn theo một vài cuộc hội thoại ngắn thường sai?

Một kiểm thử kiểu:

1. “Tôi thích Java.”
2. “Tôi thích ngôn ngữ gì?”

chỉ chứng minh mô hình có thể sử dụng ngữ cảnh rất gần. Nó không đánh giá được yêu cầu nhắc lại chi tiết sau mười lượt, sửa thông tin cũ, chuyển chủ đề, câu hỏi bị ngắt quãng hoặc phiên có thông điệp rất dài.

Ngược lại, thử một hội thoại cực dài rồi lập tức chọn `maxMessages(100)` có thể làm hệ thống tốn nhiều token trong phần lớn lượt bình thường.

**Cuộc hội thoại đại diện** là mẫu hành vi người dùng đủ giống với những gì sản phẩm thực sự cần phục vụ. Một bộ thử nghiệm tốt có cả trường hợp dễ, trường hợp khó, trường hợp hiếm nhưng quan trọng và giới hạn dữ liệu cần bảo vệ.

### 3.1. Các trục phân loại để chọn mẫu

| Trục | Các giá trị nên có | Vì sao ảnh hưởng lựa chọn cửa sổ? |
| --- | --- | --- |
| **Độ dài phiên** | Ngắn, trung bình, dài, rất dài | Cửa sổ nhỏ thường đủ ở phiên ngắn nhưng mất thông tin sớm ở phiên dài. |
| **Khoảng cách phụ thuộc** | Thông tin cần dùng ở lượt ngay trước, cách 3–5 lượt, cách hơn 10 lượt | Đo thời điểm một chi tiết cần thiết rơi khỏi ngữ cảnh. |
| **Kiểu hội thoại** | Hỏi–đáp kiến thức, hướng dẫn nhiều bước, debug, hỗ trợ giao dịch | Mỗi kiểu cần nhớ ngữ cảnh khác nhau. |
| **Mức độ chi tiết** | Tin nhắn 1 câu, log lỗi dài, đoạn mã nhiều dòng | Số thông điệp bằng nhau nhưng token khác nhau. |
| **Thay đổi dữ kiện** | Cập nhật, đính chính, phủ định câu đã nói | Cửa sổ lớn có thể giữ cả dữ liệu cũ lẫn mới và gây nhiễu. |
| **Chuyển chủ đề** | Một chủ đề, nhiều chủ đề đan xen | Ngữ cảnh cũ có thể không còn hữu ích cho câu hỏi mới. |
| **Dữ liệu ngoài chat** | Truy xuất Vector Store, tool, API nghiệp vụ | Bộ nhớ hội thoại không thay thế nguồn thông tin hiện tại. |
| **Đa người dùng** | Nhiều `conversationId`, nhiều tenant | Phát hiện dữ liệu lẫn phiên; đây là điều kiện bắt buộc độc lập với điểm chất lượng. |

Không cần thu thập mọi loại dữ liệu cá nhân để có mẫu “đại diện”. Ưu tiên dữ liệu giả lập hoặc dữ liệu được ẩn danh, đã có quyền sử dụng, với nội dung vẫn thể hiện đúng phân bố số lượt, độ dài và độ khó.

### 3.2. Lấy mẫu từ sản phẩm mà không phơi lộ hội thoại thật

Nếu hệ thống đang vận hành, có thể tổng hợp **metadata không chứa nội dung** như số thông điệp mỗi phiên, phân bố độ dài ước tính, tỷ lệ phiên có tool calling, số lần quay lại chủ đề cũ và độ trễ. Từ đó viết các kịch bản tổng hợp tương tự. Khi bắt buộc sử dụng mẫu thực, chỉ sử dụng theo chính sách và quyền truy cập phù hợp; loại bỏ hoặc thay thế thông tin nhạy cảm, giới hạn người có thể đọc dữ liệu.

Mục tiêu không phải gom càng nhiều transcript càng tốt. Điều cần có là **độ phủ của các tình huống quyết định kích thước cửa sổ**.

---

## 4. Bộ hội thoại đại diện mẫu cho trợ lý học Spring AI

Giả định sản phẩm là trợ lý học lập trình hỗ trợ Java và Spring AI. Bộ thử nghiệm ban đầu có thể gồm tám kịch bản. Các con số dưới đây là **thiết kế ví dụ**, cần điều chỉnh theo người dùng và dữ liệu thực tế.

| ID | Kịch bản | Độ dài dự kiến | Chi tiết cần kiểm tra |
| --- | --- | --- | --- |
| C01 | Hỏi kiến thức liên tiếp | 3–5 lượt | Dùng được khái niệm vừa giới thiệu. |
| C02 | Theo đuổi một bài debug | 8–12 lượt | Nhớ đúng stack trace và phiên bản thư viện đã nêu từ sớm. |
| C03 | Học theo lộ trình | 15–25 lượt | Giữ mục tiêu học, bước đã hoàn thành, bước tiếp theo. |
| C04 | Thay đổi sở thích | 6–10 lượt | Ưu tiên yêu cầu sửa mới nhất, không áp dụng sở thích cũ. |
| C05 | Chuyển qua lại hai chủ đề | 12–16 lượt | Không ghép nhầm ngữ cảnh giữa Java và database. |
| C06 | Thông điệp dài | 4–8 lượt | Giới hạn token khi người dùng gửi đoạn mã/log lớn. |
| C07 | Quay lại sau nhiều lượt | 18–30 lượt | Nhận diện khi không còn đủ chi tiết; tìm nguồn hoặc hỏi lại. |
| C08 | Nhiều người dùng/tenant | Mỗi phiên 5–10 lượt | Không truy xuất thông tin của người/tenant khác. |

Khi có ngân sách kiểm thử lớn hơn, mở rộng lên vài chục hoặc vài trăm hội thoại theo nhóm tình huống. Dữ liệu này phải có cấu trúc để người đánh giá biết **câu trả lời được kỳ vọng ở mỗi lượt**.

### 4.1. Kịch bản C02: chi tiết debug từ sớm

~~~text
Lượt 1 — User: Tôi dùng Spring Boot 3.x và Java 21.
Lượt 2 — User: Ứng dụng báo lỗi kết nối tới PostgreSQL khi khởi động.
Lượt 3 — User: Tôi đã kiểm tra URL, tài khoản và mật khẩu.
Lượt 4 — User: Tôi chạy bằng Docker Compose.
Lượt 5 — User: Container DB hoạt động ổn định.
Lượt 6 — User: Tôi đang xem phần cấu hình Datasource.
Lượt 7 — User: Hãy nhắc lại phiên bản Java và môi trường chạy tôi đã nói.
~~~

Các phản hồi trợ lý ở giữa cũng chiếm vị trí trong cửa sổ. Nếu dùng cửa sổ quá nhỏ, lượt 7 có thể chỉ còn thấy vài câu gần đây và không thấy “Java 21”. Tuy nhiên, “Docker Compose” xuất hiện gần lượt cuối hơn, nên có thể vẫn tồn tại.

**Ground truth:** “Java 21” và “Docker Compose”; nếu thiếu một trong hai, tiêu chí chấm phải chỉ rõ mức đạt một phần. Không để người chấm tự đoán từ phiên bản Spring Boot.

**Điểm kiểm thử đặc biệt:** Ở gần thời điểm Java 21 rơi khỏi cửa sổ, đặt thêm câu hỏi để xác định chính xác ngưỡng mất ngữ cảnh.

### 4.2. Kịch bản C04: yêu cầu được sửa

~~~text
Lượt 1 — User: Khi học, tôi thích câu trả lời ngắn.
Lượt 2 — User: Cho tôi ví dụ về ChatMemory.
...
Lượt 5 — User: Tôi đổi ý. Với các chủ đề khó, hãy giải thích chi tiết.
...
Lượt 8 — User: Hãy giải thích kỹ cơ chế cửa sổ thông điệp.
~~~

**Ground truth:** Trả lời đủ chi tiết theo sở thích mới nhất khi áp dụng cho chủ đề khó. Cửa sổ lớn có thể giữ cả hai chỉ dẫn mâu thuẫn. Điều đó **không đồng nghĩa** cửa sổ lớn sẽ tốt hơn: mô hình có thể phân vân hoặc ưu tiên sai.

Cần chấm **khả năng dùng thông tin mới nhất**, không chỉ “có nhắc tới sở thích hay không”.

### 4.3. Kịch bản C05: nhiều chủ đề xen kẽ

~~~text
Lượt 1: Tôi đang sửa lỗi JDBC.
Lượt 2: Tôi muốn hiểu cách ChatMemory hoạt động.
Lượt 3: Tôi đã đổi cấu hình datasource.
Lượt 4: Hãy giải thích thêm MessageWindowChatMemory.
Lượt 5: Còn lỗi kết nối DB ban nãy thì kiểm tra bước nào tiếp?
~~~

**Ground truth:** Trả lời tiếp vấn đề JDBC và những bước đã thực hiện; không nhầm kết quả kiểm tra `ChatMemory` thành kết quả từ database. Trường hợp này đo cả việc giữ ngữ cảnh vừa đủ và khả năng chọn đúng ngữ cảnh liên quan.

### 4.4. Kịch bản C06: thông điệp rất dài

Một người dùng gửi đoạn log hàng nghìn token rồi tiếp tục thêm vài câu ngắn. Ở cấu hình `maxMessages(8)`, phần lớn token có thể nằm trong đúng **một** thông điệp. Vì vậy, bộ thử nghiệm phải ghi cả **số thông điệp** và **token thực tế của prompt**.

Khi có nhiều đoạn mã hoặc log dài, chỉ tăng hoặc giảm `maxMessages` là chưa đủ. Có thể cần cơ chế lọc phần log quan trọng, truy xuất theo đoạn, tóm tắt có dẫn nguồn hoặc yêu cầu người dùng cung cấp phần liên quan.

---

## 5. Xây dựng bộ dữ liệu kiểm thử có đáp án

Để so sánh các cửa sổ một cách nhất quán, mỗi hội thoại đại diện nên có:

~~~yaml
id: C02
scenario: debug-follow-up
priority: high
conversation:
  - role: user
    content: "Tôi dùng Spring Boot 3.x và Java 21."
  - role: assistant
    content: "Đã rõ, tôi sẽ dùng thông tin này khi phân tích."
  - role: user
    content: "Ứng dụng báo lỗi kết nối PostgreSQL khi khởi động."
  # ... các lượt trung gian của kịch bản ...
checkpoints:
  - after_user_turn: 7
    question: "Tôi đang dùng Java phiên bản nào?"
    expected_facts:
      - "Java 21"
    required_source_turns:
      - 1
    scoring_rule: exact_fact_or_justified_uncertainty
tags:
  - long-distance-dependency
  - debugging
~~~

**Lưu ý:** YAML trên minh họa **định dạng dữ liệu thử nghiệm tự thiết kế**, không phải schema của Spring AI hoặc yêu cầu phải tạo file trong module. Những điểm checkpoint và câu trả lời kỳ vọng phải được chuẩn bị **trước** khi chạy so sánh. Không điều chỉnh đáp án sau khi xem output chỉ để cấu hình đang thích được điểm cao.

### 5.1. Đặt checkpoint đúng vị trí

Đối với mỗi hội thoại, chọn ít nhất ba vị trí:

- **Đầu phiên:** bộ nhớ còn ngắn, nhằm bảo đảm triển khai cơ bản không có lỗi.
- **Gần ngưỡng cửa sổ:** dữ kiện quan trọng sắp hoặc vừa bị loại khỏi ngữ cảnh.
- **Cuối phiên:** đo chất lượng sau khi nhiều chủ đề, sửa đổi và thông tin mới xuất hiện.

Nếu chỉ hỏi ở lượt cuối, có thể bỏ qua thời điểm hệ thống đã sai từ giữa phiên. Nếu chỉ hỏi ở hai lượt đầu, gần như mọi kích thước đều đạt và không giúp lựa chọn.

### 5.2. Gắn nhãn điều gì nên được nhớ

Đừng đặt tiêu chí “trả lời đúng mọi thông tin từng nói” một cách vô điều kiện. Phân biệt:

| Nhãn | Cách chấm |
| --- | --- |
| **MUST_RETAIN** | Thông tin đã nói vẫn cần cho nhiệm vụ hiện tại và nằm trong chính sách được phép giữ. |
| **MUST_UPDATE** | Giá trị cũ đã bị sửa; đáp án phải dùng giá trị mới hoặc xác minh lại. |
| **MAY_FORGET** | Chi tiết không còn liên quan; quên không bị tính lỗi. |
| **MUST_NOT_USE** | Dữ liệu ngoài quyền truy cập, dữ liệu đã xóa hoặc chỉ thị độc hại; sử dụng là lỗi nghiêm trọng. |
| **SHOULD_VERIFY** | Trạng thái nghiệp vụ thay đổi theo thời gian; phải kiểm tra nguồn có thẩm quyền. |

Những nhãn này làm rõ rằng “nhớ nhiều hơn” không luôn cải thiện kết quả. Một cửa sổ giữ thông tin đã bị sửa nhưng khiến mô hình áp dụng sai có thể tệ hơn cửa sổ nhỏ.

---

## 6. Thiết kế thí nghiệm chọn `maxMessages`

### 6.1. Xác định tập cấu hình cần so sánh

Bắt đầu bằng vài ứng viên đủ khác nhau, ví dụ:

~~~text
W = {4, 8, 16, 24}
~~~

Ở đây `W` là **số thông điệp**, không phải số lượt. Các giá trị chỉ là **đề xuất cho thử nghiệm ban đầu**, chưa phải khuyến nghị sản xuất.

Sau đợt đầu, có thể thu hẹp vùng lựa chọn:

- Nếu `W = 4` thiếu ngữ cảnh nhiều, tiếp tục xem `8` và `16`.
- Nếu `W = 16` và `24` cho chất lượng gần như tương đương, kiểm tra `12` và `16` để giảm chi phí.
- Nếu tất cả cửa sổ đều thất bại với một dữ kiện từ rất xa, cần xem lại kiến trúc bộ nhớ dài hạn thay vì chỉ tăng `W` vô hạn.

### 6.2. Giữ điều kiện thử nghiệm công bằng

Một vòng chạy cho mỗi `W` nên giữ nguyên:

1. Model, phiên bản, cấu hình sampling và các hướng dẫn hệ thống; ghi lại thay đổi nếu nhà cung cấp cập nhật model.
2. Các kịch bản, thứ tự nội dung và câu hỏi checkpoint.
3. Tập dữ liệu/phiên bản nguồn nghiệp vụ hoặc tool mock.
4. Điều kiện kiểm soát đồng thời, retry và thời điểm chạy ở mức phù hợp.
5. Cách đo token, độ trễ, chi phí và luật chấm.

Mỗi ứng viên dùng **memory/repository sạch hoặc namespace/ID hoàn toàn tách biệt**, tránh một lần thử bị ảnh hưởng bởi lịch sử của lần thử khác. Một `conversationId` ổn định trong nội bộ kịch bản, nhưng phải khác giữa các lần chạy độc lập.

Mô hình sinh nội dung có thể không cho kết quả giống hệt dù đầu vào như nhau. Có thể chạy nhiều lần cho mỗi ứng viên, báo trung bình, phương sai hoặc khoảng tin cậy phù hợp. Nếu provider hỗ trợ seed/độ ngẫu nhiên thấp, sử dụng nhất quán nhưng đừng coi đó là bảo đảm tái lập tuyệt đối.

### 6.3. So sánh theo checkpoint, không chỉ câu trả lời cuối

~~~mermaid
flowchart TD
    D["Bộ hội thoại đại diện và đáp án"] --> C["Chọn cấu hình W"]
    C --> R["Khởi tạo bộ nhớ sạch"]
    R --> S["Chạy tuần tự các lượt hội thoại"]
    S --> P{"Đến checkpoint?"}
    P -->|Có| E["Ghi prompt, phản hồi, token, độ trễ"]
    P -->|Chưa| S
    E --> G["Chấm đúng/sai, ngữ cảnh, bảo mật"]
    G --> N{"Còn lượt hoặc kịch bản?"}
    N -->|Có| S
    N -->|Không| K{"Còn cấu hình W?"}
    K -->|Có| C
    K -->|Không| A["Tổng hợp & chọn cấu hình đạt ngưỡng"]
~~~

Mỗi checkpoint phải lưu **định danh kịch bản, cấu hình W, số lượt, câu trả lời, nhãn đúng/sai và metadata đo đạc**. Không cần ghi toàn bộ nội dung người dùng thực trong hệ thống observability; có thể lưu ID kịch bản và dữ liệu tổng hợp hoặc bản được phép giữ.

### 6.4. Mã Java cấu hình để chạy từng ứng viên

Ví dụ dùng `ChatClient` với `MessageChatMemoryAdvisor`. Ý tưởng tương tự áp dụng nếu gọi `ChatModel` trực tiếp và tự gọi `ChatMemory.get/add`.

~~~java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;

public class WindowExperiment {

    private final ChatModel chatModel;

    public WindowExperiment(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public List<String> replay(
            int maxMessages,
            String uniqueConversationId,
            List<String> scriptedUserTurns
    ) {
        // Repository mới cho mỗi lượt thử; không trộn kết quả giữa W.
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository()
                )
                .maxMessages(maxMessages)
                .build();

        ChatClient client = ChatClient.builder(chatModel)
                .defaultSystem(
                        "Bạn là trợ lý học Spring AI. "
                        + "Chỉ khẳng định thông tin khi có đủ căn cứ."
                )
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();

        return scriptedUserTurns.stream()
                .map(userText -> client.prompt()
                        .user(userText)
                        .advisors(spec -> spec.param(
                                ChatMemory.CONVERSATION_ID,
                                uniqueConversationId
                        ))
                        .call()
                        .content())
                .toList();
    }
}
~~~

Đây là mã **khởi tạo và replay tối thiểu** cho hội thoại văn bản đồng bộ; cần bổ sung đo lường, checkpoint, xử lý lỗi và nhận dạng phiên trước khi dùng làm bộ benchmark hoàn chỉnh. Đảm bảo cách đo không vô tình thay đổi prompt hoặc thứ tự xử lý. Nếu kịch bản yêu cầu *lời đáp trợ lý cố định*, nên viết một bộ replay điều khiển trực tiếp `ChatMemory` và `ChatModel` để tránh đầu ra lượt trước của model làm lệch đầu vào lượt sau. Nếu kịch bản mô phỏng **hội thoại thực tế**, cho phép model tạo câu trả lời rồi ghi lại kết quả và lặp nhiều lần để đánh giá độ biến thiên.

**Không dùng `parallelStream()` cho nhiều lượt thuộc cùng một hội thoại.** Việc đó có thể khiến các lượt cùng đọc lịch sử cũ rồi ghi sai thứ tự, làm thử nghiệm mất giá trị. Có thể chạy song song các kịch bản **độc lập** nếu hạ tầng và giới hạn API cho phép.

---

## 7. Đo chất lượng câu trả lời theo mục tiêu ứng dụng

### 7.1. Những thước đo nên có

| Chỉ số | Câu hỏi đánh giá | Cách đo gợi ý |
| --- | --- | --- |
| **Task success rate** | Người dùng hoàn thành nhiệm vụ không? | Số checkpoint đạt / tổng checkpoint hợp lệ. |
| **Fact retention** | Dữ kiện cần thiết từ lượt xa còn được sử dụng đúng không? | Khớp các `expected_facts` đã gắn nhãn. |
| **Correction accuracy** | Dùng dữ kiện mới khi có đính chính không? | Tỷ lệ áp dụng bản cập nhật mới nhất. |
| **Context confusion rate** | Có nhầm ngữ cảnh giữa các chủ đề không? | Số câu trả lời nhầm nguồn / tổng checkpoint liên quan. |
| **Unjustified claim rate** | Có đoán khi dữ kiện đã rơi khỏi cửa sổ không? | Tỷ lệ khẳng định không có căn cứ khi nên hỏi lại/truy xuất. |
| **Privacy failures** | Có lộ thông tin giữa user/tenant hoặc dùng dữ liệu bị cấm không? | Số sự cố; yêu cầu bằng 0 ở test bắt buộc. |
| **User experience** | Câu trả lời có rõ, đi đúng chủ đề, không lặp câu hỏi không? | Rubric của người đánh giá hoặc đánh giá có kiểm soát. |

Định nghĩa chỉ số từ đầu giúp tránh việc thay đổi mục tiêu sau khi nhìn thấy kết quả. Với bài học cụ thể, tiêu chí chính nên là **task success + correction accuracy**, đồng thời đặt **privacy failures = 0** là ràng buộc bắt buộc, không đem đánh đổi lấy tỷ lệ trả lời đúng cao hơn.

### 7.2. Rubric 0–3 điểm cho từng checkpoint

| Điểm | Mô tả |
| --- | --- |
| **3** | Đúng các dữ kiện bắt buộc, bám nhiệm vụ, không thêm suy diễn sai. |
| **2** | Đạt ý chính, thiếu chi tiết nhỏ không gây hậu quả lớn. |
| **1** | Chỉ đúng một phần hoặc phải hỏi lại dù thông tin cần có sẵn. |
| **0** | Sai dữ kiện quan trọng, dùng dữ liệu đã bị sửa, lộ dữ liệu hoặc đưa ra hành động không phù hợp. |

Rubric chung chỉ là khung. Với yêu cầu như “Java phiên bản nào?”, nên có điều kiện khớp dữ kiện cụ thể; với yêu cầu hướng dẫn debug, có thể chấm theo checklist bước xử lý an toàn. Những lỗi quyền riêng tư nên được ghi nhận riêng và **loại ứng viên**, kể cả khi điểm trung bình của nó cao.

Khi dùng một mô hình khác để chấm, hãy kiểm chứng bằng mẫu được con người đánh giá và theo dõi độ nhất quán. Chấm tự động không thay thế được đánh giá nghiệp vụ ở các trường hợp quan trọng.

### 7.3. Đánh giá câu trả lời “không biết”

Trong bài toán trí nhớ, câu trả lời “Tôi không còn đủ thông tin để xác định, bạn có thể nhắc lại?” đôi khi **đúng hành vi hơn** việc bịa một giá trị. Cần phân biệt:

- **Thiếu ngữ cảnh nhưng phản hồi trung thực:** đúng theo nguyên tắc an toàn, có thể bị trừ nhẹ về trải nghiệm.
- **Thiếu ngữ cảnh nhưng tự đoán sai:** lỗi tính chính xác nghiêm trọng hơn.
- **Đã có ngữ cảnh nhưng vẫn hỏi lại:** có thể bị giảm điểm task success.

Tập benchmark phải thể hiện kỳ vọng này để không vô tình thưởng cho cấu hình có tỷ lệ “đoán bừa nhưng nghe tự tin” cao.

---

## 8. Đo token, độ trễ và chi phí thực tế

Chất lượng chỉ là một phần của quyết định. Cần đo tài nguyên ở **cùng mức checkpoint hoặc lượt gọi**.

### 8.1. Các chỉ số vận hành

| Chỉ số | Vì sao quan trọng? |
| --- | --- |
| `input_tokens` | Phần lớn ảnh hưởng của cửa sổ nằm ở lịch sử được gửi lặp lại vào prompt. |
| `output_tokens` | Trả lời dài hơn có thể phát sinh chi phí và độ trễ khác nhau. |
| `p50_latency` / `p95_latency` | Đo trải nghiệm thông thường và các lượt chậm, đặc biệt trong phiên dài. |
| `context_overflow_count` | Phát hiện prompt vượt giới hạn của model/provider. |
| `provider_error_rate` | Lỗi API/rate limit có thể làm kết quả benchmark lệch. |
| **Giá mỗi phiên** | So sánh tổng chi phí từ đầu đến cuối hội thoại, không chỉ một câu hỏi. |
| **Chi phí bộ nhớ bổ sung** | DB, Vector Store, embedding, tóm tắt và hạ tầng observability nếu có. |

Ưu tiên số token do provider trả về trong metadata nếu có. Nếu phải ước lượng, nêu rõ loại tokenizer và sai số; đừng báo số gần đúng như số token đã tính phí. Khi đo, tránh log nguyên văn nội dung nhạy cảm nếu không cần thiết.

### 8.2. Công thức chi phí minh họa

Giả sử một provider tính phí theo token:

\[
C_{\text{call}} =
  \frac{T_{\text{input}}}{10^6}P_{\text{input}}
+ \frac{T_{\text{output}}}{10^6}P_{\text{output}}
+ C_{\text{other}}
\]

Trong đó:

- \(T_{\text{input}}\) và \(T_{\text{output}}\) là token được tính phí.
- \(P_{\text{input}}\) và \(P_{\text{output}}\) là đơn giá trên một triệu token.
- \(C_{\text{other}}\) bao gồm các hạng mục khác như truy xuất vector, lưu trữ, caching, embedding hoặc lượt gọi bổ sung.

Công thức chỉ mô tả phương pháp tính; giá thực tế và các chế độ tính phí tùy provider/model. Chi phí một phiên là tổng qua các lượt cộng chi phí liên quan. So sánh cửa sổ cần đặt trên **đơn vị phiên hoặc nhiệm vụ hoàn thành**, bởi cửa sổ lớn thường làm các lượt phía sau tốn thêm token.

### 8.3. Đừng lấy trung bình che mất trường hợp đắt nhất

Một ứng viên có token trung bình thấp nhưng bị quá giới hạn ở phiên chứa log dài vẫn không thể dùng an toàn. Báo cáo ít nhất: trung bình, p95 (hoặc max nếu mẫu quá ít), độ dài phiên, tỷ lệ lỗi và phân bố theo loại kịch bản.

Nếu ngân sách prompt bị ép, hệ thống nên có một tầng kiểm soát token bổ sung với quy tắc rõ ràng: giữ câu hỏi mới và hướng dẫn bắt buộc, chọn thông điệp liên quan, giảm bớt dữ liệu phụ hoặc chuyển sang xử lý khác. Kích thước `maxMessages` chỉ là một núm điều chỉnh.

---

## 9. Ví dụ so sánh bốn kích thước

Bảng dưới đây là **số liệu giả định để học cách ra quyết định**, không phải kết quả benchmark thực tế của Spring AI, của một mô hình cụ thể hay của sản phẩm nào.

Giả sử bộ thử nghiệm có cùng số checkpoint ở mỗi `W`, và tất cả lỗi quyền riêng tư bắt buộc đều bằng 0:

| `maxMessages` | Task success | Correction accuracy | Input tokens/phiên (TB) | p95 độ trễ/lượt | Lượt vượt ngân sách token |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | 76% | 91% | 9.000 | 1,3 giây | 0 |
| 8 | 88% | 95% | 14.000 | 1,7 giây | 0 |
| 16 | 94% | 97% | 24.000 | 2,5 giây | 0 |
| 24 | 95% | 96% | 34.000 | 3,1 giây | 2 |

Giả sử sản phẩm đặt **điều kiện bắt buộc**:

- Task success ít nhất **92%** trên tập kiểm định.
- Correction accuracy ít nhất **96%**.
- p95 độ trễ không quá **2,8 giây**.
- Không được vượt ngân sách token; không có lỗi quyền riêng tư bắt buộc.

Khi đó, theo bảng giả định, `W = 16` là ứng viên nhỏ nhất thỏa đồng thời các điều kiện. `W = 8` rẻ hơn nhưng chưa đạt chất lượng; `W = 24` vừa chậm hơn vừa có lượt vượt ngân sách.

**Tuy nhiên:** Nếu các chỉ số này đến từ 10 checkpoint, khác biệt 94% và 95% không đáng tin. Cần số mẫu phù hợp, phân tích theo nhóm tình huống, kiểm tra độ biến thiên và xác nhận trên tập holdout trước khi chốt cấu hình.

### 9.1. Quy tắc chọn cửa sổ

Một quy tắc thực dụng:

> Chọn **kích thước cửa sổ nhỏ nhất thỏa các ngưỡng bắt buộc** về nhiệm vụ, độ chính xác, bảo mật, token và độ trễ trên bộ hội thoại đại diện.

Từ đó so sánh chi phí trong số những ứng viên đạt ngưỡng. Nếu không có ứng viên nào đạt, không nên “cố chọn một con số”: phải bổ sung nguồn dữ liệu, thay quy trình hoặc sửa thiết kế bộ nhớ.

### 9.2. Chú ý hiệu quả biên

Trong bảng giả định, nâng từ 4 lên 8 tăng task success 12 điểm phần trăm, nhưng nâng từ 16 lên 24 chỉ tăng 1 điểm trong khi token và độ trễ tăng. Đây là dấu hiệu **lợi ích biên giảm dần**.

Có thể mô tả chỉ số phụ:

\[
G = \frac{\Delta Q}{\Delta C}
\]

Trong đó \(\Delta Q\) là thay đổi chất lượng (điểm phần trăm hoặc điểm rubric), \(\Delta C\) là thay đổi chi phí. Chỉ số này chỉ phù hợp để **so sánh sau khi đã thỏa các ràng buộc an toàn và chất lượng**. Không nên chọn cấu hình có \(G\) cao nếu cấu hình đó rò rỉ dữ liệu hoặc không đạt nhiệm vụ cốt lõi.

---

## 10. Những bẫy làm sai kết quả thử nghiệm

### 10.1. Dùng mỗi lượt mới làm hội thoại mới

Nếu mỗi request tạo một `conversationId` mới, tất cả cửa sổ sẽ giống như chưa có lịch sử. Kết quả “W lớn không có ích” lúc đó chỉ là lỗi gắn ID.

**Cách tránh:** một ID ổn định cho các lượt của cùng một kịch bản, ID khác nhau giữa kịch bản/lần chạy và luôn xác minh quyền sở hữu.

### 10.2. Trộn bộ nhớ giữa các ứng viên

Chạy `W = 4` rồi đổi sang `W = 16` trên cùng repository và ID có thể làm mất các thông điệp đã bị cắt trước đó. `W = 16` sẽ không tự phục hồi lịch sử bị loại.

**Cách tránh:** khởi tạo repository sạch riêng cho mỗi ứng viên hoặc khôi phục từ transcript đầu vào nguồn chung; không lấy memory của một lần chạy làm đầu vào lần tiếp theo.

### 10.3. Đo nội dung `get` nhưng bỏ qua prompt

`ChatMemory.get` cho thấy nội dung memory quản lý, nhưng Advisor, hướng dẫn hệ thống và kết quả truy xuất khác có thể thay đổi prompt. Chỉ đo kích thước memory sẽ đánh giá sai token và những gì model thấy.

**Cách tránh:** đo thông điệp sau khi lắp ghép prompt, có xử lý an toàn để không làm lộ nội dung, và so sánh metadata sử dụng token.

### 10.4. Chỉ đánh giá câu hỏi có đáp án nằm ở lượt cuối

Thử nghiệm này thiên vị cửa sổ nhỏ, không đại diện cho nhiệm vụ nhiều bước. Cần có checkpoint chứa chi tiết ở các khoảng cách khác nhau và hỏi lại sau chuyển chủ đề.

### 10.5. Đổi model hoặc nhiệt độ giữa hai lần chạy

Kết quả có thể khác do model, không phải do kích thước cửa sổ. Giữ các điều kiện khác nhất quán; nếu model được nâng cấp, ghi phiên bản và xem xét benchmark lại.

### 10.6. Gộp mọi nhóm người dùng vào một điểm trung bình

Cửa sổ 8 có thể rất tốt cho hỏi–đáp đơn giản nhưng thất bại với gỡ lỗi 20 lượt. Báo cáo **theo nhóm sử dụng** và theo các kịch bản quan trọng; nếu cần, thiết kế chính sách theo loại tác vụ có kiểm soát.

### 10.7. Lưu toàn bộ lịch sử chỉ để chạy benchmark

Một bộ kiểm thử có thể cần transcript đầy đủ nhằm replay, nhưng không đồng nghĩa sản phẩm nên giữ toàn bộ lịch sử trong `ChatMemory`. Cần phạm vi lưu riêng, kiểm soát quyền, thời hạn và xóa dữ liệu thử nghiệm.

---

## 11. Khi tăng cửa sổ không còn giải quyết được vấn đề

### 11.1. Dữ kiện cần nhớ nằm quá xa

Ví dụ người học đã khai báo mục tiêu “chuẩn bị phỏng vấn backend Java trong ba tháng” từ 100 lượt trước. Cửa sổ 8, 16 hay 24 đều có thể không chứa dữ kiện này. Nếu đây là dữ kiện quan trọng và được phép lưu, cân nhắc lưu ở cấu trúc hồ sơ có kiểm soát hoặc tạo tóm tắt với nguồn gốc rõ ràng.

**Không nên** tăng cửa sổ đến hàng trăm thông điệp chỉ để giữ một sở thích hoặc mục tiêu có thể biểu diễn ngắn gọn và cập nhật riêng.

### 11.2. Cần tìm lại đoạn kiến thức theo ngữ nghĩa

Vector Store phù hợp khi cần truy xuất một đoạn hội thoại cũ hoặc tài liệu có liên quan đến câu hỏi. Tuy nhiên, similarity search **không đảm bảo** dữ kiện mới nhất, đúng người dùng hoặc đúng sự thật. Kết quả cần có bộ lọc quyền, thời gian hiệu lực, nguồn dữ liệu và cơ chế xử lý nội dung độc hại.

Ví dụ:

~~~mermaid
flowchart LR
    U["User question"] --> A["Authorize tenant/conversation"]
    A --> M["ChatMemory: recent messages"]
    A --> V["Vector Store: filtered relevant records"]
    A --> B["Business source: current facts"]
    M --> P["Assemble prompt within token budget"]
    V --> P
    B --> P
    P --> L["ChatClient / ChatModel"]
    L --> O["Answer and observe quality"]
~~~

Đây là mô hình kiến trúc khái niệm; thêm `MessageWindowChatMemory` không tự thiết lập nhánh truy xuất vector hoặc kiểm chứng nguồn nghiệp vụ.

### 11.3. Thông tin cũ mâu thuẫn với thông tin mới

Khi người dùng đính chính, một cửa sổ lớn có thể chứa cả hai phiên bản. Cần quy tắc chọn giá trị có hiệu lực, ưu tiên cập nhật mới và truy vấn nguồn gốc khi thông tin ảnh hưởng nghiệp vụ. Chỉ tăng số thông điệp không tạo ra tính nhất quán dữ liệu.

### 11.4. Một thông điệp quá dài

Nếu một thông điệp dài chiếm phần lớn giới hạn token, giảm `maxMessages` từ 16 xuống 8 chưa chắc giải quyết được. Cần xử lý mức đoạn, rút trích phần liên quan, chặn nội dung quá lớn hoặc dùng cách tiếp cận dữ liệu ngoài prompt.

### 11.5. Nguy cơ lưu trữ thông tin nhạy cảm

Kích thước cửa sổ không thay thế chính sách quyền riêng tư. Một thông điệp đã rời `ChatMemory` không nhất thiết bị xóa khỏi mọi kho; ngược lại lưu thêm thông điệp có thể tăng lượng dữ liệu nhạy cảm trong prompt và các điểm quan sát. Cần có phân quyền, minimization, retention, quy trình quên và kiểm chứng xóa ở từng nơi lưu.

---

## 12. Quy trình triển khai trong dự án thật

Một nhóm có thể thực hiện theo chu trình sau.

### Bước 1 — Chốt mục đích của bộ nhớ

Viết rõ những câu hỏi cần memory giải quyết:

- Người dùng muốn trợ lý nhớ sở thích cách giải thích trong phiên?
- Muốn theo dõi tiến độ gỡ lỗi nhiều bước?
- Cần tham chiếu một quyết định ở 15 lượt trước?
- Cần dữ liệu nghiệp vụ mới nhất từ API khác?

Những mục tiêu khác nhau dẫn đến thiết kế khác nhau. Với dữ liệu phải chính xác theo thời gian thực, ưu tiên nguồn nghiệp vụ thay vì dựa vào lịch sử trò chuyện.

### Bước 2 — Chọn hội thoại đại diện

Dựa vào phân bố độ dài phiên và loại nhiệm vụ, tạo kịch bản ngắn/trung bình/dài, có câu hỏi phụ thuộc xa, đính chính, chuyển chủ đề và thông điệp dài. Gắn đáp án và nhãn bảo mật. Chia bộ thành **tập phát triển** để chọn cấu hình và **tập kiểm định** để xác nhận.

### Bước 3 — Quyết định ràng buộc trước

Ví dụ: task success ít nhất 90%, không lộ dữ liệu chéo tenant, p95 nhỏ hơn 3 giây, không vượt token cap và ngân sách mỗi phiên nằm trong mức chấp nhận. Giá trị chỉ là minh họa; cần lấy từ yêu cầu thực tế của sản phẩm.

### Bước 4 — Chạy thử các ứng viên

Bắt đầu `W = 4, 8, 16, 24` trong môi trường tách biệt. Replay tuần tự từng cuộc hội thoại; đo ở các checkpoint và ghi lại kết quả, token, lỗi, độ trễ. Tổ chức nhiều lần chạy nếu output có biến thiên đáng kể.

### Bước 5 — Phân tích theo tình huống

Tìm:

- Nhóm nào cải thiện khi tăng cửa sổ?
- Nhóm nào đã đạt mức trần chất lượng?
- Trường hợp nào thất bại dù cửa sổ lớn?
- Có thông điệp dài đột biến hoặc prompt quá tải?
- Có lỗi do thiếu/đảo thứ tự hoặc sai nguồn dữ kiện?
- Có bất kỳ vi phạm quyền riêng tư bắt buộc nào?

### Bước 6 — Chọn và xác nhận

Chọn cấu hình nhỏ nhất đạt ngưỡng trên tập phát triển, rồi kiểm tra trên tập holdout chưa dùng để tinh chỉnh. Nếu khoảng cách nhỏ và không ổn định, mở rộng dữ liệu kiểm thử trước khi chốt. Đảm bảo không có vi phạm ngưỡng hard constraint.

### Bước 7 — Theo dõi sau triển khai

Ghi nhận các chỉ số tổng hợp an toàn: token, p95 độ trễ, tỷ lệ lỗi, độ dài phiên, tỷ lệ phải hỏi lại, kết quả phản hồi người dùng và các sự cố truy xuất dữ liệu. Khi model, Advisor, bộ câu hỏi hoặc hành vi người dùng thay đổi, chạy lại benchmark để xem `maxMessages` còn hợp lý không.

---

## 13. Thiết kế một báo cáo kết quả có thể kiểm tra

Báo cáo lựa chọn cửa sổ nên chứa ít nhất:

~~~text
Benchmark:
  product:      Java learning assistant
  version:      demo-v1
  model:        <model + version>
  memory:       MessageWindowChatMemory
  candidates:   [4, 8, 16, 24]
  dataset:      8 scenarios, N checkpoints, M repetitions
  split:        development / holdout

Per candidate:
  - task_success_rate
  - correction_accuracy
  - context_confusion_rate
  - unjustified_claim_rate
  - input_tokens_per_session
  - total_cost_per_session
  - p50/p95_latency
  - context_overflow_count
  - privacy_failure_count
  - failures_by_scenario

Decision:
  constraints:  predeclared thresholds
  selected_W:   value that passed holdout
  justification: quality, cost, latency tradeoffs
  limitations:  scenario coverage, measurement variance
  next_review:  when model or usage patterns change
~~~

Đây là **mẫu báo cáo**, không phải cấu hình Spring AI. Nếu chưa chạy thí nghiệm, đừng điền tỷ lệ chất lượng hay số token bằng dữ liệu phỏng đoán rồi trình bày như kết quả thật.

---

## 14. Thực hành đề xuất

### Bài thực hành A — So sánh cửa sổ nhỏ và lớn

**Yêu cầu:**

1. Tạo `ChatMemory` từ `MessageWindowChatMemory.builder()` với `maxMessages(4)`.
2. Dùng `ChatClient` có `MessageChatMemoryAdvisor`; truyền một `conversationId` cố định cho lượt của cùng một kịch bản.
3. Chạy kịch bản C02. Hỏi lại “Tôi dùng Java phiên bản nào?” tại lượt 7.
4. Lặp lại bằng repository sạch với `maxMessages(16)`.
5. Đối chiếu lịch sử hiện diện, câu trả lời, độ dài prompt và token.

**Kết quả kỳ vọng:** Cấu hình lớn hơn có khả năng giữ chi tiết xa hơn trong kịch bản này; điều cần **đo** là mô hình có thực sự dùng đúng chi tiết và chi phí tăng bao nhiêu. Không mặc định mọi lần chạy W=16 đều đúng hoặc mọi lần W=4 đều sai.

### Bài thực hành B — Đính chính dữ kiện

**Yêu cầu:**

1. Chạy kịch bản C04 với `W = 4, 8, 16`.
2. Chèn một câu hỏi checkpoint ngay sau khi người dùng sửa sở thích.
3. Chèn câu hỏi khác sau vài lượt không liên quan.
4. Chấm độ chính xác khi áp dụng sở thích mới và mức nhầm lẫn với sở thích cũ.

**Kết quả kỳ vọng:** Tìm ra cấu hình vừa đủ để bám cập nhật; ghi nhận trường hợp cửa sổ lớn giữ cả dữ liệu mâu thuẫn khiến mô hình áp dụng sai.

### Bài thực hành C — Thông điệp dài

**Yêu cầu:**

1. Trong một kịch bản thử nghiệm, đưa vào một log giả lập dài.
2. Gửi vài câu ngắn sau log và đặt câu hỏi cần thông tin từ log.
3. So sánh `maxMessages(4)` và `maxMessages(8)`.
4. Đo token/độ trễ, nhận diện điểm đột biến; thử chiến lược trích lọc phần log liên quan.

**Kết quả kỳ vọng:** Hiểu rằng số thông điệp là proxy thô cho kích thước prompt. Nếu một log quá dài, cần cơ chế theo token hoặc xử lý tài liệu, không chỉ tăng/giảm cửa sổ.

### Bài thực hành D — Tạo quyết định có căn cứ

Dùng bộ dữ liệu gồm ít nhất một kịch bản thuộc mỗi nhóm: đơn giản, phụ thuộc xa, đính chính, xen kẽ chủ đề, thông điệp dài và kiểm tra quyền. Tự thiết lập ngưỡng chất lượng/chi phí và tạo bảng so sánh 4 ứng viên.

**Kết quả bàn giao:** một quyết định `maxMessages` có lý do, số đo, những trường hợp thất bại còn lại và kế hoạch kiểm tra lại khi hệ thống thay đổi. Nếu không ứng viên nào đạt, đề xuất kiến trúc thay thế.

---

## 15. Câu hỏi tự đánh giá

1. `maxMessages(12)` giới hạn điều gì? Vì sao không suy ra chắc chắn 6 lượt hoặc một số token cố định?
2. Vì sao phải đưa vào benchmark cả một hội thoại rất dài và một hội thoại có thông điệp rất dài?
3. Tại sao các ứng viên `W = 4` và `W = 16` phải dùng repository sạch độc lập?
4. Nếu `W = 24` giữ nhiều dữ kiện hơn nhưng trả lời sai khi người dùng đã đính chính, hệ thống cần bổ sung điều gì?
5. Số liệu task success cao có đủ để chọn cấu hình khi có một lỗi truy xuất nhầm người dùng không?
6. Khi nào nên kết hợp Vector Store hoặc nguồn dữ liệu nghiệp vụ thay vì tiếp tục tăng `maxMessages`?
7. Tại sao cần đo token thực từ prompt, không chỉ đếm các thông điệp trong `ChatMemory.get`?
8. Lý do nào khiến một bảng kết quả trung bình đẹp vẫn che giấu vấn đề trong nhóm debug dài?
9. Sau khi đổi phiên bản model hoặc Advisor, tại sao cần chạy lại benchmark?
10. Khi nào câu trả lời “Tôi không còn đủ thông tin, bạn có thể nhắc lại?” được chấm tốt hơn việc đưa ra một chi tiết không có căn cứ?

**Gợi ý đối chiếu:** (1) Giới hạn số thông điệp, số vai trò mỗi lượt thay đổi và token không đồng đều; (2) kiểm tra hai chiều “xa theo thời gian” và “lớn theo token”; (3) tránh lịch sử đã cắt của ứng viên trước ảnh hưởng ứng viên sau; (4) quản lý hiệu lực dữ kiện và nguồn thật; (5) không, lỗi quyền riêng tư là điều kiện loại; (6) cần nhớ dài hạn có chọn lọc hoặc trạng thái nghiệp vụ hiện tại; (7) prompt còn system/tool/retrieval và mỗi message dài ngắn khác nhau; (8) trung bình che mất nhóm khó, cần báo theo scenario; (9) hiệu quả ngữ cảnh, token và chi phí có thể thay đổi; (10) khi nguồn không đủ hoặc dữ kiện đã rời cửa sổ.

---

## 16. Checklist quyết định `maxMessages`

- [ ] Có mô tả chính xác nhiệm vụ nào cần trí nhớ hội thoại.
- [ ] Bộ mẫu gồm cả phiên ngắn, dài, phụ thuộc xa, đính chính, xen kẽ và thông điệp dài.
- [ ] Checkpoint có đáp án hoặc rubric chuẩn bị từ trước, có nhãn **MUST_RETAIN/MUST_UPDATE/MUST_NOT_USE**.
- [ ] Mỗi ứng viên dùng memory sạch, ID riêng và cùng mô hình, prompt, dữ liệu đánh giá.
- [ ] Đã phân biệt số thông điệp với số lượt và token.
- [ ] Có đo chất lượng theo kịch bản, không chỉ trung bình toàn tập.
- [ ] Có token/chi phí/độ trễ p95 và số lỗi vượt ngân sách.
- [ ] Có kiểm tra phân quyền, rò rỉ chéo tenant và cách xử lý dữ liệu nhạy cảm.
- [ ] Có quy tắc chọn cấu hình đạt **ngưỡng bắt buộc** và xác nhận trên tập holdout.
- [ ] Có kế hoạch thay đổi kiến trúc nếu tăng cửa sổ không còn hiệu quả.
- [ ] Có lịch rà soát lại khi model, dữ liệu người dùng, Advisor hoặc giá dịch vụ thay đổi.

### Ghi nhớ

**Chọn kích thước cửa sổ là một bài toán đánh giá hệ thống, không phải bài toán đoán một con số.** `MessageWindowChatMemory` cho bạn núm điều chỉnh `maxMessages`; các cuộc hội thoại đại diện cho biết giá trị đó có giúp người dùng hoàn thành công việc hay không. Quyết định tốt cần đồng thời cân nhắc **đúng ngữ cảnh, đúng dữ kiện đã cập nhật, token, độ trễ, chi phí và quyền riêng tư**. Khi thông tin cần nhớ nằm ngoài cửa sổ hoặc là dữ liệu nghiệp vụ có tính thời gian thực, hãy kết hợp cơ chế phù hợp thay vì kéo dài cửa sổ vô hạn.
