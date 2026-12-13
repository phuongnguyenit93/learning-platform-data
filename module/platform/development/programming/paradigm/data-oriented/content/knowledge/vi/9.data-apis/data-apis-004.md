# Biểu diễn kết quả thành công, lỗi và dữ liệu không tồn tại

Khi gọi một API dữ liệu, câu hỏi không chỉ là **"hàm trả về giá trị gì?"** mà còn là **"vì sao không có giá trị?"**. Một yêu cầu có thể thành công và có dữ liệu, thành công nhưng cho tập kết quả rỗng, không tìm thấy thực thể được hỏi, hoặc thất bại do đầu vào không hợp lệ, xung đột nghiệp vụ hay lỗi hệ thống. Nếu tất cả trường hợp được biểu diễn bằng `null`, chuỗi rỗng hoặc một ngoại lệ không phân loại, bên gọi sẽ rất khó đưa ra quyết định đúng.

Trong **Data Oriented Programming (DOP)**, ta ưu tiên mô hình dữ liệu diễn đạt **những khả năng hợp lệ của kết quả**, tách logic xử lý khỏi biểu diễn vận chuyển và giảm trạng thái biến đổi chia sẻ. Một kiểu kết quả có phân biệt các nhánh thành công, không tồn tại và lỗi giúp chương trình xử lý từng tình huống rõ ràng, dễ kiểm thử, dễ mở rộng và không cần suy đoán từ giá trị giả.

Bài học thuộc chương **API dữ liệu**. Các ví dụ tập trung vào API lấy thông tin khóa học trong nền tảng học tập, sử dụng **Java 17** cho mô hình kiểu và HTTP/JSON cho giao tiếp. Cuối bài sẽ nối khái niệm này với xử lý theo lô, bố trí bộ nhớ, ECS và SIMD: tối ưu biểu diễn bên trong không được làm mất ngữ nghĩa của hợp đồng ở ranh giới API.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

1. Phân biệt **thành công có giá trị**, **thành công với kết quả rỗng**, **tài nguyên không tồn tại** và **yêu cầu thất bại**.
2. Giải thích khi nào dùng `Optional<T>`, khi nào dùng kiểu dạng `Result<T, E>` hoặc kiểu hợp nhiều nhánh.
3. Biểu diễn trạng thái bằng `sealed interface` và `record` trong Java 17, hạn chế những tổ hợp trường mâu thuẫn.
4. Ánh xạ kết quả nghiệp vụ sang HTTP status và JSON nhất quán; không đồng nhất mọi trường hợp thiếu dữ liệu với `404`.
5. Phân biệt trường JSON vắng mặt, trường có giá trị `null`, tập rỗng và giá trị mặc định.
6. Thiết kế mã lỗi ổn định, thông báo an toàn, thông tin xử lý lại và khả năng tương thích phiên bản.
7. Kiểm tra các đường đi thành công/lỗi/không tồn tại bằng test và nhận diện đánh đổi hiệu năng khi trả kết quả theo batch.

## 2. Một API có thể có nhiều kết cục hợp lệ

Giả sử dịch vụ có các API sau:

~~~text
GET /courses/C01              Lấy một khóa học theo ID
GET /courses?category=java     Liệt kê khóa học theo bộ lọc
POST /enrollments              Đăng ký học viên vào khóa học
~~~

Những tình huống khác nhau có ngữ nghĩa khác nhau:

| Yêu cầu | Tình huống | Ý nghĩa |
| --- | --- | --- |
| `GET /courses/C01` | Có khóa `C01` | Thành công, trả một `Course` |
| `GET /courses/C99` | Không có khóa `C99` | Truy vấn một thực thể xác định không tìm thấy |
| `GET /courses?category=rust` | Bộ lọc hợp lệ, không có bản ghi nào | **Thành công**, trả danh sách rỗng |
| `POST /enrollments` | Course và learner hợp lệ, ghi danh thành công | Thành công, có thể trả ID/bản ghi đã tạo |
| `POST /enrollments` | `courseId` không hợp lệ về định dạng | Yêu cầu sai, cần sửa dữ liệu đầu vào |
| `POST /enrollments` | Cặp `(learnerId, courseId)` đã tồn tại | Xung đột với trạng thái hiện tại hoặc theo chính sách idempotency |
| `GET /courses/C01` | Kho dữ liệu đang gặp sự cố | Lỗi hạ tầng; **không được** diễn dịch thành “course không tồn tại” |

Với bên gọi, hai câu hỏi luôn cần tách biệt:

- **Lệnh có thực thi thành công không?**
- **Nếu thành công, dữ liệu kết quả có hiện diện không?**

"Không có kết quả" có thể là một trạng thái hợp lệ. "Không thể biết kết quả vì hệ thống lỗi" lại là một trạng thái khác.

### 2.1. Đừng dùng một `null` cho mọi tình huống

Ví dụ API nội bộ thiếu rõ ràng:

~~~java
Course findCourse(String id); // Trả null khi nào?
~~~

`null` có thể đang mang rất nhiều nghĩa: không tìm thấy course, ID sai, kết nối database hỏng, không có quyền, hoặc lập trình viên quên gán giá trị. Bên gọi không thể phân biệt nếu không có tài liệu và cơ chế báo lỗi khác.

Một hợp đồng giàu ngữ nghĩa hơn:

~~~text
LookupCourseResult =
    Found(Course)
  | Missing(CourseId)
  | Failed(ApiError)
~~~

Đây là mô hình **kiểu tổng** (*sum type*): kết quả là **một trong các biến thể**. Ta không cần tạo một object chứa hàng loạt trường tùy chọn rồi suy đoán từ sự hiện diện của chúng.

## 3. Ba trục cần phân biệt: thao tác, sự hiện diện và lỗi

Để thiết kế API đúng, hãy xem ba trục sau:

1. **Trạng thái thao tác:** thành công hay thất bại.
2. **Hình dạng dữ liệu nếu thành công:** một thực thể, một danh sách, thống kê, hoặc không có body theo hợp đồng.
3. **Phạm vi tồn tại:** có hay không một thực thể với khóa được yêu cầu, một phần tử trong collection, hay một quan hệ được truy vấn.

Ví dụ:

~~~text
Tìm khóa học theo ID
  ├── FOUND       -> Course(C01, ...)
  ├── MISSING     -> Không có course với ID này
  └── FAILED      -> INVALID_ID / FORBIDDEN / STORAGE_UNAVAILABLE / ...

Liệt kê khóa học theo bộ lọc hợp lệ
  ├── SUCCESS     -> [Course(...), Course(...)]
  └── SUCCESS     -> []
        (không có phần tử, nhưng yêu cầu vẫn thành công)
~~~

