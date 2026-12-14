# Lỗi chỉ xuất hiện ở một cấu hình hoặc một môi trường

## Mục tiêu học tập

Một phương thức Java có thể chạy bình thường trong máy lập trình viên nhưng phát sinh lỗi ở CI, staging hoặc production. Nguyên nhân không nhất thiết là mã nguồn thay đổi: **cấu hình, dữ liệu đầu vào, classpath, JDK, hệ điều hành, vùng thời gian, thứ tự chạy luồng và những phụ thuộc bên ngoài** có thể làm đường lỗi trở nên khả thi ở một môi trường nhưng không ở môi trường khác.

Trong chương **Cảnh báo sai và bỏ sót** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, bài này giải thích cách phân tích tĩnh mã nguồn/bytecode nhìn nhận những điều kiện đó, vì sao một cảnh báo có thể bị đánh giá nhầm là *false positive*, vì sao một môi trường quét “sạch” vẫn có thể bỏ sót lỗi ở môi trường khác, và cách kiểm chứng trước khi đưa công cụ vào IDE, build và CI.

Sau bài học, bạn có thể:

1. Phân biệt **lỗi phụ thuộc môi trường** với **false positive** và **false negative**.
2. Viết điều kiện gây lỗi dưới dạng kết hợp **đường đi mã nguồn, cấu hình và điều kiện runtime**.
3. Lần theo lỗi có điều kiện ở Java: biến môi trường, feature flag, implementation được nạp động, classpath, JDK và hệ điều hành.
4. Kiểm tra xem analyzer đã **bao phủ tập môi trường được hỗ trợ** hay chỉ phân tích một cấu hình cố định.
5. Xây ma trận thử nghiệm tối thiểu, dùng test có thể tái hiện đường lỗi và xác định giới hạn của phép kiểm chứng.
6. Lập báo cáo triage có bằng chứng để sửa, giữ cảnh báo, bổ sung mô hình hoặc suppress đúng phạm vi.

## 1. “Máy tôi chạy tốt” không chứng minh mọi môi trường đều an toàn

Giả sử cùng một commit được chạy trên hai hệ thống:

| Thành phần | Máy local | Môi trường production |
| --- | --- | --- |
| Commit mã Java | Giống nhau | Giống nhau |
| `STAGE` | `local` | `prod` |
| `REGION` | Không đặt | Không đặt do lỗi triển khai |
| Đường xử lý | Dùng giá trị dự phòng cho local | Đi qua nhánh yêu cầu cấu hình |
| Kết quả | Chạy bình thường | Có thể ném `NullPointerException` |

Chỉ từ việc local chạy thành công, ta **không thể** kết luận đường production cũng an toàn. Tương tự, một finding tĩnh liên quan trường hợp `REGION` vắng mặt **không phải false positive chỉ vì người phát triển chưa từng thấy exception trên máy mình**.

Để nói chính xác, cần định nghĩa tập môi trường mà sản phẩm cam kết hỗ trợ:

```text
E_supported = {các tổ hợp môi trường và cấu hình được hỗ trợ}
I(e)        = tập đầu vào có thể xuất hiện trong môi trường e
Error(e, i) = chương trình gặp thuộc tính lỗi với môi trường e, đầu vào i

Có lỗi trong phạm vi cam kết nếu:
    tồn tại e ∈ E_supported, i ∈ I(e) sao cho Error(e, i)
```

Một lần chạy không lỗi chỉ cho ta một quan sát về **một** cặp `(e, i)`, không chứng minh mệnh đề an toàn với **mọi** cặp còn lại.

### 1.1. Phân biệt bốn phát biểu

| Phát biểu | Điều có thể rút ra |
| --- | --- |
| “Local không có exception.” | Không quan sát được exception với lần chạy local đã thử |
| “CI không in cảnh báo.” | Báo cáo CI đang xem không có finding được hiển thị; chưa biết scope/rule/hoàn tất |
| “Cảnh báo chỉ xuất hiện khi bật cờ X.” | Có điều kiện môi trường cần kiểm tra; chưa tự kết luận đúng/sai |
| “Đã chứng minh không có đường lỗi trên mọi môi trường được hỗ trợ.” | Cần bằng chứng bao phủ, hợp đồng và mô hình phù hợp cho toàn phạm vi cam kết |

**Lỗi chỉ có thể xảy ra ở production vẫn là lỗi thật** nếu production là môi trường được hỗ trợ và có đường khả thi thỏa điều kiện gây lỗi.

## 2. Một mô hình chung cho cảnh báo phụ thuộc môi trường

Một trạng thái phân tích giản lược có thể viết:

```text
State = (pc, store, heap, pathCondition, environmentAssumptions)

pc                     : vị trí trên CFG
store / heap           : giá trị local, field, array và alias
pathCondition          : các guard đã chọn trên đường đi
environmentAssumptions : cấu hình, đích gọi, classpath, JDK, OS, input contracts ...
```

Tại sink, chẳng hạn `100 / divisor`, analyzer cần hỏi:

```text
PathCondition
  ∧ EnvironmentConstraints
  ∧ (divisor == 0)

SAT?   => Có nghiệm trong mô hình; phải kiểm tra tính khả thi thực.
UNSAT? => Không có nghiệm trong mô hình; cần xem giả định có đúng không.
UNKNOWN / timeout? => Chưa đủ cơ sở để kết luận.
```

Ví dụ công cụ giả định `FAST_MODE=false` thì nhánh chia cho 0 trong `FAST_MODE=true` không được xét. Đây **không tự động là lỗi thuật toán** nếu nhiệm vụ chỉ kiểm tra cấu hình local. Nhưng kết quả ấy **không được mở rộng** thành kết luận rằng bản production với `FAST_MODE=true` cũng an toàn.

### 2.1. Những nguồn biến thiên thường bị bỏ qua

| Nhóm | Ví dụ | Vì sao thay đổi đường thực thi? |
| --- | --- | --- |
| **Feature flag** | `FAST_MODE`, `ENFORCE_AUTH` | Mở/đóng nhánh tính toán hoặc kiểm tra |
| **Biến môi trường / cấu hình** | `REGION`, database URL, secret | Có/không có giá trị, mặc định khác, parser khác |
| **Build profile** | debug/release, main/test, module được chọn | Class và rule có thể khác nhau |
| **Dependency / plugin** | JAR hoặc implementation ServiceLoader khác | Lời gọi động đến code khác |
| **JDK / bytecode target** | API, compiler flags, charset mặc định | Thay đổi API khả dụng hoặc ngữ nghĩa phụ thuộc platform |
| **OS / hệ tệp** | Đường dẫn, chữ hoa/chữ thường, quyền file | File có tồn tại hay truy cập được không |
| **Locale / timezone** | `tr-TR`, `UTC`, `America/Los_Angeles` | Kết quả định dạng, so sánh, ngày giờ khác |
| **Concurrency** | Số luồng, lịch scheduler, tải hệ thống | Interleaving hiếm có thể xuất hiện |
| **Dịch vụ ngoài** | Database schema, HTTP response, network timeout | Exception, dữ liệu và trạng thái khác |

