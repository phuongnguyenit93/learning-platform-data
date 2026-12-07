# Kiểm tra đường đi đến đoạn mã có lỗi có thể xảy ra hay không

## 1. Tại sao một cảnh báo SAST chưa phải là lỗi đã xác minh?

**SAST** (*Static Application Security Testing*) phân tích mã nguồn hoặc biểu diễn của chương trình để tìm cấu trúc, đường đi và luồng dữ liệu có thể dẫn đến hành vi không an toàn **mà không cần chạy ứng dụng**. Công cụ có thể đánh dấu một lời gọi nhạy cảm như thực thi SQL động, trả dữ liệu khách hàng, thực thi lệnh hệ thống hoặc ghi secret vào log. Nhưng câu hỏi quan trọng khi kiểm chứng là:

> **Ứng dụng có thực sự đi tới vị trí được cảnh báo trong một điều kiện vận hành hợp lệ, với dữ liệu và quyền truy cập tương ứng không?**

Trong mô-đun **DEVSECOPS_SAST_DAST**, việc kiểm tra tính khả thi của đường đi (*path feasibility*) là cầu nối giữa **đọc kết quả SAST bằng Semgrep/CodeQL**, **xác minh cảnh báo sai** và **kiểm thử động bằng ZAP hoặc integration test**. Một đường đi do công cụ suy ra giúp hình thành giả thuyết; người kiểm thử phải chứng minh điều kiện dẫn tới đường đi và hành vi của hệ thống ở phiên bản đang kiểm tra.

Ví dụ, một đoạn code có `db.execute(sql)` là *sink* cần chú ý. Điều đó chưa chứng minh SQL Injection nếu câu SQL luôn là hằng và giá trị được bind đúng. Ngược lại, đoạn code có kiểm tra `if (user == null)` chưa đủ chứng minh quyền truy cập an toàn nếu một nhánh khác vẫn trả dữ liệu trước khi kiểm tra chủ sở hữu.

Sau bài này, người học có thể:

- Phân biệt **đường đi tồn tại trên CFG**, **đường đi khả thi theo điều kiện**, **đường đi có thể kích hoạt từ bên ngoài**, và **khả năng gây tác động bảo mật**.
- Đọc nhánh `if/else`, vòng lặp, ngoại lệ, `return`, gọi hàm, middleware/annotation và điều kiện môi trường.
- Ghi lại *path condition* và xác định mâu thuẫn khiến một nhánh không thể xảy ra trong phạm vi giả định.
- Kiểm tra nguồn, đích, phép truyền dữ liệu và bước chặn trong cảnh báo taint/data-flow của Semgrep/CodeQL.
- Xây ca kiểm chứng trên môi trường được phép với dữ liệu tổng hợp, phân loại đúng `CONFIRMED`, `FALSE_POSITIVE`, `NEEDS_REVIEW` hoặc `BLOCKED`.

## 2. Bốn cấp độ cần tách riêng khi nói “có thể xảy ra”

| Cấp độ | Câu hỏi | Bằng chứng phù hợp | Không nên suy ra |
|---|---|---|---|
| **Reachable trên CFG** | Có chuỗi cạnh trong đồ thị điều khiển dẫn tới câu lệnh không? | Đồ thị và nhánh mã được mô hình | Các điều kiện nhánh cùng lúc thỏa được |
| **Đường đi khả thi** (*feasible path*) | Có giá trị/trạng thái nào làm tất cả điều kiện của đường đi cùng đúng không? | Ràng buộc kiểu, path condition, logic và giả định môi trường | Request bên ngoài có thể gọi được |
| **Kích hoạt được trong vận hành** | Entry point, authentication, route, feature flag, cấu hình và dữ liệu cần thiết có hiện diện không? | Phân tích cấu hình, test và log thực thi của phiên bản cụ thể | Tác động đã thành lỗ hổng thực sự |
| **Có tác động bảo mật** | Đường đi làm vượt quyền, lộ dữ liệu, thay đổi trạng thái hoặc thực thi không mong muốn không? | Test kiểm tra điều kiện trước/sau, source–sink, quyền, tài sản | Mọi người dùng đều khai thác được hoặc mọi môi trường đều bị ảnh hưởng |

**Đường đi tồn tại** là điều kiện cần cho nhiều loại bug, nhưng **chưa đủ** để xác nhận một lỗ hổng. Một đường đi khả thi trong logic vẫn có thể chỉ dành cho công cụ quản trị không được bật trong production; một endpoint có thể truy cập được nhưng dữ liệu vào đã được tham số hóa an toàn. Cũng không nên kết luận “không thể xảy ra” chỉ vì chạy một ca test không tái hiện được: ca test có thể thiếu role, điều kiện, dữ liệu hoặc cấu hình cần thiết.

### 2.1. Những thuật ngữ dễ nhầm

- **Control flow:** chương trình có thể chuyển từ lệnh nào tới lệnh nào, bao gồm nhánh, vòng lặp và các điểm thoát.
- **Data flow:** một giá trị có thể đi từ nơi định nghĩa tới chỗ sử dụng như thế nào.
- **Call graph:** các hàm hoặc phương thức có thể gọi nhau ra sao.
- **Path condition:** tập điều kiện phải thỏa để chạy theo một chuỗi nhánh cụ thể.
- **Taint path:** đường truyền của dữ liệu bị coi là không tin cậy từ *source* tới *sink* theo mô hình công cụ.
- **Path feasibility:** tồn tại ít nhất một trạng thái/đầu vào thỏa các ràng buộc của đường đi theo ngữ nghĩa được xét.
- **Exploitability:** khả năng biến đường đi thành hành vi có tác động bảo mật trong bối cảnh cụ thể; đòi hỏi phân tích rộng hơn tính khả thi về mặt cú pháp.

## 3. Bắt đầu từ CFG: đi được theo cạnh chưa chắc chạy được

**Đồ thị luồng điều khiển** (*Control-Flow Graph, CFG*) biểu diễn các *basic block* và cạnh chuyển điều khiển. Người kiểm chứng xác định đường đi từ **entry** tới **sink/đoạn lỗi nghi ngờ**, sau đó ghi điều kiện tại mỗi cạnh.

Ví dụ Java giản lược:

