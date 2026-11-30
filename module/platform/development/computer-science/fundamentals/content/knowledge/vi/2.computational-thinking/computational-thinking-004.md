# Lựa chọn mức trừu tượng phù hợp với câu hỏi đang giải quyết

Một hệ thống học trực tuyến có thể được nhìn như hành trình của người học, tập hợp các quy tắc nghiệp vụ, một chương trình xử lý dữ liệu, những câu truy vấn cơ sở dữ liệu hoặc các tiến trình trao đổi gói tin qua mạng. Tất cả đều mô tả **cùng một hệ thống**, nhưng mỗi cách nhìn trả lời một loại câu hỏi khác nhau.

Giả sử màn hình hiển thị: “Bạn đã hoàn thành 50% khóa học”. Khi hỏi *“50% được tính theo quy tắc nào?”*, ta cần hiểu khái niệm bài học bắt buộc và điều kiện hoàn thành. Khi hỏi *“Vì sao mở màn hình mất ba giây?”*, ta cần quan sát các truy vấn, lượng dữ liệu được đọc và số lần gọi dịch vụ. Phân tích từng bit được lưu trong bộ nhớ có thể chính xác về mặt kỹ thuật nhưng thường không giúp trả lời câu hỏi đầu tiên.

Đó là trọng tâm của **lựa chọn mức trừu tượng**: giữ lại những đặc điểm có khả năng làm thay đổi câu trả lời, tạm bỏ qua những chi tiết chưa liên quan và biết khi nào cần đổi cách nhìn.

## 1. Trừu tượng là gì?

**Trừu tượng hóa (abstraction)** là xây dựng một mô hình đơn giản hơn của đối tượng hoặc quá trình bằng cách làm nổi bật một số thuộc tính, quan hệ và hành vi, đồng thời ẩn các chi tiết khác. Mô hình không nhất thiết là sơ đồ; nó có thể là câu mô tả quy tắc, công thức, kiểu dữ liệu, giao diện hàm, biểu đồ luồng hoặc cấu trúc bảng.

Ví dụ, để giải bài toán tìm đường giữa các địa điểm, ta thường biểu diễn bản đồ thành **đồ thị**: địa điểm là đỉnh, đường nối là cạnh, độ dài hay thời gian di chuyển là trọng số. Ta chưa cần biết màu sơn của tòa nhà, nhưng có thể phải biết đường một chiều, đoạn cấm đi hoặc thời gian kẹt xe. Việc bỏ qua một thuộc tính chỉ hợp lý khi thuộc tính đó **không ảnh hưởng đến câu hỏi đang giải**.

Một mô hình tốt có ba thành phần:

1. **Ranh giới:** những đối tượng và quá trình nào nằm trong phạm vi đang xét?
2. **Quan hệ hoặc quy tắc được giữ lại:** trạng thái nào là hợp lệ, dữ liệu nào liên quan, kết quả thay đổi theo điều gì?
3. **Giả định và chi tiết bị ẩn:** điều gì đang được coi là không đổi, không đáng kể hoặc thuộc trách nhiệm của lớp khác?

Hai mô hình của cùng một hệ thống có thể đều đúng trong phạm vi riêng. Tuy nhiên, một mô hình **quá cao** có thể che mất nguyên nhân lỗi hoặc chi phí thực thi; một mô hình **quá thấp** có thể khiến ta sa vào chi tiết trước khi xác định đúng vấn đề.

> **Nguyên tắc làm việc:** Hãy bắt đầu ở mức trừu tượng cao nhất vẫn giữ được những yếu tố có thể làm thay đổi quyết định hoặc kết quả. Chỉ đi xuống chi tiết khi câu hỏi, giả định hoặc bằng chứng cho thấy mức hiện tại chưa đủ.

