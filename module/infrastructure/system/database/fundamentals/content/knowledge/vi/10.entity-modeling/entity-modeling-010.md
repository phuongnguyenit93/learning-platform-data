# Kế thừa và chuyên biệt hóa trong mô hình khái niệm

> **Chương:** Mô hình thực thể  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Trong một nền tảng đào tạo, **An** vừa đăng ký học SQL, vừa giảng dạy một khóa lập trình. Nếu hệ thống thiết kế hai thực thể `Student` (học viên) và `Instructor` (giảng viên) hoàn toàn độc lập, thông tin tên, email và danh tính của An có thể bị lưu lặp, cập nhật không đồng bộ hoặc khiến hệ thống tưởng có hai người khác nhau.

Ta có thể nhận ra một khái niệm chung: cả học viên và giảng viên đều là **người (Person)**, nhưng mỗi nhóm có thêm thuộc tính và quan hệ riêng. Cách mô hình hóa này được gọi là **chuyên biệt hóa (specialization)** trong mô hình thực thể–liên kết mở rộng (Enhanced Entity–Relationship, **EER**). Chiều ngược lại, nhận diện các điểm chung từ nhiều loại thực thể để xây dựng một loại tổng quát, là **tổng quát hóa (generalization)**.

Bài học tập trung vào **ý nghĩa nghiệp vụ ở mô hình khái niệm**, sau đó minh họa cách chuyển thành lược đồ quan hệ và ràng buộc toàn vẹn. Đây là nền tảng để hiểu khóa, mô hình quan hệ/phi quan hệ, chuẩn hóa, SQL, giao dịch và vận hành dữ liệu trong mô-đun DATABASE_FUNDAMENTALS.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **thực thể cha/siêu loại (supertype)**, **thực thể con/loại con (subtype)** và quan hệ **IS-A**.
2. Phân biệt **chuyên biệt hóa từ trên xuống** với **tổng quát hóa từ dưới lên**.
3. Nêu ý nghĩa **kế thừa thuộc tính, định danh và quan hệ** ở mức khái niệm.
4. Xác định hai nhóm ràng buộc độc lập: **loại trừ hay chồng lấn** và **toàn phần hay từng phần**.
5. Phân biệt quan hệ IS-A với quan hệ HAS-A, vai trò nghiệp vụ và trạng thái thay đổi.
6. So sánh ba cách ánh xạ một phân cấp EER sang mô hình quan hệ và nhận biết giới hạn ràng buộc của SQL.
7. Tự xây dựng một phân cấp thực thể có quy tắc rõ ràng từ yêu cầu nghiệp vụ.

## 1. Tại sao cần kế thừa và chuyên biệt hóa?

Hãy xét yêu cầu của nền tảng đào tạo:

- Người dùng có **họ tên** và **email**.
- Học viên có **mã học viên** và **ngày bắt đầu học**.
- Giảng viên có **mã giảng viên** và **chuyên môn**.
- Một người có thể **vừa học vừa dạy**.
- Đăng ký khóa học chỉ áp dụng với người thuộc loại **học viên**.
- Phân công giảng dạy chỉ áp dụng với người thuộc loại **giảng viên**.

Nếu đặt thông tin người ở hai bảng độc lập, một số vấn đề dễ xuất hiện:

| Thiết kế thiếu phân cấp | Hệ quả có thể gặp |
|---|---|
| `students` và `instructors` mỗi bảng có họ tên/email riêng | Cùng một người bị lặp thông tin và khó đối soát |
| Mã học viên và mã giảng viên không có định danh chung | Khó thể hiện rõ hai hồ sơ là cùng một người |
| Đặt mọi thuộc tính trong một bảng `persons` và không có quy tắc loại | Nhiều trường không áp dụng, khó kiểm soát ai được làm gì |
| Dựa vào giá trị `role = 'STUDENT'` duy nhất | Không thể biểu diễn người vừa là học viên vừa là giảng viên nếu chỉ cho một vai trò |

Giải pháp khái niệm là mô tả **cái chung** ở `Person`, **cái riêng** ở `Student` và `Instructor`, cùng quy tắc ai có thể thuộc một hoặc nhiều loại con.

Mục tiêu không phải luôn giảm số bảng. Mục tiêu trước tiên là **mô hình phản ánh đúng ý nghĩa và danh tính của thực thể**.

## 2. Thực thể cha, thực thể con và quan hệ IS-A

### 2.1. Thực thể cha (supertype)

**Supertype** mô tả tập đối tượng có những đặc điểm chung. Trong ví dụ:

**`Person`** có:

- `person_id`: định danh mỗi người trong hệ thống.
- `full_name`: họ tên.
- `email`: địa chỉ email liên hệ.

Những thông tin này không phụ thuộc việc người đó đang học hay đang dạy.

### 2.2. Thực thể con (subtype)

**Subtype** mô tả một **tập con** của những đối tượng thuộc supertype, có thêm thuộc tính, quan hệ hoặc quy tắc riêng.

- **`Student`** là người có thêm `student_code` và `enrolled_at`.
- **`Instructor`** là người có thêm `instructor_code` và `specialty`.

Mỗi đối tượng thuộc `Student` **cũng chính là một** `Person`, không phải “có một người khác đi kèm”. Tương tự, mỗi `Instructor` cũng là `Person`.

Có thể mô tả bằng quan hệ tập hợp:

\[
\text{Student} \subseteq \text{Person},\qquad
\text{Instructor} \subseteq \text{Person}.
\]

Trong ký pháp mô hình khái niệm, đó là quan hệ **IS-A** (“là một loại của”):

```mermaid
classDiagram
    class Person {
        +person_id
        +full_name
        +email
    }
    class Student {
        +student_code
        +enrolled_at
    }
    class Instructor {
        +instructor_code
        +specialty
    }
    Person <|-- Student
    Person <|-- Instructor
```

Mũi tên kế thừa ở sơ đồ trên diễn tả:

- Một `Student` **là một** `Person`.
- Một `Instructor` **là một** `Person`.
- Các thuộc tính chung được xác định tại `Person`; thuộc tính chuyên biệt thuộc về từng loại con.