```java
void process(int quantity) {
    if (quantity > 100) {
        if (quantity < 0) {
            chargeCustomer(quantity); // Vị trí nghi ngờ
        }
    }
}
```

CFG có cạnh đến `chargeCustomer` nếu chọn nhánh đúng ở cả hai câu `if`:

```mermaid
flowchart TD
    A([Entry]) --> B{"quantity > 100?"}
    B -- "Sai" --> X([Exit])
    B -- "Đúng" --> C{"quantity < 0?"}
    C -- "Sai" --> X
    C -- "Đúng" --> D["chargeCustomer(quantity)"]
    D --> X
```

Đường đi trên đồ thị có điều kiện:

```text
quantity > 100
AND
quantity < 0
```

Đối với `quantity` là kiểu `int` Java, hai điều kiện **mâu thuẫn**. Không có giá trị nào làm cả hai đúng. Một phép phân tích chỉ quan tâm các cạnh CFG có thể báo vị trí này là *reachable* về cấu trúc; phân tích **path-sensitive** hoặc người review có thể chứng minh nhánh không khả thi và đánh giá lại cảnh báo.

Không phải mọi mâu thuẫn đều dễ thấy. Chúng có thể liên quan kiểu nullable, các hàm biến đổi dữ liệu, điều kiện giữa nhiều biến, dữ liệu trong cơ sở dữ liệu, phép toán số nguyên tràn hoặc một giả định chỉ đúng trên một môi trường.

### 3.1. Cách tự dựng *path condition*

1. Xác định điểm vào: HTTP handler, worker, scheduler, command-line entry hoặc callback.
2. Tìm mọi nhánh trên đường tới vị trí bị báo: `if`, `switch`, các điều kiện vòng lặp, `return`, `throw`.
3. Ghi rõ cạnh đúng/sai của từng nhánh. Nếu chọn cạnh sai của `if (x > 5)` thì điều kiện là `x <= 5` theo miền giá trị thích hợp.
4. Ghi giả định từ kiểu và hợp đồng: `x` có thể `null` không, dữ liệu có được parse/normalize trước đó không, một enum có thể có những giá trị nào?
5. Xem có tồn tại tập đầu vào/trạng thái thỏa **đồng thời** các điều kiện không.
6. Kiểm tra đường đi có cần event hoặc trạng thái do hệ thống tạo ra mà người dùng bên ngoài không điều khiển được không.

**Không được bỏ qua ngữ nghĩa ngôn ngữ.** Chẳng hạn điều kiện trong JavaScript có ép kiểu, Java có phân biệt `int` và `Integer`, và phép cộng số nguyên có thể tràn; một kết luận “bất khả thi” dựa trên số thực toán học có thể sai nếu chương trình dùng số nguyên với ngữ nghĩa khác.

## 4. Kiểm tra điểm chặn: nhánh từ chối có thật sự kết thúc không?

Một nguồn cảnh báo quan trọng là **guard được viết nhưng không ngăn thao tác nhạy cảm**. Xét ví dụ API Spring trả đơn hàng; các đối tượng `repository` và `principal` được giả định đã được cung cấp đúng cách:

```java
public ResponseEntity<?> getOrder(long orderId, UserPrincipal principal) {
    if (principal == null) {
        return ResponseEntity.status(401).build();
    }

    Order order = repository.findById(orderId).orElse(null);
    if (order == null) {
        return ResponseEntity.notFound().build();
    }

    if (!order.getOwnerId().equals(principal.getId())) {
        auditService.recordDenied(principal.getId(), orderId);
    }

    return ResponseEntity.ok(order);  // Cần kiểm tra tính khả thi
}
```

Đường đi có thể xảy ra:

1. Có `principal` hợp lệ.
2. `orderId` tồn tại.
3. `order.ownerId` **khác** `principal.id`.
4. Code ghi nhận `recordDenied(...)` nhưng **không `return` hoặc `throw`**.
5. Luồng điều khiển đi tiếp tới `ResponseEntity.ok(order)`.

Với giả định `recordDenied` chỉ ghi audit và trả về bình thường, người dùng đăng nhập có thể nhận đơn của người khác. Đây là một giả thuyết **Broken Object Level Authorization (BOLA/IDOR)** có điều kiện rõ. Nếu `recordDenied` luôn ném ngoại lệ trên nhánh này, kết luận phải đổi sau khi review implementation; không đoán dựa vào tên hàm.

```mermaid
flowchart TD
    A([Entry]) --> B{"principal != null?"}
    B -- "Không" --> R1["401 + return"]
    B -- "Có" --> C["repository.findById(orderId)"]
    C --> D{"Tìm thấy order?"}
    D -- "Không" --> R2["404 + return"]
    D -- "Có" --> E{"Khác chủ sở hữu?"}
    E -- "Có" --> F["auditService.recordDenied(...)"]
    E -- "Không" --> G["200 + trả order"]
    F --> G
    R1 --> X([Exit])
    R2 --> X
    G --> X
```

Sửa bằng cách kết thúc rõ ràng trên nhánh không có quyền:

```java
if (!order.getOwnerId().equals(principal.getId())) {
    auditService.recordDenied(principal.getId(), orderId);
    return ResponseEntity.status(403).build();
}

return ResponseEntity.ok(order);
```

Hệ thống có thể chọn `404` thay cho `403` để không tiết lộ sự tồn tại tài nguyên, tùy hợp đồng API. Kiểm tra quyền cũng phải xét admin, tenant hoặc quyền ủy quyền nếu nghiệp vụ cho phép; bài học chỉ dùng chính sách **chủ sở hữu duy nhất** để minh họa.

### 4.1. Dominator có giúp chứng minh một bước kiểm tra không bị bỏ qua?

Một đỉnh `A` **dominate** đỉnh `B` trong CFG khi mọi đường từ entry đến `B` đều qua `A`. Nếu vị trí kiểm tra nằm trên mọi đường đến sink, đó là dấu hiệu tốt nhưng **chưa đủ** chứng minh chặn đúng:

- Câu `if` có thể kiểm tra sai điều kiện.
- Nhánh từ chối có thể ghi log rồi tiếp tục.
- Giá trị đã xác minh có thể **khác** giá trị được sử dụng sau đó.
- Có một entry point khác không đi qua middleware tương tự.