Đặc biệt, một feature flag trong chương trình **không bảo đảm** toàn bộ mã của nhánh bị tắt sẽ không được analyzer xem. Analyzer có thể xem cả hai nhánh, chỉ một nhánh, hoặc giả định cờ là hằng, tùy chế độ và cấu hình.

## 3. Ví dụ chính: cấu hình khiến cùng một phương thức có hoặc không có NPE

Xét một ứng dụng đọc tên vùng triển khai. Nhà phát triển cho phép môi trường `local` dùng tên vùng dự phòng `vn`, còn các môi trường khác phải cấu hình `REGION`.

### 3.1. Phiên bản có lỗi

```java
import java.util.Map;

public final class RegionConfiguration {
    private RegionConfiguration() {}

    public static int unsafeRegionLength(Map<String, String> settings) {
        String stage = settings.getOrDefault("STAGE", "prod");
        String region = settings.get("REGION");

        if ("local".equals(stage) && region == null) {
            region = "vn";
        }

        return region.length();
    }
}
```

Ví dụ giả định tham số `settings` khác null. Nếu caller truyền `null`, lỗi có thể xảy ra sớm hơn tại `settings.getOrDefault`; không nên nhầm điều kiện đó với lỗi đang khảo sát.

Kết quả khi truyền các map cụ thể:

| `settings` | `stage` thực tế | `region` sau guard | Kết quả |
| --- | --- | --- | --- |
| `Map.of("STAGE","local")` | local | `"vn"` | Trả 2 |
| `Map.of("STAGE","prod","REGION","us")` | prod | `"us"` | Trả 2 |
| `Map.of("STAGE","prod")` | prod | `null` | **NPE** tại `region.length()` |
| `Map.of()` | prod (mặc định) | `null` | **NPE** |
| `Map.of("STAGE","staging","REGION","eu")` | staging | `"eu"` | Trả 2 |

`Map.of` là API Java 9+ và không cho phép value null; **thiếu key** là cách tạo kết quả `settings.get("REGION")==null` trong các trường hợp trên. Một số triển khai `Map` khác có thể chứa mapping tới `null`; phương thức hiện tại không phân biệt hai trường hợp.

### 3.2. Lần theo CFG và điều kiện gây NPE

```mermaid
flowchart TD
    E(["Entry: settings khác null"]) --> S["stage = settings.getOrDefault(STAGE, prod)"]
    S --> R["region = settings.get(REGION)"]
    R --> C{"stage == local && region == null?"}
    C -- "true" --> F["region = vn"]
    C -- "false" --> K["Giữ region ban đầu"]
    F --> D["region.length()"]
    K --> D
    D --> X{"region == null?"}
    X -- "yes" --> N["NullPointerException"]
    X -- "no" --> O["Trả độ dài vùng"]
```

Nút `region == null?` cuối là câu hỏi **dùng trong phân tích**, không phải một lệnh `if` có trong mã. Đường NPE đòi hỏi `region` vẫn null sau guard. Với `region` ban đầu null:

```text
Guard = (stage == "local") ∧ (region == null)

Nếu stage == "local":
    region ban đầu null  -> guard true -> region := "vn" -> NON_NULL

Nếu stage != "local":
    region ban đầu null  -> guard false -> giữ NULL
    sink region.length() -> NPE
```

Điều kiện lỗi trên đường bình thường từ map khác null có thể viết:

```text
PC_error =
    (settings != null)
    ∧ (stage != "local")
    ∧ (settings.get("REGION") == null)
```

Có một witness rõ ràng:

```java
RegionConfiguration.unsafeRegionLength(Map.of("STAGE", "prod"));
// Ném NullPointerException.
```

**Đây là lỗi thật phụ thuộc cấu hình, không phải false positive** trong tập triển khai có cho phép `STAGE=prod` và thiếu `REGION`.

### 3.3. Vì sao local có thể không thấy lỗi?

Nếu local luôn đặt `STAGE=local`, đường gán giá trị dự phòng được thực thi mỗi khi thiếu `REGION`. Lúc đó, các test chạy **chỉ với cấu hình local** chưa kiểm tra nhánh còn lại.

Mặt khác, nếu production có một bước khởi động đã **bảo đảm `REGION` khác null và không rỗng** trước khi gọi phương thức, công cụ quét `unsafeRegionLength` **tách khỏi caller** có thể báo possible NPE dù các lời gọi production thực sự tuân thủ tiền điều kiện. Nhưng chỉ được đánh giá là false positive trong phạm vi đã chứng minh khi:

1. Mọi đường production đi qua bước validation đó.
2. Giá trị cấu hình được dùng đúng bản đã validation, không thay đổi giữa check và use.
3. Không có entry point, test harness, callback hay luồng khác gọi bỏ qua hợp đồng.
4. Analyzer thực sự báo dựa trên đường `REGION` thiếu trong khi đường đó bị hợp đồng sản phẩm loại bỏ.

Không nên viện cớ “CI của chúng tôi luôn đặt biến ấy” mà chưa kiểm tra cấu hình deployment và biến thể môi trường còn được hỗ trợ.

## 4. Sửa lỗi bằng hợp đồng và validation rõ ràng

Yêu cầu nghiệp vụ của ví dụ:

- `local` được phép thiếu `REGION` và dùng mặc định `vn`.
- Môi trường khác **bắt buộc** có `REGION` khác null, không blank.
- Cấu hình không hợp lệ phải thất bại **có kiểm soát và với thông báo rõ ràng**, không NPE ngẫu nhiên tại sink.

```java
import java.util.Map;
import java.util.Objects;

public final class SafeRegionConfiguration {
    private SafeRegionConfiguration() {}

    public static int regionLength(Map<String, String> settings) {
        Objects.requireNonNull(settings, "settings");

        String stage = settings.getOrDefault("STAGE", "prod");
        String region = settings.get("REGION");

        if ("local".equals(stage)
                && (region == null || region.isBlank())) {
            region = "vn";
        }
        if (region == null || region.isBlank()) {
            throw new IllegalStateException(
                    "REGION is required for stage " + stage);
        }
        return region.length();
    }
}
```

`String.isBlank()` yêu cầu Java 11+. Phiên bản trên không **bịa ra** một vùng production mặc định: nó từ chối cấu hình thiếu theo chính sách đã đặt.

Giữa hai cách sửa thường có khác biệt quan trọng:

| Cách xử lý | Ưu điểm | Rủi ro nếu dùng sai |
| --- | --- | --- |
| Mặc định `"vn"` trong mọi môi trường | Tránh NPE và giảm cấu hình | Có thể âm thầm định tuyến sai khách hàng/dữ liệu |
| Từ chối cấu hình không hợp lệ ở môi trường không local | Phát hiện vấn đề cấu hình sớm | Deployment sẽ thất bại nếu chưa chuẩn bị cấu hình |
| Tin tiền điều kiện `REGION != null` từ caller | Giữ method nhỏ | Cần bảo đảm và kiểm chứng mọi caller/đường vào |

**Sửa một cảnh báo không đồng nghĩa chỉ làm cho exception biến mất.** Với cấu hình nghiệp vụ, giá trị mặc định sai có thể còn nguy hiểm hơn một lỗi khởi động được báo rõ ràng.

## 5. Feature flag mở một đường chia cho 0 chỉ ở cấu hình nhất định

Xét một hàm dùng đường tính toán nhanh nếu bật `FAST_MODE`:

```java
import java.util.Map;

public final class FastModeCalculator {
    private FastModeCalculator() {}

    public static int compute(Map<String, String> settings, int input) {
        boolean fast = Boolean.parseBoolean(
                settings.getOrDefault("FAST_MODE", "false"));
        int divisor = fast ? input : 1;
        return 100 / divisor;
    }
}
```

Kết quả:

| `FAST_MODE` | `input` | `divisor` | Kết quả |
| --- | ---: | ---: | --- |
| Không có key (mặc định false) | 0 | 1 | 100 |
| `"false"` | 0 | 1 | 100 |
| `"true"` | 2 | 2 | 50 |
| `"true"` | 0 | 0 | **ArithmeticException** |
| `"TRUE"` | 0 | 0 | **ArithmeticException** |
| `"not-a-boolean"` | 0 | 1 | 100 vì parseBoolean trả false |

`Boolean.parseBoolean` chỉ trả true khi chuỗi bằng `"true"` không phân biệt hoa/thường; giá trị khác, kể cả `null`, được diễn giải thành false. Đây là hành vi thư viện Java cần hiểu khi phân tích cấu hình.

### 5.1. Ràng buộc đường lỗi

Đặt `F` là kết quả parse cấu hình, `I` là `input`:

```text
divisor = (F ? I : 1)

PC_error = F ∧ (I == 0)

Witness:
    FAST_MODE = "true"
    input = 0
```

Khi analyzer giả định `FAST_MODE=false`, `PC_error` trở thành bất khả thi **trong cấu hình đó**. Nhưng nếu release cho phép `FAST_MODE=true`, tập môi trường cần xét rộng hơn. Bỏ nhánh true do chỉ cấu hình local có thể tạo **khoảng trống bao phủ**, không phải bằng chứng không có lỗi.

### 5.2. Một cách sửa tôn trọng hai chế độ

Nếu hợp đồng cho phép giá trị 0 và muốn trả kết quả vắng mặt thay vì chia cho 0:

```java
import java.util.Map;
import java.util.OptionalInt;

public final class SafeFastModeCalculator {
    private SafeFastModeCalculator() {}

    public static OptionalInt compute(
            Map<String, String> settings, int input) {
        boolean fast = Boolean.parseBoolean(
                settings.getOrDefault("FAST_MODE", "false"));
        int divisor = fast ? input : 1;

        if (divisor == 0) {
            return OptionalInt.empty();
        }
        return OptionalInt.of(100 / divisor);
    }
}
```

Việc đổi return type từ `int` sang `OptionalInt` là một **quyết định API có tác động tới caller**, không phải bản vá tự động phù hợp cho mọi dự án. Nếu hợp đồng yêu cầu input dương, có thể ném `IllegalArgumentException` sớm và giữ return type `int`; nếu 0 có ý nghĩa nghiệp vụ khác, cần xử lý riêng.

### 5.3. Feature flag bảo mật còn nguy hiểm hơn

Đặt cờ bật kiểm tra quyền:

```java
import java.util.Map;

static boolean authorize(Map<String, String> settings, boolean hasToken) {
    boolean enforce = Boolean.parseBoolean(
            settings.getOrDefault("ENFORCE_AUTH", "false"));
    return !enforce || hasToken;
}
```

Nếu cấu hình `ENFORCE_AUTH` **bị thiếu hoặc viết sai**, `enforce` thành false, và một yêu cầu không token có thể được chấp nhận. Đây là một kiểu **fail-open** của cấu hình. Nếu hệ thống kỳ vọng production luôn kiểm tra token, cần validation khởi động, mặc định fail-closed và kiểm soát ai được thay đổi cấu hình.

Không được kết luận rằng mọi nơi dùng `Boolean.parseBoolean` đều có lỗ hổng: điều đó phụ thuộc **ý nghĩa bảo mật của cờ** và tập giá trị hợp lệ. Nhưng khi rule bảo mật hoặc reviewer đánh giá, trạng thái “cấu hình thiếu” phải là một nhánh được xem xét, không chỉ thử `"true"` và `"false"`.

## 6. Phân biệt false positive, false negative và lỗi có điều kiện

Một cảnh báo có thể phân loại đúng **chỉ sau khi chốt phạm vi**: loại lỗi, tập môi trường/đầu vào, giả định và khả năng phân tích.

| Tình huống | Phân loại chính xác hơn | Lý do |
| --- | --- | --- |
| Rule cảnh báo NPE của `unsafeRegionLength` và production có thể thiếu `REGION` | **True positive** | Có đường gây NPE thực trong phạm vi hỗ trợ |
| Rule cảnh báo, nhưng mọi entry point được hỗ trợ đã chứng minh `REGION` khác null và không có đường khác | **Có thể là false positive** trong phạm vi đã chứng minh | Đường nghi vấn không khả thi nếu hợp đồng thật sự được duy trì |
| Quét cố định `FAST_MODE=false` không báo lỗi, nhưng release hỗ trợ true và `input=0` | **Thiếu bao phủ cấu hình**; có thể thành false negative nếu tuyên bố quét bao phủ mọi cấu hình | Đường lỗi nằm ngoài cấu hình được quét |
| Tool báo `UNKNOWN` vì không biết giá trị flag | **Chưa kết luận** | Không chứng minh được lỗi cũng không chứng minh được an toàn |
| Rule bị tắt, module không được quét hoặc CI chỉ hiển thị issue mới | **Không có kết luận từ lần quét đó** | Không thể dùng “0 findings” làm bằng chứng |

**False positive/false negative luôn gắn với một thuộc tính và phạm vi kỳ vọng.** Đừng gọi mọi cảnh báo chưa tái hiện được là false positive; cũng đừng gán nhãn false negative cho một công cụ được giao chỉ kiểm tra một cấu hình và đã báo rõ giới hạn đó.