### Trừu tượng hóa khác với phân rã và khái quát hóa như thế nào?

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Trừu tượng hóa** | Cần nhìn thấy điều gì và có thể ẩn điều gì? | Xem tiến độ học như tập bài bắt buộc đã hoàn thành, chưa xét cách lưu dữ liệu. |
| **Phân rã (decomposition)** | Bài toán lớn gồm những bài toán nhỏ nào? | Tách chức năng tiến độ thành xác định bài bắt buộc, ghi nhận hoàn thành, tính tỷ lệ và hiển thị. |
| **Khái quát hóa (generalization)** | Nhiều trường hợp có quy luật chung nào? | Cùng một phép tính tỷ lệ có thể dùng cho nhiều khóa học nếu truyền vào các tập bài học tương ứng. |
| **Che giấu thông tin (information hiding)** | Thành phần nào cần công khai hợp đồng và được phép thay đổi nội bộ? | Hàm `getProgress(userId, courseId)` không yêu cầu màn hình biết dữ liệu nằm trong bảng hay bộ nhớ đệm. |

Những kỹ thuật này thường phối hợp với nhau nhưng không thay thế cho nhau. Việc chia hệ thống thành nhiều hàm nhỏ tự nó chưa đảm bảo ta đang nhìn hệ thống ở mức trừu tượng phù hợp.

## 2. Một hệ thống có nhiều mức nhìn

Các mức dưới đây là **những góc nhìn thường dùng**, không phải những tầng cứng nhắc mà mọi hệ thống bắt buộc phải có.

| Mức nhìn | Những câu hỏi phù hợp | Thứ thường được ẩn tạm thời |
| --- | --- | --- |
| **Mục tiêu và nghiệp vụ** | Người dùng cần kết quả gì? Quy tắc đúng là gì? | Chi tiết hàm, bảng dữ liệu, gói tin. |
| **Mô hình khái niệm** | Có những thực thể, trạng thái, quan hệ và bất biến nào? | Cú pháp ngôn ngữ, chỉ mục và triển khai vật lý. |
| **Thuật toán và cấu trúc dữ liệu** | Tính kết quả như thế nào? Có cần tập hợp, hàng đợi, đồ thị, bảng băm? | Cách CPU thực hiện lệnh, bố trí máy chủ cụ thể. |
| **Thành phần và giao diện phần mềm** | Dữ liệu đi qua API, dịch vụ, tiến trình nào? Ai chịu trách nhiệm cho điều gì? | Chi tiết bên trong mỗi thành phần nếu hợp đồng còn đúng. |
| **Thực thi và hạ tầng** | Vì sao chậm, mất dữ liệu, trùng thao tác, hết bộ nhớ hoặc lỗi mạng? | Các ý nghĩa nghiệp vụ không liên quan đến sự cố cụ thể. |
| **Biểu diễn ở mức thấp** | Có tràn số, sai khác số thực, mã hóa ký tự, lỗi căn chỉnh hay sử dụng bộ nhớ? | Những khái niệm cấp cao đã được đặc tả rõ. |

Chẳng hạn, câu hỏi “Một khóa học có được tính là hoàn thành khi bỏ qua bài tự chọn không?” phải bắt đầu từ **quy tắc nghiệp vụ**. Ngược lại, câu hỏi “Vì sao hai lần gửi yêu cầu hoàn thành lại tạo ra hai bản ghi?” đưa ta tới **giao diện, trạng thái lưu trữ và cơ chế xử lý yêu cầu lặp**. Cố giải cả hai bằng một sơ đồ tổng quan sẽ bỏ sót chi tiết quyết định ở câu hỏi thứ hai.

Ta thường phải di chuyển hai chiều:

```mermaid
flowchart TD
    A[Đặt câu hỏi và quyết định cần đưa ra] --> B[Chọn mô hình đơn giản nhất còn đủ thông tin]
    B --> C{Mô hình có giải thích được kết quả và các trường hợp quan trọng?}
    C -- Có --> D[Kiểm tra giả định, đưa ra kết luận]
    C -- Không --> E[Xác định thông tin hoặc ràng buộc bị ẩn]
    E --> F[Đổi mô hình hoặc đi xuống mức chi tiết cần thiết]
    F --> C
    D --> G{Bằng chứng mới làm thay đổi giả định?}
    G -- Có --> E
    G -- Không --> H[Kết thúc ở mức vừa đủ]
```