Khi kiểm tra truy cập, cần xác minh cả **sự hiện diện**, **tính đúng**, **thứ tự** và **hành vi khi thất bại** của guard.

## 5. Cảnh báo source–sink: đường dữ liệu và đường điều khiển phải cùng khả thi

SAST có thể nêu một đường dữ liệu từ request đến API truy vấn cơ sở dữ liệu, nhưng kiểm tra đường đi cần xét cả điều kiện được chạy. Ví dụ:

```java
public List<Map<String, Object>> search(
        String accountId, boolean experimentalMode) {

    if (!experimentalMode) {
        return jdbcTemplate.queryForList(
            "SELECT id FROM accounts WHERE id = ?",
            accountId
        );
    }

    String sql = "SELECT id FROM accounts WHERE id = '" + accountId + "'";
    return jdbcTemplate.queryForList(sql); // Đường có rủi ro
}
```

Có hai vấn đề phải phân biệt:

- **Dữ liệu có thể ảnh hưởng cú pháp SQL:** ở nhánh thử nghiệm, `accountId` được nối trực tiếp vào chuỗi SQL; đó là cách xây query cần sửa bằng tham số hóa.
- **Đường đi có được kích hoạt:** nhánh này yêu cầu `experimentalMode == true`. Nếu tham số này được cấp bởi feature flag, cấu hình hoặc route mà người gọi không kiểm soát được, cần xác minh môi trường nào bật nhánh.

Ngay cả khi feature flag hiện tắt trong production, code có vấn đề vẫn đáng sửa hoặc loại bỏ, vì cấu hình có thể đổi, bản triển khai khác có thể bật, và cảnh báo có thể còn tác động tại staging hoặc luồng nội bộ. **Không gắn nhãn false positive chỉ vì một flag đang tắt**, nếu chưa xác định rõ mục tiêu, phiên bản, phạm vi và cơ chế kiểm soát việc bật lại.

### 5.1. Ta phải kiểm tra *source*, *sink* và cách xử lý trung gian

| Câu hỏi | Ví dụ | Ý nghĩa |
|---|---|---|
| `source` ở đâu? | `@RequestParam accountId`, `req.getParameter("id")` | Dữ liệu có do người gọi kiểm soát không? |
| Dữ liệu có đi tới sink không? | Truyền qua controller → service → repository | Xem alias, lời gọi và giá trị trả về |
| Có **sanitizer** đúng sink không? | `PreparedStatement`, `JdbcTemplate` args, JPA `setParameter` | Tách giá trị khỏi cú pháp SQL |
| Sanitizer có trên mọi đường không? | Một nhánh bind, nhánh còn lại concat | Không được kết luận an toàn chung |
| Sink có nhận đúng biến đang theo dõi không? | Validate `idA` nhưng thực thi với `idB` | Tránh nhầm giá trị |
| Điều kiện nhánh có đồng thời thỏa được không? | Flag, role, status, kiểu dữ liệu | Xác định feasibility |
| Hành vi có vượt quyền không? | Query trả tài nguyên tenant khác | Injection và authorization là hai loại lỗi khác nhau |

Sửa đường injection bằng cách dùng câu lệnh cố định và bind giá trị. Điều này **không tự động sửa lỗi phân quyền**; cần kiểm tra người gọi có quyền đọc thông tin `accountId` đã chọn hay không.

## 6. Đọc luồng liên thủ tục trong ứng dụng Java/Spring

Một cảnh báo SAST có thể bắt đầu từ `@RequestParam` ở controller, đi qua service, rồi tới repository. Ví dụ mô phỏng:

```java
@RestController
@RequestMapping("/api/accounts")
class AccountController {
    private final AccountService service;

    AccountController(AccountService service) {
        this.service = service;
    }

    @GetMapping("/search")
    List<Map<String, Object>> search(@RequestParam String id) {
        return service.lookup(id);
    }
}

@Service
class AccountService {
    private final AccountRepository repository;

    AccountService(AccountRepository repository) {
        this.repository = repository;
    }

    List<Map<String, Object>> lookup(String id) {
        return repository.findByIdUnsafe(id);
    }
}

@Repository
class AccountRepository {
    private final JdbcTemplate jdbc;

    AccountRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    List<Map<String, Object>> findByIdUnsafe(String id) {
        String sql = "SELECT id FROM accounts WHERE id = '" + id + "'";
        return jdbc.queryForList(sql);
    }
}
```

Một đường gọi tiềm năng là:

```text
HTTP GET /api/accounts/search?id=...
  → AccountController.search(id)
  → AccountService.lookup(id)
  → AccountRepository.findByIdUnsafe(id)
  → JdbcTemplate.queryForList(sql)
```

Để kết luận **đường này có thể xảy ra**, người kiểm chứng cần xem:

1. **Endpoint có được đăng ký** trong phiên bản build đang xem không? Bean controller có khởi tạo và profile có bật không?
2. **Route có bị ràng buộc** bởi Spring Security filter chain, `@PreAuthorize` hoặc cơ chế khác không?
3. **Đầu vào `id`** có tới repository mà không bị thay bằng giá trị khác, hoặc bị trả lỗi trước đó không?
4. `JdbcTemplate.queryForList(sql)` có nhận chuỗi đã chứa phần input hay một câu lệnh cố định với tham số?
5. Người có quyền nào có thể gửi request? Quyền gọi endpoint không đồng nghĩa quyền đọc mọi bản ghi.

Một **call graph** tĩnh có thể nối controller với service/repository. Tuy nhiên nó có thể không biết đầy đủ về bean wiring, dynamic proxy, AOP, annotation-driven security hoặc cấu hình triển khai. **Data flow** cũng cần nhận diện việc chuyển giá trị `id` qua từng tham số. Đọc tên hàm `findByIdUnsafe` không phải bằng chứng; phải đọc việc thực thi.

## 7. Path condition và suy luận ràng buộc

Đối với đường đi phức tạp, có thể biểu diễn điều kiện bằng biểu thức logic. Ví dụ:

```java
boolean canReview(String role, boolean enabled, int amount) {
    if (!enabled) return false;
    if ("AUDITOR".equals(role) && amount > 1000) {
        return true;
    }
    return false;
}
```

