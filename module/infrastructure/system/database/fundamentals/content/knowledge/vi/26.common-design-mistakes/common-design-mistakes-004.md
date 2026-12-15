# Dùng tên hoặc số thứ tự hiển thị làm định danh thiếu ổn định

> **Chương:** Lỗi thiết kế thường gặp  
> **Phạm vi:** DATABASE_FUNDAMENTALS — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành kho dữ liệu.

## 1. Vì sao tên và thứ tự hiển thị không phải định danh tốt?

Một hệ thống quản lý khóa học ban đầu chỉ có vài khóa học. Nhóm phát triển tạo bảng với các trường course_name và display_order, rồi dùng tên hoặc số thứ tự để liên kết bài học:

| course_name | display_order | lesson_name |
|---|---:|---|
| Cơ sở dữ liệu | 1 | Tổng quan |
| SQL cơ bản | 2 | SELECT và WHERE |
| Thiết kế dữ liệu | 3 | Khóa chính |

Cách làm có vẻ đơn giản, nhưng khi sản phẩm phát triển, nhiều thay đổi tự nhiên sẽ xảy ra:

- Khóa học “SQL cơ bản” được đổi tên thành “Truy vấn SQL”.
- Một khóa học mới được chèn vào vị trí thứ hai; các mục sau được đánh lại số thứ tự.
- Hai khóa học ở hai chương trình khác nhau cùng có tên “Nhập môn”.
- Nội dung được dịch sang tiếng Anh, tiếng Nhật hoặc tiếng Việt; tên hiển thị thay đổi theo ngôn ngữ.
- Quản trị viên sắp xếp lại thứ tự bài học.
- Một khóa học bị ẩn rồi được mở lại.
- Dữ liệu được nhập từ hệ thống khác, nơi tên hoặc số thứ tự đã được dùng với quy ước khác.

Nếu course_name hoặc display_order đang được dùng làm khóa tham chiếu, một thay đổi trình bày có thể làm hỏng quan hệ, API, bookmark, báo cáo và dữ liệu lịch sử.

**Định danh trả lời câu hỏi “đây là đối tượng nào?”; tên hiển thị trả lời “nên gọi đối tượng này là gì?”; thứ tự hiển thị trả lời “nên đặt đối tượng ở vị trí nào?”** Ba câu hỏi này có vòng đời và quy tắc thay đổi khác nhau.

Một thiết kế tốt cấp cho mỗi thực thể một định danh ổn định, rồi lưu tên, nhãn, slug và thứ tự như các thuộc tính có thể thay đổi theo nhu cầu.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt identity, business key, display name, slug và display order.
2. Giải thích vì sao tên, email, tiêu đề, số thứ tự và vị trí trong danh sách thường không phải khóa ổn định.
3. Chọn surrogate key, natural key hoặc composite key theo ngữ cảnh.
4. Thiết kế khóa chính, khóa ngoại và unique constraint đúng phạm vi.
5. Xử lý đổi tên, dịch thuật, sắp xếp lại và thay đổi cấu trúc mà không phá vỡ tham chiếu.
6. Thiết kế API, URL và event không phụ thuộc nhãn trình bày.
7. Di chuyển dữ liệu từ hệ thống cũ đang dùng tên hoặc thứ tự làm khóa.
8. Phát hiện và ngăn lỗi tham chiếu do định danh không ổn định.

## 2. Phân biệt identity với các thuộc tính mô tả

Một bản ghi thường có nhiều giá trị trông giống định danh, nhưng chúng có ý nghĩa khác nhau.

| Thành phần | Mục đích | Có thể thay đổi? | Dùng làm tham chiếu chính? |
|---|---|---|---|
| Internal ID | Nhận diện bản ghi trong hệ thống | Không nên đổi trong vòng đời bản ghi | Có |
| Business key | Nhận diện theo quy tắc nghiệp vụ | Tùy domain; có thể thay đổi hoặc tái cấp | Có thể, nếu thực sự ổn định |
| External ID | Định danh từ hệ thống bên ngoài | Theo hợp đồng nguồn | Có thể, trong phạm vi nguồn |
| Display name | Tên hiển thị cho con người | Có | Không nên |
| Slug | Chuỗi thân thiện trong URL | Có thể đổi | Không nên là identity duy nhất |
| Display order | Vị trí trình bày trong danh sách | Có | Không |
| Description | Nội dung mô tả | Có | Không |
| Status | Trạng thái vòng đời | Có | Không |

Ví dụ một khóa học có thể được biểu diễn như sau:

~~~text
course_id       = 8f2d...          -- identity ổn định
course_code     = DB-FUND-01      -- mã nghiệp vụ
display_name    = Cơ sở dữ liệu   -- nhãn tiếng Việt
slug            = co-so-du-lieu   -- đường dẫn thân thiện
display_order   = 3               -- vị trí hiện tại
status          = PUBLISHED       -- trạng thái hiện tại
~~~

Nếu đổi tên khóa học, course_id vẫn giữ nguyên. Nếu đổi vị trí, display_order thay đổi. Nếu đổi slug, URL cũ có thể được chuyển hướng. Những thay đổi này không tạo ra một khóa học mới.

## 3. Tên hiển thị thay đổi vì nhiều lý do hợp lệ

Tên thường được thiết kế để con người đọc, tìm và hiểu. Vì vậy, nó có thể thay đổi mà không làm thay đổi danh tính đối tượng.

### 3.1. Sửa lỗi và cải thiện nội dung

Tên ban đầu có thể sai chính tả, thiếu dấu, không nhất quán hoặc không phản ánh đúng nội dung. Sửa tên là một thao tác biên tập bình thường.

Ví dụ:
- “He quan tri co so du lieu” thành “Hệ quản trị cơ sở dữ liệu”.
- “SQL Basic” thành “SQL cơ bản”.
- “Bài 1” thành “Tổng quan về bảng và khóa”.

Nếu tên là primary key, việc sửa một lỗi văn bản sẽ buộc cập nhật mọi foreign key và tham chiếu liên quan.

### 3.2. Đa ngôn ngữ

Một thực thể có thể có nhiều nhãn:

| course_id | locale | display_name |
|---|---|---|
| C-100 | vi | Cơ sở dữ liệu |
| C-100 | en | Database Fundamentals |
| C-100 | ja | データベース基礎 |

Tên theo locale là bản dịch của cùng một thực thể. Không nên tạo ba course identity chỉ vì có ba tên hiển thị.

Một mô hình thường dùng:

~~~sql
CREATE TABLE courses (
    course_id UUID PRIMARY KEY,
    course_code TEXT UNIQUE NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE course_translations (
    course_id UUID NOT NULL REFERENCES courses(course_id),
    locale TEXT NOT NULL,
    display_name TEXT NOT NULL,
    description TEXT,
    PRIMARY KEY (course_id, locale)
);
~~~

Khóa course_id nhận diện khóa học. Cặp (course_id, locale) nhận diện bản dịch trong một ngôn ngữ.

### 3.3. Tên có thể trùng

Hai người có thể cùng tên; hai sản phẩm có thể cùng tên thương mại; hai lớp học ở hai kỳ khác nhau có thể cùng tên. Tên không duy nhất trên toàn hệ thống.

Nếu cần tìm kiếm theo tên, hãy tạo index phù hợp. Nếu cần bảo đảm tên duy nhất trong một phạm vi, hãy xác định phạm vi đó và dùng constraint riêng. Không biến một yêu cầu tìm kiếm thành identity.

### 3.4. Tên có thể chứa ký tự khó dùng trong khóa

Tên có thể chứa dấu tiếng Việt, dấu câu, khoảng trắng, emoji, ký tự Unicode kết hợp, dấu gạch chéo hoặc ký tự có quy tắc escaping. Dùng tên làm khóa khiến việc encode URL, so sánh, chuẩn hóa và tích hợp trở nên phức tạp.

## 4. Số thứ tự hiển thị không phải ID

Một số thứ tự thường biểu diễn vị trí tương đối, không biểu diễn danh tính.

Ví dụ danh sách bài học:

| lesson_id | title | display_order |
|---|---|---:|
| L-101 | Giới thiệu | 1 |
| L-102 | Bảng và cột | 2 |
| L-103 | Khóa chính | 3 |

Nếu thêm bài “Kiểu dữ liệu” vào vị trí thứ hai, các bài phía sau có thể được đánh lại thứ tự:

| lesson_id | title | display_order mới |
|---|---|---:|
| L-101 | Giới thiệu | 1 |
| L-104 | Kiểu dữ liệu | 2 |
| L-102 | Bảng và cột | 3 |
| L-103 | Khóa chính | 4 |

lesson_id không thay đổi; chỉ display_order thay đổi. Bookmark, tiến độ học, kết quả kiểm tra và tham chiếu đến lesson phải dựa vào lesson_id.

### 4.1. Không dùng vị trí mảng làm định danh

API có thể trả về:

~~~json
{
  "lessons": [
    {"title": "Giới thiệu"},
    {"title": "Bảng và cột"},
    {"title": "Khóa chính"}
  ]
}
~~~

Nếu client lưu “lesson thứ 2”, sau khi danh sách được sắp xếp lại, vị trí thứ hai có thể trỏ đến bài khác. API nên trả ID rõ ràng:

~~~json
{
  "lessons": [
    {"lessonId": "L-101", "title": "Giới thiệu", "displayOrder": 1},
    {"lessonId": "L-102", "title": "Bảng và cột", "displayOrder": 2},
    {"lessonId": "L-103", "title": "Khóa chính", "displayOrder": 3}
  ]
}
~~~

Client giữ lessonId để tham chiếu; displayOrder chỉ dùng để trình bày.

### 4.2. Số thứ tự có thể tái sử dụng

Sau khi xóa mục ở vị trí 2, hệ thống có thể:
- Để trống vị trí 2.
- Đánh lại các vị trí phía sau.
- Chèn một mục mới vào vị trí 2.

Trong cả ba trường hợp, số 2 không còn nhận diện cùng một đối tượng. Đây là dấu hiệu rõ rằng nó là thuộc tính sắp xếp.

### 4.3. Phân biệt sequence sinh ID với thứ tự hiển thị

Một cột BIGINT GENERATED ... AS IDENTITY hoặc sequence có thể cấp surrogate key ổn định. Dù giá trị thường tăng dần, nó không phải thứ tự nghiệp vụ hay thứ tự hiển thị:
- Có thể có khoảng trống do rollback hoặc cấp ID trước khi transaction thất bại.
- Các transaction đồng thời có thể nhận ID theo thứ tự khác thời điểm commit.
- Import dữ liệu có thể giữ ID cũ hoặc tạo ID mới.
- ID không nhất thiết liên tục và không nên dùng để suy ra vị trí.

Dùng sequence để tạo identity là hợp lệ. Dùng chính số thứ tự trình bày hoặc giả định ID tăng liên tục để biểu diễn vị trí là một lỗi thiết kế.

## 5. Khóa chính và surrogate key

Surrogate key là định danh do hệ thống tạo, không mang ý nghĩa nghiệp vụ trực tiếp. Ví dụ UUID, BIGINT IDENTITY hoặc một ID được sinh bởi ứng dụng.

~~~sql
CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    display_order INTEGER NOT NULL,
    status TEXT NOT NULL
);
~~~

Trong ví dụ:
- course_id nhận diện bản ghi.
- course_code là mã nghiệp vụ, có constraint unique theo phạm vi hiện tại.
- display_name là nhãn có thể sửa.
- display_order là vị trí có thể đổi.
- status là trạng thái vòng đời.

### 5.1. Lợi ích

Surrogate key hữu ích khi:
- Tên và thuộc tính nghiệp vụ có thể thay đổi.
- Một thực thể có nhiều tên hoặc nhiều locale.
- Nguồn dữ liệu có business key không ổn định.
- Cần tham chiếu gọn từ nhiều bảng.
- Cần nhập dữ liệu từ nhiều hệ thống.
- Muốn tách danh tính nội bộ khỏi quy tắc đặt mã bên ngoài.

### 5.2. Surrogate key không thay thế unique constraint

Một course_id duy nhất không ngăn hai khóa học có cùng course_code nếu nghiệp vụ yêu cầu mã duy nhất. Cần constraint riêng:

~~~sql
ALTER TABLE courses
ADD CONSTRAINT uq_courses_course_code UNIQUE (course_code);
~~~

Tương tự, surrogate key không tự ngăn duplicate business entity. Identity và business uniqueness là hai yêu cầu khác nhau.

### 5.3. BIGINT hay UUID?

| Tiêu chí | BIGINT identity | UUID |
|---|---|---|
| Kích thước | Thường nhỏ hơn | 16 byte ở dạng nhị phân |
| Tạo ID | Thường cần database/sequence hoặc allocator | Có thể tạo ở client/service |
| Tính khó đoán | Dễ đoán nếu tăng tuần tự | Khó đoán hơn tùy phiên bản/cách sinh |
| Tích hợp nhiều nguồn | Có thể cần phân vùng ID | Thuận tiện khi tạo độc lập |
| Index locality | Giá trị tăng thường có locality tốt | Phụ thuộc loại UUID và cách sinh |
| Hiển thị | Ngắn hơn | Dài hơn |