### 6.1. Khi nào một lỗi ở môi trường khác là *counterexample*?

Một phản ví dụ đủ mạnh thường gồm:

```text
Code revision:
Runtime/JDK:
OS/architecture:
Relevant config:
Entry point:
Input values:
Branch path:
Sink and observed failure:
Dependency/model assumptions:
```

Ví dụ cho `FastModeCalculator.compute`:

```text
Code: phương thức compute(Map, int) như trên
Relevant config: FAST_MODE="true"
Input: input=0
Branch: fast=true -> divisor=input
Sink: 100 / divisor, divisor=0
Failure: ArithmeticException
```

Đây là witness về lỗi số học của mã. Nó không phụ thuộc vào tên nhà cung cấp CI; điều thiết yếu là **các điều kiện cần để đi qua nhánh**.

## 7. Môi trường có thể thay đổi **implementation** mà analyzer nhìn thấy

Không chỉ giá trị cấu hình thay đổi; **lớp được nạp khi chạy** cũng có thể khác giữa local và production.

### 7.1. Ví dụ qua interface và dependency injection

```java
interface NamePolicy {
    String normalize(String value);
}

final class FallbackNamePolicy implements NamePolicy {
    @Override
    public String normalize(String value) {
        return value == null ? "unknown" : value;
    }
}

final class PassThroughNamePolicy implements NamePolicy {
    @Override
    public String normalize(String value) {
        return value;
    }
}

public final class PolicyConsumer {
    private PolicyConsumer() {}

    public static int normalizedLength(NamePolicy policy, String name) {
        return policy.normalize(name).length();
    }
}
```

Với `name=null`:

| Implementation thực | `normalize(null)` | Kết quả |
| --- | --- | --- |
| `FallbackNamePolicy` | `"unknown"` | Trả 7 |
| `PassThroughNamePolicy` | `null` | **NPE** tại `.length()` |

Nếu môi trường local chỉ nạp `FallbackNamePolicy`, developer có thể chưa thấy NPE. Nếu deployment dùng `PassThroughNamePolicy`, đường lỗi là khả thi.

Các cơ chế có thể tạo khác biệt:

- Dependency injection chọn bean theo profile.
- `ServiceLoader` tìm provider trong JAR hiện diện ở một môi trường.
- Reflection hoặc cấu hình tên class chỉ có trên production.
- Phiên bản dependency chứa implementation khác.
- Build shading hoặc packaging đưa vào/loại bớt JAR.

### 7.2. Hệ quả với call graph và summary liên phương thức

Analyzer dựa trên call graph phải xác định các đích gọi khả thi của `policy.normalize`. Nếu chỉ mô hình hóa implementation an toàn, nó có thể bỏ sót NPE khi deployment nạp implementation còn lại.

Ngược lại, nếu chương trình production được cấu hình **chắc chắn chỉ nạp `FallbackNamePolicy`**, nhưng analyzer đưa cả `PassThroughNamePolicy` vào call graph, cảnh báo có thể là false positive **đối với phạm vi production đã chứng minh**.

**Tập các implementation khả thi phải được xác định theo artifact, classpath và cấu hình triển khai**, không chỉ theo tên interface trong source.

### 7.3. Phân tích source và bytecode khác nhau thế nào?

Một analyzer trên mã nguồn có thể đọc các class trong repository nhưng **không nhìn thấy** những class chỉ tồn tại trong JAR được nạp lúc runtime. Một analyzer bytecode có thể đọc artifact đóng gói nhưng vẫn **không chắc dự đoán đúng reflection hoặc plugin động**.

Classpath cho **phân giải kiểu** không nhất thiết đồng nghĩa mọi class trên classpath là **analysis target**. Khi kiểm tra kết quả, xác minh cả **đích phân tích**, **auxiliary classpath** và **đích gọi động**.

## 8. Khác biệt do JDK, hệ điều hành, locale và timezone

Một số vấn đề không được mô tả chỉ bằng feature flag.

### 8.1. `Locale`: đổi chữ hoa/thường không luôn có cùng kết quả

```java
import java.util.Locale;

static String keyUsingDefaultLocale(String key) {
    return key.toLowerCase(); // Phụ thuộc default Locale của JVM.
}

static String keyIndependentOfUserLocale(String key) {
    return key.toLowerCase(Locale.ROOT);
}
```

Ví dụ ký tự `I` trong cách chuyển chữ thường của tiếng Thổ Nhĩ Kỳ có thể khác cách chuyển trong môi trường tiếng Anh. Vì thế một phép chuẩn hóa key kỹ thuật dùng `toLowerCase()` không tham số có thể chạy khác khi default locale đổi.

Để kiểm thử mà **không đổi global default locale của toàn bộ JVM**, hãy truyền locale tường minh:

```java
static String lowerWithLocale(String key, Locale locale) {
    return key.toLowerCase(locale);
}
```

Điều cần chọn đúng theo nghiệp vụ: `Locale.ROOT` phù hợp cho nhiều định danh kỹ thuật không phụ thuộc ngôn ngữ, nhưng không phải lựa chọn thay thế cho quy tắc ngôn ngữ tự nhiên dành cho người dùng cuối.

### 8.2. `ZoneId`: cùng một instant có thể thuộc hai ngày khác nhau

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

static LocalDate dateAt(Instant instant, ZoneId zone) {
    return instant.atZone(zone).toLocalDate();
}
```

Với `Instant.parse("2026-01-01T00:30:00Z")`:

- Trong `UTC`: ngày địa phương là **2026-01-01**.
- Trong `America/Los_Angeles`: ngày địa phương là **2025-12-31**.

Do đó, code dựa vào `LocalDate.now()` mà không xác định zone/clock có thể xử lý deadline hoặc chu kỳ hóa đơn khác nhau giữa máy và server. Với tác vụ nhạy về ngày giờ, nên truyền `Clock` hoặc `ZoneId` rõ ràng và viết test ở ranh giới ngày.

### 8.3. Charset mặc định và dữ liệu file

`new String(byte[])` sử dụng **default charset** của JVM, có thể phụ thuộc phiên bản/cấu hình runtime. Kể từ JDK 18, charset mặc định thường là UTF-8 theo JEP 400, nhưng có những ngoại lệ/cấu hình tương thích; không được khái quát rằng mọi JDK và mọi môi trường luôn có cùng charset.

```java
import java.nio.charset.StandardCharsets;

static String decodeUtf8(byte[] bytes) {
    return new String(bytes, StandardCharsets.UTF_8);
}
```

Chỉ định charset làm hợp đồng giải mã rõ ràng hơn. Nếu hệ thống nhận nhiều charset thật, cần nhận dạng/metadata hợp lệ thay vì mặc định UTF-8 cho tất cả dữ liệu.

### 8.4. OS và hệ tệp

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;

static String loadConfig(Path path) throws IOException {
    return Files.readString(path);
}
```