Điều kiện để trả `true` là:

```text
enabled == true
AND role == "AUDITOR"
AND amount > 1000
```

Giá trị minh họa `enabled=true`, `role="AUDITOR"`, `amount=1200` làm đường đi **khả thi về mặt logic**. Nhưng việc một HTTP user có thể trở thành `AUDITOR` không thể suy ra chỉ từ hàm này. Nó còn phụ thuộc cách gán role, xác thực và nguồn `amount`.

### 7.1. Phân tích tượng trưng và công cụ giải điều kiện

**Symbolic execution** có thể đại diện một số input bằng biến tượng trưng, tích lũy điều kiện nhánh rồi hỏi **solver** (ví dụ SMT solver) xem điều kiện có nghiệm không. Nếu vô nghiệm theo mô hình, đường đi bị loại. Nếu có nghiệm, solver có thể gợi ý một bộ giá trị phù hợp với điều kiện đã mô hình hóa.

Tuy nhiên, điều đó **không đồng nghĩa công cụ đã chứng minh khai thác được**. Giới hạn thường thấy:

- Phương thức thư viện, database, hệ điều hành và framework có thể chỉ được mô hình gần đúng.
- Vòng lặp, đệ quy và trạng thái lớn tạo nhiều đường đi (*path explosion*).
- Giá trị từ mạng, cache, đồng hồ hoặc service ngoài có thể không được mô hình chính xác.
- Solver có nghiệm theo biểu thức, nhưng quy tắc nghiệp vụ và cấu hình runtime có thể khiến nghiệm không tạo ra request hợp lệ.
- Timeout hoặc kết quả `unknown` không phải chứng minh đường đi an toàn.

Trong thực hành kiểm chứng SAST, không bắt buộc chạy symbolic execution chuyên dụng. Chỉ cần **ghi path condition một cách có kỷ luật**, tìm mâu thuẫn rõ ràng và chuyển phần chưa biết thành kiểm chứng có phạm vi là đã giảm đáng kể việc đánh giá sai.

### 7.2. Phân biệt các dạng giới hạn

| Khái niệm | Ví dụ | Rủi ro khi diễn giải |
|---|---|---|
| **Path-insensitive** | Gộp dữ liệu của hai nhánh trước sink | Có thể báo đường đi không có trong một lần chạy thật |
| **Path-sensitive** | Giữ điều kiện của từng nhánh | Có thể chính xác hơn nhưng tốn tài nguyên |
| **Context-insensitive** | Trộn nhiều lần gọi cùng một hàm với các đối số khác nhau | Có thể đưa taint từ cuộc gọi A sang cuộc gọi B |
| **Context-sensitive** | Phân biệt một số ngữ cảnh gọi | Chi phí phân tích cao hơn; vẫn có giới hạn |
| **Flow-insensitive** | Không phân biệt thứ tự gán giá trị | Có thể báo giá trị cũ tồn tại ở nơi đã bị ghi đè |
| **Flow-sensitive** | Xét trạng thái trước/sau câu lệnh | Hữu ích cho nhánh validate, gán và chuẩn hóa |

Không phải phiên bản Semgrep hay CodeQL nào cũng có cùng mức phân tích cho mọi ngôn ngữ, thư viện và loại truy vấn. Khi triage, ghi rõ **phép phân tích đang giả định điều gì** thay vì suy ra năng lực từ tên sản phẩm.

## 8. Ngoại lệ, vòng lặp, callback và bất đồng bộ

### 8.1. `return`, `throw` và ngoại lệ

Một nhánh `throw new AccessDeniedException(...)` có thể chặn luồng bình thường tới sink. Nhưng cần xem ngoại lệ có bị bắt và xử lý như thế nào. Ví dụ:

```java
try {
    securityService.assertAllowed(user, order);
} catch (AccessDeniedException e) {
    auditService.recordDenied(user.getId(), order.getId());
    // Thiếu throw/return: tiếp tục xuống dưới.
}

return ResponseEntity.ok(order);
```

Một reviewer chỉ nhìn tên `assertAllowed` có thể cho rằng đã bảo vệ tài nguyên, nhưng handler bắt ngoại lệ và **không dừng**. Tương tự, `finally`, resource cleanup và handler lỗi có thể bổ sung các cạnh CFG mà phép phân tích chỉ theo luồng bình thường không xét hết.

### 8.2. Vòng lặp và trạng thái

```java
for (Order order : orders) {
    if (!permissionService.mayRead(user, order)) {
        continue;
    }
    exportService.write(order);
}
```

Trong mỗi lần lặp, thao tác `write(order)` theo luồng thường chỉ chạy khi phép kiểm `mayRead` trả true. Để đánh giá an toàn, cần xác minh danh sách `orders` lấy từ đâu, `mayRead` có kiểm tra đúng tenant/chủ sở hữu không, và có đường xuất dữ liệu **ngoài vòng lặp** hay không. Một vòng lặp cũng có thể có 0 lần chạy; không được khẳng định sink chắc chắn được thực thi chỉ vì nó nằm trong body.

### 8.3. Queue, callback, job theo lịch

Một hàm không được controller nào gọi trực tiếp vẫn có thể chạy từ:

- Consumer của message queue.
- Cron/scheduled job.
- Event listener hoặc callback do thư viện kích hoạt.
- Reflection, dependency injection, AOP hoặc plugin runtime.

Vì vậy, kết luận “không reachable do không thấy lời gọi trực tiếp” thường quá vội. Hãy tìm **entry point thực** của hệ thống đang kiểm tra và xác nhận cách đăng ký job/handler. Nếu SAST không mô hình được callback hoặc phản xạ, nó cũng có thể **bỏ sót lỗi thật**.

### 8.4. Đường đi phụ thuộc nhiều request

Một request có thể **lưu giá trị không tin cậy** vào database, request khác đọc lại rồi đưa vào sink. Đây là ví dụ luồng dữ liệu nhiều giai đoạn (*second-order vulnerability*). Không nên tự coi dữ liệu đọc từ database là đáng tin hoặc kết luận đường đi bất khả thi chỉ vì một request duy nhất chưa đưa input tới sink. Cần kiểm tra **trạng thái trước–sau** và nguồn gốc của dữ liệu lưu trữ.