**Lưu ý:** sơ đồ lớp Mermaid chỉ minh họa mối quan hệ phân cấp. Nó **không tự diễn đạt** đầy đủ ràng buộc “có được thuộc đồng thời hai loại con không?” hoặc “mọi Person có bắt buộc thuộc một loại con không?”. Ta phải ghi riêng các quy tắc đó ở phần sau.

### 2.3. Kế thừa ở mức khái niệm nghĩa là gì?

Trong EER, một đối tượng loại con **kế thừa** từ loại cha:

1. **Danh tính:** An trong `Student` và An trong `Person` là **cùng đối tượng**. Định danh cha là điểm nối để nhận biết đối tượng chung.
2. **Thuộc tính chung:** An là học viên vẫn có họ tên, email như mọi `Person`.
3. **Quan hệ chung:** nếu `Person` có quan hệ “sở hữu hồ sơ liên hệ”, học viên và giảng viên cũng tham gia quan hệ đó với tư cách là người.
4. **Ràng buộc chung:** nếu mọi người đều phải có định danh hợp lệ, các loại con không được bỏ qua điều kiện này.

Loại con có thể có thêm **quan hệ riêng**. Chẳng hạn `Student` đăng ký `Course`; `Instructor` giảng dạy `Course`. Không thể suy rằng một người chỉ thuộc `Person` thì được đăng ký học hoặc giảng dạy nếu người đó chưa đáp ứng điều kiện của loại con tương ứng.

Đây là **kế thừa khái niệm dữ liệu**; không nhất thiết liên quan đến kế thừa lớp, phương thức hay đa hình khi viết mã hướng đối tượng. Khi chuyển sang SQL, ta phải **chọn cách hiện thực hóa**, chứ cơ sở dữ liệu không tự sinh ra bảng con từ sơ đồ EER.

## 3. Chuyên biệt hóa và tổng quát hóa

### 3.1. Chuyên biệt hóa (specialization): từ chung đến riêng

Đây là tư duy **từ trên xuống**:

1. Bắt đầu với thực thể tổng quát `Person`.
2. Phát hiện những nhóm có thuộc tính và quy tắc riêng.
3. Tạo các subtype `Student` và `Instructor`.
4. Xác định **điều kiện thuộc loại** và **các ràng buộc phân cấp**.

Ví dụ điều kiện thuộc `Student` không nhất thiết là “đã từng đăng ký ít nhất một khóa”. Nền tảng có thể cho phép tạo tài khoản học viên trước khi đăng ký khóa đầu tiên. Vì vậy, cần thỏa thuận rõ: **những sự kiện nào làm một người trở thành học viên, và khi nào thôi là học viên?**

### 3.2. Tổng quát hóa (generalization): từ riêng đến chung

Đây là tư duy **từ dưới lên**:

1. Hệ thống ban đầu chỉ có `Student` với họ tên và email.
2. Sau đó thêm `Instructor`, cũng có họ tên và email.
3. Nhận ra cả hai có thể đại diện cùng một người và chia sẻ thuộc tính chung.
4. Rút phần chung vào `Person`, giữ phần đặc thù ở hai subtype.

Tổng quát hóa tránh mô tả hai lần cùng một khái niệm, đặc biệt khi hệ thống mở rộng hoặc tích hợp nhiều chức năng.

| Tiêu chí | Chuyên biệt hóa | Tổng quát hóa |
|---|---|---|
| Hướng suy luận | `Person` → `Student`, `Instructor` | `Student`, `Instructor` → `Person` |
| Điểm bắt đầu | Một nhóm thực thể chung | Nhiều nhóm thực thể đã biết |
| Mục tiêu trực tiếp | Tách thuộc tính/quy tắc riêng | Rút thuộc tính/quy tắc chung |
| Kết quả có thể giống nhau? | Có | Có |

Hai hướng không loại trừ nhau. Trong một dự án, nhóm thiết kế có thể đi từ yêu cầu chung xuống các loại con, rồi quay lại tổng quát hóa khi tìm ra thuộc tính trùng lặp.

## 4. Hai chiều ràng buộc quan trọng của chuyên biệt hóa

Một phân cấp IS-A chưa hoàn chỉnh nếu chưa xác định hai câu hỏi:

1. **Các loại con có được chồng lấn lên nhau không?**
2. **Mọi đối tượng thuộc loại cha có bắt buộc thuộc ít nhất một loại con không?**

Đó là **ràng buộc loại trừ/chồng lấn** và **ràng buộc tham gia toàn phần/từng phần**. Hai chiều này **độc lập**.

### 4.1. Loại trừ (disjoint) và chồng lấn (overlapping)

**Disjoint:** một đối tượng loại cha có thể thuộc **tối đa một** subtype trong nhóm chuyên biệt hóa đang xét.

Ví dụ, giả sử hệ thống nghiệp vụ quy định **một giao dịch thanh toán** dùng đúng **một phương thức**: `CardPayment` **hoặc** `BankTransferPayment`. Theo quy định giả định đó, một bản ghi `Payment` không thể đồng thời thuộc hai subtype.

**Overlapping:** cùng một đối tượng loại cha được phép thuộc **nhiều subtype**.

Ví dụ: một `Person` có thể đồng thời là `Student` và `Instructor`. Khi đó, `Student` và `Instructor` **chồng lấn**, vì cùng một `person_id` có thể xuất hiện ở cả hai tập con.

Viết ngắn gọn:

- **Disjoint:** `Student ∩ Instructor = ∅` *nếu* nghiệp vụ cấm học viên đồng thời làm giảng viên.
- **Overlapping:** `Student ∩ Instructor` *có thể* khác rỗng *nếu* nghiệp vụ cho phép hai vai trò cùng tồn tại.

Trong bài này, yêu cầu đã cho phép An vừa học vừa dạy nên phải chọn **overlapping** cho phân cấp `Person`. Chọn disjoint chỉ vì “học viên và giảng viên là hai vai trò khác nhau” sẽ làm sai mô hình.

### 4.2. Toàn phần (total) và từng phần (partial)

**Total specialization:** **mọi** đối tượng thuộc supertype phải nằm trong **ít nhất một** subtype của nhóm đang xét.

Ví dụ giả định: mọi `Payment` bắt buộc có loại `CardPayment` hoặc `BankTransferPayment`; không được tồn tại bản ghi thanh toán chưa có phương thức.

