# Xây dựng bộ tùy chọn bằng EnumSet

## 1. Bài toán thực hành tổng hợp

Giả sử một hệ thống Java chạy các tác vụ nền (*job runner*) và cho phép cấu hình tính năng khi khởi động. Mỗi tác vụ có thể bật hoặc tắt logging, audit, metrics, retry và một số chế độ chẩn đoán. Chúng ta muốn xây dựng bộ tùy chọn vừa dễ kiểm tra, vừa tránh lỗi nhập tên tính năng dưới dạng chuỗi tự do.

Mục tiêu của bài thực hành:

1. Mô hình hóa tập tùy chọn hữu hạn bằng `enum`.
2. Dùng `EnumSet` để lưu, kiểm tra, thêm, loại bỏ và kết hợp các tùy chọn.
3. Phân tích cấu hình CSV thành tập tùy chọn có kiểu.
4. Xác thực quy tắc phụ thuộc và xung đột giữa các tùy chọn.
5. Tạo snapshot không thể sửa qua API công khai, tránh thay đổi cấu hình ngoài ý muốn.
6. Xây dựng một chương trình Java hoàn chỉnh, có kiểm tra các trường hợp hợp lệ và không hợp lệ.

`EnumSet` thuộc `java.util`, có từ Java 5 và vẫn phù hợp với Java hiện đại. Bài sử dụng cú pháp Java 5 cho phần triển khai cốt lõi, tránh API đã lỗi thời hoặc thiết kế không còn được khuyến nghị.

## 2. Vì sao dùng EnumSet thay vì chuỗi hay nhiều boolean?

Một thiết kế dùng chuỗi tự do có thể gặp lỗi:

~~~java
Set<String> flags = new HashSet<String>();
flags.add("metric");
flags.add("metrics");
flags.add("audti");
~~~

Các chuỗi trên đều được chấp nhận nhưng có thể chỉ là lỗi gõ. Một cấu trúc chứa nhiều `boolean` cũng khó mở rộng khi cần thao tác tập hợp.

Với `EnumSet<Feature>`, các phần tử luôn thuộc đúng một enum và không thể vô tình lưu giá trị không được khai báo:

~~~java
enum Feature {
    LOGGING, AUDIT, METRICS, RETRY, DEBUG, STRICT_PRIVACY
}

EnumSet<Feature> enabled =
        EnumSet.of(Feature.LOGGING, Feature.METRICS);
~~~

`EnumSet` được tối ưu cho tập hợp enum, thường sử dụng biểu diễn bit ở bên trong; các thao tác membership và tập hợp thường rất hiệu quả. Đây là chi tiết triển khai mà code nghiệp vụ không nên phụ thuộc vào. Không tự giả định vị trí bit bằng `ordinal()` để lưu dữ liệu lâu dài.

## 3. Yêu cầu nghiệp vụ và quy tắc cấu hình

Chúng ta dùng sáu tùy chọn:

| Tùy chọn | Ý nghĩa trong ví dụ |
| --- | --- |
| `LOGGING` | Ghi log vận hành |
| `AUDIT` | Ghi sự kiện audit theo cơ chế của hệ thống |
| `METRICS` | Thu thập chỉ số của job |
| `RETRY` | Cho phép retry tác vụ thất bại theo chính sách |
| `DEBUG` | Bật chẩn đoán chi tiết trong môi trường được phép |
| `STRICT_PRIVACY` | Áp dụng cấu hình hạn chế dữ liệu quan sát |

Trong **ứng dụng mẫu** này, nhóm phát triển quy định:

- Bật `AUDIT` thì phải bật `LOGGING`.
- Bật `RETRY` thì phải bật `METRICS`, để theo dõi retry.
- Không được bật `DEBUG` cùng `STRICT_PRIVACY`.
- Tập rỗng hợp lệ: tất cả chức năng tùy chọn đều tắt.

Đây là **quy tắc do bài toán đặt ra**, không phải ràng buộc có sẵn của `EnumSet`. Một ứng dụng khác có thể có yêu cầu khác.