## 9. Điều kiện môi trường và quyền truy cập ảnh hưởng thế nào?

**Tính khả thi luôn gắn với phạm vi cụ thể**: commit, artifact build, môi trường, cấu hình, phiên bản framework, quyền truy cập, dữ liệu và trạng thái tính năng.

| Phụ thuộc | Ví dụ | Cách xác minh |
|---|---|---|
| **Profile/feature flag** | `@Profile("dev")` hoặc flag bật route đặc biệt | Kiểm tra config đã deploy, cách đổi flag và các môi trường liên quan |
| **Spring Security filter chain** | Endpoint yêu cầu login/role | Review matcher, annotation và ca test có/không có quyền |
| **Bean wiring/conditional bean** | Có hai implementation của repository | Xác nhận implementation được inject trong artifact đang chạy |
| **Database state** | Nhánh chỉ chạy khi có order ở trạng thái `PAID` | Dùng fixture tổng hợp tạo điều kiện cần thiết |
| **Network/egress** | Service được phép gọi host nội bộ | Xác minh route, DNS, chính sách mạng, không suy ra từ source |
| **Config động và secrets** | Key hoặc cờ do secret manager cấp | Xác nhận quyền/chính sách không làm lộ giá trị bí mật |
| **Role và tenant** | Chỉ admin tenant A có thể gọi chức năng | Dùng tài khoản thử nhiều role và tenant |
| **Phiên bản triển khai** | Code trên branch chưa được deploy | Đối chiếu commit SHA, image digest và cấu hình đã deploy |

Một phát hiện có thể **không kích hoạt được ở production hiện tại** nhưng vẫn là nợ bảo mật đáng sửa. Đối với một ngoại lệ tạm thời, cần ghi rõ tại sao nhánh không kích hoạt được, những điều kiện nào có thể làm thay đổi kết luận và thời điểm đánh giá lại.

**Đừng dùng HTTP status để suy luận một cách máy móc.** Ví dụ `403` có thể do reverse proxy từ chối trước khi request đến ứng dụng, trong khi một đường đi nguy hiểm trong ứng dụng vẫn tồn tại nếu proxy bị cấu hình lại hoặc có entry point khác. Kết luận phải ghi phạm vi kiểm thử thực tế.

## 10. Phân biệt đường đi không khả thi, false positive và không đủ bằng chứng

Một cảnh báo **false positive** là phát hiện không đúng với vấn đề mà rule khẳng định trong phạm vi phân tích đã định. Nhưng **một lần không tái hiện được** không đủ để đóng nó.

| Phát hiện | Khả năng kết luận | Bằng chứng cần ghi |
|---|---|---|
| Hai nhánh đòi `int x > 100` và `x < 0` cùng lúc | **Đường không khả thi** theo kiểu/điều kiện đã kiểm tra | Đoạn code, biểu thức mâu thuẫn, kiểu `int` và phạm vi |
| Có kiểm tra role nhưng nhánh từ chối chỉ ghi log | **Nguy cơ thật** nếu sink vẫn chạy và quyền thiếu | CFG, ngữ nghĩa hàm log, test role khác nhau |
| Query xây bằng SQL cố định với bind parameter | Có thể là **false positive** của rule injection quá rộng | Chuỗi query, API driver/provider, giá trị được bind |
| Route không được deploy ở một môi trường | **Không áp dụng ở môi trường đó**, chưa chắc false positive toàn dự án | Artifact/config, version, các môi trường và đường bật |
| Test trả `403` nhưng không có tài khoản admin hoặc không seed đủ dữ liệu | **Chưa đủ bằng chứng** | Giới hạn role/test data; ca test còn thiếu |
| ZAP không khám phá endpoint đăng nhập | **Không có coverage** cho endpoint đó | Scope/context, authentication, URL discovery |
| Công cụ SAST timeout hoặc không build module | **BLOCKED/INCOMPLETE** | Log scan, module bị bỏ qua, hành động khắc phục |
| Taint path qua helper không hiểu rõ | **NEEDS_REVIEW** | Source/sink, implementation helper, assumption và thử nghiệm bổ sung |

Không cần ép mọi cảnh báo vào hai nhãn “lỗi thật/lỗi giả”. Các trạng thái trung gian giúp giữ rõ ràng **khoảng trống bằng chứng** và tránh bỏ sót lỗi vì quá sớm đóng cảnh báo.

## 11. Dùng Semgrep để tìm đường đáng rà soát và hiểu giới hạn của kết quả

**Semgrep** có thể so khớp mẫu AST và, với cấu hình phù hợp, phân tích taint. Rule đơn giản sau tìm vị trí dùng `JdbcTemplate.queryForList(...)` với một đối số:

```yaml
rules:
  - id: java-review-single-arg-jdbc-query
    languages: [java]
    severity: WARNING
    message: Xem câu SQL có chứa dữ liệu không tin cậy hay không.
    pattern: $JDBC.queryForList($SQL)
```

Khi lưu trong `rules/java-query-review.yml`, chạy:

```bash
semgrep scan --config rules/java-query-review.yml --json \
  --output semgrep-review.json .
```

Đây là **rule rà soát** một dạng lời gọi, không phải bộ kiểm tra SQL Injection hoàn chỉnh. Nó có thể khớp lời gọi dùng câu SQL hằng và có thể bỏ sót overload khác, alias hoặc wrapper. Để kiểm chứng một cảnh báo, phải quay về code, xem `$SQL` được xây ra sao, những nhánh nào dẫn tới lệnh và input nào thực sự kiểm soát dữ liệu.

### 11.1. Cấu hình taint chỉ là giả thuyết khi model chưa đầy đủ

Ví dụ rule khái niệm về nguồn HTTP dẫn tới việc thực thi query:

```yaml
rules:
  - id: java-request-to-query-review
    languages: [java]
    mode: taint
    severity: ERROR
    message: Kiểm tra đầu vào HTTP có đi vào chuỗi truy vấn động không.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: $JDBC.queryForList($SQL)
```