**Partial specialization:** một đối tượng có thể thuộc supertype nhưng **chưa thuộc subtype nào** trong nhóm.

Ví dụ: hệ thống có `Person` là người liên hệ hoặc người đang đăng ký tài khoản; một người có thể **chưa phải học viên và cũng chưa phải giảng viên**. Khi đó `Person` → `Student`, `Instructor` là **partial**.

Hai ràng buộc này thường được thể hiện bằng ký hiệu EER:

- **`d`**: disjoint; **`o`**: overlapping.
- **Đường đôi** từ supertype đến nhóm subtype: total; **đường đơn**: partial, trong một số ký pháp EER thông dụng.

**Ký pháp có thể khác nhau giữa công cụ và tài liệu**; bản mô hình phải đi kèm định nghĩa bằng lời để tránh hiểu nhầm.

### 4.3. Ma trận bốn khả năng

| Tính chồng lấn | Mức tham gia | Ý nghĩa |
|---|---|---|
| **Disjoint + Total** | Đúng một subtype | Mọi `Payment` chỉ thuộc `CardPayment` hoặc `BankTransferPayment` trong mô hình thanh toán hai phương thức |
| **Disjoint + Partial** | Không hoặc đúng một subtype | `Vehicle` có thể là `Car` hoặc `Truck`, nhưng còn loại xe chưa được chuyên biệt hóa |
| **Overlapping + Total** | Ít nhất một subtype, có thể nhiều | Mọi `Contributor` phải là `Author` hoặc `Reviewer`; một người có thể làm cả hai |
| **Overlapping + Partial** | Không, một hoặc nhiều subtype | `Person` có thể là `Student`, `Instructor`, cả hai hoặc chưa là loại nào |

Ma trận mô tả **những trạng thái được phép**; ví dụ thuộc về nghiệp vụ giả định chứ không phải quy luật chung. Một hệ thống có thể thiết kế Payment theo nhiều loại nguồn thanh toán, hoặc cho phép chia một thanh toán thành nhiều phương thức — khi đó phải thay đổi mô hình thay vì áp dụng máy móc bảng trên.

### 4.4. Bảng trạng thái hợp lệ cho ví dụ Person

Giả sử phân cấp `Person` dùng **overlapping + partial**:

| Person tồn tại | Thuộc Student? | Thuộc Instructor? | Hợp lệ? |
|---|---|---|---|
| Có | Không | Không | Có — người chưa giữ vai trò nào |
| Có | Có | Không | Có — chỉ học |
| Có | Không | Có | Có — chỉ dạy |
| Có | Có | Có | Có — vừa học vừa dạy |
| Không | Có | Không | Không — subtype không thể tồn tại nếu thiếu supertype |

Nếu nghiệp vụ chuyển thành **total**, hàng “không vai trò nào” sẽ không còn hợp lệ. Nếu chuyển thành **disjoint**, hàng “cả hai” sẽ không còn hợp lệ. Hai thay đổi này tác động đến ràng buộc thiết kế và dữ liệu đang lưu.

## 5. Quy tắc thuộc loại: dựa trên điều kiện hay được gán?

Không phải subtype nào cũng được xác định giống nhau.

### Chuyên biệt hóa theo điều kiện (predicate/attribute-defined)

Một subtype có thể được xác định từ giá trị của một thuộc tính, nếu điều kiện đủ rõ. Ví dụ, hệ thống giả định `Payment` có trường `payment_method`:

- `payment_method = 'CARD'` → `CardPayment`.
- `payment_method = 'BANK_TRANSFER'` → `BankTransferPayment`.

Trường xác định loại thường được gọi là **discriminator**. Nếu hai giá trị loại trừ nhau và mọi bản ghi đều phải có một trong hai giá trị, đây là cách biểu diễn gần với **disjoint + total**.

Nhưng discriminator đơn trị **không đủ** để biểu diễn một người đồng thời thuộc hai loại con `Student` và `Instructor`. Khi cần chồng lấn, có thể dùng nhiều điều kiện/quan hệ hoặc mô hình khác.

### Chuyên biệt hóa do người dùng/quy trình gán (user-defined)

Một người có thể trở thành giảng viên khi hoàn tất quy trình xét duyệt, không phải chỉ do `email` hay tuổi tác. Khi đó, thành viên của subtype được xác định bằng **quyết định nghiệp vụ**, thường có thời điểm, người phê duyệt và trạng thái.

Trong cả hai trường hợp, nên ghi rõ:

- Điều kiện **bắt đầu** thuộc subtype.
- Điều kiện **ngừng** thuộc subtype.
- Có cần lưu **lịch sử thuộc loại** hay chỉ trạng thái hiện tại?
- Ai có quyền gán/bỏ loại và quy tắc ảnh hưởng tới các quan hệ liên quan.

Không nên suy ra rằng **có cột `student_code` khác `NULL`** luôn đồng nghĩa người đó đã trở thành học viên nếu nghiệp vụ còn yêu cầu xét duyệt khác.

## 6. Kế thừa quan hệ và ràng buộc nghiệp vụ

Một subtype ngoài thuộc tính riêng còn có thể tham gia **quan hệ riêng**.

```mermaid
flowchart TD
    P["Person: person_id, full_name, email"]
    S["Student: student_code, enrolled_at"]
    I["Instructor: instructor_code, specialty"]
    C["Course"]
    P -->|"IS-A"| S
    P -->|"IS-A"| I
    S -->|"ENROLLS_IN"| C
    I -->|"TEACHES"| C
```

Sơ đồ flowchart dùng mũi tên gắn nhãn `IS-A` để minh họa trực quan, không biểu thị lực lượng liên kết (cardinality). Cần xác định riêng các quy tắc như:

- Học viên có thể đăng ký nhiều khóa; mỗi khóa có thể có nhiều học viên.
- Giảng viên có thể giảng dạy nhiều khóa; một khóa có thể có một hoặc nhiều giảng viên tùy nghiệp vụ.
- Một người chưa thuộc `Instructor` không được nhận phân công giảng dạy, dù đã có hồ sơ `Person`.
- Một `Student` có thể trở thành `Instructor` mà không tạo thêm một `Person` mới.