Không có lựa chọn mặc định đúng cho mọi hệ thống. Chọn theo nhu cầu tạo ID phân tán, khả năng tích hợp, kích thước index, bảo mật và công cụ vận hành. Dù chọn loại nào, không dùng ID như bí mật hoặc cơ chế phân quyền.

## 6. Natural key và business key

Natural key là thuộc tính hoặc tổ hợp thuộc tính vốn đã có ý nghĩa trong domain và có thể nhận diện thực thể. Ví dụ:
- Mã ISBN trong phạm vi quy tắc xuất bản.
- Mã quốc gia theo chuẩn.
- Mã số thuế của tổ chức theo quốc gia và loại định danh.
- Mã giao dịch do provider cấp trong phạm vi tài khoản/provider.

Natural key có thể phù hợp nếu nó ổn định, duy nhất, không tái sử dụng và được quản lý bởi một authority rõ ràng.

### 6.1. Đừng giả định mọi mã trông có vẻ duy nhất đều ổn định

Email có thể đổi hoặc được tái cấp. Số điện thoại có thể đổi chủ. Tên đăng nhập có thể được đổi. Mã nhân viên có thể chỉ duy nhất trong một công ty. Mã sản phẩm có thể được tái sử dụng sau khi ngừng bán.

Trước khi dùng natural key, hỏi:
1. Ai cấp mã?
2. Mã duy nhất trong phạm vi nào?
3. Có thể thay đổi không?
4. Có thể tái sử dụng sau khi xóa/ngừng hoạt động không?
5. Có phụ thuộc quốc gia, tenant, nhà cung cấp hoặc thời gian không?
6. Nếu quy tắc cấp mã thay đổi, hệ thống xử lý ra sao?

### 6.2. Có thể giữ natural key như alternate key

Thường có thể dùng surrogate primary key và vẫn giữ natural key với unique constraint. Cách này tách quan hệ nội bộ khỏi mã nghiệp vụ, nhưng vẫn bảo đảm business uniqueness.

~~~sql
CREATE TABLE customers (
    customer_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    external_customer_code TEXT NOT NULL,
    display_name TEXT NOT NULL,
    UNIQUE (tenant_id, external_customer_code)
);
~~~

Mã khách hàng chỉ duy nhất trong tenant, nên unique constraint gồm cả tenant_id.

## 7. Composite key và phạm vi duy nhất

Composite key là khóa gồm nhiều cột. Nó phù hợp khi danh tính chỉ có nghĩa trong một phạm vi hoặc là một tổ hợp.

Ví dụ bản dịch của một khóa học:

~~~sql
CREATE TABLE course_translations (
    course_id UUID NOT NULL REFERENCES courses(course_id),
    locale TEXT NOT NULL,
    display_name TEXT NOT NULL,
    PRIMARY KEY (course_id, locale)
);
~~~

Cặp (course_id, locale) nhận diện một bản dịch. locale riêng lẻ không duy nhất; display_name cũng không duy nhất.

Ví dụ bảng nối:

~~~sql
CREATE TABLE course_categories (
    course_id UUID NOT NULL REFERENCES courses(course_id),
    category_id UUID NOT NULL REFERENCES categories(category_id),
    PRIMARY KEY (course_id, category_id)
);
~~~

### 7.1. Tenant và namespace

Nếu mã chỉ duy nhất trong một tenant hoặc một hệ thống nguồn, unique key cần bao gồm namespace:

~~~sql
UNIQUE (tenant_id, external_id)
~~~

hoặc:

~~~sql
UNIQUE (source_system, external_id)
~~~

Bỏ namespace có thể làm hai bản ghi hợp lệ xung đột hoặc ghép nhầm thực thể.

### 7.2. Không tạo composite key từ thuộc tính dễ đổi

Một khóa ghép như (first_name, last_name, birth_date) thường không an toàn để nhận diện người:
- Tên có thể đổi.
- Ngày sinh có thể nhập sai.
- Hai người có thể có cùng giá trị.
- Quy tắc chuẩn hóa tên có thể khác nhau.

Composite key chỉ tốt khi mọi thành phần và phạm vi uniqueness được bảo đảm bởi nghiệp vụ.

## 8. Slug và URL thân thiện

Slug thường được tạo từ tên để URL dễ đọc:

~~~text
/courses/co-so-du-lieu
/courses/sql-co-ban
~~~

Slug có ích cho SEO và trải nghiệm người dùng, nhưng thường không phải identity tốt:
- Đổi tên có thể làm slug đổi.
- Hai tên có thể sinh cùng slug.
- Dấu tiếng Việt và Unicode cần quy tắc transliteration.
- Slug có thể bị chiếm bởi thực thể khác sau khi một thực thể bị xóa.
- URL cũ có thể được lưu trong bookmark, email hoặc liên kết bên ngoài.

### 8.1. Đưa ID vào URL hoặc tra slug qua ID

Một lựa chọn:

~~~text
/courses/8f2d7c4a
~~~

Một lựa chọn khác là dùng slug nhưng tra ra ID:

~~~text
/courses/co-so-du-lieu
~~~

Ở phương án slug, cần lưu mapping và quy tắc đổi slug. Khi slug cũ được yêu cầu, hệ thống có thể redirect đến slug mới hoặc tiếp tục resolve đến cùng ID.

### 8.2. Lưu lịch sử slug nếu URL bền vững

~~~sql
CREATE TABLE course_slugs (
    course_id UUID NOT NULL REFERENCES courses(course_id),
    slug TEXT NOT NULL UNIQUE,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (course_id, slug)
);
~~~

Trong production, cần thêm constraint/index bảo đảm mỗi course chỉ có một slug hiện hành; cách triển khai phụ thuộc DBMS. Slug cũ có thể giữ để redirect, tránh làm hỏng liên kết đã phát hành.

## 9. Display order là thuộc tính có vòng đời riêng

Để sắp xếp mục trong một danh sách, dùng cột riêng như display_order, position hoặc sort_rank.

~~~sql
CREATE TABLE lessons (
    lesson_id UUID PRIMARY KEY,
    course_id UUID NOT NULL REFERENCES courses(course_id),
    title TEXT NOT NULL,
    display_order INTEGER NOT NULL
);
~~~

Truy vấn:

~~~sql
SELECT lesson_id, title, display_order
FROM lessons
WHERE course_id = $1
ORDER BY display_order, lesson_id;
~~~

lesson_id là định danh. display_order là vị trí. Thêm lesson_id làm tie-breaker giúp thứ tự ổn định khi hai hàng có cùng display_order.

### 9.1. Có cần unique vị trí không?

Nếu mỗi course yêu cầu mỗi vị trí chỉ có một lesson, có thể dùng unique constraint:

~~~sql
ALTER TABLE lessons
ADD CONSTRAINT uq_lesson_position
UNIQUE (course_id, display_order);
~~~