Một quy tắc quan trọng: **"Danh sách không có phần tử" khác "định danh bản ghi không tồn tại"**. Đối với API liệt kê, `[]` thường là một giá trị hợp lệ và nên được coi là thành công. Đối với API truy vấn theo ID, không có bản ghi thường là một trạng thái không tìm thấy cần phân biệt.

### 3.1. Vắng trường, `null` và tập rỗng

Ba JSON dưới đây **không tương đương**:

~~~json
{}
~~~

~~~json
{"description": null}
~~~

~~~json
{"description": ""}
~~~

- Trường **vắng mặt** có thể mang nghĩa “không được cung cấp”, “không thay đổi trong PATCH”, hoặc “không được đưa vào biểu diễn này”.
- `null` là một giá trị JSON hiện diện rõ ràng, có thể có nghĩa “không có mô tả” hoặc “xóa giá trị hiện tại”, tùy hợp đồng.
- Chuỗi rỗng `""` vẫn là một chuỗi; có thể được coi là mô tả đã cung cấp nhưng rỗng.
- Mảng rỗng `[]` biểu diễn một tập hợp không có phần tử; không mặc nhiên là lỗi.

Cần chỉ ra trong hợp đồng API **trường nào bắt buộc, trường nào có thể vắng, trường nào cho phép `null`**, và điều gì xảy ra khi client gửi một giá trị rỗng.

## 4. `Optional<T>`: phù hợp khi chỉ cần nói "có hoặc không"

Trong Java, `Optional<T>` phù hợp với một phép tra cứu nội bộ mà **không tìm thấy là bình thường** và không cần kèm nguyên nhân riêng:

~~~java
import java.util.Map;
import java.util.Optional;

record Course(String id, String title) {}

static Optional<Course> lookup(
        Map<String, Course> courses, String id
) {
    return Optional.ofNullable(courses.get(id));
}
~~~

Bên gọi có thể xử lý:

~~~java
Optional<Course> result = lookup(courses, "C01");

result.ifPresent(course ->
        System.out.println(course.title())
);
~~~

Ưu điểm: `Optional.empty()` diễn đạt thiếu giá trị rõ hơn việc âm thầm trả `null`.

Nhưng giới hạn quan trọng là **`Optional.empty()` không mang nguyên nhân**. Nó không thể tự nói:

- Khóa không tồn tại trong kho dữ liệu.
- Người dùng không có quyền biết thực thể đó tồn tại hay không.
- ID chưa được xác thực.
- Kho dữ liệu không truy cập được.

Nếu hàm chỉ thực hiện tìm kiếm đơn giản trên một `Map` đã được xác thực, điều đó có thể đủ. Nhưng không nên bắt mọi lỗi hệ thống thành `Optional.empty()`, vì như vậy biến lỗi thành “không có dữ liệu”.

> **Quy tắc thực hành:** dùng `Optional<T>` cho *sự hiện diện của một giá trị* khi các dạng lỗi khác đã được xử lý riêng; dùng kiểu kết quả có nhánh lỗi rõ ràng khi phía gọi phải ra quyết định theo nguyên nhân.

Ngoài ra, `Map.get(key) == null` có thể là khóa không tồn tại **hoặc** một khóa hiện diện với giá trị `null`. Ví dụ trên giả định map không lưu giá trị `null`; nếu không có giả định đó, phải dùng `containsKey` và quy tắc dữ liệu riêng.

## 5. `Result<T, E>` và kiểu hợp nhiều nhánh

Một cách tổng quát để biểu diễn thành công/thất bại:

~~~text
Result<T, E> =
    Ok(T)
  | Err(E)
~~~

Kiểu này phù hợp khi mọi trường hợp không thành công đều được mô hình hóa thành `Err`. Nếu bài toán muốn phân biệt **thực thể không tồn tại** với **lỗi yêu cầu/hệ thống**, có thể dùng ba nhánh:

~~~text
LookupResult<T> =
    Found(T)
  | Missing(ResourceKey)
  | Failed(ApiError)
~~~

Sơ đồ các nhánh xử lý:

~~~mermaid
flowchart TD
    A["Yêu cầu truy vấn dữ liệu"] --> B["Kiểm tra đầu vào"]
    B -->|Không hợp lệ| E["Failed: INVALID_ID"]
    B -->|Hợp lệ| C["Tra nguồn dữ liệu"]
    C -->|Có thực thể| F["Found: Course"]
    C -->|Không có thực thể| G["Missing: courseId"]
    C -->|Lỗi truy cập nguồn| H["Failed: STORAGE_UNAVAILABLE"]
    F --> I["Ánh xạ HTTP / JSON"]
    G --> I
    E --> I
    H --> I
~~~

Bên sử dụng phải biết biến thể nào đã xảy ra trước khi truy cập payload. Ví dụ không nên thử gọi `result.data().title()` nếu kết quả thuộc nhánh `Missing`.

### 5.1. Vì sao tagged union tốt hơn object chứa các trường tùy chọn?

Một thiết kế yếu:

~~~json
{
  "success": true,
  "data": null,
  "error": {
    "code": "NOT_FOUND"
  }
}
~~~

Ở đây `success=true` nhưng có `error`; rất khó xác định hợp đồng. Nếu dùng object có `data?`, `error?`, `found?`, hệ thống có thể tạo ra những tổ hợp vô nghĩa như "vừa thành công vừa thất bại" hoặc "không có dữ liệu và cũng không có lý do".

Kiểu hợp có trường phân biệt giúp hạn chế những trạng thái đó ngay tại biên dịch, đặc biệt với ngôn ngữ có kiểu tĩnh. Nó không thay thế kiểm tra JSON lúc chạy: client vẫn phải xác thực dữ liệu nhận từ mạng trước khi tin rằng dữ liệu khớp kiểu đã khai báo.

## 6. Ví dụ Java 17 hoàn chỉnh: ba nhánh kết quả có kiểu

Ví dụ dưới dùng `sealed interface` và các `record` lồng nhau. Nó biểu diễn một hàm tra course thuần theo dữ liệu đầu vào, sau đó tách bước chuyển kết quả sang HTTP/JSON ở adapter bên ngoài.

Lưu thành `CourseApiDemo.java` và chạy trên Java 17 trở lên:

~~~java
import java.util.Map;
import java.util.Objects;

public final class CourseApiDemo {
    private CourseApiDemo() {}

    public record Course(String id, String title) {
        public Course {
            id = requireText(id, "course.id");
            title = requireText(title, "course.title");
        }
    }

    public record ApiError(
            String code,
            String safeMessage,
            boolean retryable
    ) {
        public ApiError {
            code = requireText(code, "code");
            safeMessage = requireText(
                    safeMessage, "safeMessage"
            );
        }
    }