**Kế thừa quan hệ chung:** nếu `Person` có quan hệ với `ContactAddress`, các subtype của `Person` cũng được xem là có thể tham gia quan hệ đó ở mức khái niệm. Ngược lại, quan hệ **chỉ dành cho `Student`** không mặc nhiên áp dụng cho toàn bộ `Person`.

### Phân biệt IS-A với HAS-A

| Câu mô tả | Loại quan hệ phù hợp | Giải thích |
|---|---|---|
| “Học viên **là một** người.” | **IS-A** | `Student` là loại con của `Person` |
| “Một khóa học **có** nhiều bài học.” | **HAS-A/quan hệ liên kết** | `Course` không phải là một `Lesson` |
| “Một học viên **đăng ký** nhiều khóa.” | **Quan hệ nghiệp vụ** | `Student` không phải `Course` |
| “Một nhân viên **có** thẻ ra vào.” | **Quan hệ liên kết/sở hữu** | Thẻ không phải loại con của nhân viên |

**Bài kiểm tra ngôn ngữ:** nếu câu “X là một loại Y” không đúng với từng thực thể, không nên tạo quan hệ kế thừa chỉ để tái sử dụng vài trường.

## 7. Khi nào không nên tạo subtype?

Không phải mọi phân nhóm nghiệp vụ đều cần phân cấp kế thừa.

### Trạng thái có thể chỉ là một thuộc tính

`Order` có trạng thái `DRAFT`, `CONFIRMED`, `CANCELLED`. Nếu các trạng thái chỉ mô tả **vòng đời của cùng một đơn hàng**, và không tạo ra thuộc tính/quan hệ khác biệt đáng kể, một cột `status` có kiểm tra giá trị có thể đủ. Tạo ba subtype `DraftOrder`, `ConfirmedOrder`, `CancelledOrder` có thể khiến việc chuyển trạng thái trở thành di chuyển bản ghi phức tạp không cần thiết.

Tuy nhiên, nếu mỗi giai đoạn có nghĩa nghiệp vụ và ràng buộc khác biệt lớn, nhóm thiết kế vẫn có thể cân nhắc phân cấp hoặc bảng quy trình. **Không có công thức cố định**; hãy đánh giá thay đổi danh tính, thuộc tính và quan hệ.

### Vai trò có thể là dữ liệu quan hệ

Nếu một tài khoản có thể giữ hàng chục vai trò được quản trị linh hoạt, dùng:

```text
USERS(user_id, ...)
ROLES(role_id, role_code, ...)
USER_ROLES(user_id, role_id, assigned_at, ...)
```

thường linh hoạt hơn tạo một subtype cho mỗi quyền truy cập. **Vai trò phân quyền** có thể thay đổi thường xuyên và cần cấu hình động, khác với subtype khái niệm có thuộc tính, quan hệ riêng và yêu cầu toàn vẹn đặc thù.

Trong ví dụ `Student` và `Instructor`, vì mỗi nhóm có mã, thuộc tính và quan hệ riêng, việc mô hình hóa subtype là hợp lý. Nhưng điều này không có nghĩa mọi vai trò đăng nhập của người dùng đều trở thành subtype.

### Tách theo nhóm phân loại không đồng nghĩa kế thừa

Các nhãn như “khách hàng VIP”, “học viên năng động”, “người có doanh số cao” đôi khi là **kết quả tính toán** hoặc phân khúc báo cáo thay đổi theo thời gian. Có thể biểu diễn bằng truy vấn, bảng gắn thẻ hoặc thuộc tính nếu không có cấu trúc và ràng buộc riêng cần kế thừa.

## 8. Ánh xạ phân cấp EER sang mô hình quan hệ

Mô hình khái niệm diễn tả điều gì **đúng** với dữ liệu. Mô hình quan hệ/SQL cần quyết định **lưu thế nào**. Có nhiều phương án phổ biến, mỗi cách có khả năng biểu diễn và chi phí khác nhau.

### 8.1. Phương án A: một bảng cha và các bảng con (table per type)

Ta dùng `persons` lưu thuộc tính chung, `students` và `instructors` lưu thuộc tính riêng. Mỗi bảng con dùng **cùng khóa `person_id`** với bảng cha:

```text
persons(person_id PK, full_name, email)
students(person_id PK/FK -> persons.person_id,
         student_code UNIQUE, enrolled_at)
instructors(person_id PK/FK -> persons.person_id,
            instructor_code UNIQUE, specialty)
```

Ví dụ PostgreSQL:

```sql
CREATE TABLE persons (
    person_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL
              CHECK (BTRIM(full_name) <> ''),
    email VARCHAR(200) NOT NULL UNIQUE
);

CREATE TABLE students (
    person_id BIGINT PRIMARY KEY REFERENCES persons(person_id),
    student_code VARCHAR(24) NOT NULL UNIQUE,
    enrolled_at DATE NOT NULL DEFAULT CURRENT_DATE
);

CREATE TABLE instructors (
    person_id BIGINT PRIMARY KEY REFERENCES persons(person_id),
    instructor_code VARCHAR(24) NOT NULL UNIQUE,
    specialty VARCHAR(150) NOT NULL
);
```

Trong thiết kế này, `students.person_id` đồng thời là **khóa chính** và **khóa ngoại** tham chiếu `persons.person_id`; `instructors.person_id` cũng vậy. Do đó:

- Không thể có một hàng `Student` hoặc `Instructor` **thiếu Person tương ứng**.
- Mỗi `Person` có tối đa một hàng `Student` và một hàng `Instructor`.
- Cùng một `person_id` **có thể nằm trong cả hai bảng con** → hỗ trợ **overlapping**.
- Một `Person` có thể **không có hàng nào trong hai bảng con** → hỗ trợ **partial**.

Tức là chính mô hình bảng này hỗ trợ **overlapping + partial**, đúng với ví dụ ban đầu.

**Lưu ý giới hạn:** các khóa ngoại từ bảng con đến cha **chưa tự đảm bảo total** (mỗi Person phải có ít nhất một bảng con) hoặc **disjoint** (cấm nằm trong cả hai bảng). Nếu nghiệp vụ chọn kiểu khác, cần thiết kế cơ chế bổ sung phù hợp.

### 8.2. Thêm một người vừa là học viên vừa là giảng viên