Nhưng việc đánh lại nhiều vị trí có thể tạm thời vi phạm unique constraint trong lúc cập nhật. Cần thiết kế transaction, deferred constraint nếu DBMS hỗ trợ, hoặc thuật toán đổi vị trí an toàn.

Nếu cho phép vị trí trùng, hãy quy định tie-breaker và không dựa vào thứ tự trả về ngầm định của database.

### 9.2. Đổi thứ tự đồng thời

Hai quản trị viên có thể cùng sắp xếp một danh sách. Nếu không có kiểm soát, thao tác sau có thể ghi đè thao tác trước.

Một số cách:
- Lock danh sách hoặc parent row khi sắp xếp.
- Dùng optimistic version và từ chối bản cập nhật dựa trên phiên bản cũ.
- Gửi toàn bộ thứ tự mới trong một transaction.
- Dùng rank/fractional position để giảm số hàng phải đánh lại thứ tự.

### 9.3. Fractional ranking

Thay vì đánh số 1, 2, 3, có thể dùng rank như 100, 200, 300 để chèn mục mới vào giữa bằng 150. Một số hệ thống dùng số thập phân hoặc chuỗi rank.

Cách này giảm cập nhật hàng loạt, nhưng vẫn cần:
- Xử lý hai mục nhận cùng rank.
- Rebalance khi khoảng trống cạn.
- Quy tắc so sánh và collation ổn định.
- Version/concurrency control.

Rank vẫn là thuộc tính sắp xếp, không phải ID.

## 10. Khóa ngoại phải tham chiếu identity ổn định

Giả sử có bảng bài học và tiến độ người học. Thiết kế đúng là:

~~~sql
CREATE TABLE lessons (
    lesson_id UUID PRIMARY KEY,
    title TEXT NOT NULL,
    display_order INTEGER NOT NULL
);

CREATE TABLE learner_progress (
    learner_id UUID NOT NULL,
    lesson_id UUID NOT NULL REFERENCES lessons(lesson_id),
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (learner_id, lesson_id)
);
~~~

Không nên tạo quan hệ bằng title hoặc display_order:

~~~text
learner_progress.lesson_title = "Khóa chính"
learner_progress.lesson_number = 3
~~~

Nếu bài học đổi tên hoặc chuyển vị trí, tiến độ vẫn trỏ đến lesson_id cũ và không bị gắn nhầm sang bài khác.

### 10.1. ON UPDATE CASCADE không sửa được lỗi mô hình

Một số thiết kế dùng tên làm primary key rồi đặt ON UPDATE CASCADE để đổi tên lan sang các bảng con. Điều đó có thể hoạt động kỹ thuật, nhưng:
- Mỗi lần đổi tên phải cập nhật nhiều index và foreign key.
- Transaction có thể lớn và gây lock.
- Hệ thống bên ngoài vẫn giữ tên cũ.
- Event và log lịch sử có thể khó diễn giải.
- Nếu tên trùng hoặc đổi đồng thời, xử lý phức tạp.

ON UPDATE CASCADE hữu ích cho một số natural key thật sự có thể thay đổi, nhưng không biến display name thành identity tốt.

## 11. Định danh trong API và hợp đồng tích hợp

API nên phân biệt ID với nhãn.

Không nên thiết kế endpoint:

~~~text
GET /api/courses/Cơ sở dữ liệu
GET /api/lessons/3
~~~

nếu Cơ sở dữ liệu là tên hiển thị hoặc 3 là vị trí trong danh sách.

Thiết kế ổn định hơn:

~~~text
GET /api/courses/8f2d7c4a-...
GET /api/lessons/5b19c1d2-...
~~~

Payload:

~~~json
{
  "courseId": "8f2d7c4a-0000-4000-8000-000000000001",
  "courseCode": "DB-FUND-01",
  "displayName": "Cơ sở dữ liệu",
  "slug": "co-so-du-lieu",
  "displayOrder": 3
}
~~~

### 11.1. ID trong API là hợp đồng dài hạn

Khi client lưu ID trong:
- Bookmark.
- Local storage.
- Cache.
- Event consumer.
- Báo cáo.
- Tích hợp đối tác.

thì thay đổi ID có thể ảnh hưởng nhiều hệ thống. Hãy xem ID như một phần của API contract.

### 11.2. Không dùng ID để cấp quyền

ID chỉ nhận diện đối tượng. Biết course_id hoặc customer_id không đồng nghĩa người dùng được phép truy cập. API phải kiểm tra authorization theo user, tenant và chính sách.

ID khó đoán có thể giảm khả năng dò quét nhưng không thay thế kiểm soát quyền.

### 11.3. Giữ cả ID và nhãn trong event

Event có thể chứa ID làm tham chiếu và snapshot nhãn để dễ đọc log:

~~~json
{
  "eventType": "LessonCompleted",
  "lessonId": "5b19c1d2-0000-4000-8000-000000000002",
  "lessonTitleAtEventTime": "Khóa chính",
  "occurredAt": "2026-12-15T08:30:00Z"
}
~~~

Consumer dùng lessonId để liên kết. lessonTitleAtEventTime là snapshot phục vụ lịch sử/hiển thị, không phải khóa.

## 12. Định danh từ hệ thống bên ngoài

Một hệ thống có thể nhận dữ liệu từ CRM, payment provider, LMS hoặc đối tác. Không giả định ID bên ngoài có thể dùng trực tiếp làm primary key nội bộ.

Lưu mapping:

~~~sql
CREATE TABLE external_identifiers (
    source_system TEXT NOT NULL,
    external_id TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    internal_id UUID NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_system, entity_type, external_id)
);
~~~

Lợi ích:
- Hai nguồn có thể cấp cùng chuỗi ID mà không xung đột.
- Có thể thay nhà cung cấp mà không đổi internal ID.
- Có thể lưu nhiều external ID cho cùng entity nếu nghiệp vụ cho phép.
- Có thể điều tra mapping sai và tái đồng bộ.

Cần quy định khi external ID bị tái sử dụng hoặc thay đổi. Không âm thầm trỏ external ID cũ sang entity mới.

## 13. Enum, mã trạng thái và thứ tự của chúng

Một lỗi tương tự là dùng nhãn trạng thái làm identity hoặc dùng số thứ tự enum như hợp đồng bền vững.

Ví dụ trạng thái:
- DRAFT
- PUBLISHED
- ARCHIVED

Tên hiển thị có thể là “Bản nháp”, “Đã xuất bản”, “Đã lưu trữ”. Có thể đổi bản dịch mà không đổi mã trạng thái.

Không nên lưu vị trí enum 0, 1, 2 rồi giả định vị trí luôn có cùng ý nghĩa khi thứ tự enum thay đổi trong code hoặc khi thêm trạng thái mới.