Rule minh họa **chưa bao quát** nguồn `@RequestParam`, mọi API JDBC/JPA hoặc những cách query được tạo bên trong helper. Nó cũng không tự biết giá trị đã được bind như thế nào, không chứng minh đường đi khả thi trên mọi nhánh hoặc một lỗ hổng khai thác được. Trong thực hành, cần mở rộng model theo framework, có **test cases dương tính/âm tính**, pin phiên bản rule và ghi giới hạn khi báo cáo.

### 11.2. Quy trình đọc kết quả Semgrep

1. Đọc `rule ID`, file, dòng, message và phiên bản config.
2. Phân biệt **khớp pattern** với **data-flow path** thật sự được cung cấp.
3. Xác định method được gọi thuộc API nào, overload nào và thư viện nào.
4. Truy ngược các nhánh từ sink về entry; ghi `return`, `throw`, guard, flag và kiểu dữ liệu.
5. Xem có tồn tại input/trạng thái thỏa các nhánh không; nếu chưa biết, ghi vấn đề chưa xác minh.
6. Đề xuất ca kiểm tra runtime cụ thể nếu lỗ hổng phụ thuộc cấu hình hoặc dữ liệu; không dùng kết quả “không tái hiện” không đủ coverage để tự động suppress rule.

## 12. Đọc đường đi CodeQL và kiểm tra từng bước

**CodeQL** có thể biểu diễn quan hệ cú pháp/ngữ nghĩa và cung cấp *path query* cho một số loại phân tích data flow, giúp reviewer theo đường source–sink qua các hàm. Nhưng một đường đi trong kết quả CodeQL là **kết quả theo mô hình đã định nghĩa**; không phải nhật ký thực thi của một request thật.

Quy trình kiểm tra một cảnh báo CodeQL:

```text
Alert (file, rule/query, commit)
  → Source (request, event, external input)
  → Step 1 / Step 2 / ... (argument, assignment, return, field)
  → Guard / sanitizer / conditional branch
  → Sink (SQL, command execution, sensitive response)
  → Path condition + framework/config assumptions
  → Test hoặc bằng chứng khả thi / bất khả thi
  → Kết luận triage và regression test
```

Đặt câu hỏi ở **mỗi bước**:

- Tham số được truyền có đúng là giá trị lấy từ source hay một hằng khác?
- Có hàm mã hóa/validation nào được model? Hàm đó thực sự làm dữ liệu an toàn cho sink cụ thể không?
- Khi có hai lần gọi cùng một helper, công cụ có trộn dữ liệu từ hai **ngữ cảnh gọi** khác nhau không?
- Có điều kiện nhánh loại trừ đường đang báo?
- Query/model đã hiểu proxy, annotation, dependency injection hoặc thư viện đặc thù chưa?
- Code đang xem có đúng **commit** mà báo cáo phân tích và bản staging sử dụng không?

Trong CI, ghi phiên bản CodeQL CLI/action, query pack, database extraction, ngôn ngữ và scope. Nếu module không được trích xuất hoặc framework thiếu model, **không có alert không chứng minh đường đi không tồn tại**.

## 13. Xác minh bằng test động mà không đánh đồng DAST với SAST

**DAST** quan sát ứng dụng đang chạy. Nó có thể giúp xác nhận một số hành vi do đường đi tĩnh gợi ý, nhưng **một lượt ZAP Baseline không đảm bảo có đủ account, session, input và trạng thái để kích hoạt mọi nhánh**.

### 13.1. Chọn fixture tối thiểu để phân biệt nhánh

Với ví dụ trả đơn hàng:

| Fixture | Vai trò | Kết quả dự kiến |
|---|---|---|
| `customer-a` sở hữu `order-a` | Chủ tài nguyên | Có thể đọc `order-a` theo hợp đồng |
| `customer-b` sở hữu `order-b` | Chủ tài nguyên khác | `customer-a` không được đọc `order-b` |
| Khách chưa đăng nhập | Không có principal | Bị từ chối bởi xác thực |
| `admin-test` nếu nghiệp vụ có admin | Role đặc biệt | Chỉ được phép theo chính sách rõ ràng |
| Đơn không tồn tại | Không có bản ghi | Trả `404` hoặc response được định nghĩa |

Mọi tài khoản, đơn hàng và token phải thuộc **môi trường staging được phép, dữ liệu tổng hợp**, không sao chép khách hàng thật. Test phải xác định **phiên bản artifact, cấu hình quyền và giá trị fixture**.

### 13.2. Kịch bản Gherkin kiểm chứng đường BOLA

```gherkin
Feature: Không đi qua nhánh trả đơn hàng trái quyền

  Scenario: Khách A đọc đơn của mình
    Given tài khoản A đã đăng nhập và sở hữu orderA
    When A gọi GET /api/orders/orderA
    Then API trả dữ liệu được phép của orderA

  Scenario: Khách A truy cập đơn B
    Given tài khoản B sở hữu orderB
    And tài khoản A không có quyền đọc orderB
    When A gọi GET /api/orders/orderB
    Then API từ chối theo hợp đồng quyền truy cập
    And response không chứa dữ liệu riêng của orderB
    And dữ liệu orderB không thay đổi

  Scenario: Không có principal
    Given request chưa được xác thực
    When request gọi GET /api/orders/orderA
    Then API từ chối truy cập
```

Khi chạy thật, phải chọn **mã trạng thái cụ thể theo hợp đồng** (thường `401` cho thiếu xác thực, `403` hoặc `404` theo chính sách không có quyền), kiểm tra body và ảnh hưởng tới trạng thái dữ liệu. Một test chỉ khẳng định `status != 200` là quá yếu nếu service có thể trả dữ liệu trong log hoặc thực hiện side effect trước khi trả lỗi.

### 13.3. Integration test dạng pseudocode

```python
# Pseudocode: client và fixtures do dự án thử nghiệm cung cấp.
def test_user_cannot_read_foreign_order(client, fixtures):
    token_a = fixtures.token_for("customer-a")
    order_b = fixtures.order_for("customer-b")
    before = fixtures.snapshot(order_b.id)

    response = client.get(
        f"/api/orders/{order_b.id}",
        headers={"Authorization": f"Bearer {token_a}"}
    )

    assert response.status_code == 403  # Ví dụ hợp đồng API của dự án
    assert order_b.private_marker not in response.text
    assert fixtures.snapshot(order_b.id) == before
```