## 4. Những factory method quan trọng

`EnumSet` cung cấp các factory method tĩnh:

| Phương thức | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `noneOf(Class<E>)` | `EnumSet.noneOf(Feature.class)` | Tạo tập rỗng nhưng giữ đúng kiểu enum |
| `allOf(Class<E>)` | `EnumSet.allOf(Feature.class)` | Chứa tất cả hằng enum hiện có |
| `of(E, ...)` | `EnumSet.of(LOGGING, METRICS)` | Chứa các phần tử cụ thể |
| `range(E, E)` | `EnumSet.range(LOGGING, RETRY)` | Chứa các hằng theo thứ tự khai báo, kể cả hai đầu |
| `complementOf(EnumSet<E>)` | `EnumSet.complementOf(selected)` | Lấy phần bù so với toàn bộ hằng enum |
| `copyOf(...)` | `EnumSet.copyOf(selected)` | Tạo bản sao độc lập |

Ví dụ:

~~~java
EnumSet<Feature> none = EnumSet.noneOf(Feature.class);
EnumSet<Feature> common =
        EnumSet.of(Feature.LOGGING, Feature.METRICS);
EnumSet<Feature> everyFeature = EnumSet.allOf(Feature.class);
EnumSet<Feature> missing = EnumSet.complementOf(common);
EnumSet<Feature> snapshot = EnumSet.copyOf(common);
~~~

`range()` dựa trên **thứ tự khai báo enum**, không phải quan hệ nghiệp vụ. `complementOf()` bao gồm mọi hằng chưa có trong tập đầu vào, kể cả những hằng được bổ sung khi phần mềm nâng phiên bản. Không tự động dùng phần bù làm danh sách tính năng được phép bật trong production.

## 5. Chú ý trường hợp copyOf tập rỗng

Một điểm dễ nhầm:

~~~java
Set<Feature> empty = Collections.emptySet();
// Không dùng cho Collection rỗng không mang metadata loại enum:
// EnumSet<Feature> result = EnumSet.copyOf(empty);
~~~

Overload `EnumSet.copyOf(Collection<E>)` cần suy ra loại enum từ phần tử đầu tiên. Nếu `Collection` rỗng và **không phải EnumSet**, nó ném `IllegalArgumentException`.

Hai cách đúng:

~~~java
EnumSet<Feature> fromNothing =
        EnumSet.noneOf(Feature.class);

EnumSet<Feature> typedEmpty =
        EnumSet.noneOf(Feature.class);
EnumSet<Feature> clonedEmpty =
        EnumSet.copyOf(typedEmpty);
~~~

`copyOf(EnumSet<E>)` có thể sao chép một `EnumSet` rỗng vì kiểu phần tử đã được lưu trong đối tượng nguồn. Đối với đầu vào kiểu `Collection<Feature>` bất kỳ, cách chắc chắn là tạo `noneOf(Feature.class)` rồi thêm các phần tử.

## 6. Thao tác tập hợp cơ bản

Các phép toán trong `EnumSet` tương ứng với `Set`:

~~~java
EnumSet<Feature> flags =
        EnumSet.of(Feature.LOGGING, Feature.METRICS);

flags.add(Feature.AUDIT);                     // Bật AUDIT.
flags.remove(Feature.METRICS);               // Tắt METRICS.
boolean hasAudit = flags.contains(Feature.AUDIT);

EnumSet<Feature> extra =
        EnumSet.of(Feature.METRICS, Feature.RETRY);
flags.addAll(extra);                          // Hợp.
flags.retainAll(extra);                       // Giao.
flags.removeAll(EnumSet.of(Feature.RETRY));   // Hiệu.
~~~

Đây là các thao tác **làm thay đổi tập gốc**. Nếu đang lưu cấu hình đã được chia sẻ, không được chỉnh sửa trực tiếp tập mà các thành phần khác đang dùng. Các ví dụ trong bài sẽ tạo bản sao rồi xác thực lại trước khi công bố cấu hình mới.