    public sealed interface LookupResult<T>
            permits LookupResult.Found,
                    LookupResult.Missing,
                    LookupResult.Failed {

        record Found<T>(T data) implements LookupResult<T> {
            public Found {
                Objects.requireNonNull(data, "data");
            }
        }

        record Missing<T>(
                String resource,
                String key
        ) implements LookupResult<T> {
            public Missing {
                resource = requireText(resource, "resource");
                key = requireText(key, "key");
            }
        }

        record Failed<T>(ApiError error)
                implements LookupResult<T> {
            public Failed {
                Objects.requireNonNull(error, "error");
            }
        }
    }

    public record HttpResponse(int status, Object body) {}

    private static String requireText(
            String raw, String field
    ) {
        String value = Objects.requireNonNull(
                raw, field
        ).strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException(
                    field + " không được rỗng"
            );
        }
        return value;
    }

    // Hàm nghiệp vụ không phụ thuộc HTTP.
    public static LookupResult<Course> getCourse(
            String rawId,
            Map<String, Course> catalog
    ) {
        Objects.requireNonNull(catalog, "catalog");

        if (rawId == null || rawId.isBlank()) {
            return new LookupResult.Failed<>(
                    new ApiError(
                            "INVALID_COURSE_ID",
                            "Mã khóa học không hợp lệ",
                            false
                    )
            );
        }

        String id = rawId.strip();

        if (!catalog.containsKey(id)) {
            return new LookupResult.Missing<>(
                    "course", id
            );
        }

        Course course = catalog.get(id);
        if (course == null) {
            // Có khóa nhưng value null: lỗi hợp đồng catalog.
            return new LookupResult.Failed<>(
                    new ApiError(
                            "CATALOG_INVALID",
                            "Không thể đọc thông tin khóa học",
                            false
                    )
            );
        }

        return new LookupResult.Found<>(course);
    }

    // Adapter minh họa mapping sang HTTP;
    // Object body chỉ là mô hình body, chưa serialize JSON.
    public static HttpResponse toHttp(
            LookupResult<Course> result
    ) {
        Objects.requireNonNull(result, "result");

        if (result instanceof LookupResult.Found<?> found) {
            return new HttpResponse(
                    200, Map.of("data", found.data())
            );
        }

        if (result instanceof LookupResult.Missing<?> missing) {
            return new HttpResponse(
                    404,
                    Map.of("error", Map.of(
                            "code", "COURSE_NOT_FOUND",
                            "message", "Không tìm thấy khóa học"
                    ))
            );
        }

        if (result instanceof LookupResult.Failed<?> failed) {
            ApiError error = failed.error();
            int status = error.code().equals("INVALID_COURSE_ID")
                    ? 400 : 500;

            return new HttpResponse(
                    status,
                    Map.of("error", Map.of(
                            "code", error.code(),
                            "message", error.safeMessage(),
                            "retryable", error.retryable()
                    ))
            );
        }

        throw new IllegalStateException(
                "Biến thể kết quả chưa được xử lý"
        );
    }

    public static void main(String[] args) {
        // Map.of không cho khóa/giá trị null.
        Map<String, Course> catalog = Map.of(
                "C01", new Course("C01", "Java cơ bản"),
                "C02", new Course("C02", "DOP nhập môn")
        );

        System.out.println(
                toHttp(getCourse("C01", catalog)).status()
        ); // 200

        System.out.println(
                toHttp(getCourse("C99", catalog)).status()
        ); // 404

        System.out.println(
                toHttp(getCourse(" ", catalog)).status()
        ); // 400
    }
}
~~~

### 6.1. Hợp đồng được đặt ở đâu?

- `Course` là **dữ liệu miền**, gồm hai trường có ý nghĩa. Constructor bảo đảm hai trường không rỗng.
- `LookupResult<T>` là **dạng kết quả nghiệp vụ**, chỉ cho phép các nhánh `Found`, `Missing` và `Failed` đã định nghĩa.
- `Found<T>` yêu cầu payload khác `null`. Không thể tạo thành công mà không có dữ liệu trong loại kết quả này.
- `Missing<T>` biểu diễn khóa không tìm thấy nhưng không tự nói lỗi cơ sở dữ liệu hoặc lỗi xác thực.
- `Failed<T>` chứa `ApiError` với mã ổn định, thông điệp an toàn và gợi ý có thể thử lại.
- `getCourse` chỉ đọc map được truyền vào; nó không phát sinh HTTP response, không ghi log và không đụng tới trạng thái dùng chung.
- `toHttp` là **adapter giao vận**, quyết định mã HTTP và dạng body. Nếu đổi sang message queue hoặc CLI, mô hình `LookupResult` vẫn có thể sử dụng.
- `Map.of` trong `main` tạo map không thể sửa qua API, nên các lần tra từ demo không bị biến động. Trong hệ thống thật, cần xác định vòng đời và mức nhất quán của dữ liệu catalog.

Mô hình này phân biệt **bản ghi không tồn tại** với **đầu vào không hợp lệ** và **hợp đồng kho dữ liệu bị vi phạm**. Không cần dựa vào giá trị giả như `Course("", "")`.

### 6.2. Giới hạn chủ ý của ví dụ

Đoạn code minh họa được đặt ở tầng **mô hình hóa**:

- `HttpResponse.body` là `Object` để dễ quan sát, không phải JSON đã được serialize. Trong ứng dụng thật, serializer và schema HTTP phải được khai báo riêng.
- `ApiError` biểu diễn lỗi an toàn cho phía gọi; ngoại lệ hệ thống thực tế cần được ghi log nội bộ cùng mã theo dõi, **không** gửi stack trace hoặc thông tin bí mật ra client.
- Bộ ánh xạ `toHttp` mới xử lý một số mã lỗi để minh họa. Bảng mã lỗi đầy đủ cần được định nghĩa tập trung ở hợp đồng API.
- `LookupResult<T>` chỉ nhận những loại dữ liệu cần thiết; nó không tự đảm bảo tính bất biến sâu nếu `T` chứa object mutable.
- Ví dụ không giả định mọi lỗi đều cần trở thành giá trị `Failed`: lỗi lập trình không dự kiến có thể được ném thành ngoại lệ, ghi nhận ở ranh giới hệ thống và chuyển thành phản hồi an toàn.

## 7. Ánh xạ trạng thái nghiệp vụ sang HTTP

HTTP là **giao thức vận chuyển** với các mã trạng thái giúp client hiểu kết quả ở tầng request/response. Nó không thay thế mô hình kết quả ở tầng miền, nhưng nên phản ánh ngữ nghĩa một cách nhất quán.