**Đi xuống** giúp tìm cơ chế gây ra một hiện tượng; **đi lên** giúp gom các phát hiện cụ thể thành kết luận có ích cho người dùng hoặc thiết kế. Không phải cứ đi xuống là hiểu sâu hơn về *bài toán*: đôi khi cần quay lên để phát hiện rằng mình đang tối ưu một phép tính sai về ý nghĩa.

## 3. Chọn mức trừu tượng bằng chính câu hỏi

Trước khi lập mô hình, hãy làm rõ năm điểm.

**1. Kết quả cần quyết định là gì?** “Hiển thị bao nhiêu phần trăm?” là bài toán tính đúng. “Có nên dùng cache?” là quyết định kiến trúc liên quan tới tần suất đọc, độ trễ và độ mới dữ liệu. “Tại sao số liệu lệch?” là bài toán điều tra với bằng chứng.

**2. Tiêu chí đúng là gì?** Xác định những **bất biến (invariants)**: quy tắc phải luôn đúng bất kể cài đặt. Ví dụ, số bài bắt buộc được tính là hoàn thành không được lớn hơn tổng số bài bắt buộc trong cùng một phiên bản khóa học.

**3. Những yếu tố nào có thể thay đổi kết luận?** Đó có thể là dữ liệu trùng, quyền truy cập, thứ tự sự kiện, giá trị rỗng, kích thước đầu vào, truy cập đồng thời hoặc thời gian truyền qua mạng. Chỉ giữ các yếu tố có khả năng phân biệt đáp án đúng với đáp án sai.

**4. Cần độ chính xác đến đâu?** Ở bước phác thảo, “tỷ lệ = số đã học / tổng số bài” có thể đủ. Khi viết yêu cầu sản phẩm, phải xác định “đã học” là mở bài, xem hết video, vượt bài kiểm tra hay được hệ thống ghi nhận hoàn thành. Khi triển khai, còn phải xác định làm tròn, bài tự chọn và khóa học không có bài bắt buộc.

**5. Có bằng chứng nào cho thấy mô hình hiện tại không đủ?** Nếu hệ thống chậm, đo thời gian API và truy vấn trước khi giả định thuật toán là nguyên nhân. Nếu tiến độ nhảy lùi, kiểm tra thời điểm cập nhật và quy tắc đồng bộ trước khi nghi ngờ phép chia.

Một quy trình ngắn có thể áp dụng mỗi khi gặp bài toán mới:

1. Viết câu hỏi thành một kết quả có thể kiểm tra, ví dụ: “Tính đúng tỷ lệ bài bắt buộc đã hoàn thành của người học A trong khóa K”.
2. Chọn các khái niệm cần thiết: người học, khóa học, bài bắt buộc, hoàn thành.
3. Viết quy tắc, giả định và ít nhất một trường hợp biên trước khi chọn công nghệ.
4. Thử mô hình với dữ liệu nhỏ; tìm phản ví dụ có thể làm kết quả sai.
5. Chỉ bổ sung lớp dữ liệu, thuật toán, API hoặc hạ tầng khi chúng ảnh hưởng tới tính đúng, hiệu năng hay khả năng vận hành.
6. Kiểm tra lại xem chi tiết vừa thêm có thực sự phục vụ câu hỏi ban đầu hay không.

## 4. Ví dụ xuyên suốt: tính tiến độ học tập

Giả sử nền tảng có một khóa học gồm các bài **bắt buộc** và **tự chọn**. Người học được tính hoàn thành một bài khi hệ thống đã ghi nhận trạng thái hoàn thành của bài đó. Yêu cầu là tính tỷ lệ các bài bắt buộc mà người học đã hoàn thành.

### 4.1. Mức nghiệp vụ: định nghĩa điều đang tính

Gọi:

- \(R(K)\): tập mã bài **bắt buộc** thuộc khóa học \(K\).
- \(C(U)\): tập mã bài đã được ghi nhận **hoàn thành** của người học \(U\).

Khi \(|R(K)| > 0\), tiến độ là:

\[
P(U,K) = \frac{|R(K) \cap C(U)|}{|R(K)|} \times 100\%.
\]