Để tăng độ tin cậy, test nên lưu request ID, trạng thái DB trước/sau và log đã làm sạch. Nếu nhận `403` từ proxy chứ handler không chạy, test chứng minh đường không được kích hoạt qua **đường truy cập đó**, chứ không phủ nhận mọi đường khác có thể tới handler.

### 13.4. ZAP nên dùng ở đâu?

**OWASP ZAP** hỗ trợ khám phá và kiểm tra HTTP trên ứng dụng được triển khai. Dùng trong phạm vi được phép, có tài khoản thử và môi trường reset được; **active scan** có thể tạo tải hoặc thay đổi trạng thái nên cần phê duyệt. Với cảnh báo liên quan quyền sở hữu tài nguyên, kiểm thử API có ma trận user/role là bổ sung bắt buộc nếu scan tự động không mô hình được chính sách. Không nên đóng cảnh báo SAST chỉ vì ZAP không báo finding.

## 14. Chuẩn ghi nhận bằng chứng và quyết định triage

Một quyết định có thể kiểm chứng cần có **điều kiện, phạm vi và dữ liệu hỗ trợ**, không chỉ nhãn kết quả:

| Trường | Nội dung nên ghi |
|---|---|
| `finding_id` | ID alert Semgrep/CodeQL và rule/query |
| `commit/build` | Commit SHA, artifact/image và cấu hình môi trường |
| `entry_point` | HTTP route, job, event hoặc callback có thể gọi vào |
| `source_to_sink` | Source, các bước truyền giá trị, sink và API thực tế |
| `path_condition` | Điều kiện nhánh, kiểu dữ liệu, flag, role, trạng thái dữ liệu |
| `assumptions` | Mô hình framework, library, runtime, điểm chưa chắc chắn |
| `test_evidence` | Ca test, fixture, request/response đã redact, log và trạng thái trước/sau |
| `decision` | `CONFIRMED`, `FALSE_POSITIVE`, `NEEDS_REVIEW`, `BLOCKED` hoặc trạng thái nội bộ đã định |
| `action` | Bản vá, regression test, người xử lý, ngoại lệ có hạn và ngày xem lại |

### 14.1. Mẫu báo cáo ngắn

```text
Finding: SAST-ORDER-017
Rule: possible-missing-object-authorization
Commit: <commit-sha>
Entry: GET /api/orders/{id}
Sink: trả về đối tượng Order
Path condition:
  principal != null
  order != null
  principal.id != order.ownerId
  auditDenied(...) returns normally
Observed:
  Staging build <id>; customer-a gọi order-b
  Response: <documented status + sanitized evidence>
Conclusion:
  CONFIRMED / FALSE_POSITIVE / NEEDS_REVIEW / BLOCKED
Next action:
  <fix + test owner + reviewer + due date>
```

Thông tin `<...>` ở mẫu trên là placeholder, không phải dữ liệu thật. **Không đưa cookie, token, mật khẩu, PII hoặc payload nhạy cảm** vào báo cáo không được kiểm soát quyền.

### 14.2. Đóng false positive thế nào?

Chỉ đóng khi đã xác minh **không tồn tại đường đi mà rule giả định trong phạm vi được xét**, hoặc điều kiện của rule không áp dụng vì có cơ chế xử lý đã được chứng minh. Ví dụ về bằng chứng mạnh:

- Điều kiện nhánh mâu thuẫn đối với kiểu đã xác nhận, có phân tích code thể hiện rõ.
- Sink dùng truy vấn hằng và bind giá trị; rule nhận nhầm mọi lời gọi `queryForList` thành injection.
- Đường gọi được công cụ gắn nhầm do một alias/implementation không thể được chọn trong artifact đã kiểm tra, có dữ liệu cấu hình và test xác nhận.

Nếu chỉ biết một flag hiện tắt hoặc thiếu ca test, dùng **NEEDS_REVIEW** / trạng thái “không áp dụng ở môi trường đang xét” và ghi thời điểm xem lại. Mọi suppression phải **hẹp theo rule/vị trí** và kèm owner, lý do, bằng chứng, ngày hết hạn; không tắt rule toàn repository.

## 15. Đưa kiểm chứng đường đi vào CI/CD

Để phát hiện sớm nhưng không khóa phát hành vì cảnh báo chưa được hiểu, cần phân tầng pipeline:

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["Semgrep và unit tests"]
    B --> C["Triage phát hiện mới theo đường đi"]
    C --> D{"Có lỗi mức chặn đã xác minh?"}
    D -- "Có" --> E["Sửa nguyên nhân và thêm regression test"]
    E --> A
    D -- "Không" --> F["CodeQL/phân tích sâu theo chính sách"]
    F --> G["Deploy staging với fixtures tổng hợp"]
    G --> H["API authorization tests và DAST có phạm vi"]
    H --> I{"Đủ bằng chứng theo security criteria?"}
    I -- "Không" --> J["NEEDS_REVIEW hoặc BLOCKED và xử lý"]
    J --> C
    I -- "Có" --> K["Đánh giá/phê duyệt phát hành"]