| HTTP status | Khi thường dùng | Lưu ý thiết kế |
| --- | --- | --- |
| `200 OK` | GET thành công; có object hoặc danh sách, kể cả danh sách rỗng | Mô tả payload trong schema |
| `201 Created` | Tạo tài nguyên thành công | Có thể cung cấp `Location` tới tài nguyên mới |
| `202 Accepted` | Đã nhận yêu cầu xử lý bất đồng bộ | Chưa cam kết công việc cuối cùng đã hoàn thành |
| `204 No Content` | Thành công và không có body trả về | Không gửi JSON body; phân biệt với `200` có `data: null` |
| `400 Bad Request` | Request không hợp lệ về cú pháp, tham số, kiểu hoặc điều kiện xử lý đầu vào theo hợp đồng | Trả lỗi có mã và vị trí trường nếu phù hợp |
| `401 Unauthorized` | Chưa có thông tin xác thực hợp lệ để truy cập | Không đánh đồng với `403` |
| `403 Forbidden` | Đã xác định quyền nhưng không được phép | Chính sách bảo mật có thể che giấu sự tồn tại bằng `404` |
| `404 Not Found` | Không tìm thấy tài nguyên được yêu cầu | Không mặc định dùng cho danh sách hợp lệ rỗng |
| `409 Conflict` | Xung đột với trạng thái hiện tại, chẳng hạn ghi danh trùng theo chính sách | Cung cấp mã lỗi cụ thể; có thể khác với validation error |
| `412 Precondition Failed` | Điều kiện của request, ví dụ `If-Match`, không còn đúng | Phù hợp với cập nhật có điều kiện/ETag |
| `422 Unprocessable Content` | Nội dung có cú pháp hợp lệ nhưng không xử lý được theo một số ràng buộc | Cần nhất quán với chính sách phân biệt `400` và `422` |
| `429 Too Many Requests` | Vượt giới hạn tốc độ | Có thể kèm `Retry-After` |
| `500 Internal Server Error` | Lỗi phía máy chủ không được xử lý thành kết quả khác | Không công khai stack trace |
| `503 Service Unavailable` | Dịch vụ tạm thời không sẵn sàng | Có thể kèm thông tin thử lại khi phù hợp |

**Không có ánh xạ 1:1 cố định từ một biến thể miền sang mọi HTTP API.** Chẳng hạn, `Missing` của một phép tra cứu theo ID thường là `404`, nhưng một phép tìm kiếm danh sách rỗng là `200` với `[]`. Một phép thử tồn tại trong nội bộ có thể trả `boolean` mà không cần tạo response `404`.

Tương tự, **lỗi validate** có thể dùng `400` hoặc `422` tùy quy ước của API; điều thiết yếu là hợp đồng và cách dùng nhất quán, không để các endpoint tự chọn ngẫu nhiên.

### 7.1. Ví dụ JSON cho bốn tình huống

**Thành công, dữ liệu tồn tại:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"data":{"id":"C01","title":"Java cơ bản"}}
~~~

**Truy vấn một tài nguyên không tồn tại:**

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "error": {
    "code": "COURSE_NOT_FOUND",
    "message": "Không tìm thấy khóa học"
  }
}
~~~

**Liệt kê thành công nhưng không có kết quả:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"data":[]}
~~~

**Đầu vào không hợp lệ:**

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": {
    "code": "INVALID_COURSE_ID",
    "message": "Mã khóa học không hợp lệ",
    "details": [
      {
        "field": "courseId",
        "reason": "REQUIRED"
      }
    ]
  }
}
~~~

Đây là các ví dụ **hợp đồng tự chọn** cho một dịch vụ giả định. Chúng không phải định dạng body duy nhất được HTTP quy định. Một hệ thống có thể dùng định dạng lỗi chuẩn hóa khác, miễn là công bố rõ schema và không thay đổi tùy tiện giữa các endpoint.

### 7.2. `204` không tương đương `200 {"data": null}`

Nếu một lệnh xóa thành công và API không trả biểu diễn tài nguyên mới, `204 No Content` có thể phù hợp. Khi đó **không gửi phần thân phản hồi**.

Nếu API trả `200 OK` với `{"data": null}`, JSON vẫn có một trường mang giá trị `null`. Client và hệ thống sinh code từ schema sẽ xử lý khác với không có body. Không nên coi hai cách trả là một nếu chưa khai báo trong hợp đồng.

### 7.3. `202` và xử lý bất đồng bộ

API có thể chấp nhận yêu cầu import một triệu sự kiện nhưng chưa hoàn thành công việc. `202 Accepted` diễn đạt **đã nhận xử lý**, không bảo đảm toàn bộ dữ liệu đã hợp lệ hoặc đã ghi.

Một thiết kế có thể trả ID công việc:

~~~json
{
  "data": {
    "jobId": "J100",
    "state": "PENDING"
  }
}
~~~

Sau đó client hỏi trạng thái công việc ở endpoint riêng. Trạng thái `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED` phải được định nghĩa; không nên dùng phản hồi `200` ban đầu làm bằng chứng rằng import đã hoàn tất.

## 8. Lỗi nên là dữ liệu có cấu trúc

Một chuỗi lỗi đơn lẻ như `"Không thực hiện được"` khó cho client lập trình xử lý và khó cho hệ thống theo dõi.

Một cấu trúc lỗi hữu ích thường phân biệt:

| Trường | Ý nghĩa |
| --- | --- |
| `code` | Mã máy đọc ổn định, ví dụ `ENROLLMENT_CONFLICT` |
| `message` | Thông điệp an toàn để hiển thị hoặc ghi nhận |
| `details` | Danh sách lỗi theo trường/chỉ số bản ghi nếu cần |
| `retryable` | Tín hiệu hoặc gợi ý về việc có thể thử lại, không phải lời hứa chắc chắn thành công |
| `requestId` / `traceId` | Mã tương quan để nối phản hồi với log nội bộ |
| `status` (nếu có) | Mã trạng thái tương ứng với hợp đồng HTTP |

Ví dụ lỗi gồm nhiều trường:

~~~json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Dữ liệu yêu cầu không hợp lệ",
    "details": [
      {"field": "learnerId", "reason": "REQUIRED"},
      {"field": "score", "reason": "OUT_OF_RANGE"}
    ],
    "requestId": "req-123"
  }
}
~~~

**Mã lỗi** được dùng cho logic máy: client có thể phân nhánh theo `VALIDATION_FAILED`. **Thông điệp** có thể thay đổi theo ngôn ngữ hoặc cách diễn đạt; không nên viết logic bằng cách so khớp nguyên văn câu tiếng Việt.

### 8.1. Những loại lỗi cần phân biệt