Mô hình dùng **tập hợp** thay vì danh sách lượt ghi nhận vì ở mức nghiệp vụ một bài chỉ được tính một lần. Phép giao loại bỏ cả bài tự chọn lẫn bài thuộc khóa học khác. Với định nghĩa này, \(0 \le P(U,K) \le 100\).

Nếu khóa học **không có bài bắt buộc**, mẫu số bằng 0. Đây là trường hợp phải có quyết định sản phẩm, ví dụ hiển thị “Chưa có bài bắt buộc”, thay vì tự ý thực hiện phép chia hoặc mặc định kết quả là 100%. Cũng cần xác định khóa học có nhiều phiên bản thì tiến độ được tính theo phiên bản nào.

Ở mức này, chưa cần quyết định dùng SQL, Redis hay cấu trúc dữ liệu nào trong bộ nhớ. Câu hỏi đang được giải là **thế nào mới là một tỷ lệ đúng**.

### 4.2. Phản ví dụ: chọn mức quá cao khiến sai số

Khóa K có hai bài bắt buộc `L1`, `L2` và một bài tự chọn `L3`. Dữ liệu hoàn thành của người học U có ba lượt ghi nhận: `L1`, `L1`, `L3`.

| Bài | Bắt buộc? | Số lượt ghi nhận hoàn thành | Có đóng góp vào tử số? |
| --- | --- | ---: | --- |
| `L1` | Có | 2 | Có, **một** bài |
| `L2` | Có | 0 | Không |
| `L3` | Không | 1 | Không |

Nếu đếm mọi lượt ghi nhận rồi chia cho hai bài bắt buộc, kết quả là \(3/2 = 150\%\), vô lý với ý nghĩa tiến độ. Mô hình tập hợp cho \(|\{L1,L2\} \cap \{L1,L3\}| = 1\), nên kết quả đúng là **50%**.

Phản ví dụ giúp phát hiện hai chi tiết không thể ẩn: **một bài có thể được ghi nhận nhiều lần** và **không phải mọi bài đều bắt buộc**. Ta chỉ đưa hai chi tiết này vào mô hình; chưa cần mô tả định dạng tệp lưu trữ hay đường truyền mạng.

### 4.3. Mức thuật toán: biểu diễn quy tắc bằng thao tác

Một cách triển khai khái niệm là dùng hai tập hợp:

```text
function calculateProgress(userId, courseId):
    required = Set(getRequiredLessonIds(courseId))
    if required.isEmpty():
        return NotApplicable   // Theo quy tắc sản phẩm đã chọn

    completed = Set(getCompletedLessonIds(userId))
    completedRequired = required INTERSECTION completed

    return 100 * completedRequired.size / required.size
```

Giả sử các tập được xây bằng bảng băm và phép tra cứu có chi phí trung bình hằng số, việc tạo tập rồi tính giao tốn thời gian kỳ vọng \(O(r+c)\), trong đó \(r\) và \(c\) là số mã bài được đưa vào hai danh sách. Nó cần thêm bộ nhớ tỷ lệ với số phần tử phân biệt. Đây là một **mô hình chi phí** ở mức thuật toán; thời gian thực tế còn tùy cách tải dữ liệu, cấu trúc dữ liệu cụ thể và hệ thống lưu trữ.

Nếu dữ liệu đã nằm trong cơ sở dữ liệu, không nhất thiết phải lấy toàn bộ danh sách về ứng dụng. Ta có thể đẩy phép lọc và đếm xuống tầng truy vấn.

### 4.4. Mức dữ liệu: ánh xạ khái niệm sang lưu trữ

Giả sử có hai bảng minh họa:

- `lessons(id, course_id, is_required)` lưu bài học và tính bắt buộc.
- `completions(user_id, lesson_id, completed_at)` lưu lượt ghi nhận hoàn thành; có thể chứa nhiều dòng cho cùng cặp người học và bài học.

Một truy vấn SQL mang tính minh họa:

```sql
WITH required_lessons AS (
    SELECT id
    FROM lessons
    WHERE course_id = :course_id
      AND is_required = TRUE
)
SELECT
    (
        SELECT COUNT(DISTINCT c.lesson_id)
        FROM completions AS c
        JOIN required_lessons AS r ON r.id = c.lesson_id
        WHERE c.user_id = :user_id
    ) AS completed_required_count,
    (
        SELECT COUNT(*)
        FROM required_lessons
    ) AS total_required_count;
```

Ứng dụng dùng hai số đếm để tính tỷ lệ và xử lý riêng trường hợp `total_required_count = 0`. `JOIN` giữ lại những bài thuộc tập bắt buộc; `COUNT(DISTINCT ...)` bảo đảm mỗi mã bài chỉ góp một đơn vị vào tử số, ngay cả khi có các lượt ghi nhận trùng. Ví dụ giả định `lessons.id` xác định duy nhất một bài; với lược đồ khác phải điều chỉnh khóa và truy vấn tương ứng.

Truy vấn phù hợp với **câu hỏi tính đúng dữ liệu**. Nhưng nếu câu hỏi trở thành “Vì sao tính tiến độ chậm khi có hàng triệu lượt hoàn thành?”, phải chuyển sang mức thực thi: xem kế hoạch truy vấn, số dòng được quét, chỉ mục, phân bố dữ liệu, tải đồng thời và độ trễ truy cập. Chỉ mục như `completions(user_id, lesson_id)` hoặc `lessons(course_id, is_required, id)` *có thể* hữu ích tùy hệ quản trị và kế hoạch thực tế; không thể kết luận chỉ từ công thức tập hợp.

### 4.5. Mức hệ thống: khi nào cần quan tâm tới mạng, đồng thời và tính nhất quán?

Giả sử ứng dụng gửi yêu cầu “Đánh dấu L1 đã hoàn thành”. Máy chủ ghi dữ liệu thành công nhưng phản hồi bị mất trên đường truyền. Ứng dụng không biết yêu cầu đã thành công nên gửi lại. Nếu chỉ nhìn mức giao diện người dùng, ta có thể hiểu nhầm đây là “người học hoàn thành hai lần”. Khi điều tra dữ liệu trùng, cần mô hình thêm **yêu cầu mạng có thể được thử lại** và **thao tác ghi có thể được thực hiện nhiều lần**.

Một số cơ chế thường được cân nhắc là dùng khóa duy nhất cho `(user_id, lesson_id)` khi nghiệp vụ chỉ cho phép một trạng thái hoàn thành, xử lý thao tác theo hướng **idempotent** (lặp lại không làm thay đổi kết quả cuối), hoặc dùng khóa định danh yêu cầu nếu cần ghi nhận lịch sử sự kiện. Cơ chế được chọn tùy việc hệ thống lưu **trạng thái hiện tại** hay **nhật ký sự kiện**; không thể thay thế bằng một phép `COUNT(DISTINCT)` ở màn hình nếu yêu cầu còn là tránh tác dụng phụ do thao tác lặp.

Ngược lại, nếu người học thắc mắc vì sao **màn hình chưa cập nhật ngay**, mô hình có thể cần bổ sung cache, hàng đợi sự kiện và độ trễ đồng bộ. Đây là câu hỏi về **tính mới của dữ liệu**. Nó khác với việc tính tỷ lệ đúng từ một ảnh chụp dữ liệu nhất định.

Nếu chương trình tải hàng triệu bản ghi vào bộ nhớ rồi tiến trình bị hệ điều hành chấm dứt vì vượt giới hạn RAM, phải xét thêm **bộ nhớ thực tế của tiến trình, cách cấp phát và hạn mức tài nguyên**. Độ phức tạp bộ nhớ ở mức thuật toán là điểm khởi đầu, nhưng không tự nó cho biết ứng dụng có vượt giới hạn của môi trường chạy hay không. Một phương án là tính kết quả ngay trong cơ sở dữ liệu để tránh tải toàn bộ dữ liệu vào tiến trình ứng dụng, sau khi đã đo và kiểm chứng cách truy vấn.

Các câu hỏi vì thế cần được phân biệt:

| Câu hỏi | Mức nên khảo sát đầu tiên | Bằng chứng cần tìm |
| --- | --- | --- |
| “50% nghĩa là gì?” | Nghiệp vụ và bất biến | Quy tắc bắt buộc, tiêu chí hoàn thành, phiên bản khóa. |
| “Tại sao ra 150%?” | Mô hình dữ liệu và thuật toán | Bản ghi trùng, bài tự chọn, cách đếm. |
| “Tại sao mất ba giây?” | Truy vấn và thực thi | Thời gian truy vấn, kế hoạch thực thi, số lời gọi API, kích thước dữ liệu. |
| “Tại sao bấm lại tạo thêm dữ liệu?” | Giao diện dịch vụ, mạng và ghi đồng thời | Retry, khóa duy nhất, idempotency, log yêu cầu. |
| “Tại sao hai màn hình hiện hai số?” | Luồng dữ liệu và tính nhất quán | Nguồn dữ liệu, cache, thời điểm cập nhật, độ trễ đồng bộ. |

Điểm quan trọng là **cùng một chức năng nhưng đổi câu hỏi thì phải đổi mức trừu tượng**. Một câu trả lời đúng về phép tính chưa chắc giải thích được hành vi của hệ thống khi truyền tin thất bại.

## 5. Ví dụ thứ hai: chọn mô hình thuật toán cho bài toán tìm đường

Giả sử cần chọn đường đi giữa các tòa nhà trong khuôn viên trường:

- Nếu câu hỏi là “Có đường nối từ A tới B không?”, đồ thị với thông tin **có cạnh hay không** có thể đủ; DFS hoặc BFS dùng để kiểm tra khả năng đi tới.
- Nếu câu hỏi là “Đường đi qua **ít đoạn** nhất là đường nào?”, BFS phù hợp khi mỗi cạnh đều được tính là một đoạn như nhau.
- Nếu câu hỏi là “Đường đi có **tổng thời gian** nhỏ nhất?”, cần trọng số thời gian trên cạnh. Với trọng số không âm và không thay đổi theo thời điểm, có thể dùng Dijkstra.
- Nếu có **đường một chiều**, đồ thị vô hướng làm sai bài toán; phải biểu diễn hướng đi.
- Nếu có **lối đi chỉ mở theo giờ**, một trọng số cố định có thể không đủ; có thể phải mô hình hóa thời gian xuất phát, lịch mở cửa và thời gian chờ.

Cách biểu diễn quyết định thuật toán nào có ý nghĩa. Dùng BFS khi các cạnh có trọng số khác nhau sẽ tối ưu **số cạnh** chứ không nhất thiết tối ưu **thời gian**.

Ví dụ có hai tuyến từ A đến C:

| Tuyến | Số đoạn | Tổng thời gian |
| --- | ---: | ---: |
| A → C | 1 | 12 phút |
| A → B → C | 2 | 4 phút |

BFS theo số cạnh có thể chọn A → C; tìm đường ngắn nhất theo trọng số thời gian phải chọn A → B → C. Ta không “sai thuật toán” theo nghĩa chung chung; ta **đã chọn một mức mô hình bỏ mất thông tin quyết định đáp án**.

Đồng thời, nếu chỉ lập kế hoạch đường đi giữa các tòa nhà, ta chưa cần mô hình bộ nhớ của chương trình. Chỉ khi có vấn đề về dữ liệu quá lớn, tràn bộ nhớ hoặc thời gian xử lý, những chi tiết đó mới trở nên liên quan.

## 6. Những dấu hiệu cho thấy cần đổi mức trừu tượng

**Cần đi xuống một mức hoặc đổi mô hình khi:**

- Có hai tình huống trông giống nhau trong mô hình hiện tại nhưng yêu cầu kết quả khác nhau. Ví dụ: bài tự chọn và bài bắt buộc cùng là “bài đã học”, nhưng chỉ một loại được tính vào tiến độ.
- Kết quả vi phạm bất biến hoặc phản ví dụ nhỏ, như tiến độ trên 100% hoặc tuyến “nhanh nhất” lại tốn nhiều thời gian hơn.
- Một giả định bị phá vỡ trong môi trường thật: dữ liệu có thể đến trễ, yêu cầu bị thử lại, hai người cùng cập nhật hoặc số đầu vào tăng rất lớn.
- Quyết định phụ thuộc vào chi phí thực thi mà mô hình chưa mô tả: lượng bộ nhớ, độ phức tạp, số lần truy vấn, độ trễ mạng hoặc chi phí lưu trữ.
- Không thể giải thích nguyên nhân lỗi bằng những biến và quan hệ mà mô hình hiện có.