### 13.1. Lưu stable code, không lưu nhãn dịch

~~~sql
CREATE TABLE course_statuses (
    status_code TEXT PRIMARY KEY,
    is_terminal BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE course_status_translations (
    status_code TEXT NOT NULL REFERENCES course_statuses(status_code),
    locale TEXT NOT NULL,
    display_label TEXT NOT NULL,
    PRIMARY KEY (status_code, locale)
);
~~~

Nếu dùng enum native của DBMS, cần hiểu quy trình thêm/đổi giá trị và tương thích schema. Với API/event lâu dài, mã trạng thái ổn định thường dễ version hơn nhãn hiển thị.

## 14. Định danh và lịch sử dữ liệu

Khi tên hoặc vị trí thay đổi, lịch sử cần cho biết:
- Đối tượng nào đã thay đổi?
- Tên cũ và tên mới là gì?
- Ai thay đổi?
- Khi nào thay đổi?
- Thay đổi có hiệu lực từ thời điểm nào?
- Có phải đổi identity hay chỉ đổi thuộc tính?

Ví dụ bảng lịch sử:

~~~sql
CREATE TABLE course_name_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id UUID NOT NULL REFERENCES courses(course_id),
    old_name TEXT,
    new_name TEXT NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    changed_by TEXT NOT NULL
);
~~~

Nếu hệ thống cần temporal history đầy đủ, có thể dùng audit log hoặc bảng version. Điều quan trọng là mọi phiên bản đều tham chiếu cùng course_id.

### 14.1. Soft delete và tái sử dụng tên

Khi một thực thể bị archive, tên của nó có thể được dùng cho thực thể mới. Nếu tham chiếu chỉ dựa trên tên, dữ liệu lịch sử có thể trỏ nhầm sang thực thể mới.

ID cũ cần giữ nguyên và có trạng thái lifecycle rõ. Không tái sử dụng primary key của bản ghi đã xóa.

### 14.2. Xóa và tạo lại không phải cùng một thực thể

Nếu một khóa học bị xóa rồi tạo lại với cùng tên, nó thường là một thực thể mới, có ID mới. Tiến độ, chứng chỉ và lịch sử cũ không nên tự động chuyển sang thực thể mới chỉ vì tên giống nhau.

Nếu nghiệp vụ muốn phục hồi đúng thực thể cũ, hãy restore bản ghi cũ theo ID hoặc thực hiện quy trình merge có audit.

## 15. Tác động của định danh không ổn định

Dùng tên hoặc thứ tự làm khóa có thể gây ra nhiều loại lỗi:

| Lớp hệ thống | Hậu quả |
|---|---|
| Database | UPDATE lan truyền, FK lỗi, unique conflict |
| API | URL cũ hỏng, client cache tham chiếu sai |
| Frontend | Vị trí mảng thay đổi khiến thao tác nhầm đối tượng |
| Integration | Hệ thống ngoài không biết tên đã đổi |
| Analytics | Lịch sử bị tách thành nhiều nhóm theo các tên khác nhau |
| Authorization | Quyền gắn với tên/slug có thể bị tái sử dụng sai |
| Event processing | Consumer không nhận ra event cũ thuộc cùng entity |
| Migration | Phải đồng bộ nhiều bảng và hệ thống |
| Audit | Khó phân biệt đổi tên với tạo thực thể mới |

### 15.1. Analytics bị chia nhóm

Nếu báo cáo group by display_name, một khóa học đổi tên có thể xuất hiện thành hai dòng riêng trong lịch sử. Báo cáo theo stable ID có thể hiển thị một thực thể với nhiều tên theo thời gian hoặc dùng tên hiện tại theo mục đích báo cáo.

Cần quyết định báo cáo muốn:
- Tên hiện tại cho toàn bộ lịch sử.
- Tên tại thời điểm sự kiện.
- Tên theo kỳ hiệu lực.
- Mã ổn định và nhãn hiển thị riêng.

Không có một cách hiển thị đúng cho mọi báo cáo; identity phải ổn định để có thể lựa chọn.

## 16. Chuyển đổi từ thiết kế cũ đang dùng tên hoặc số thứ tự

Nếu hệ thống đã dùng tên hoặc thứ tự làm khóa, không nên đổi trực tiếp trong một lần khi nhiều ứng dụng đang phụ thuộc.

### Bước 1: Kiểm kê mọi nơi dùng khóa cũ

Tìm:
- Primary key và foreign key.
- API route và request payload.
- Frontend state và local storage.
- Cache key.
- Event schema.
- Import/export file.
- Báo cáo và warehouse.
- Job định kỳ.
- URL bookmark và liên kết bên ngoài.

### Bước 2: Tạo identity ổn định

Thêm cột ID mới, cấp một ID cho mỗi thực thể hiện tại:

~~~sql
ALTER TABLE courses
ADD COLUMN course_id UUID;
~~~

Sinh ID cho các hàng hiện tại bằng cơ chế phù hợp với DBMS/ứng dụng. Sau đó đặt NOT NULL và primary key sau khi backfill, kiểm tra duplicate và xác minh mapping.

### Bước 3: Tạo bảng mapping cũ sang mới

~~~sql
CREATE TABLE course_id_migration_map (
    legacy_course_name TEXT NOT NULL,
    legacy_display_order INTEGER,
    course_id UUID NOT NULL REFERENCES courses(course_id),
    source_scope TEXT NOT NULL,
    PRIMARY KEY (legacy_course_name, source_scope)
);
~~~

Nếu tên cũ có thể trùng trong cùng scope, cần bổ sung thêm thông tin phân biệt như parent ID hoặc legacy key. Không tự ghép chỉ bằng tên nếu mapping không duy nhất.

### Bước 4: Backfill foreign key ở bảng con

~~~sql
ALTER TABLE lessons
ADD COLUMN course_id UUID;
~~~

Dùng mapping đã xác minh để cập nhật lessons.course_id. Kiểm tra:
- Có lesson nào không map được?
- Có lesson nào map tới nhiều course?
- Có FK orphan không?
- Số lượng trước và sau có khớp?
- Các quan hệ cũ có bị gộp nhầm không?

### Bước 5: Thêm constraint và chuyển đọc

Sau khi dữ liệu đã được kiểm tra:
- Thêm FK và NOT NULL khi quan hệ bắt buộc.
- Thêm unique constraint theo business key thật.
- Chuyển ứng dụng đọc và ghi theo ID mới.
- Có thể duy trì tương thích API cũ trong thời gian chuyển tiếp.
- Theo dõi lỗi lookup và mismatch.

### Bước 6: Ngừng dùng khóa cũ sau khi mọi consumer đã chuyển