```

| Giai đoạn | Phép kiểm | Gate và kết quả |
|---|---|---|
| **PR** | Semgrep và test các nhánh guard mới/chỉnh sửa | Tạo cảnh báo có ID, không đánh đồng `0 alerts` với an toàn |
| **Phân tích sâu** | CodeQL, truy vấn source–sink, review call graph/CFG | Ghi path condition, model và phần thiếu coverage |
| **Staging** | Integration test có role/tenant/state tổng hợp | Phải chạy các ca bắt buộc; đối chiếu body và trạng thái dữ liệu |
| **DAST** | ZAP và HTTP/API test trong phạm vi cho phép | Lưu response/traces đã che secret, giới hạn scan và host |
| **Release gate** | Tổng hợp phát hiện và bằng chứng retest | Chặn lỗ hổng đã xác minh theo chính sách; `BLOCKED` không phải `PASS` |
| **Theo lịch** | Review false positives, ngoại lệ và branch ít chạy | Có owner, hạn xử lý và kế hoạch kiểm tra lại |

Một *baseline* cho code cũ giúp phân biệt **phát hiện mới** với nợ tồn tại, nhưng không miễn trừ rủi ro cao từ trước. Khi tăng độ phủ hoặc nâng rule/query pack, số lượng alert có thể đổi vì **cách phát hiện thay đổi**, không có nghĩa code đột ngột kém an toàn hơn.

**Phạm vi phải tái hiện được:** lưu commit SHA, phiên bản Java/Spring, tool/rule version, module đã quét, kiểu build, bản staging, account test, fixture, giả định cấu hình và danh sách phép kiểm bị bỏ qua. Một job SAST lỗi, timeout hoặc không trích xuất được module phải là **INCOMPLETE/BLOCKED**, không được quy đổi thành `PASS`.

## 16. Bài thực hành: phân tích ba đường đi và đưa kết luận

Xem ba đoạn mã giả định sau; không cần chạy trên hệ thống thật.

### 16.1. Đoạn A — điều kiện không thể cùng đúng

```java
void inspect(int score) {
    if (score >= 90) {
        if (score < 0) {
            writeSensitiveReport(score);
        }
    }
}
```

**Câu hỏi:** vị trí `writeSensitiveReport` có reachable theo CFG không? Path condition là gì? Với kiểu `int` Java, đường đi có thể xảy ra không?

### 16.2. Đoạn B — guard không chặn

```java
ResponseEntity<?> download(UserPrincipal principal, Document document) {
    if (!document.ownerId().equals(principal.id())) {
        audit.recordDenied(principal.id(), document.id());
    }
    return ResponseEntity.ok(document.contents());
}
```

**Câu hỏi:** giả sử `principal`/`document` không null và `audit.recordDenied` trả về bình thường, điều kiện nào dẫn tới tài liệu được trả cho người không phải chủ? Hãy sửa code và thiết kế ca test với hai user tổng hợp.

### 16.3. Đoạn C — dữ liệu tới SQL nhưng phải xem nhánh

```java
List<Map<String, Object>> query(String id, boolean useLegacy) {
    if (useLegacy) {
        String sql = "SELECT id FROM accounts WHERE id = '" + id + "'";
        return jdbc.queryForList(sql);
    }
    return jdbc.queryForList(
        "SELECT id FROM accounts WHERE id = ?", id);
}
```

**Câu hỏi:** nhánh nào có nguy cơ SQL Injection? Điều kiện `useLegacy` có thể được tạo từ đâu? Nếu config production đang tắt `useLegacy` thì nên kết luận gì, và bản sửa ổn định nhất là gì?

### 16.4. Hướng giải

1. **A:** CFG có các cạnh tới lời gọi, nhưng path condition `score >= 90 AND score < 0` vô nghiệm đối với `int`; vị trí không khả thi theo đoạn mã đã cho.
2. **B:** khi `document.ownerId != principal.id`, nhánh ghi audit không dừng, rồi trả `document.contents()`. Sửa bằng `return` hoặc `throw` trên nhánh từ chối và test tài khoản A không tải được tài liệu B; đồng thời xác nhận thực tế của audit helper.
3. **C:** nhánh `useLegacy=true` nối input vào SQL, còn nhánh còn lại dùng placeholder. Tính khả thi của nhánh cũ phụ thuộc nguồn flag và môi trường, nhưng nên **loại bỏ nhánh không an toàn hoặc tham số hóa cả hai nhánh**; việc flag tắt trên một môi trường không đủ để gọi cảnh báo là sai trên toàn sản phẩm.

Kết quả tốt phải ghi **đoạn mã, ràng buộc nhánh, giả định, bằng chứng và giới hạn**; không chỉ trả lời “true/false”.

## 17. Checklist kiểm chứng một cảnh báo SAST

- [ ] Xác định sink hoặc đoạn mã bị báo, loại tác động và source nếu có.
- [ ] Tìm **entry point thực**: controller, job, callback, consumer hoặc task.
- [ ] Dựng các nhánh CFG liên quan và liệt kê `return`, `throw`, `catch`, vòng lặp.
- [ ] Ghi **path condition**, kiểu dữ liệu và những giả định về giá trị/trạng thái.
- [ ] Kiểm tra guard có **thực thi trên mọi đường cần bảo vệ** và có thật sự dừng luồng khi thất bại.
- [ ] Với data flow, kiểm tra truyền giá trị qua hàm, biến, field, sanitizer và sink.
- [ ] Xem cấu hình Spring Security, bean/profile, feature flag và artifact đang deploy.
- [ ] Không bỏ sót entry point gián tiếp qua callback, queue, scheduler, reflection hoặc request sau.
- [ ] Tạo tài khoản/dữ liệu thử đủ để kích hoạt nhánh nghi ngờ trên staging được phép.
- [ ] Test cả hành vi **được phép**, **bị từ chối**, body/secret và thay đổi dữ liệu trước/sau.
- [ ] Phân biệt **đường không khả thi đã chứng minh** với **không tái hiện do thiếu coverage**.
- [ ] Ghi trạng thái triage, bằng chứng, chủ sở hữu, bản sửa, regression test và lần quét lại.
- [ ] Chặn những vấn đề thuộc security gate đã xác minh; không gắn `PASS` cho job lỗi hoặc `BLOCKED`.

## 18. Tổng kết

**Kiểm tra đường đi đến đoạn mã có lỗi có thể xảy ra hay không** là quá trình kiểm chứng nhiều lớp: có đường đi trên **CFG**, các điều kiện nhánh có **nghiệm**, entry point có thể **được kích hoạt** trong cấu hình đang xét, và hành vi cuối cùng có **tác động bảo mật** hay không. Một cảnh báo SAST là điểm bắt đầu tốt nhưng chưa đủ để khẳng định lỗi; ngược lại, một lần DAST không tái hiện không chứng minh mã an toàn.

Trong **DEVSECOPS_SAST_DAST**, hãy dùng **Semgrep/CodeQL** để chỉ ra mẫu mã, source–sink và đường cần xem xét; dùng suy luận điều kiện, review framework và **integration test/ZAP trên staging** để xác minh hành vi. Kết luận phải gắn với giả định, phiên bản, dữ liệu thử, bằng chứng và khoảng trống còn lại. Cách làm này giúp giảm cảnh báo sai, tránh bỏ sót những đường nguy hiểm và chuyển kết quả kiểm tra thành **quyết định có thể truy vết trong CI/CD**.