**Lỗi đầu vào:** thiếu trường, sai kiểu, định dạng ID sai, số nằm ngoài phạm vi. Đây là lỗi phía yêu cầu cần sửa; không nên retry nguyên request mãi.

**Lỗi nghiệp vụ:** khóa học đã đóng đăng ký, học viên đã đăng ký, số chỗ đã hết. Payload có thể đúng schema nhưng không thỏa quy tắc hiện tại.

**Lỗi xác thực/phân quyền:** cần phân biệt yêu cầu chưa xác thực với yêu cầu đã xác thực nhưng không được phép. Đừng tiết lộ dữ liệu nhạy cảm qua thông báo lỗi.

**Lỗi hạ tầng:** database timeout, hàng đợi unavailable, phụ thuộc hệ thống không đáp ứng. Nếu biến thành “không tìm thấy”, ứng dụng có thể xóa hoặc tạo dữ liệu sai dựa trên giả định rằng bản ghi không tồn tại.

**Lỗi lập trình không dự kiến:** invariant bị phá, null xuất hiện bất ngờ, serializer lỗi. Ở ranh giới máy chủ cần chặn để phát phản hồi an toàn và ghi log; không giả vờ đây là một trạng thái nghiệp vụ dự kiến.

### 8.2. `retryable` chưa đủ để retry an toàn

Một lỗi có thể tạm thời nhưng **thử lại có thể gây tác động lặp**, nhất là với thao tác ghi như thanh toán hoặc tạo ghi danh.

Để retry an toàn, cần cân nhắc:

- Request có **idempotent** không? Lặp lại có giữ cùng kết quả nghiệp vụ không?
- Có **idempotency key** để nhận diện lần gửi lại không?
- Lệnh đã được server thực thi một phần trước khi kết nối bị ngắt chưa?
- Client có cơ chế chờ tăng dần, giới hạn số lần thử và tôn trọng `Retry-After` khi được cung cấp không?

`retryable: true` chỉ nên diễn đạt chính sách được hệ thống hỗ trợ. Nó không phải bằng chứng rằng có thể gửi lặp yêu cầu ghi mà không tạo bản ghi trùng.

## 9. Tách lỗi nghiệp vụ khỏi ngoại lệ

Trong Java, một hướng tiếp cận thực dụng:

- **Trạng thái dự kiến:** không tìm thấy, dữ liệu thiếu bắt buộc, xung đột nghiệp vụ — biểu diễn thành các nhánh kết quả.
- **Lỗi bất thường:** lập trình sai, hạ tầng lỗi không dự kiến — sử dụng exception và cơ chế xử lý ở ranh giới thích hợp.
- **Tại adapter:** chuyển exception được kiểm soát thành mã lỗi an toàn, không làm rò stack trace, kết nối nội bộ hoặc thông tin nhạy cảm.

Ví dụ xử lý phụ thuộc có thể thất bại:

~~~java
// Pseudocode minh họa ranh giới với repository.
LookupResult<Course> findById(String id) {
    if (!isValidId(id)) {
        return new Failed<>(
                new ApiError(
                        "INVALID_COURSE_ID",
                        "Mã khóa học không hợp lệ",
                        false
                )
        );
    }

    try {
        return repository.find(id)
                .<LookupResult<Course>>map(Found::new)
                .orElseGet(() -> new Missing<>("course", id));
    } catch (StorageTimeoutException ex) {
        // Log nội bộ với request ID, không gửi ex.getMessage() cho client.
        return new Failed<>(
                new ApiError(
                        "STORAGE_UNAVAILABLE",
                        "Dịch vụ dữ liệu tạm thời không sẵn sàng",
                        true
                )
        );
    }
}
~~~

Đoạn này là **mã minh họa**, giả định đã có `repository`, `isValidId`, `StorageTimeoutException` và các kiểu kết quả được import. Nó thể hiện điều quan trọng: **chỉ bắt ngoại lệ mà ta thực sự hiểu và có thể ánh xạ**, không dùng `catch (Exception)` để biến mọi lỗi thành `Missing`.

Nếu lựa chọn dùng exception cho kiểm tra đầu vào thay vì `Failed`, adapter HTTP cần có trách nhiệm nhất quán để đổi exception đã biết sang status phù hợp. Hai thiết kế đều có thể hợp lệ nếu ranh giới và cách thử nghiệm được làm rõ.

## 10. Đầu vào cũng cần hợp đồng: thiếu trường khác giá trị `null`

Các API nhận dữ liệu thường bị lỗi khi dùng một DTO với nhiều trường nullable mà không biểu diễn sự khác biệt giữa **không gửi** và **gửi `null`**.

Hãy xét cập nhật tên khóa học:

~~~http
PATCH /courses/C01
Content-Type: application/json

{}
~~~

và:

~~~http
PATCH /courses/C01
Content-Type: application/json

{"description": null}
~~~

Một hợp đồng PATCH có thể định nghĩa:

- Trường `description` **vắng mặt**: giữ nguyên giá trị cũ.
- Trường `description: null`: xóa mô tả.
- Trường `description: ""`: đặt mô tả thành chuỗi rỗng, nếu hợp lệ.

Khi đó, kiểu `Optional<String>` thông thường không đủ nếu parser ánh xạ cả vắng mặt lẫn `null` thành `Optional.empty()`. Ta cần mô hình ba khả năng:

~~~text
PatchField<T> =
    Absent
  | Set(T)
  | Clear
~~~

Một ngôn ngữ có tagged union có thể mô tả rõ:

~~~typescript
type PatchField<T> =
  | { kind: "absent" }
  | { kind: "set"; value: T }
  | { kind: "clear" };

type CoursePatch = {
  description: PatchField<string>;
};
~~~

Đây là kiểu dùng **bên trong** sau khi giải mã request. Wire format JSON không nhất thiết gửi trường `kind`; bộ giải mã xác định nhánh từ việc trường vắng, có `null` hoặc có giá trị. Điều quan trọng là **không mất ngữ nghĩa** trong lúc chuyển từ JSON sang DTO.

## 11. Thiết kế lỗi và kết quả cho xử lý theo lô

Một API nhập 1.000 bản ghi có thể gặp 997 bản ghi hợp lệ, 2 bản ghi sai ID và 1 bản ghi trùng. Cần quyết định **mức nguyên tử của thao tác**.

**Phương án A — toàn bộ thành công hoặc thất bại (*all-or-nothing*):** nếu có một bản ghi lỗi, từ chối cả lô; không ghi bất kỳ bản ghi nào. Phù hợp khi các bản ghi cùng tạo nên một trạng thái không thể tách rời.

**Phương án B — thành công một phần (*partial success*):** các bản ghi hợp lệ vẫn được chấp nhận; mỗi vị trí có kết quả riêng. Phù hợp khi các bản ghi độc lập và người dùng cần sửa riêng những phần lỗi.