Không xóa mapping cũ ngay nếu URL, file import hoặc tích hợp vẫn cần tra cứu. Giữ legacy alias theo retention và hợp đồng migration.

### 16.1. Dual-write cần cẩn trọng

Trong giai đoạn chuyển tiếp, ghi cả khóa cũ và mới có thể giúp tương thích nhưng tạo nguy cơ lệch. Nếu bắt buộc dual-write:
- Xác định một nguồn có thẩm quyền.
- Ghi trong cùng transaction khi cùng database.
- Có reconciliation để phát hiện mismatch.
- Đặt thời hạn loại bỏ đường cũ.
- Không để hai khóa cùng được chỉnh độc lập.

## 17. Quy tắc thiết kế khóa và constraint

Một schema rõ ràng có thể tách các trường:

~~~sql
CREATE TABLE courses (
    course_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    course_code TEXT NOT NULL,
    slug TEXT NOT NULL,
    display_name TEXT NOT NULL,
    display_order INTEGER NOT NULL,
    status_code TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_course_code_per_tenant
        UNIQUE (tenant_id, course_code),
    CONSTRAINT uq_course_slug_per_tenant
        UNIQUE (tenant_id, slug),
    CONSTRAINT ck_course_display_order
        CHECK (display_order >= 0)
);
~~~

Mô hình này tách:
- course_id: identity.
- (tenant_id, course_code): business uniqueness.
- (tenant_id, slug): URL lookup uniqueness hiện tại.
- display_name: nhãn hiển thị.
- display_order: vị trí.
- status_code: trạng thái nghiệp vụ.

Nếu cần lịch sử slug, unique constraint trên bảng hiện tại có thể cần thay đổi để cho phép slug cũ tồn tại trong bảng alias riêng. Hãy xác định rõ phạm vi unique và chính sách tái sử dụng slug.

### 17.1. Không thêm unique constraint tùy tiện trên display name

Tên có thể trùng hợp lệ. Nếu nghiệp vụ yêu cầu tên duy nhất trong một parent, có thể dùng constraint scoped:

~~~sql
UNIQUE (parent_id, normalized_name)
~~~

Nhưng phải định nghĩa cách normalize, collation, Unicode và xử lý đổi tên. Không tạo unique toàn cục chỉ vì dữ liệu mẫu hiện tại chưa có tên trùng.

### 17.2. Index theo truy vấn, không thay identity

Có thể index display_name để tìm kiếm:

~~~sql
CREATE INDEX ix_courses_display_name
ON courses (display_name);
~~~

Index giúp truy vấn nhanh hơn nhưng không làm tên trở thành khóa. Với tìm kiếm không phân biệt hoa thường hoặc fuzzy search, cần expression index, collation hoặc search engine phù hợp.

## 18. Các ví dụ anti-pattern và cách sửa

### 18.1. Dùng title làm primary key

Không nên:

~~~sql
CREATE TABLE lessons (
    title TEXT PRIMARY KEY,
    content TEXT NOT NULL
);
~~~

Nên:

~~~sql
CREATE TABLE lessons (
    lesson_id UUID PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL
);
~~~

### 18.2. Dùng vị trí làm foreign key

Không nên:

~~~sql
CREATE TABLE learner_progress (
    learner_id UUID NOT NULL,
    lesson_number INTEGER NOT NULL,
    completed_at TIMESTAMPTZ
);
~~~

Nên tham chiếu lesson identity:

~~~sql
CREATE TABLE learner_progress (
    learner_id UUID NOT NULL,
    lesson_id UUID NOT NULL REFERENCES lessons(lesson_id),
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (learner_id, lesson_id)
);
~~~

### 18.3. Dùng tên làm cache key

Không nên tạo cache key chỉ từ tên vì đổi tên khiến cache cũ không được invalidation đúng hoặc tên trùng gây collision.

Nên dùng stable ID, kèm version nếu cache phụ thuộc trạng thái:

~~~text
course:8f2d7c4a:v17
~~~

### 18.4. Dùng array index để gọi API

Không nên:

~~~text
POST /api/courses/2/publish
~~~

nếu 2 là vị trí thứ ba trong danh sách.

Nên:

~~~text
POST /api/courses/8f2d7c4a-0000-4000-8000-000000000001/publish
~~~

### 18.5. Dùng tên làm khóa trong file import

Một file có cột course_name có thể phục vụ con người, nhưng import nên có course_code hoặc external ID trong namespace rõ. Nếu chỉ có tên, cần mapping được xác minh và quarantine trường hợp mơ hồ.

## 19. Kiểm thử tính ổn định của identity

Một thiết kế khóa tốt phải vượt qua các thay đổi bình thường mà không làm thay đổi quan hệ.

Các kiểm thử cần có:
- Đổi display name nhưng foreign key vẫn trỏ đúng.
- Đổi locale hoặc thêm bản dịch không tạo entity mới.
- Sắp xếp lại danh sách nhưng bookmark/progress vẫn đúng.
- Đổi slug nhưng URL cũ được redirect hoặc resolve theo chính sách.
- Hai entity có cùng display name vẫn được phân biệt.
- Hai tenant có cùng external code không xung đột nếu uniqueness theo tenant.
- Import cùng external record lần hai không tạo entity duplicate.
- Xóa/restore không tái sử dụng ID cũ cho entity khác.
- Consumer cũ và mới cùng đọc event trong giai đoạn migration.
- Migration từ legacy key không tạo orphan hoặc merge sai.

### 19.1. Invariant hữu ích

Có thể diễn đạt các invariant:

1. course_id không thay đổi sau khi entity được tạo.
2. Mọi foreign key tham chiếu course_id, không tham chiếu display name/order.
3. Đổi tên không tạo entity mới.
4. Đổi display order không làm thay đổi identity.
5. Mỗi business key chỉ unique trong namespace đã định nghĩa.
6. Slug có thể đổi nhưng phải resolve về đúng identity hoặc redirect.
7. Không tái sử dụng ID đã phát hành cho entity khác.

Các invariant này có thể được bảo vệ bằng constraint, test và code review.

## 20. Những lỗi thường gặp

**“Tên hiện tại là duy nhất nên có thể dùng làm khóa.”** Dữ liệu hiện tại không chứng minh tên sẽ duy nhất trong tương lai. Tên có thể đổi, trùng hoặc được dịch.

**“Tên đã được dùng trong URL nên không thể đổi.”** URL là hợp đồng cần quản lý, không phải lý do để biến tên thành identity. Dùng ID hoặc slug mapping và redirect.

**“Số thứ tự là duy nhất trong danh sách.”** Nó chỉ duy nhất tại một thời điểm và một phạm vi; chèn, xóa hoặc sắp xếp lại sẽ thay đổi nó.