Ví dụ dùng giao dịch và lấy `person_id` từ DBMS thay vì đoán giá trị khóa tự sinh:

```sql
BEGIN;

WITH new_person AS (
    INSERT INTO persons (full_name, email)
    VALUES ('An Nguyễn', 'an@example.test')
    RETURNING person_id
)
INSERT INTO students (person_id, student_code)
SELECT person_id, 'HV001'
FROM new_person;

INSERT INTO instructors (person_id, instructor_code, specialty)
SELECT person_id, 'GV001', 'Cơ sở dữ liệu'
FROM persons
WHERE email = 'an@example.test';

COMMIT;
```

Kết quả: **một người** có cùng `person_id` trong `persons`, `students` và `instructors`. Việc chèn hai loại con không tạo ra hai người khác nhau.

Ở hệ thống thật, cần kiểm tra phân quyền, xác nhận người đó đủ điều kiện mang mỗi vai trò và xử lý xung đột nếu email hoặc mã subtype đã tồn tại. `UNIQUE(email)` ở đây là giả định thiết kế cho ví dụ; email thực tế có thể thay đổi hoặc có quy tắc duy nhất khác.

### 8.3. Truy vấn thuộc tính kế thừa và vai trò

Để liệt kê học viên cùng họ tên:

```sql
SELECT
    p.person_id,
    p.full_name,
    p.email,
    s.student_code,
    s.enrolled_at
FROM students AS s
JOIN persons AS p ON p.person_id = s.person_id
ORDER BY s.student_code;
```

Để biết một người có thể thuộc cả hai loại con:

```sql
SELECT
    p.person_id,
    p.full_name,
    (s.person_id IS NOT NULL) AS is_student,
    (i.person_id IS NOT NULL) AS is_instructor
FROM persons AS p
LEFT JOIN students AS s ON s.person_id = p.person_id
LEFT JOIN instructors AS i ON i.person_id = p.person_id;
```

Những giá trị boolean này được **suy ra từ sự tồn tại của hàng subtype**, không phải là hai cờ độc lập cần cập nhật riêng. Với An, cả hai cờ là `TRUE`. Một `Person` chưa có subtype sẽ nhận cả hai cờ `FALSE`.

### 8.4. Quan hệ chỉ dành cho subtype

Giả sử chỉ giảng viên mới được phân công dạy khóa, và chỉ học viên mới được đăng ký:

```sql
CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    instructor_person_id BIGINT REFERENCES instructors(person_id)
);

CREATE TABLE enrollments (
    student_person_id BIGINT NOT NULL REFERENCES students(person_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_person_id, course_id)
);
```

Khi đó:

- `courses.instructor_person_id` phải tham chiếu một hàng **`Instructor`**, không chỉ một hàng `Person`.
- `enrollments.student_person_id` phải tham chiếu một hàng **`Student`**.
- Nếu một người vừa là học viên vừa là giảng viên, họ vẫn có thể dạy một khóa và đăng ký học một khóa theo **hai quan hệ khác nhau**, nhưng cùng `person_id`.
- `instructor_person_id` trong ví dụ được phép `NULL` để biểu diễn khóa chưa được phân công. Nếu nghiệp vụ yêu cầu mọi khóa luôn có giảng viên, cần thêm điều kiện tương ứng và quản lý thời điểm tạo khóa.

Đây là ví dụ **chuyển quan hệ subtype ở mô hình khái niệm thành khóa ngoại** ở mô hình quan hệ.

## 9. Hai cách ánh xạ khác và những đánh đổi

### 9.1. Phương án B: một bảng cho toàn bộ phân cấp (single table)

Nếu phân cấp **disjoint + total**, có thể lưu tất cả loại trong một bảng với cột phân loại (discriminator) và các cột đặc thù.

Ví dụ nghiệp vụ minh họa: một `Payment` phải dùng **đúng một** trong hai phương thức, thẻ hoặc chuyển khoản:

```sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    amount_vnd NUMERIC(18,0) NOT NULL CHECK (amount_vnd >= 0),
    method VARCHAR(12) NOT NULL
           CHECK (method IN ('CARD', 'BANK')),
    card_last4 VARCHAR(4),
    bank_reference VARCHAR(64),

    CONSTRAINT ck_payment_method_fields CHECK (
        (
            method = 'CARD'
            AND card_last4 IS NOT NULL
            AND card_last4 ~ '^[0-9]{4}$'
            AND bank_reference IS NULL
        )
        OR
        (
            method = 'BANK'
            AND bank_reference IS NOT NULL
            AND BTRIM(bank_reference) <> ''
            AND card_last4 IS NULL
        )
    )
);
```

Với cấu trúc này:

- `method` bắt buộc và chỉ có một giá trị trong hai phương thức → thể hiện **disjoint + total** cho tập phương thức đang hỗ trợ.
- `CHECK` liên hệ các cột: thanh toán thẻ có `card_last4`; chuyển khoản có `bank_reference`.
- Các cột không áp dụng được để `NULL` theo nhánh tương ứng.
- `card_last4` chỉ là **bốn chữ số cuối** để tham chiếu/hiển thị, **không phải** toàn bộ số thẻ; không lưu thông tin thanh toán nhạy cảm chỉ để minh họa phân cấp.

Cách này giúp tránh phép nối để đọc các trường cơ bản, và ràng buộc **total + disjoint** tương đối rõ khi chỉ có hai loại. Nhưng khi số loại con và thuộc tính riêng tăng, bảng có thể chứa nhiều cột `NULL` không áp dụng, các `CHECK` dài và thay đổi lược đồ trở nên khó quản lý.

**Không phải mọi loại subtype đều có thể biểu diễn bằng một cột `method` duy nhất.** Với `Person` overlapping, một người vừa học vừa dạy sẽ không phù hợp với cột `person_type` chỉ nhận `STUDENT` hoặc `INSTRUCTOR`.

### 9.2. Phương án C: mỗi subtype là một bảng đầy đủ (table per concrete type)

Mỗi bảng con có thể tự chứa cả trường chung và trường riêng:

```text
students(person_id, full_name, email, student_code, enrolled_at)
instructors(person_id, full_name, email, instructor_code, specialty)
```

Ưu điểm là đọc một loại con không phải nối bảng cha. Tuy nhiên:

- Thuộc tính chung như email, họ tên có thể bị **lặp**.
- Một người vừa học vừa dạy cần cơ chế **đồng bộ danh tính chung**.
- Khó áp dụng ràng buộc duy nhất **toàn bộ các loại con** chỉ bằng `UNIQUE` trong mỗi bảng.
- Truy vấn mọi `Person` có thể cần `UNION` và chiến lược xử lý trùng, đặc biệt khi các subtype chồng lấn.
- Khi thêm một thuộc tính chung, có thể phải thay đổi nhiều bảng.

Phương án này thường dễ cân nhắc hơn khi phân cấp **disjoint** và không cần lưu/tra cứu loại cha như một thực thể độc lập. Với ví dụ `Person` overlapping + partial, nó **không phải phương án khởi đầu thuận lợi**.

### 9.3. So sánh tổng quan

| Phương án | Ưu điểm nổi bật | Giới hạn cần lưu ý |
|---|---|---|
| **Bảng cha + bảng con** | Giữ danh tính chung, thuộc tính riêng rõ; hỗ trợ overlapping và partial | Đọc toàn bộ thông tin subtype thường cần JOIN; total/disjoint phải kiểm soát thêm |
| **Một bảng toàn phân cấp** | Truy vấn đơn giản; discriminator dễ kiểm tra với disjoint + total | Nhiều trường tùy chọn, `CHECK` phức tạp, khó thể hiện overlapping bằng một discriminator |
| **Bảng riêng cho từng loại cụ thể** | Truy vấn một subtype thuận tiện; không cần JOIN cha–con | Dữ liệu chung lặp, khó bảo vệ cùng danh tính/khóa giữa các bảng |

Không có lựa chọn tối ưu tuyệt đối. Cần xét **ngữ nghĩa subtype**, **mẫu đọc/ghi**, **ràng buộc**, **phạm vi dữ liệu**, **khả năng thay đổi** và **công cụ DBMS cụ thể** trước khi chọn.

## 10. Thực thi disjoint và total trong cơ sở dữ liệu

Một lỗi phổ biến là **vẽ đúng sơ đồ EER nhưng không đảm bảo các bất biến khi lưu**.

### Với mô hình bảng cha + bảng con

- **Subtype phải có parent:** khóa ngoại của bảng con đảm bảo được.
- **Overlapping được phép:** cùng `person_id` có thể tồn tại ở cả hai bảng con.
- **Disjoint bắt buộc:** FK cha–con đơn thuần **không cấm** cùng khóa có mặt trong nhiều bảng con.
- **Total bắt buộc:** FK từ bảng con lên cha **không ép** mỗi hàng cha phải có ít nhất một hàng con.

Để đảm bảo **disjoint**, hệ thống có thể dùng bảng cha lưu discriminator, ràng buộc ghép, trigger hoặc cách lưu khác. Nhưng phải thiết kế cẩn thận khi **chuyển loại**, ví dụ một đối tượng từ subtype A sang B.

Để đảm bảo **total** với nhiều bảng con, cần xem xét các trạng thái tạm thời lúc tạo đối tượng: thường phải tạo hàng cha **trước** hàng con. Nếu kiểm tra “mọi parent đều có child” ngay sau từng lệnh `INSERT`, việc tạo phân cấp đúng trong một giao dịch có thể bị chặn. Có thể cần cơ chế kiểm tra ở **cuối giao dịch**, hoặc chọn thiết kế như một bảng có discriminator, hoặc kiểm soát quy trình ghi trong cùng giao dịch và giới hạn mọi đường ghi.

**Không nên khẳng định `CHECK` thông thường trên một hàng PostgreSQL đủ bảo vệ tổng số hàng trong hai bảng con.** `CHECK` hàng không phải công cụ truy vấn chéo nhiều bảng. Các chiến lược trigger/trì hoãn hoặc kiểm soát ở tầng nghiệp vụ vẫn cần xử lý đồng thời, quyền ghi trực tiếp và ngoại lệ.

### Ví dụ kiểm tra phát hiện vi phạm (không phải cơ chế ngăn chặn)

Nếu đã có phân cấp `persons`, `students` và `instructors`, truy vấn sau tìm những người **chưa thuộc loại con nào**:

```sql
SELECT p.person_id, p.full_name
FROM persons AS p
LEFT JOIN students AS s ON s.person_id = p.person_id
LEFT JOIN instructors AS i ON i.person_id = p.person_id
WHERE s.person_id IS NULL
  AND i.person_id IS NULL;
```

Với phân cấp **partial**, kết quả này có thể hoàn toàn hợp lệ. Với phân cấp **total**, đây là danh sách cần xem xét vi phạm quy tắc. Bản thân `SELECT` không ngăn giao dịch khác chèn dữ liệu sai về sau.

Nếu muốn phát hiện người **đang thuộc cả hai subtype** (chỉ vi phạm khi thiết kế là disjoint):

```sql
SELECT p.person_id, p.full_name
FROM persons AS p
JOIN students AS s ON s.person_id = p.person_id
JOIN instructors AS i ON i.person_id = p.person_id;
```

Ở mô hình **overlapping** của bài học, truy vấn này sẽ tìm đúng những người như An và **không có nghĩa là lỗi**.

### Giao dịch và chuyển loại

Giả sử một người ban đầu chỉ học, sau đó được duyệt trở thành giảng viên:

- Với **overlapping**, thêm hàng `instructors` cho **cùng `person_id`**, không cần xóa `students`.
- Với **disjoint**, trước khi thêm subtype mới phải thỏa quy tắc không đồng thời thuộc hai subtype; việc chuyển loại cần giao dịch an toàn.
- Nếu người đó có đăng ký khóa, lịch sử kết quả hoặc phân công giảng dạy, việc xóa hàng subtype có thể bị ràng buộc khóa ngoại ngăn lại. Phải quyết định **giữ lịch sử** và thời điểm kết thúc vai trò, không đơn giản xóa bản ghi.

Hệ thống nhiều kết nối phải kiểm thử tình huống **hai giao dịch cùng cấp hoặc chuyển subtype**. Một chuỗi `SELECT` kiểm tra rồi `INSERT` không nhất thiết đủ để đảm bảo loại trừ nếu thiếu ràng buộc hoặc cơ chế đồng thời thích hợp.