Ví dụ dạng body cho partial success:

~~~json
{
  "summary": {
    "accepted": 2,
    "rejected": 1
  },
  "results": [
    {
      "index": 0,
      "status": "accepted",
      "resourceId": "E101"
    },
    {
      "index": 1,
      "status": "rejected",
      "error": {
        "code": "INVALID_COURSE_ID",
        "message": "Mã khóa học không hợp lệ"
      }
    },
    {
      "index": 2,
      "status": "accepted",
      "resourceId": "E102"
    }
  ]
}
~~~

Cần xác định rõ:

1. `results[index]` tương ứng với phần tử nào trong request; dùng chỉ số gốc hoặc ID do client gửi để tránh nhầm khi pipeline sắp xếp lại dữ liệu.
2. Nếu một phần tử thành công mà request bị gửi lại, hệ thống sẽ tránh tạo trùng như thế nào?
3. Nếu một phần tử lỗi do phụ thuộc vào bản ghi khác trong cùng lô, có thể chấp nhận độc lập hay không?
4. Nếu client mất kết nối sau khi server đã ghi một phần, client truy vấn trạng thái ở đâu?
5. HTTP status của **toàn request** được chọn theo hợp đồng ra sao? Không nên coi một mã HTTP đơn lẻ là biểu diễn đầy đủ của mọi phần tử trong lô.

Một API có thể dùng `200` với body nêu rõ thành công một phần, hoặc thiết kế khác có status được tài liệu hóa. Đừng tự động dùng `207 Multi-Status` chỉ vì có nhiều kết quả mà không định nghĩa rõ cách client đọc các trạng thái thành phần.

### 11.1. Khi streaming, kết quả cũng phải có ranh giới

Nếu API stream bản ghi hoặc stream sự kiện, một lỗi có thể xảy ra **sau khi đã phát một số phần tử**. Lúc này không thể giả định có thể thay HTTP status ban đầu để báo lại như một request đồng bộ chưa gửi body.

Thiết kế có thể cần một record kết thúc với trạng thái, số dòng đã xử lý và mã lỗi, hoặc một kênh theo dõi công việc riêng. Điều này phải được công bố trong giao thức streaming; không nên khiến client đoán xem luồng đóng là “đã xong” hay “bị lỗi giữa chừng”.

## 12. Tương thích phiên bản và tính ổn định của hợp đồng

Khi nhiều client cùng sử dụng API, thay đổi hình dạng kết quả có thể phá vỡ mã phía gọi.

Ví dụ phiên bản đầu chỉ có:

~~~json
{"error":{"code":"NOT_FOUND","message":"Không tìm thấy"}}
~~~

Sau đó thêm `requestId` hoặc `details`:

~~~json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Không tìm thấy",
    "requestId": "req-123",
    "details": []
  }
}
~~~

Việc **thêm trường** thường dễ tương thích hơn việc đổi tên hoặc đổi kiểu trường cũ, nhưng còn phụ thuộc client có từ chối trường không biết không và schema có cho phép mở rộng không.

Những thay đổi cần cân nhắc đặc biệt:

- Đổi nghĩa `404` thành `200 {data: null}` cho cùng một endpoint.
- Đổi từ object sang danh sách hoặc ngược lại.
- Xóa/đổi `error.code` mà client đang dùng.
- Thêm một biến thể lỗi mới khiến `switch`/pattern matching của client chưa xử lý.
- Đổi ngữ nghĩa phân biệt `null` và trường vắng.
- Thay đổi ý nghĩa số phiên bản hoặc khóa định danh mà không có hướng dẫn chuyển đổi.

Trong nội bộ, kiểu `sealed interface` giúp xác định tập biến thể có thể xảy ra tại thời điểm biên dịch; phía ngoài mạng, JSON vẫn cần **versioning và runtime validation**. Việc thêm biến thể trong mô hình nội bộ có thể làm các client có xử lý đầy đủ nhánh phải được cập nhật.

### 12.1. Hợp đồng lỗi nên có tài liệu độc lập với thông điệp

Một danh mục lỗi có thể ghi:

| Code | Ý nghĩa | Có thể retry? | Hành vi client |
| --- | --- | --- | --- |
| `INVALID_COURSE_ID` | ID thiếu hoặc sai định dạng | Không | Sửa đầu vào |
| `COURSE_NOT_FOUND` | Không có course theo ID trong phạm vi được phép truy vấn | Không theo dữ liệu hiện tại | Hiển thị không tìm thấy |
| `ENROLLMENT_CONFLICT` | Đã có ghi danh theo chính sách duy nhất | Tùy idempotency | Tải trạng thái mới hoặc điều hướng |
| `VERSION_CONFLICT` | Dữ liệu được sửa sau phiên bản client đã đọc | Có thể thử lại sau khi đọc mới | Đồng bộ rồi áp dụng lại lệnh nếu hợp lệ |
| `STORAGE_UNAVAILABLE` | Nguồn dữ liệu tạm không sẵn sàng | Có thể | Retry có giới hạn theo quy tắc API |

Đây là ví dụ danh mục ở cấp sản phẩm. Mỗi code cần có ý nghĩa rõ ràng và được giữ nhất quán; không nên để mọi endpoint tự đặt cùng một lỗi với tên khác nhau.

## 13. Thiết kế API theo DOP: mô hình miền tách khỏi HTTP và I/O

Một pipeline API có thể diễn đạt như sau:

~~~mermaid
flowchart TD
    A["HTTP request / JSON"] --> B["Decode + validate cấu trúc"]
    B --> C["Command / Query có kiểu rõ ràng"]
    C --> D["Hàm miền + dữ liệu nguồn có thẩm quyền"]
    D --> E["Found / Missing / Failed"]
    E --> F["Adapter ánh xạ HTTP status + JSON"]
    F --> G["HTTP response"]
    B --> H["Lỗi validation có cấu trúc"]
    H --> F
~~~

Điều đáng chú ý:

- **Hợp đồng đầu vào:** chuẩn hóa ID, phân biệt trường thiếu với `null`, kiểm tra enum/giới hạn.
- **Xử lý miền:** nhận command/query cùng dữ liệu cần thiết, trả kết quả; không cần biết HTTP status.
- **Ranh giới I/O:** database, cache, network; chỉ tầng có đủ dữ liệu mới xác định thực thể tồn tại hay không.
- **Hợp đồng đầu ra:** một kiểu kết quả với các nhánh phân biệt và payload có schema.
- **Quan sát hệ thống:** request ID, log nội bộ, mã lỗi ổn định; không trộn lỗi kỹ thuật chi tiết vào dữ liệu công khai.
- **Trạng thái biến đổi:** nếu phải xây danh sách lỗi hoặc bộ đếm, giới hạn mutation trong một tác vụ rồi trả snapshot kết quả.