## 7. Thiết kế API cấu hình

Chúng ta xây dựng class `Options` với các tính chất:

- Cấu hình được tạo từ `Collection<Feature>` hoặc chuỗi CSV.
- Sau khi tạo, tập bên trong không thay đổi.
- Chỉ tạo được trạng thái hợp lệ theo quy tắc nghiệp vụ.
- Các phương thức `with()`, `without()` trả về đối tượng cấu hình **mới**.
- Có thể ghép lớp mặc định, tùy chọn bật thêm và tùy chọn cấm.
- Tập trả về từ `asSet()` không thể bị caller sửa.

Vì `EnumSet` tự nó là mutable và không thread-safe, class wrapper phải đảm bảo không làm rò rỉ tham chiếu mutable. Cách đơn giản là tạo bản sao nội bộ rồi dùng `Collections.unmodifiableSet()` để chỉ công bố view không thể sửa.

## 8. Chương trình hoàn chỉnh: FeatureOptionsDemo

Tạo file `FeatureOptionsDemo.java`. Code dưới đây dùng cú pháp tương thích Java 5: có enum, generics, for-each và `EnumSet`; không yêu cầu lambda, streams, records, diamond syntax hay `Set.of()`.

~~~java
import java.util.Collection;
import java.util.Collections;
import java.util.EnumSet;
import java.util.Locale;
import java.util.Set;

public final class FeatureOptionsDemo {

    public enum Feature {
        LOGGING,
        AUDIT,
        METRICS,
        RETRY,
        DEBUG,
        STRICT_PRIVACY
    }

    public static final class Options {
        private final Set<Feature> enabled;

        public Options(Collection<Feature> source) {
            if (source == null) {
                throw new IllegalArgumentException(
                        "Options source must not be null");
            }

            // Không dùng copyOf(Collection) để hỗ trợ cả tập rỗng.
            EnumSet<Feature> copy =
                    EnumSet.noneOf(Feature.class);
            for (Feature feature : source) {
                if (feature == null) {
                    throw new IllegalArgumentException(
                            "Null feature is not allowed");
                }
                copy.add(feature);
            }

            validate(copy);
            // copy không bị lộ ra ngoài constructor.
            this.enabled = Collections.unmodifiableSet(copy);
        }

        public boolean isEnabled(Feature feature) {
            if (feature == null) {
                throw new IllegalArgumentException(
                        "Feature must not be null");
            }
            return enabled.contains(feature);
        }

        public Set<Feature> asSet() {
            return enabled;
        }

        public Options with(Feature feature) {
            EnumSet<Feature> changed = mutableCopy();
            changed.add(requireFeature(feature));
            return new Options(changed);
        }

        public Options without(Feature feature) {
            EnumSet<Feature> changed = mutableCopy();
            changed.remove(requireFeature(feature));
            return new Options(changed);
        }

        private EnumSet<Feature> mutableCopy() {
            EnumSet<Feature> copy =
                    EnumSet.noneOf(Feature.class);
            copy.addAll(enabled);
            return copy;
        }

        private static Feature requireFeature(Feature feature) {
            if (feature == null) {
                throw new IllegalArgumentException(
                        "Feature must not be null");
            }
            return feature;
        }

        private static void validate(Set<Feature> values) {
            if (values.contains(Feature.AUDIT)
                    && !values.contains(Feature.LOGGING)) {
                throw new IllegalArgumentException(
                        "AUDIT requires LOGGING");
            }
            if (values.contains(Feature.RETRY)
                    && !values.contains(Feature.METRICS)) {
                throw new IllegalArgumentException(
                        "RETRY requires METRICS");
            }
            if (values.contains(Feature.DEBUG)
                    && values.contains(Feature.STRICT_PRIVACY)) {
                throw new IllegalArgumentException(
                        "DEBUG conflicts with STRICT_PRIVACY");
            }
        }