**Cần đi lên hoặc giản lược mô hình khi:**

- Cuộc thảo luận sa vào tên bảng, cú pháp API hoặc công nghệ trước khi thống nhất tiêu chí đúng.
- Chi tiết được đưa vào không làm thay đổi bất kỳ quyết định, phép thử hay kết quả nào.
- Người tham gia không nhìn thấy quan hệ giữa các thành phần với mục tiêu người dùng.
- Nhiều lỗi cụ thể cùng bắt nguồn từ một quy tắc chung chưa được phát biểu rõ.

Không có thứ tự cố định bắt buộc như “nghiệp vụ → code → mạng → CPU”. Chọn mức là một quá trình **có chủ đích và có thể lặp lại**. Với lỗi làm tròn tiền, ta có thể bắt đầu ngay ở biểu diễn số; với một yêu cầu tính năng mới, thường nên bắt đầu từ quy tắc sản phẩm.

### Hai cực đoan thường gặp

| Lựa chọn | Biểu hiện | Hệ quả | Cách điều chỉnh |
| --- | --- | --- | --- |
| **Quá trừu tượng** | “Hệ thống tự đồng bộ”, “đếm số bài đã học” nhưng không định nghĩa đồng bộ hoặc “đã học”. | Không kiểm tra được đúng sai, dễ bỏ sót trường hợp biên. | Thêm trạng thái, thời điểm, danh tính, điều kiện hoặc giới hạn làm thay đổi kết quả. |
| **Quá chi tiết** | Vẽ toàn bộ bảng dữ liệu, tiến trình và byte trước khi biết mục tiêu. | Tốn công, khó thấy quy tắc cốt lõi, dễ tối ưu nhầm vấn đề. | Quay về kết quả cần quyết định và lược bỏ chi tiết không ảnh hưởng tới kết quả đó. |

## 7. Trừu tượng hóa và hợp đồng giữa các thành phần

Trong lập trình, một **giao diện (interface/API)** thường là ranh giới trừu tượng: bên gọi biết mình được phép yêu cầu điều gì và sẽ nhận điều gì; bên thực hiện được quyền thay đổi nội bộ nếu vẫn giữ đúng hợp đồng.

Ví dụ:

```text
getProgress(userId, courseId) ->
    { completedRequiredCount, totalRequiredCount, progressPercent }
```

Giao diện này chưa hoàn chỉnh nếu không định nghĩa rõ `progressPercent` sẽ có giá trị gì khi tổng số bài bắt buộc bằng 0, dữ liệu thuộc phiên bản khóa học nào và trạng thái hoàn thành được xác định ra sao. **Hợp đồng tốt mô tả hành vi quan sát được và các trường hợp biên**, chứ không chỉ tên hàm hoặc kiểu dữ liệu.

Ở phía triển khai, một phiên bản có thể tính bằng tập hợp trong bộ nhớ; phiên bản khác tính bằng SQL hoặc đọc từ bảng tổng hợp. Việc thay thế chỉ an toàn khi vẫn giữ đúng kết quả và những cam kết khác mà giao diện đã công bố, chẳng hạn độ mới dữ liệu nếu có quy định.

Che giấu chi tiết giúp giảm phụ thuộc, nhưng không có nghĩa là được che giấu **mọi** tính chất thực thi. Chẳng hạn, API có thể phát sinh hàng trăm truy vấn hoặc một thao tác từ xa có thể thất bại; những đặc điểm này phải xuất hiện trong mô hình khi thiết kế giới hạn thời gian, retry hoặc mức tải hệ thống. Trừu tượng tốt **giảm gánh nặng nhận thức mà vẫn giữ những ràng buộc thiết yếu**.