## 11. Kế thừa nhiều tầng và nhiều supertype

### Phân cấp nhiều tầng

Một subtype có thể được chuyên biệt hóa tiếp, ví dụ:

```mermaid
classDiagram
    class Person
    class Employee
    class TeachingAssistant
    class ResearchAssistant
    Person <|-- Employee
    Employee <|-- TeachingAssistant
    Employee <|-- ResearchAssistant
```

Một `TeachingAssistant` là một `Employee` và cũng là một `Person`. Theo ý nghĩa khái niệm, loại con ở tầng sâu kế thừa các thuộc tính và quan hệ chung qua các tầng trên.

Tuy nhiên, cần xác định `TeachingAssistant` và `ResearchAssistant` **có thể đồng thời** hay không, và mọi `Employee` có bắt buộc là một trong hai loại không. Đừng suy diễn hai ràng buộc này chỉ từ độ sâu của sơ đồ.

### Nhiều supertype và phân loại chéo

Một số cách mô hình EER cho phép subtype có **nhiều supertype** hoặc xây dựng một loại từ giao của nhiều tập thực thể. Ví dụ, một “trợ giảng đang theo học” có thể được định nghĩa theo cả quan hệ với `Student` và `Instructor` nếu đó là quy tắc nghiệp vụ.

Nhưng **kế thừa nhiều nguồn** có thể tạo xung đột khi các supertype mang thuộc tính cùng tên nhưng khác ý nghĩa, có định danh khác nhau hoặc có điều kiện không tương thích. Với mô hình quan hệ, cần xác định rõ **định danh chung**, khóa tham chiếu và cách bảo vệ thành viên của tập giao; không giả định DBMS tự thực thi mọi tính chất kế thừa như ngôn ngữ lập trình hướng đối tượng.

Đối với người mới học, hãy ưu tiên **một định danh cha rõ ràng và các subtype có điều kiện minh bạch**, chỉ thêm độ phức tạp khi nghiệp vụ thật sự đòi hỏi.

## 12. Từ mô hình khái niệm đến thiết kế ứng dụng và vận hành

### Thay đổi lược đồ và dữ liệu

Nếu sau một thời gian nền tảng thêm subtype `Mentor`:

1. Làm rõ mentor có phải một **`Person`** không và có thể đồng thời là học viên/giảng viên không.
2. Xác định thuộc tính chuyên biệt và quan hệ của mentor với khóa hoặc học viên.
3. Cập nhật ràng buộc chồng lấn/toàn phần của **nhóm chuyên biệt hóa**.
4. Ánh xạ subtype mới vào bảng hoặc cấu trúc lưu trữ phù hợp.
5. Di chuyển, bổ sung hoặc đối soát dữ liệu cũ; cập nhật truy vấn và giao diện.
6. Kiểm thử dữ liệu lịch sử, phân quyền và các cập nhật đồng thời.

Nếu chỉ thêm một vai trò quyền truy cập không có cấu trúc riêng, bảng vai trò có thể phù hợp hơn việc mở rộng hệ phân cấp.

### Liên hệ tới chuẩn hóa và khóa

Đặt `full_name`, `email` ở `persons` giúp tránh lưu lặp thông tin chung ở `students` và `instructors` trong phương án bảng cha–con. Khóa chính `person_id` giữ **danh tính chung**, còn các mã như `student_code`, `instructor_code` là các **định danh nghiệp vụ riêng** có thể có ràng buộc `UNIQUE`.

Nhưng chuẩn hóa không thay thế việc xác minh danh tính ngoài đời. Nếu ứng dụng tạo hai hàng `persons` cho cùng người, phân cấp vẫn có thể chứa hai đối tượng kỹ thuật độc lập. Cần quy tắc đối soát và gộp hồ sơ khi phát sinh trùng lặp.

### Liên hệ tới SQL và hiệu năng

Lược đồ phân cấp ảnh hưởng tới các phép `JOIN`, đường truy vấn theo subtype và thiết kế chỉ mục. Một bảng cha–con có thể đòi hỏi thêm phép nối để lấy họ tên giảng viên, nhưng cho phép chia sẻ thông tin và ràng buộc chung.

Chỉ mục giúp truy vấn nhanh hơn trong điều kiện phù hợp; **chỉ mục không tự thực thi tất cả ràng buộc total/disjoint**. Nên đo với các truy vấn thực tế như “liệt kê học viên”, “tìm giảng viên”, “những người có cả hai vai trò” và “kiểm tra lịch sử dạy/học”.

### Liên hệ tới kho dữ liệu

Trong kho dữ liệu, đôi khi cần báo cáo một người **đã từng** là giảng viên, dù hiện tại đã ngừng dạy. Nếu chỉ lưu thành viên subtype tại thời điểm hiện hành, các báo cáo lịch sử có thể không trả lời được.

Nếu có yêu cầu lịch sử, cân nhắc lưu `valid_from`, `valid_to` hoặc bảng sự kiện cấp/thu hồi loại theo thời gian. Khi ấy phải phân biệt:

- **Danh tính người** xuyên thời gian.
- **Vai trò/loại chuyên biệt** tại từng thời điểm.
- **Một phiên bản hàng phân tích** (nếu kho dữ liệu dùng mô hình lưu lịch sử).

Không đồng nhất khóa thay thế của bảng chiều lịch sử với định danh duy nhất của thực thể ngoài đời mà chưa xác định rõ phạm vi.