Mô hình DOP không bắt buộc mọi hàm đều hoàn toàn thuần túy. Truy vấn database rõ ràng là I/O. Nhưng tách chức năng xác thực, chuyển đổi kết quả và ánh xạ giao thức giúp kiểm tra phần logic cốt lõi mà không phụ thuộc database hay HTTP server.

## 14. Bố trí bộ nhớ và hiệu năng không làm thay đổi ý nghĩa kết quả

Một API có thể trả hàng triệu bản ghi, trong khi nội bộ sử dụng **Array of Structures (AoS)**, **Structure of Arrays (SoA)**, dữ liệu cột, ECS hoặc mảng số liên tục để tăng tốc xử lý.

Ví dụ, hệ thống phân tích tiến độ có các cột:

~~~text
learnerIds: [U01, U02, U03]
courseIds:  [C01, C01, C02]
seconds:    [ 60, 120,  30]
~~~

Một vòng xử lý theo lô có thể quét mảng số `seconds[]`, dùng SIMD nếu môi trường thực thi hỗ trợ, rồi tạo thống kê. Nhưng **API công khai** vẫn phải phân biệt rõ:

- Truy vấn thống kê thành công: trả số hoặc object thống kê hợp lệ.
- Không có bản ghi khớp: có thể trả thống kê bằng 0 hoặc danh sách rỗng **theo hợp đồng**.
- Không có khóa học cần xem: trả nhánh `Missing` nếu truy vấn là một tài nguyên theo ID.
- Không thể đọc dữ liệu: trả lỗi kỹ thuật/ứng dụng, không ngụy trang thành số 0.

**ECS (Entity–Component–System)** cũng có thể dùng system xử lý các component theo nhóm, nhưng kết quả truy vấn entity vẫn cần mô hình hóa tình trạng entity còn tồn tại, thiếu component hay tác vụ bị lỗi. ECS không tự quyết định HTTP status.

### 14.1. Không vật liệu hóa dữ liệu thừa chỉ để báo "không tồn tại"

Nếu mục đích chỉ là kiểm tra có course theo ID, nên dùng một phép lookup theo khóa hoặc chỉ mục thay vì đọc toàn bộ danh sách rồi dựng DTO cho mọi course.

Nếu cần danh sách theo bộ lọc, dữ liệu rỗng có thể được biểu diễn bằng một collection rỗng mà không tạo bản ghi giả. Với dữ liệu lớn, lựa chọn phân trang, streaming hoặc lọc ở nguồn lưu trữ có thể giảm tải mạng và cấp phát.

Một hệ thống thực tế cần đo:

- Độ trễ truy vấn thành công, không tìm thấy và lỗi phụ thuộc.
- Kích thước payload, số đối tượng/collection tạo ra và chi phí serialize JSON.
- Tỷ lệ lỗi, tải retry, tài nguyên bị giới hạn và cache hit/miss.
- Bộ nhớ sống của batch, tính cục bộ bộ nhớ và chi phí chuyển đổi AoS/SoA.
- Tính đúng đắn của kết quả khi chạy song song hoặc khi dữ liệu thay đổi trong lúc xử lý.

**Tối ưu nội bộ không được đánh đổi tính rõ ràng ở ranh giới API.** Một byte mã trạng thái nội bộ có thể tiết kiệm bộ nhớ trong batch, nhưng ra phía gọi vẫn cần ý nghĩa và trường dữ liệu đúng schema.

## 15. Những lỗi thiết kế phổ biến

**Lỗi 1 — Coi `null` là đủ cho mọi kết quả.** Bên gọi không biết không tìm thấy hay hệ thống thất bại. Dùng `Optional` cho thiếu giá trị đơn giản hoặc kết quả nhiều nhánh khi có nhiều nguyên nhân.

**Lỗi 2 — Trả `404` cho danh sách rỗng.** Một truy vấn danh sách hợp lệ không có bản ghi thường là thành công với `[]`. Phân biệt API liệt kê và truy vấn một định danh cụ thể.

**Lỗi 3 — Trộn `data` và `error` trong cùng kết quả mà không có quy tắc.** Tạo ra trạng thái mâu thuẫn. Dùng tagged union/biến thể với trường phân biệt.

**Lỗi 4 — Bắt mọi exception rồi trả `Missing`.** Mất thông tin hạ tầng lỗi và khiến client kết luận sai về sự tồn tại. Chỉ ánh xạ lỗi đã biết theo chính sách.

**Lỗi 5 — Gửi `ex.getMessage()` hoặc stack trace ra API.** Có thể lộ chi tiết truy vấn, đường dẫn tệp hoặc hệ thống nội bộ. Gửi thông điệp an toàn, ghi chẩn đoán chi tiết ở nơi được kiểm soát.

**Lỗi 6 — Dựa vào lời văn `message` để xử lý tự động.** Câu chữ có thể thay đổi theo ngôn ngữ. Dùng `error.code` ổn định.

**Lỗi 7 — Không phân biệt trường PATCH vắng mặt và `null`.** Dễ ghi đè hoặc xóa dữ liệu ngoài ý muốn. Dùng mô hình kiểu ba nhánh cho thao tác cập nhật một trường.

**Lỗi 8 — Cho rằng `Optional.empty()` là lỗi.** Nó chỉ biểu diễn thiếu giá trị; bản thân `Optional` không giải thích vì sao thiếu.

**Lỗi 9 — Tin kiểu tĩnh thay cho xác thực JSON.** Dữ liệu từ mạng vẫn có thể sai schema. Cần giải mã và kiểm tra khi chạy trước khi tạo giá trị miền.

**Lỗi 10 — Dùng HTTP status làm toàn bộ schema kết quả.** Status không mang chi tiết trường nào sai, mã lỗi nào cần xử lý hoặc lô nào thành công. Dùng body được định nghĩa rõ khi cần.

**Lỗi 11 — Cho phép retry mọi request ghi không giới hạn.** Có thể tạo nhiều bản ghi trùng hoặc gây tác động lặp. Xác định idempotency và chính sách retry.

**Lỗi 12 — Thay đổi schema mà không nghĩ đến client cũ.** Đổi status, đổi mã lỗi, chuyển từ `null` sang trường vắng hoặc thêm biến thể cần có chiến lược tương thích.

## 16. Bài tập thực hành: API quản lý ghi danh

**Bối cảnh:** nền tảng học tập có các bản ghi `Course(id, title, active)` và `Enrollment(learnerId, courseId)`. Một học viên chỉ được ghi danh một lần vào mỗi course đang hoạt động.