`Files.readString(Path)` dùng UTF-8 trong JDK hỗ trợ API này (Java 11+), không dùng default charset tùy ý. Tuy nhiên thao tác vẫn phụ thuộc hệ tệp:

- File có được triển khai vào đúng đường dẫn không?
- Quyền đọc của account service có cho phép không?
- Hệ tệp có phân biệt chữ hoa/thường với tên file không?
- Path có phù hợp OS, mount point và sandbox/container không?
- Ký tự và encoding của **tên path**, symlink hay file ngoài phạm vi có khác không?

Một cảnh báo “file may not exist” không thể bị bác bỏ chỉ vì đường dẫn ấy tồn tại trên máy local; phải kiểm tra điều kiện vận hành thực.

## 9. Lỗi phụ thuộc tải và lịch chạy: concurrency

Khác với feature flag, một **data race** có thể tồn tại trên cả hai môi trường nhưng **chỉ dễ tái hiện ở môi trường nhiều luồng hoặc tải cao**. Vì vậy, mô tả “lỗi chỉ có trên production” có thể là cách nói thiếu chính xác: bug có thể khả thi ở local, chỉ là lịch chạy gây lỗi hiếm gặp.

```java
public final class UnsafeCounter {
    private int count;

    public void increment() {
        count++; // Đọc - cộng - ghi không nguyên tử.
    }

    public int get() {
        return count;
    }
}
```

Hai thread có thể cùng đọc `count=0` rồi cùng ghi `count=1`. Nếu mỗi thread gọi `increment` một lần, kỳ vọng về mặt nghiệp vụ thường là 2, nhưng phép cập nhật có thể bị mất (*lost update*).

**Không gọi đây là một lỗi “chỉ có ở CPU nhiều lõi”.** Vấn đề là thiếu quan hệ đồng bộ đủ mạnh giữa các truy cập xung đột; môi trường chỉ tác động đến **xác suất xuất hiện lịch chạy**.

Một cách sửa nếu chỉ cần bộ đếm đơn:

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    public int incrementAndGet() {
        return count.incrementAndGet();
    }

    public int get() {
        return count.get();
    }
}
```

`AtomicInteger` có thao tác tăng nguyên tử nhưng vẫn có thể wraparound `int`; nếu miền nghiệp vụ không cho phép overflow, phải thiết kế thêm chính sách.

### 9.1. Analyzer cần biết những gì?

- Object có thể bị **chia sẻ giữa các thread** không?
- Field nào bị đọc/ghi và các truy cập có thể xung đột không?
- Có dùng cùng monitor, `Lock` hoặc atomic APIs phù hợp không?
- Có ràng buộc **happens-before** nào bảo vệ tính hiển thị không?
- Công cụ có hỗ trợ phân tích concurrency hay chỉ xét luồng tuần tự?

Nếu tool không mô hình hóa concurrency, kết quả “safe” trong giả định tuần tự **không thể suy rộng** thành thread-safe. Nếu tool cảnh báo nhưng object được chứng minh **thread-confined**, đây có thể là false positive do phân tích escape/alias quá thô.

## 10. Lỗi phụ thuộc dịch vụ ngoài và trạng thái triển khai

Trong ứng dụng Java, kết quả phân tích còn chịu ảnh hưởng từ môi trường mà mã tương tác:

| Tình huống | Nhánh gây lỗi | Dạng rủi ro |
| --- | --- | --- |
| Database schema khác version | Query đọc cột chưa tồn tại | SQL exception, sai hợp đồng |
| HTTP service trả body null/thiếu field | Caller dereference field thiếu | NPE/validation lỗi |
| Secret chưa được cấp cho pod | Factory nhận chuỗi null | Lỗi khởi động, fallback không an toàn |
| Feature flag được đổi khi runtime | Guard và thao tác thấy giá trị khác nhau | Check-then-act, xử lý không nhất quán |
| Đĩa đầy hoặc quyền file thay đổi | Ghi file/cấu hình thất bại | IOException hoặc dữ liệu không được lưu |
| Endpoint trả quá chậm | Timeout, retry, circuit breaker đổi nhánh | Lỗi tài nguyên, lặp tác vụ, thất bại |

Không phải mọi vấn đề này đều có thể được một rule tĩnh chứng minh: analyzer có thể không biết trạng thái database, mạng hay provider runtime. Khi đánh giá báo cáo:

1. Xác định lời gọi nào **phụ thuộc môi trường**.
2. Xem tool có **library summary** hoặc hợp đồng cho lời gọi đó không.
3. Kiểm tra đường ngoại lệ và giá trị trả về có được mô hình hóa không.
4. Xem giả định có đúng cho **mọi triển khai được hỗ trợ** không.
5. Nếu không, ghi **UNKNOWN/incomplete**, không xem kết quả sạch là chứng minh an toàn.

### 10.1. Bảo mật: cấu hình cũng là một phần của threat model

Một bộ quét taint có thể tìm thấy đường từ HTTP input tới SQL sink **chỉ khi** mô hình source/sink và implementation của truy vấn có trong phạm vi. Nếu production dùng một plugin truy vấn khác hoặc cờ bảo vệ bị tắt, chỉ quét cấu hình local an toàn là chưa đủ.

Đừng dựa vào “production không bao giờ bật cờ đó” nếu cờ có thể được thay trong runtime mà không có policy, kiểm toán hoặc validation ngăn trạng thái không an toàn.

## 11. Xác minh một cảnh báo: ghi rõ cấu hình và đường đi

Một workflow triage thực tế cho warning phụ thuộc môi trường:

1. **Ghi đúng thuộc tính lỗi.** Null dereference, division by zero, leak, race, authorization bypass, SQL injection hay invalid state?
2. **Ghi nơi phát hiện.** Rule ID, source/bytecode location, commit, analyzer version, JDK và classpath.
3. **Phân tách dữ liệu chương trình và môi trường.** Biến cục bộ/field nào đến từ input; giá trị nào đến từ config, feature flag, file, service hoặc scheduler?
4. **Lập điều kiện đường đi.** Viết `PC` qua các guard, `switch`, `return`, ngoại lệ và method calls tới sink.
5. **Liệt kê giả định của công cụ.** Cờ đang được coi cố định hay bất định? Callee/plugin nào có trong call graph? Mô hình thư viện/OS có gì?
6. **Xác định tập môi trường được hỗ trợ.** Local/staging/prod, release profile, JDK, operating systems, feature combinations, dependency versions.
7. **Kiểm tra tính khả thi.** Có cặp `(môi trường, input)` hợp lệ làm `PC ∧ Violation` thỏa không?
8. **Tái hiện có kiểm soát.** Dùng config injection, fixture, container/matrix hoặc mock external service; tránh thử bằng cách tắt cơ chế bảo mật thật ở production.
9. **Phân loại theo phạm vi chứng minh.** True positive, false positive trong phạm vi đã chứng minh, incomplete/unknown, hay rule không áp dụng?
10. **Sửa và kiểm thử hồi quy.** Sửa guard, validation, mô hình API hoặc cấu hình; bổ sung một ca ở môi trường gây lỗi và một ca ở môi trường bình thường.
11. **Kiểm tra lại CI và raw report.** Đảm bảo rule chạy, class là target và finding không chỉ biến mất do suppression, filter hoặc hết ngân sách.
12. **Lưu chứng cứ.** Ghi rõ biến môi trường liên quan, không sao chép secret hoặc token thật vào báo cáo.

### 11.1. Mẫu phiếu triage

```text
Finding:
Rule ID and property:
Code revision:
Source / bytecode target:
JDK / OS / dependency profile:
Relevant configuration (redacted):
Entry point and input:
Branch/path condition:
Sink and violation condition:
Analyzer assumptions:
Supported environments considered:
Concrete witness or counterproof:
Raw finding / suppression / run status:
Decision and fix:
Regression tests / CI coverage:
```

Ví dụ nhận định đúng phạm vi:

```text
Issue: NPE tại RegionConfiguration.unsafeRegionLength
Witness: STAGE=prod, REGION absent
Conclusion: true positive nếu deployment cho phép trạng thái đó.
Action: validation của REGION và kiểm tra startup/deploy.
```

Đối với một warning chưa có witness, không kết luận false positive trước khi đánh giá mô hình, khả năng thiếu dữ liệu môi trường và các nhánh chưa được thử.

## 12. Kiểm thử cấu hình bằng Java và JUnit 5

Để kiểm thử dễ tái hiện, các ví dụ ở trên **nhận `Map<String,String>` làm tham số** thay vì gọi `System.getenv` trực tiếp. Cách này giúp mỗi ca test kiểm soát chính xác config mà không sửa biến môi trường của tiến trình đang chạy.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import java.util.OptionalInt;
import org.junit.jupiter.api.Test;

class EnvironmentDependentBugTest {
    @Test
    void localFallbackHidesMissingRegion() {
        assertEquals(2, RegionConfiguration.unsafeRegionLength(
                Map.of("STAGE", "local")));
    }

    @Test
    void productionMissingRegionHasRealNullPath() {
        assertThrows(NullPointerException.class,
                () -> RegionConfiguration.unsafeRegionLength(
                        Map.of("STAGE", "prod")));
    }

    @Test
    void safeVersionRejectsMisconfigurationExplicitly() {
        assertEquals(2, SafeRegionConfiguration.regionLength(
                Map.of("STAGE", "local")));
        assertThrows(IllegalStateException.class,
                () -> SafeRegionConfiguration.regionLength(
                        Map.of("STAGE", "prod")));
    }

    @Test
    void fastModeFlagChangesDivisionPath() {
        assertEquals(100, FastModeCalculator.compute(Map.of(), 0));
        assertThrows(ArithmeticException.class,
                () -> FastModeCalculator.compute(
                        Map.of("FAST_MODE", "true"), 0));
    }

    @Test
    void explicitSafeFastModeHandlesZero() {
        assertEquals(OptionalInt.empty(),
                SafeFastModeCalculator.compute(
                        Map.of("FAST_MODE", "true"), 0));
        assertEquals(OptionalInt.of(100),
                SafeFastModeCalculator.compute(Map.of(), 0));
    }

    @Test
    void runtimeImplementationChangesNullness() {
        assertEquals(7, PolicyConsumer.normalizedLength(
                new FallbackNamePolicy(), null));
        assertThrows(NullPointerException.class,
                () -> PolicyConsumer.normalizedLength(
                        new PassThroughNamePolicy(), null));
    }
}
```