## 8. Luyện tập chọn mức trừu tượng

Hãy tự trả lời trước khi đọc phần gợi ý. Trong mỗi tình huống, hãy xác định **mức cần bắt đầu**, **một chi tiết cần giữ lại** và **một chi tiết có thể ẩn tạm thời**.

**Tình huống A.** Học viên hoàn thành mọi bài nhưng hệ thống vẫn hiện 90%. Người quản lý hỏi “Khi nào một khóa được xem là hoàn thành?”.

**Tình huống B.** Chức năng tìm kiếm cho kết quả đúng với một nghìn bài, nhưng rất chậm với một triệu bài. Đội phát triển hỏi “Nên đổi thuật toán hay thêm chỉ mục?”.

**Tình huống C.** Người dùng bấm “Thanh toán” một lần, ứng dụng báo hết thời gian, sau đó phát hiện có hai lệnh đặt hàng. Đội kỹ thuật hỏi “Làm sao tránh tạo đơn trùng khi yêu cầu được gửi lại?”.

**Tình huống D.** Kết quả tính tiền bị lệch vài đơn vị nhỏ sau nhiều phép cộng. Người phụ trách hỏi “Có phải số thực nhị phân đang gây sai số không?”.

**Gợi ý tự kiểm tra:**

- **A — Nghiệp vụ và mô hình trạng thái:** Giữ định nghĩa “hoàn thành” (bài bắt buộc, điểm tối thiểu, thời điểm xác nhận). Có thể tạm ẩn cách CPU lưu dữ liệu.
- **B — Thuật toán, cấu trúc dữ liệu và truy vấn:** Giữ kích thước đầu vào, hình thức tìm kiếm, kế hoạch thực thi và phép đo. Có thể tạm ẩn quy tắc hiển thị màu sắc trên giao diện.
- **C — Mạng, giao dịch và thiết kế API:** Giữ sự khác biệt giữa phản hồi bị mất và thao tác chưa thực hiện, cùng định danh đơn hàng/yêu cầu. Có thể tạm ẩn cách sắp xếp nút bấm trên màn hình.
- **D — Biểu diễn số:** Giữ kiểu số, phép làm tròn, đơn vị tiền và thứ tự phép toán. Có thể tạm ẩn chi tiết giao diện hoặc cơ chế phân trang dữ liệu.

## 9. Bộ câu hỏi tự kiểm trước khi chốt mô hình

Trước khi đi từ phân tích sang thiết kế hoặc viết mã, hãy tự hỏi:

1. **Tôi đang trả lời chính xác câu hỏi nào?** Có thể viết thành một câu kiểm chứng được không?
2. **Thứ gì phải luôn đúng?** Tôi đã nêu bất biến, trường hợp biên và quy tắc ngoại lệ chưa?
3. **Chi tiết nào sẽ làm đáp án thay đổi?** Mô hình hiện tại có giữ chúng lại không?
4. **Tôi đang giả định điều gì?** Dữ liệu không trùng, mạng không lỗi, thời gian không đổi, chỉ một người ghi hay khối lượng nhỏ?
5. **Tôi có cần quan tâm tới chi phí và thất bại khi thực thi không?** Nếu có, đã đo hoặc mô hình hóa chúng ở mức phù hợp chưa?
6. **Nếu thay cách cài đặt, kết quả phải giữ nguyên những gì?** Những cam kết ấy đã thành hợp đồng rõ ràng chưa?
7. **Có chi tiết nào đang làm phân tán sự chú ý mà chưa phục vụ quyết định không?** Nếu có, hãy tạm ẩn và chỉ ghi nhận như một giả định.

Mức trừu tượng phù hợp không phải mức có nhiều chi tiết nhất hay sơ đồ đẹp nhất. Đó là **mức đơn giản đủ để suy luận đúng, nhận ra phản ví dụ và đưa ra quyết định có thể kiểm tra**, đồng thời cho phép mở rộng xuống dữ liệu, thuật toán, hệ điều hành, mạng hoặc biểu diễn thông tin khi vấn đề thực sự đòi hỏi.