        public static Options parseCsv(String csv) {
            if (csv == null) {
                throw new IllegalArgumentException(
                        "CSV must not be null");
            }
            EnumSet<Feature> parsed =
                    EnumSet.noneOf(Feature.class);
            if (csv.trim().length() == 0) {
                return new Options(parsed);
            }

            String[] tokens = csv.split(",", -1);
            for (String token : tokens) {
                String name = token.trim()
                        .toUpperCase(Locale.ENGLISH)
                        .replace('-', '_');
                if (name.length() == 0) {
                    throw new IllegalArgumentException(
                            "Empty feature token");
                }

                Feature feature;
                try {
                    feature = Feature.valueOf(name);
                } catch (IllegalArgumentException ex) {
                    throw new IllegalArgumentException(
                            "Unknown feature: " + token, ex);
                }

                if (!parsed.add(feature)) {
                    throw new IllegalArgumentException(
                            "Duplicate feature: " + token);
                }
            }
            return new Options(parsed);
        }

        public static Options resolve(
                Collection<Feature> defaults,
                Collection<Feature> enable,
                Collection<Feature> disable) {
            if (defaults == null || enable == null
                    || disable == null) {
                throw new IllegalArgumentException(
                        "Configuration layers must not be null");
            }
            EnumSet<Feature> result =
                    EnumSet.noneOf(Feature.class);
            result.addAll(defaults);
            result.addAll(enable);
            result.removeAll(disable);
            // Lớp disable ưu tiên hơn lớp enable.
            return new Options(result);
        }