Các test này minh họa **đường lỗi thực từ cấu hình cụ thể**. Chúng không tự chứng minh tất cả các cấu hình production đều được phép hoặc mọi nơi gọi method đều giống fixture; những điều đó cần hợp đồng triển khai và kiểm tra scope.

### 12.1. Test locale và timezone không làm thay đổi global JVM

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class PlatformVariationTest {
    @Test
    void caseConversionDependsOnLocale() {
        assertEquals("title", "TITLE".toLowerCase(Locale.ROOT));
        assertEquals("tıtle",
                "TITLE".toLowerCase(Locale.forLanguageTag("tr-TR")));
    }

    @Test
    void oneInstantCanBelongToDifferentLocalDates() {
        Instant instant = Instant.parse("2026-01-01T00:30:00Z");
        LocalDate utc = instant.atZone(ZoneId.of("UTC"))
                .toLocalDate();
        LocalDate losAngeles = instant.atZone(
                ZoneId.of("America/Los_Angeles")).toLocalDate();

        assertEquals(LocalDate.of(2026, 1, 1), utc);
        assertEquals(LocalDate.of(2025, 12, 31), losAngeles);
    }
}
```

Trong kết quả `"tıtle"` của phép kiểm thử, chữ *i không chấm* (U+0131) minh họa khác biệt giữa `tr-TR` và `Locale.ROOT`. Khi viết kiểm thử platform, ưu tiên **truyền locale, zone, clock, config** tường minh; không tự ý gọi `Locale.setDefault` hoặc `TimeZone.setDefault` trong test chạy song song nếu không có cơ chế cô lập.

## 13. Ma trận môi trường: bao nhiêu là đủ?

Tập môi trường có thể là tích Descartes của nhiều biến:

```text
2 feature flags × 3 JDKs × 2 OSs × 2 DB variants
    = 24 tổ hợp