Yêu cầu thiết kế ba phép xử lý:

- `getCourse(courseId)`: lấy thông tin một course.
- `listCourses(category)`: liệt kê các course theo nhóm.
- `enroll(learnerId, courseId, expectedVersion)`: ghi danh có kiểm tra trạng thái và phiên bản.

### 16.1. Câu hỏi

1. Với `getCourse("C99")`, nên trả dạng kết quả nào nếu course không tồn tại?
2. Với `listCourses("category-khong-co")`, có nên trả `404` không nếu không có course nào khớp?
3. Nếu `learnerId` là chuỗi rỗng, nên chọn nhánh nào và mã lỗi gì?
4. Nếu course có tồn tại nhưng `active=false`, đây là "not found", "validation error" hay "business conflict"? Hãy công bố một chính sách hợp lý.
5. Nếu người dùng đã được ghi danh, cần phân biệt xung đột với một request gửi lại có khóa idempotency như thế nào?
6. Khi hai request cùng đọc `expectedVersion=7` rồi cùng ghi, cần cơ chế nào bảo vệ dữ liệu?
7. Hãy đề xuất cấu trúc JSON trả lỗi có `code`, `message` và `requestId`. Trường nào được dùng cho logic client?
8. Với API nhập 100 enrollment, bạn chọn all-or-nothing hay partial success? Giải thích cách phát hiện bản ghi trùng và cách trả lỗi theo chỉ số đầu vào.
9. Nếu kho dữ liệu timeout sau khi request ghi danh đã được gửi, client nên làm gì để tránh ghi lại hai lần?
10. Hãy viết test cho các tình huống: thành công, không tìm thấy, danh sách rỗng, đầu vào sai, xung đột, lỗi kho dữ liệu và retry.

### 16.2. Gợi ý thiết kế

Một kiểu kết quả cho thao tác ghi danh có thể là:

~~~text
EnrollResult =
    Enrolled(EnrollmentId, Version)
  | AlreadyEnrolled(EnrollmentId)
  | InvalidInput(List<FieldViolation>)
  | CourseUnavailable(CourseId)
  | VersionConflict(ExpectedVersion, CurrentVersion)
  | DependencyFailure(ApiError)
~~~

Đây là **một ví dụ hợp đồng miền**, không phải bộ mã HTTP mặc định. Đối với `AlreadyEnrolled`, API có thể coi là thành công idempotent hoặc xung đột dựa trên quy tắc đã công bố; không được chọn ngẫu nhiên theo cách triển khai.

Phép tra course có thể dùng `LookupResult<Course>` ở mục 6. Phép liệt kê trả danh sách, trong đó `[]` là giá trị thành công. Phép enroll kiểm tra các ràng buộc liên bản ghi trong **giao dịch/nguồn dữ liệu có thẩm quyền**, không chỉ dùng một map cục bộ trước khi ghi.

### 16.3. Bài tập mở rộng: mô hình kết quả theo lô

Viết hàm:

~~~text
processBatch(List<EnrollCommand>) -> BatchReport
~~~

Trong đó `BatchReport` có `acceptedCount`, `rejectedCount` và một danh sách `ItemResult` với các biến thể `Accepted`, `Rejected`, `Duplicate`. Quy định rõ khi nào một bản ghi không hợp lệ khiến cả batch thất bại, khi nào có thể chấp nhận từng phần.

Thử với những dữ liệu sau:

- Lô rỗng.
- Hai lệnh giống nhau trong cùng lô.
- Lệnh trùng với bản ghi đã có trong database.
- ID hợp lệ về kiểu nhưng trỏ tới course không tồn tại.
- Một lỗi hạ tầng xảy ra sau khi đã chấp nhận một số dòng.
- Hai worker xử lý trùng một lệnh cùng lúc.

Trong mỗi trường hợp, viết rõ **dữ liệu nào đã được ghi**, **bên gọi nhận trạng thái nào**, **có thể retry hay không** và **làm sao xác minh không mất hoặc nhân đôi kết quả**.

## 17. Câu hỏi tự kiểm tra

1. Vì sao `GET /courses/C99` và `GET /courses?category=unknown` thường có kết quả HTTP khác nhau?
2. `Optional<T>` khác kiểu `Result<T,E>` ở khả năng biểu diễn điều gì?
3. Hợp đồng `Found(T) | Missing(Key) | Failed(Error)` ngăn những tổ hợp vô nghĩa nào?
4. `204 No Content` khác `200 {"data": null}` như thế nào?
5. Vì sao `Map.get(key) == null` chưa chắc chứng minh khóa không tồn tại?
6. Khi nào nên dùng `409`, `412` hoặc `422`? Cần dựa trên thông tin nào của yêu cầu?
7. `error.code` và `error.message` có nhiệm vụ khác nhau ra sao?
8. Tại sao kết quả JSON phải được xác thực lúc chạy dù ứng dụng dùng kiểu tĩnh?
9. Vì sao `PATCH {}` có thể khác `PATCH {"description": null}`?
10. Trường hợp nào `retryable=true` vẫn không đủ để đảm bảo thao tác ghi được retry an toàn?
11. Khi batch cho phép thành công một phần, tại sao cần giữ chỉ số hoặc ID của từng lệnh?
12. Hợp đồng API nên được giữ nguyên như thế nào khi pipeline nội bộ đổi từ mảng record sang SoA, ECS hoặc SIMD?

## 18. Tổng kết

Một API dữ liệu tốt không chỉ trả đúng payload; nó phải **biểu diễn rõ trạng thái của phép xử lý**. Thành công với dữ liệu, thành công với tập rỗng, tài nguyên không tồn tại, lỗi đầu vào, xung đột nghiệp vụ và lỗi hạ tầng là những tình huống có ý nghĩa khác nhau.

`Optional<T>` phù hợp cho trường hợp chỉ cần biết một giá trị có tồn tại hay không; `Result<T,E>` và kiểu hợp nhiều nhánh thích hợp khi bên gọi cần biết nguyên nhân và cách xử lý. Dùng `record`, `sealed interface`, mã lỗi ổn định và adapter HTTP/JSON giúp **tách hợp đồng miền khỏi phương thức vận chuyển**, đồng thời hạn chế những trạng thái mâu thuẫn.

Trong **Data Oriented Programming**, hãy xác thực dữ liệu ở ranh giới, giữ kết quả có cấu trúc, giới hạn trạng thái mutable trong phép xử lý và xuất bản những snapshot có ngữ nghĩa rõ ràng. Bố trí bộ nhớ, batch, ECS hay SIMD có thể được tối ưu bên trong, nhưng **không được đánh đổi sự khác biệt giữa “không có dữ liệu” và “không thể lấy dữ liệu”**.