        public String toString() {
            return enabled.toString();
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void expectInvalid(String csv) {
        try {
            Options.parseCsv(csv);
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError(
                "Expected invalid configuration: " + csv);
    }

    public static void main(String[] args) {
        EnumSet<Feature> input = EnumSet.of(
                Feature.LOGGING, Feature.AUDIT,
                Feature.METRICS, Feature.RETRY);
        Options initial = new Options(input);

        input.clear();
        check(initial.isEnabled(Feature.AUDIT),
                "Constructor must copy input");

        Options withDebug = initial.with(Feature.DEBUG);
        check(!initial.isEnabled(Feature.DEBUG),
                "with() must not change initial options");
        check(withDebug.isEnabled(Feature.DEBUG),
                "DEBUG should be enabled in new options");

        Options fromCsv = Options.parseCsv(
                "logging, audit, metrics, retry");
        check(fromCsv.isEnabled(Feature.RETRY),
                "CSV parsing failed");

        Options empty = Options.parseCsv("   ");
        check(empty.asSet().isEmpty(),
                "Empty CSV should mean no optional features");

        EnumSet<Feature> defaults =
                EnumSet.of(Feature.LOGGING, Feature.METRICS);
        EnumSet<Feature> enable =
                EnumSet.of(Feature.AUDIT, Feature.RETRY);
        EnumSet<Feature> disable =
                EnumSet.of(Feature.RETRY);
        Options resolved = Options.resolve(
                defaults, enable, disable);
        check(resolved.isEnabled(Feature.AUDIT)
                && !resolved.isEnabled(Feature.RETRY),
                "Configuration merge failed");

        expectInvalid("audit");
        expectInvalid("retry");
        expectInvalid("debug,strict_privacy");
        expectInvalid("logging,logging");
        expectInvalid("logging,unknown");
        expectInvalid("logging,");

        try {
            initial.asSet().add(Feature.DEBUG);
            throw new AssertionError("Set must be unmodifiable");
        } catch (UnsupportedOperationException expected) {
            // Caller cannot modify the published configuration.
        }

        System.out.println("Initial: " + initial);
        System.out.println("With DEBUG: " + withDebug);
        System.out.println("Resolved: " + resolved);
        System.out.println("All checks passed");
    }
}
~~~

Chương trình tập trung vào tập tùy chọn và các quy tắc kiểm tra; không tạo executor, không thực thi retry thật và không ghi audit thật. Những hành vi đó thuộc các service sử dụng cấu hình.

## 9. Đọc luồng dữ liệu trong chương trình

Luồng xử lý:

~~~text
CSV / tập Feature / các lớp cấu hình
                   |
                   v
          EnumSet<Feature> bản sao
                   |
                   v
       Kiểm tra phụ thuộc và xung đột
                   |
                   v
     Options chứa Set không sửa được
                   |
          +--------+---------+
          |                  |
      isEnabled()        with()/without()
          |                  |
     Quyết định bật       Tạo bản sao mới
     chức năng                 |
                              v
                        Validate lần nữa
~~~

`Options` có một điểm kiểm tra hợp lệ tại constructor. Vì mọi cách tạo cấu hình cuối cùng đều gọi constructor, không có đường đi công khai nào vô tình bỏ qua validation.

`with()` và `without()` là phương thức tạo giá trị mới, không phải thao tác thay đổi trạng thái của `Options` cũ. Điều này giúp cấu hình đã đưa vào một tác vụ không bị một tác vụ khác thay đổi giữa chừng.

## 10. Parsing CSV có kiểm soát

Input ví dụ:

~~~text
logging, audit, metrics, retry
~~~

Parser thực hiện:

1. Từ chối `null` thay vì âm thầm xem là không có cấu hình.
2. Cho phép chuỗi rỗng hoặc chỉ có dấu cách đại diện cho tập rỗng.
3. Dùng `split(",", -1)` để phát hiện token rỗng ở cuối, đầu hoặc giữa.
4. `trim()` để bỏ khoảng trắng thừa.
5. Chuẩn hóa chữ hoa bằng `Locale.ENGLISH` cho mã tùy chọn ASCII và đổi dấu `-` thành `_`.
6. Dùng `Feature.valueOf()` để ánh xạ vào enum.
7. Từ chối token không biết hoặc trùng nhau.
8. Xác thực ràng buộc giữa các tính năng sau khi parse.

Ví dụ hành vi:

| Chuỗi | Kết quả |
| --- | --- |
| `logging,metrics` | Hợp lệ |
| `logging, audit` | Hợp lệ |
| `logging,audit,metrics,retry` | Hợp lệ |
| Chuỗi rỗng | Hợp lệ, tập rỗng |
| `audit` | Không hợp lệ vì thiếu LOGGING |
| `retry` | Không hợp lệ vì thiếu METRICS |
| `debug,strict-privacy` | Không hợp lệ vì xung đột |
| `logging,logging` | Không hợp lệ vì lặp token |
| `logging,` | Không hợp lệ vì token cuối rỗng |
| `metric` | Không hợp lệ vì không có hằng enum này |

Việc từ chối cấu hình sai rõ ràng tốt hơn cơ chế “đoán” ý người vận hành hoặc âm thầm bỏ qua tùy chọn không nhận diện.

## 11. Ghép lớp cấu hình: defaults, enable, disable

Nhiều hệ thống lấy cấu hình từ nhiều lớp: mặc định của sản phẩm, policy theo môi trường và overrides cho một job.

Trong bài này, quy tắc merge là:

~~~text
effective = (defaults ∪ enable) \ disable
~~~

Tương ứng:

~~~java
EnumSet<Feature> result =
        EnumSet.noneOf(Feature.class);
result.addAll(defaults);
result.addAll(enable);
result.removeAll(disable);
~~~

`disable` được ưu tiên khi một tùy chọn xuất hiện đồng thời trong `enable` và `disable`. Đây là chính sách merge đã chọn, không phải cách ưu tiên mặc định của `EnumSet`.

Phải **validate sau merge**. Ví dụ, defaults bật AUDIT và LOGGING nhưng lớp disable bỏ LOGGING: kết quả thiếu dependency và bị từ chối. Không được chỉ validate từng lớp riêng lẻ rồi cho rằng hợp của chúng luôn hợp lệ.

Trong hệ thống có policy bảo mật, lớp cấu hình bị cấm phải được áp dụng tại ranh giới tin cậy. Không cho phép tùy chọn từ một request tự bỏ qua chính sách authorization của hệ thống.

## 12. Defensive copy và immutable snapshot

`EnumSet` có thể sửa được:

~~~java
EnumSet<Feature> input =
        EnumSet.of(Feature.LOGGING, Feature.METRICS);
Options config = new Options(input);
input.clear();
~~~

Nếu constructor chỉ gán lại tham chiếu đầu vào, việc gọi `clear()` có thể âm thầm thay đổi cấu hình bên trong. Constructor của chúng ta tạo một `EnumSet` mới nên không có vấn đề này.

Một sai lầm khác:

~~~java
EnumSet<Feature> mutable =
        EnumSet.of(Feature.LOGGING);
Set<Feature> view =
        Collections.unmodifiableSet(mutable);
mutable.clear(); // view cũng phản ánh thay đổi này!
~~~

`Collections.unmodifiableSet()` tạo view không cho phép sửa qua **view**, nhưng không tự đóng băng collection gốc. Trong `Options`, bản sao nội bộ không bị lộ ra ngoài và không được sửa sau constructor, nên view được công bố có nội dung ổn định.

Với API nhận dữ liệu từ bên ngoài, giữ quy tắc: **copy trước, validate, rồi mới công bố**.

## 13. Thread safety và vòng đời cấu hình

`EnumSet` không đồng bộ hóa các thao tác ghi/đọc giữa các thread. Không dùng cùng một tập mutable và vừa add/remove vừa đọc mà không có đồng bộ hóa phù hợp.

`Options` trong ví dụ có:

- Trường `final`.
- Bản sao nội bộ không thể bị caller sửa.
- Không có phương thức mutate nội bộ sau khởi tạo.
- Các phương thức cập nhật trả về giá trị mới.

Do vậy, một instance `Options` đã khởi tạo đúng có thể được **chia sẻ để đọc** giữa các thread, với điều kiện reference được publish an toàn theo Java Memory Model. Nếu ứng dụng thay cấu hình khi đang chạy, dùng cơ chế publish phù hợp, chẳng hạn một reference `volatile` hoặc `AtomicReference<Options>`.

Ví dụ:

~~~java
private volatile FeatureOptionsDemo.Options current;

public FeatureOptionsDemo.Options currentOptions() {
    return current;
}

public void updateOptions(FeatureOptionsDemo.Options next) {
    if (next == null) {
        throw new IllegalArgumentException("next must not be null");
    }
    current = next;
}
~~~

Ví dụ này chỉ minh họa publish reference; các thao tác kiểm tra authorization, audit thay đổi cấu hình và quản lý version cần được triển khai ở lớp nghiệp vụ.

## 14. EnumSet có thực sự luôn nhanh hơn HashSet?

`EnumSet` là cấu trúc chuyên dụng cho enum, thường rất gọn và có các phép toán tập hợp hiệu quả. Tuy nhiên, hiệu năng còn tùy kích thước enum, kiểu thao tác và workload.

Không nên kết luận hiệu năng chỉ từ một microbenchmark không có warm-up hoặc từ một vòng lặp chưa kiểm soát tối ưu hóa JIT. Với bài toán cấu hình, **tính đúng đắn và API rõ ràng** quan trọng hơn việc cố tối ưu vài nanosecond.

Nên chọn `EnumSet` khi tập phần tử là một enum cụ thể, số giá trị hữu hạn và cần membership hoặc các phép toán tập hợp. Chọn cấu trúc khác khi dữ liệu là chuỗi/tên tính năng động lấy từ dịch vụ cấu hình ngoài, không có miền enum ổn định.

## 15. Thứ tự phần tử và chuyện lưu trữ

Khi lặp `EnumSet`, các phần tử đi theo **thứ tự khai báo enum**, không phải thứ tự `add()` hoặc thứ tự trong CSV.

~~~java
EnumSet<Feature> flags = EnumSet.of(
        Feature.RETRY, Feature.LOGGING);
for (Feature feature : flags) {
    System.out.println(feature.name());
}
~~~

Output theo thứ tự khai báo: LOGGING trước RETRY.

Không dùng `ordinal()` như mã lưu trữ bên ngoài hoặc giao thức trao đổi dữ liệu. Thêm một hằng vào giữa enum sẽ làm thay đổi ordinal của các hằng phía sau. Nếu cần mã ổn định, khai báo một field `code` có chủ đích trong enum và quản lý backward compatibility của mã đó.

`name()` có thể dùng cho cấu hình nội bộ được kiểm soát, nhưng đổi tên hằng sẽ làm mất tương thích cấu hình cũ. Với dữ liệu tồn tại lâu dài, chọn và công bố quy ước serialization rõ ràng. Không khuyến nghị Java object serialization cho dữ liệu cấu hình từ nguồn không tin cậy.

## 16. Các giới hạn và lỗi thường gặp

| Lỗi | Vì sao có vấn đề | Cách xử lý |
| --- | --- | --- |
| Dùng `Set<String>` cho tập tính năng cố định | Dễ sai chính tả, khó kiểm soát | Dùng enum và EnumSet |
| Gọi `EnumSet.copyOf(emptyCollection)` | Không suy ra được kiểu enum | Dùng `noneOf(Feature.class)` hoặc copy một EnumSet |
| Thêm `null` vào EnumSet | Không phải giá trị enum hợp lệ | Từ chối null ngay tại API |
| Bỏ qua token không nhận diện | Che lỗi cấu hình | Fail fast với thông báo rõ |
| Không kiểm tra xung đột sau merge | Có thể tạo trạng thái bất hợp lệ | Validate cấu hình hiệu lực cuối |
| Công bố EnumSet mutable | Caller có thể thay cấu hình | Defensive copy và unmodifiable view |
| Chỉ dùng unmodifiable view trên tập gốc do caller giữ | Caller vẫn có thể sửa tập gốc | Copy trước khi tạo view |
| Chia sẻ EnumSet mutable giữa thread | Race condition hoặc quan sát không nhất quán | Dùng snapshot bất biến hoặc đồng bộ hóa |
| Dùng `complementOf` để bật tất cả tính năng không có trong danh sách | Hằng mới có thể vô tình được bật sau nâng cấp | Chỉ enable theo allowlist rõ ràng |
| Dùng `ordinal()` làm mã lưu trữ | Thay thứ tự enum làm đổi dữ liệu | Dùng mã versioned ổn định |
| Cho rằng debug flag là ranh giới bảo mật | Feature flag không thay thế authorization | Áp dụng policy ở tầng quyền truy cập |
| Coi thứ tự add là thứ tự iteration | EnumSet đi theo thứ tự khai báo | Không dựa vào thứ tự insertion |

`EnumSet` cũng có hành vi đặc biệt với iterator: iterator yếu nhất quán, không đảm bảo phản ánh chính xác mọi thay đổi đồng thời và không được dùng như cơ chế đồng bộ. Điều này không làm cho các phép ghi đồng thời trở nên an toàn.

## 17. Tự kiểm thử thêm bằng ma trận trường hợp

Ngoài các kiểm tra trong `main()`, nên bổ sung test case:

| Nhóm | Input / thao tác | Kỳ vọng |
| --- | --- | --- |
| Tập rỗng | `new Options(Collections.<Feature>emptyList())` | Hợp lệ |
| Phụ thuộc hợp lệ | LOGGING + AUDIT | Hợp lệ |
| Thiếu dependency | AUDIT | Lỗi |
| Thiếu dependency | RETRY | Lỗi |
| Xung đột | DEBUG + STRICT_PRIVACY | Lỗi |
| CSV không phân biệt hoa/thường | `LoGgInG, MeTrIcS` | Hợp lệ |
| CSV có dấu gạch nối | `strict-privacy` | Ánh xạ STRICT_PRIVACY |
| CSV lặp | `logging,logging` | Lỗi |
| CSV token rỗng | `logging,,metrics` | Lỗi |
| Cấu hình đầu vào bị sửa | Clear EnumSet sau khi truyền vào Options | Options không đổi |
| View được trả về | Gọi add trên `asSet()` | `UnsupportedOperationException` |
| Remove dependency | Tắt LOGGING khi AUDIT còn bật | Lỗi |
| Merge các lớp | Disable LOGGING khi AUDIT vẫn bật | Lỗi |
| Tính độc lập | Gọi `with(DEBUG)` | Options cũ không đổi |

Các test có thể được chuyển sang JUnit của dự án, nhưng nội dung bài không phụ thuộc một phiên bản JUnit cụ thể.

## 18. Bài tập nâng cao

### Bài 1: Mở rộng ràng buộc

Thêm tùy chọn `COMPRESSION` và quy tắc không bật COMPRESSION với một mode streaming đặc biệt của ứng dụng. Hãy cập nhật enum, validation và test. Nêu rõ đây là policy nghiệp vụ, không phải ràng buộc sẵn có của EnumSet.

### Bài 2: In cấu hình theo dạng ổn định

Viết phương thức chuyển tập tùy chọn thành chuỗi CSV theo thứ tự khai báo enum. Giải thích vì sao thứ tự này ổn định trong một phiên bản enum, nhưng không được coi ordinal là một public ID.

### Bài 3: Đổi cấu hình atomically

Thiết kế class giữ `AtomicReference<Options>` để thay cả snapshot qua một thao tác. Giải thích vì sao cập nhật một reference bất biến khác với việc sửa `EnumSet` đang được nhiều thread đọc.

### Bài 4: Xác thực lớp cuối

Defaults gồm LOGGING và AUDIT; lớp disable tắt LOGGING. Dự đoán kết quả `resolve()` và giải thích tại sao validate sau merge là bắt buộc.

### Bài 5: Kiểm soát phiên bản

Giả sử rename `METRICS` thành `TELEMETRY`. Hãy thiết kế lớp chuyển đổi cấu hình cũ sang tên mới mà không phụ thuộc `ordinal()`.

## 19. Tiêu chí hoàn thành capstone

Một bài nộp đạt yêu cầu khi:

- Có enum biểu diễn đúng các tùy chọn hợp lệ.
- Dùng `EnumSet` thay cho các chuỗi không kiểm soát.
- Phân tích được input CSV, báo rõ lỗi unknown, duplicate và empty token.
- Hỗ trợ cấu hình rỗng mà không gặp lỗi `copyOf(emptyCollection)`.
- Kiểm tra các ràng buộc phụ thuộc, xung đột và validate sau merge.
- Có defensive copy, không cho caller sửa snapshot đã công bố.
- Các thao tác thêm/bớt tạo giá trị mới hoặc sử dụng đồng bộ hóa có chủ đích.
- Có test cho trường hợp hợp lệ, không hợp lệ, aliasing và cấu hình nhiều lớp.
- Không dựa vào `ordinal()`, feature flags không được coi là biện pháp authorization.
- Code và giải thích không phụ thuộc tính năng Java đã legacy hoặc bị loại bỏ.

## 20. Tài liệu đối chiếu

- [Java SE 25 API — EnumSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html): factory methods, iterator và hiệu quả sử dụng.
- [Java SE 25 API — Enum](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html): `name()`, `valueOf()` và các đặc tính của enum.
- [Java SE 25 API — Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): unmodifiable wrappers.
- [Java SE 25 API — Set](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html): hợp đồng của Set, membership và các thao tác tập hợp.
- [Java Language Specification — Enum Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9): định nghĩa và tính chất của enum class.

**Ghi nhớ:** `EnumSet` là lựa chọn tốt khi các tùy chọn thuộc một enum hữu hạn. Hãy tạo tập có kiểu bằng `noneOf`/`of`, parse đầu vào rõ ràng, validate quy tắc nghiệp vụ, tạo defensive snapshot và không để lộ tập mutable. Khi kết hợp nhiều lớp cấu hình, validate trạng thái cuối; không dùng ordinal làm mã bền vững và không coi feature flags là ranh giới bảo mật.