```

Nếu có thêm 10 feature flags boolean độc lập, số tổ hợp lý thuyết tăng nhanh. Vì vậy:

- **Phân tích tĩnh** giúp suy luận nhiều nhánh mà không cần chạy mọi tổ hợp.
- **Kiểm thử ma trận** kiểm tra những cấu hình quan trọng được hỗ trợ.
- **Pairwise/covering arrays** có thể giảm số ca khi lỗi nhiều khả năng đến từ tương tác ít biến, nhưng **không bảo đảm** tìm lỗi cần sự kết hợp của ba hay nhiều biến.
- **Boundary tests** tập trung vào giá trị thiếu, rỗng, sai định dạng, 0, giới hạn số nguyên, thay đổi ngày và timeout.
- **Threat modeling** ưu tiên các kết hợp có thể làm cơ chế bảo mật bị tắt hoặc hệ thống fail-open.

### 13.1. Một ma trận tối thiểu cho ví dụ

| Ca | `STAGE` | `REGION` | `FAST_MODE` | `input` | Điều cần kiểm tra |
| --- | --- | --- | --- | ---: | --- |
| A | local | thiếu | false | 0 | Giá trị local dự phòng; nhánh chậm an toàn |
| B | prod | us | false | 0 | Cấu hình production hợp lệ |
| C | prod | thiếu | false | 0 | Validation bắt lỗi cấu hình, không NPE ngẫu nhiên |
| D | prod | us | true | 0 | Xử lý chia cho 0 của chế độ nhanh |
| E | staging | blank | true | 2 | Phát hiện vùng không hợp lệ và trạng thái fast bình thường |
| F | prod | eu | sai định dạng | 0 | Cơ chế parse flag phải rõ: mặc định false hay từ chối? |

Ma trận là **đề xuất kiểm thử**, không có nghĩa các phương thức ví dụ đọc tất cả biến cùng lúc. Mỗi ca cần chạy những component tương ứng và ghi rõ hợp đồng giữa các component.

### 13.2. Phương pháp chọn ca quan trọng

1. Liệt kê môi trường và config **thực sự được hỗ trợ**.
2. Gắn từng flag với những method/nhánh mà nó ảnh hưởng.
3. Tìm **sink nguy hiểm** sau các nhánh: dereference, chia, truy cập mảng, SQL, authorization, resource close.
4. Chọn ít nhất một ca cho mỗi **nhánh có thể đổi thuộc tính an toàn**.
5. Thêm ca **cấu hình thiếu/sai** nếu có thể xảy ra khi deploy hoặc chuyển phiên bản.
6. Kiểm tra cơ chế fallback và fail-closed đối với các setting nhạy cảm.
7. Đối chiếu coverage của static analyzer: nhánh được chứng minh, bị giả định, hay không được phân tích.

## 14. Cách cải thiện static analysis trước khi tăng số cảnh báo

Không phải lúc nào cũng phải yêu cầu công cụ “nhạy hơn” một cách mơ hồ. Có thể cải thiện bằng cách:

| Vấn đề | Cách tiếp cận | Rủi ro cần tránh |
| --- | --- | --- |
| Config được xem là luôn có giá trị local | Phân tích thêm profile production, mô hình symbolic cho biến cấu hình | Đánh đồng profile local với mọi deployment |
| Không biết callee từ dependency injection | Cung cấp đúng artifact/call graph/model của các implementation | Loại nhầm implementation runtime có thể được chọn |
| NPE sau guard ở method khác | Dùng hợp đồng non-null đúng, phân tích liên phương thức hoặc validate tại entry point | Gắn annotation sai để tắt warning |
| Mất tương quan giữa flags và giá trị | Tăng path/context sensitivity hoặc giữ quan hệ ở summary khi công cụ hỗ trợ | Bùng nổ trạng thái, timeout |
| Cảnh báo giả do object không thể được chia sẻ | Chứng minh thread confinement/ownership | Dùng giả định đơn luồng ở service đa luồng |
| Dùng sai model số nguyên/locale/charset | Sửa mô hình Java và explicit API semantics | Tăng timeout không sửa được mô hình sai |
| CI không thấy lỗi ở source set khác | Mở scope quét và xác nhận class target/rule activation | Chỉ đọc số issue mà bỏ qua skip/filter |

**Phạm vi và độ sâu** luôn cần được ghi rõ. Một lần quét chỉ trên cấu hình `FAST_MODE=false` có thể hợp lệ cho một mục tiêu hẹp. Nếu kết quả được dùng như bằng chứng để deploy `FAST_MODE=true`, đó mới là sự suy diễn vượt phạm vi.

## 15. Cách đưa phát hiện vào IDE, build và CI

### 15.1. IDE: phản hồi nhanh nhưng chưa chắc là cấu hình deploy

Trong IDE, developer thường dùng classpath, JDK và config local. Những đường phụ thuộc plugin, profile hoặc secret production có thể không được nạp. Khi cảnh báo chỉ xuất hiện trên CI, hãy đối chiếu effective configuration thay vì chỉ mở cùng một file source.

Nếu IDE **không cảnh báo** trên ví dụ `RegionConfiguration`, cần hỏi rule đã bật chưa, method được phân tích chưa, và tool có mô hình hóa config khác local không. Không nên suy ra code đúng khi không có trace.

### 15.2. Build: source và bytecode khác phạm vi

Một số công cụ Java làm việc trên source/AST, một số làm việc trên bytecode:

- Build profile có thể quyết định class được biên dịch hoặc dependency được thêm.
- JAR mới có thể thay implementation được nạp runtime.
- Annotation/summary cần có trên đúng classpath và đúng phiên bản.
- Tệp nguồn tồn tại trong repository chưa có nghĩa class của nó là target phân tích.

Khi lỗi chỉ có ở release, xác minh **artifact release thực sự được quét**. Không thay việc kiểm tra artifact bằng chỉ quét code từ development configuration.

### 15.3. CI: gắn kết quả với ma trận và bằng chứng

Một báo cáo kiểm tra có giá trị nên ghi:

```text
Commit / artifact digest:
Analyzer and rule versions:
JDK / target bytecode:
OS / architecture / timezone / locale (nếu ảnh hưởng):
Module/source set/class targets:
Config profiles and flags modeled:
Dependency/plugin versions:
Run status: completed / incomplete / timeout / skipped
Raw findings and filters/baseline:
Environment-dependent assumptions:
Known unverified combinations:
```

Khi có nhiều profile, tránh gộp tất cả thành một hàng “CI xanh”. Nên nêu rõ **profile nào đã quét** và kết quả tìm lỗi ở từng profile. Nếu chỉ quét một tập theo thay đổi, hãy giữ nhãn “changed code” thay vì tuyên bố bao phủ toàn bộ ứng dụng.

### 15.4. Không tiết lộ secret khi triage

Biến cấu hình có thể chứa mật khẩu hoặc token. Để tái hiện và chia sẻ finding:

- Ghi **tên biến, có/không có, loại giá trị, profile và nhánh được chọn**.
- Dùng **giá trị giả** có cùng tính chất logic, ví dụ `TOKEN=present` thay vì nội dung token thật.
- Không dán environment dump hoặc raw secret vào issue, log hay bài kiểm thử.
- Nếu lỗi cần dữ liệu nhạy cảm để tái hiện, dùng fixture đã loại bỏ bí mật và giữ bằng chứng an toàn.

## 16. Một số bẫy khi phân loại cảnh báo

| Nhận định vội | Vấn đề | Cách sửa cách nghĩ |
| --- | --- | --- |
| “Local không lỗi nên đây là false positive.” | Chỉ thử một môi trường | Tìm witness ở các profile được hỗ trợ |
| “Prod lỗi, analyzer hỏng.” | Có thể tool chỉ được giao quét local | Xem scope và tuyên bố bao phủ trước khi gọi false negative |
| “Chỉ xảy ra lúc tải cao, chắc không phải lỗi logic.” | Data race/lost update phụ thuộc scheduler | Xét concurrency model và interleaving |
| “Tất cả JVM đều giải mã giống nhau.” | Charset/locale có thể khác theo runtime | Ghi charset và locale rõ ràng |
| “JAR có trên classpath nghĩa là mọi implementation đã được phân tích.” | Auxiliary classpath khác target và call graph | Xác minh đích gọi và scope |
| “Config không tồn tại sẽ được `parseBoolean` báo lỗi.” | `parseBoolean` trả false với input không phải true | Validation phải tường minh khi flag nhạy cảm |
| “Warning biến mất sau thay profile nghĩa là đã fix.” | Có thể do loại nhánh hoặc class khỏi scope | So sánh PC, raw findings, rule activation và completion |
| “Một test pass chứng minh mọi platform an toàn.” | Test chỉ chạy một tổ hợp | Dùng ma trận và phân tích ràng buộc |
| “Không cần xử lý đường ngoại lệ.” | Exception có thể chỉ xảy ra khi dịch vụ/file khác môi trường | Xét CFG ngoại lệ và hợp đồng API |

## 17. Bài tập tự kiểm tra

**Câu 1.** Khi local chạy tốt nhưng production ném NPE, tại sao không thể lập tức gọi cảnh báo của analyzer là false positive?

**Đáp án:** Vì có thể tồn tại một cấu hình production và đầu vào cụ thể đi tới NPE. False positive chỉ hợp lý nếu chứng minh đường vi phạm không khả thi trong phạm vi đã chốt.

**Câu 2.** Với `unsafeRegionLength(Map.of("STAGE","local"))`, vì sao không có NPE?

**Đáp án:** `REGION` thiếu nên `region=null`, nhưng `STAGE=local` khiến guard gán dự phòng `"vn"` trước `region.length()`.

**Câu 3.** Với `unsafeRegionLength(Map.of("STAGE","prod"))`, sink có trạng thái gì?

**Đáp án:** `region=null` vì guard local không chạy; `region.length()` ném `NullPointerException`.

**Câu 4.** Để xảy ra chia cho 0 trong `FastModeCalculator.compute`, cần điều kiện gì?

**Đáp án:** `Boolean.parseBoolean(FAST_MODE) == true` và `input == 0`. Khi flag false, divisor=1.

**Câu 5.** `Boolean.parseBoolean("not-a-boolean")` trả gì và vì sao cần lưu ý?

**Đáp án:** Trả `false`. Với flag bảo mật, dữ liệu cấu hình sai có thể làm vô hiệu hóa kiểm tra nếu code mặc định theo hướng fail-open.

**Câu 6.** Nếu analyzer chỉ xem `FallbackNamePolicy` nhưng runtime có thể nạp `PassThroughNamePolicy`, rủi ro nào xuất hiện?

**Đáp án:** Tool có thể bỏ sót đường NPE khi `normalize(null)` của implementation thứ hai trả null; cần xác minh call graph và artifact thực.

**Câu 7.** Nếu production được chứng minh chỉ có implementation an toàn nhưng analyzer báo từ một implementation khác không thể được nạp, kết luận thế nào?

**Đáp án:** Có thể là false positive trong phạm vi production đó, sau khi kiểm tra deployment/classpath và không có entry point khác làm implementation kia khả thi.

**Câu 8.** Tại sao `String.toLowerCase()` không tham số có thể cho kết quả khác nhau giữa máy?

**Đáp án:** Nó dùng default `Locale`. Khi xử lý định danh kỹ thuật không phụ thuộc ngôn ngữ, dùng một locale tường minh như `Locale.ROOT` nếu hợp đồng phù hợp.

**Câu 9.** Cùng instant có thể thuộc hai ngày địa phương khác nhau không?

**Đáp án:** Có. `2026-01-01T00:30:00Z` thuộc ngày 2026-01-01 ở UTC nhưng 2025-12-31 ở `America/Los_Angeles`.

**Câu 10.** Một lost update xuất hiện thường xuyên dưới tải cao có nghĩa nó không thể xảy ra khi chạy trên một core không?

**Đáp án:** Không. Vấn đề nằm ở lịch xen kẽ và thiếu đồng bộ; tải cao chỉ có thể làm khả năng tái hiện tăng. Phải xét Java Memory Model và giao thức truy cập.

**Câu 11.** Một test chỉ dùng `FAST_MODE=false` có chứng minh bản release với true an toàn không?

**Đáp án:** Không. Nó chưa đi vào nhánh dùng `input` làm divisor; cần thêm test/analysis cho cờ true và các giá trị biên.

**Câu 12.** Một finding biến mất khi đổi classpath sang bản local. Đã đủ chứng minh đã sửa lỗi chưa?

**Đáp án:** Chưa. Có thể implementation gây lỗi không còn được nạp hay class không còn là target; phải so sánh tập đích gọi và phạm vi được hỗ trợ.

**Câu 13.** Khi nào có thể gọi “không có issue” là bằng chứng an toàn?

**Đáp án:** Chỉ khi có một kết luận chứng minh đủ mạnh cho thuộc tính, phạm vi, mô hình và các giả định đã xác minh. “0 findings” từ một lần quét thông thường không tự chứa bảo đảm ấy.

**Câu 14.** Nếu solver trả `UNSAT` sau khi giả định `FAST_MODE=false`, có suy ra `FAST_MODE=true` an toàn không?

**Đáp án:** Không. UNSAT chỉ nói về công thức dưới giả định false; đổi cấu hình cần phân tích lại hoặc chứng minh tổng quát.

**Câu 15.** Tại sao không nên lưu environment dump thật cùng với cảnh báo?

**Đáp án:** Nó có thể chứa secret, token hoặc dữ liệu nhạy cảm. Chỉ ghi các thuộc tính cần cho path condition và dùng giá trị giả đã loại bỏ bí mật.

## Ghi nhớ

- **Lỗi phụ thuộc cấu hình/môi trường có thể là lỗi thật**; một lần chạy local không lỗi không phải phản chứng cho đường production.
- **False positive và false negative phải gắn với tập môi trường được hỗ trợ** cùng thuộc tính, scope và giả định cụ thể.
- Khi đọc warning, hãy viết **đường đi + cấu hình + giá trị đầu vào + sink**, rồi kiểm tra witness thay vì suy từ tên môi trường.
- **Feature flags, call graph, JDK, OS, locale, timezone, concurrency và external services** có thể thay đổi cả đường runtime lẫn phạm vi suy luận của analyzer.
- Trong **IDE, build và CI**, lưu bằng chứng về **artifact, cấu hình thực tế, rule, phạm vi, trạng thái hoàn tất, ma trận ca thử và các giới hạn**, để không lẫn “không được quét” với “được chứng minh an toàn”.