**“ID tăng dần chính là thứ tự hiển thị.”** Sequence có thể có khoảng trống, cấp trước commit và không phản ánh thứ tự nghiệp vụ. Dùng display_order riêng.

**“UUID giải quyết mọi vấn đề định danh.”** UUID giúp tạo identity, nhưng vẫn cần unique business key, namespace, authorization và mapping nguồn ngoài.

**“Surrogate key làm business key không còn cần thiết.”** Không. Business uniqueness vẫn cần constraint để ngăn duplicate nghiệp vụ.

**“ON UPDATE CASCADE khiến tên làm khóa trở nên an toàn.”** Nó chỉ lan truyền cập nhật trong phạm vi constraint, không xử lý URL, cache, event, file và consumer ngoài database.

**“Slug là identity vì nó nằm trong URL.”** Slug thường thay đổi khi tên đổi hoặc quy tắc SEO thay đổi. Cần identity ổn định và lịch sử slug nếu URL cần bền vững.

**“Có thể dùng email làm customer_id.”** Email có thể đổi, được tái cấp hoặc dùng chung. Dùng internal ID và lưu email như thuộc tính/alternate key theo chính sách.

**“Xóa bản ghi rồi tạo lại cùng tên là cùng đối tượng.”** Không nhất thiết. Entity mới nên có ID mới; lịch sử cũ phải giữ tham chiếu đến ID cũ.

**“Có thể gộp hai bản ghi cùng tên.”** Không. Cần bằng chứng về cùng entity, không chỉ một thuộc tính trùng.

**“Mỗi bảng phải dùng một kiểu ID giống nhau.”** Không bắt buộc. Chọn kiểu theo phạm vi, khả năng tích hợp và quy ước hệ thống; quan trọng là FK tương thích và semantics rõ.

**“ID khó đoán thay thế kiểm tra quyền.”** Không. Authorization luôn phải được kiểm tra riêng.

## 21. Quy trình chọn định danh cho một thực thể

Khi thiết kế bảng mới, thực hiện theo trình tự:

1. Xác định thực thể nghiệp vụ và ranh giới vòng đời.
2. Liệt kê các candidate key đang có.
3. Kiểm tra uniqueness, stability, mutability, reuse và namespace của từng candidate.
4. Chọn internal identity phù hợp: BIGINT, UUID hoặc loại ID khác.
5. Giữ natural/business key như alternate key nếu cần.
6. Định nghĩa unique constraint theo đúng tenant/source/parent scope.
7. Tách display name, locale, slug và display order thành thuộc tính riêng.
8. Dùng stable ID trong foreign key, API, event, cache và progress/reference.
9. Định nghĩa lifecycle khi đổi tên, đổi slug, archive, delete và restore.
10. Viết migration plan nếu có legacy identifiers.
11. Kiểm thử rename, reorder, duplicate labels, tenant collision và replay.
12. Ghi rõ quyết định và hợp đồng ID cho consumer.

### 21.1. Câu hỏi kiểm tra candidate key

| Câu hỏi | Nếu câu trả lời là “có” |
|---|---|
| Giá trị có thể đổi trong nghiệp vụ bình thường? | Không nên dùng làm identity duy nhất |
| Hai thực thể có thể cùng giá trị? | Cần namespace hoặc candidate khác |
| Giá trị có thể tái sử dụng? | Cần ID nội bộ ổn định |
| Giá trị phụ thuộc ngôn ngữ/trình bày? | Không phù hợp làm identity |
| Giá trị biểu diễn vị trí? | Chỉ là sort attribute |
| Nguồn cấp giá trị có thể thay đổi? | Cần internal identity và mapping |
| Giá trị được client lưu lâu dài? | Cần hợp đồng ổn định, versioning và migration |

## 22. Bài tập thực hành

### Bài 1. Đổi tên khóa học

Một khóa học đổi tên từ “SQL cơ bản” thành “Truy vấn SQL”. Bảng tiến độ đang tham chiếu bằng tên. Rủi ro là gì và thiết kế nên dùng trường nào?

*Đáp án:* Rename làm hỏng lookup hoặc tạo bản ghi tiến độ tách biệt. Tiến độ cần tham chiếu stable course_id/lesson_id; tên là thuộc tính hiển thị.

### Bài 2. Chèn mục vào danh sách

Danh sách có 10 lesson, progress lưu lesson_number. Khi chèn lesson mới ở vị trí 3, điều gì xảy ra?

*Đáp án:* Các vị trí phía sau có thể đổi; progress cũ có thể trỏ sang lesson khác. Dùng lesson_id làm tham chiếu và display_order riêng.

### Bài 3. Tên trùng

Hai giảng viên cùng tên “Nguyễn Văn An”. Có thể dùng tên làm primary key không?

*Đáp án:* Không. Dùng instructor_id; có thể index tên để tìm kiếm và lưu thông tin bổ sung.

### Bài 4. Đa ngôn ngữ

Một course có tên tiếng Việt và tiếng Anh. Có nên tạo hai course ID?

*Đáp án:* Không nếu đó là cùng một thực thể. Giữ một course_id và bảng translation với khóa ghép (course_id, locale).

### Bài 5. Sequence và display order

ID tự tăng có thể nhảy từ 101 lên 105. Đây có phải lỗi dữ liệu không?

*Đáp án:* Không. Sequence có thể có gap do rollback hoặc cấp ID thất bại. Không dùng ID để suy ra thứ tự hiển thị.

### Bài 6. Business key

Mã khách hàng chỉ duy nhất trong một tenant. Constraint nào phù hợp?

*Đáp án:* UNIQUE(tenant_id, customer_code), đồng thời dùng customer_id làm internal identity nếu cần.

### Bài 7. Email thay đổi

Một khách hàng đổi email. Hệ thống cần giữ lịch sử đơn hàng. Có nên đổi customer primary key không?

*Đáp án:* Không. Customer ID giữ nguyên; email được cập nhật hoặc lưu trong bảng lịch sử email theo yêu cầu.

### Bài 8. Slug đổi

Một bài viết đổi slug vì tiêu đề được sửa. Bookmark cũ nên hoạt động thế nào?

*Đáp án:* Lưu slug alias hoặc redirect từ slug cũ đến slug mới, cả hai resolve về cùng post_id.

### Bài 9. Composite key

Một bản dịch được nhận diện bởi course và locale. Khóa nào phù hợp?

*Đáp án:* PRIMARY KEY(course_id, locale), với FK tới course.

### Bài 10. External ID

CRM và LMS đều có external_id là 12345. Làm sao tránh xung đột?

*Đáp án:* Namespace theo source_system và entity_type; map sang internal ID.

### Bài 11. Enum status