## 13. Các lỗi mô hình hóa thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Student có Person, nên quan hệ phải là HAS-A.” | Khi cùng một đối tượng được nhìn dưới hai loại, `Student IS-A Person`; HAS-A dành cho quan hệ đối tượng này **có/sở hữu** đối tượng khác. |
| “Subtype chỉ là bảng con có FK.” | Subtype trước tiên là **khái niệm tập con** với ngữ nghĩa kế thừa; bảng/FK chỉ là một cách hiện thực hóa. |
| “Mọi subtype đều loại trừ nhau.” | Có thể **overlapping**, như người vừa học vừa dạy. |
| “Mọi Person bắt buộc phải là Student hoặc Instructor.” | Chỉ đúng nếu nghiệp vụ chọn **total**. Ví dụ này chọn **partial**. |
| “Có khóa ngoại subtype → supertype là đã đảm bảo total.” | FK đó chỉ cấm **hàng con không có hàng cha**, không cấm hàng cha thiếu hàng con. |
| “Hai bảng con có PK riêng là đủ chứng minh cùng một người.” | Cần định danh chung và cách tham chiếu rõ; hai mã riêng không tự xác định danh tính chung. |
| “Một cột `person_type` luôn đủ cho mọi phân cấp.” | Cột đơn trị thường không biểu diễn người cùng lúc thuộc nhiều subtype. |
| “Bất kỳ trạng thái nào cũng cần subtype.” | Các trạng thái vòng đời đơn giản thường phù hợp với cột trạng thái và ràng buộc. |
| “Cứ có thuộc tính khác nhau là tạo subtype.” | Cân nhắc quy tắc thuộc loại, quan hệ riêng, tính ổn định và chi phí vận hành; có thể chỉ cần bảng thông tin bổ sung. |
| “Sơ đồ EER tự động đảm bảo quy tắc trong DBMS.” | Phải ánh xạ ràng buộc và kiểm thử cách triển khai, nhất là total/disjoint. |
| “Xóa subtype là xóa toàn bộ người.” | Phụ thuộc chính sách dữ liệu và FK; chấm dứt vai trò không nhất thiết xóa `Person` hoặc lịch sử. |

## 14. Tự kiểm tra

**Câu 1.** Một người vừa làm học viên vừa giảng dạy. Phân cấp `Person → Student, Instructor` phải dùng **disjoint** hay **overlapping**? Vì sao?

**Câu 2.** Nếu hệ thống cho phép người mới có hồ sơ `Person` nhưng chưa học và chưa dạy, chuyên biệt hóa là **total** hay **partial**?

**Câu 3.** Trong mô hình EER, “Một học viên là một người” là quan hệ gì? “Một khóa học có nhiều bài” là quan hệ gì?

**Câu 4.** Phân biệt **specialization** và **generalization** về hướng suy luận.

**Câu 5.** Loại con `Student` kế thừa những gì từ `Person` trong ví dụ? `student_code` nên thuộc loại nào?

**Câu 6.** Với ba bảng `persons`, `students` và `instructors` có `person_id` chung, FK từ bảng con đến cha bảo vệ điều kiện nào? Nó có tự bảo vệ **total** và **disjoint** không?

**Câu 7.** Nêu một cách để phát hiện `Person` đang thuộc cả hai subtype trong thiết kế bảng cha–con. Với mô hình overlapping, đây có phải lỗi không?

**Câu 8.** Một hệ thống dùng `person_type` với giá trị chỉ `STUDENT` hoặc `INSTRUCTOR`. Điều gì xảy ra nếu An vừa học vừa dạy? Nêu hướng sửa mô hình.

**Câu 9.** Giả sử mọi thanh toán buộc phải thuộc đúng một trong hai phương thức thẻ hoặc chuyển khoản. Đây là tổ hợp ràng buộc nào?

**Câu 10.** Khi một học viên được bổ nhiệm làm giảng viên và vẫn học tiếp, nên tạo thêm một hàng `Person` hay thêm tư cách `Instructor` cho cùng định danh? Tại sao?

**Câu 11.** Vì sao phân cấp `Order → DraftOrder, CompletedOrder` có thể không cần thiết trong một số hệ thống?

**Câu 12.** Nếu muốn biết ai từng là giảng viên vào năm trước, vì sao chỉ nhìn bảng `instructors` hiện hành có thể không đủ?

### Đáp án gợi ý

1. **Overlapping**, vì cùng một `Person` được phép có cả hai vai trò.
2. **Partial**, vì có thể tồn tại `Person` không thuộc subtype nào.
3. `Student IS-A Person`; `Course HAS-A/quan hệ chứa Lesson`, không phải kế thừa.
4. **Specialization:** từ chung xuống riêng. **Generalization:** từ các loại riêng rút ra phần chung.
5. Kế thừa **danh tính, thuộc tính và quan hệ chung** của `Person`. `student_code` là thuộc tính chuyên biệt của `Student`.
6. FK bảo vệ **hàng subtype có Person tồn tại**. Nó **không** tự buộc mọi Person có subtype (**total**) và **không** cấm một Person thuộc hai subtype (**disjoint**).
7. `JOIN students` với `instructors` theo `person_id`. Với **overlapping**, hàng khớp cả hai là **hợp lệ**.
8. Một trường đơn trị không biểu diễn hai vai trò. Có thể dùng bảng cha–con với hai hàng subtype, hoặc cách lưu vai trò nhiều giá trị kèm cấu trúc thích hợp.
9. **Disjoint + total**: mỗi Payment thuộc đúng một loại con.
10. Thêm hàng `Instructor` cho **cùng `person_id`** để giữ danh tính chung và tránh lặp thông tin người.
11. Nếu đó chỉ là các **trạng thái vòng đời** với ít khác biệt cấu trúc, một cột `status` và quy tắc chuyển trạng thái có thể đơn giản hơn.
12. Vai trò có thể đã kết thúc; cần dữ liệu hiệu lực theo thời gian hoặc lịch sử thay đổi để tái dựng trạng thái quá khứ.

## Ghi nhớ

- **IS-A** biểu thị “loại con là một loại của loại cha”; subtype **kế thừa danh tính, thuộc tính và quan hệ chung**.
- **Specialization** đi từ chung đến riêng; **generalization** đi từ các loại riêng đến loại chung.
- Hai chiều **disjoint/overlapping** và **total/partial** phải được xác định riêng theo nghiệp vụ.
- `Person → Student, Instructor` trong ví dụ là **overlapping + partial**: một người có thể học, dạy, làm cả hai hoặc chưa thuộc loại nào.
- Khi ánh xạ sang SQL, phương án **bảng cha + bảng con chia sẻ khóa chính** thường giúp giữ danh tính chung; nhưng **total/disjoint** có thể cần cơ chế kiểm tra bổ sung.
- Không nhầm **kế thừa** với quan hệ sở hữu, vai trò phân quyền hoặc trạng thái vòng đời; chọn mô hình theo ý nghĩa thực thể, quy tắc toàn vẹn và cách dữ liệu thay đổi.