Code status 1 đang có nghĩa PUBLISHED. Nhóm chèn trạng thái mới vào đầu danh sách enum, làm code 1 mang nghĩa khác. Vấn đề là gì?

*Đáp án:* Dùng vị trí enum như hợp đồng bền vững là không an toàn. Dùng stable code như PUBLISHED và nhãn hiển thị riêng.

### Bài 12. Hai quản trị viên sắp xếp đồng thời

Hai người cùng thay đổi display_order. Cần cơ chế gì?

*Đáp án:* Transaction/locking hoặc optimistic version để phát hiện xung đột; không dùng display_order làm identity.

### Bài 13. ON UPDATE CASCADE

Nếu title là primary key và có ON UPDATE CASCADE, đổi title có thể gây vấn đề nào ngoài database?

*Đáp án:* API URL, cache, event, export, external consumer và audit vẫn có thể giữ giá trị cũ. Cascade không bao phủ toàn bộ hệ thống.

### Bài 14. Xóa và tạo lại

Một course bị xóa rồi tạo course mới cùng tên. Progress cũ nên gắn với course mới không?

*Đáp án:* Không tự động. Entity mới có ID mới; lịch sử cũ vẫn trỏ ID cũ trừ khi có quy trình merge/restore rõ ràng.

### Bài 15. Migration legacy key

Bảng lessons dùng (course_name, lesson_number) làm khóa. Bước nào cần làm trước khi backfill lesson_id?

*Đáp án:* Kiểm kê scope và duplicate, tạo mapping duy nhất từ legacy key sang identity mới, xác minh ambiguity và orphan trước khi cập nhật FK.

### Bài 16. Cache key

Cache dùng key course:SQL cơ bản. Sau khi đổi tên, rủi ro gì? Nên dùng gì?

*Đáp án:* Cache cũ có thể không invalidation hoặc tên trùng gây collision. Dùng course_id, thêm version nếu cache phụ thuộc dữ liệu thay đổi.

### Bài 17. Tên duy nhất trong parent

Một chương không cho hai lesson cùng title. Có thể đặt unique toàn hệ thống trên title không?

*Đáp án:* Không. Nếu nghiệp vụ thật sự yêu cầu, unique scope nên là (chapter_id, normalized_title), với quy tắc normalization rõ.

### Bài 18. Số thứ tự bị tái sử dụng

Lesson thứ 4 bị xóa và lesson khác được đưa vào vị trí 4. Vì sao client không nên dùng 4 làm bookmark?

*Đáp án:* Vị trí 4 giờ chỉ một lesson khác. Bookmark cần stable lesson_id hoặc URL resolve tới ID.

### Bài 19. UUID và authorization

Một endpoint dùng UUID khó đoán. Có thể bỏ kiểm tra quyền truy cập không?

*Đáp án:* Không. ID không phải quyền; server phải kiểm tra user/tenant có quyền thao tác đối tượng.

### Bài 20. Chọn identity

Một entity có tên hiển thị, mã nghiệp vụ có thể đổi, slug URL, thứ tự trong danh sách và external ID từ CRM. Đề xuất cách phân vai.

*Đáp án gợi ý:* Internal UUID/BIGINT làm primary identity; business code có unique scope nếu cần; slug có alias/history; display name là nhãn; display_order chỉ sắp xếp; external ID được map theo source namespace.

## 23. Checklist trước khi phát hành schema/API

- [ ] Mỗi thực thể có internal identity ổn định.
- [ ] Display name không được dùng làm foreign key.
- [ ] Display order không được dùng làm bookmark hoặc ID.
- [ ] Sequence sinh ID được phân biệt với thứ tự hiển thị.
- [ ] Natural/business key có quy tắc uniqueness và stability rõ.
- [ ] Composite key có namespace/parent scope chính xác.
- [ ] Tenant và source system được đưa vào phạm vi uniqueness khi cần.
- [ ] Slug có chính sách đổi, alias và redirect.
- [ ] Translation dùng locale riêng, không tạo identity mới.
- [ ] Status dùng stable code, nhãn hiển thị tách biệt.
- [ ] Foreign key tham chiếu identity.
- [ ] API/event/cache dùng ID ổn định và không xem ID là quyền truy cập.
- [ ] Snapshot nhãn được lưu khi cần giữ lịch sử tại thời điểm sự kiện.
- [ ] Archive/delete/restore không tái sử dụng ID cho entity khác.
- [ ] Migration legacy key có mapping và kiểm tra ambiguity.
- [ ] Rename/reorder được kiểm thử mà không làm mất quan hệ.
- [ ] Constraint và index phản ánh business rule, không áp đặt uniqueness sai.
- [ ] Concurrency khi sắp xếp hoặc đổi key được kiểm soát.
- [ ] Báo cáo lịch sử phân biệt tên hiện tại và tên tại thời điểm sự kiện.
- [ ] Tài liệu API ghi rõ semantics và vòng đời của ID.

## 24. Ghi nhớ

- **Identity** trả lời đối tượng nào; **display name** trả lời gọi nó là gì; **display order** trả lời đặt nó ở đâu.
- Tên có thể đổi, trùng, được dịch và chứa Unicode; không nên dùng tên hiển thị làm primary key hoặc foreign key.
- Số thứ tự danh sách là vị trí tương đối, có thể thay đổi hoặc tái sử dụng; nó không phải định danh.
- Sequence/identity column có thể tạo surrogate key ổn định dù giá trị tăng dần có khoảng trống; không suy ra thứ tự nghiệp vụ từ ID.
- Dùng **surrogate key** cho identity nội bộ khi business attributes có thể đổi; giữ business key bằng unique constraint khi nghiệp vụ yêu cầu.
- Natural key chỉ phù hợp khi uniqueness, namespace, stability và non-reuse được bảo đảm.
- Composite key cần phản ánh đúng phạm vi như tenant, source system, parent và locale.
- Slug là địa chỉ thân thiện; cần alias/redirect nếu URL cũ phải tiếp tục hoạt động.
- Foreign key, API, event, cache, progress và bookmark nên tham chiếu stable ID.
- ON UPDATE CASCADE không giải quyết tham chiếu bên ngoài database.
- Migration cần mapping legacy key, kiểm tra duplicate/orphan, backfill, chuyển consumer và chỉ bỏ đường cũ sau khi xác minh.
- ID không thay thế authorization; biết ID không đồng nghĩa có quyền truy cập.

Thiết kế định danh tốt giúp một thực thể giữ nguyên danh tính qua các lần đổi tên, dịch thuật, sắp xếp lại và tích hợp hệ thống. Khi identity được tách khỏi nhãn và vị trí, dữ liệu lịch sử, quan hệ, API và báo cáo có thể tiếp tục hoạt động dù giao diện và quy trình nghiệp vụ thay đổi.
