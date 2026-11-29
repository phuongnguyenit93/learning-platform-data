# Constant pool, stack map và các hỗ trợ tự động của API

Class file của Java không chỉ chứa bytecode. Mỗi class còn có constant pool để biểu diễn chuỗi, kiểu, trường, phương thức và các hằng số; các attribute mô tả metadata; riêng thân phương thức có code array, exception table và thông tin phục vụ bytecode verifier. Khi tạo hoặc biến đổi class file, các thành phần này liên kết với nhau bằng index và offset. Chèn một instruction hoặc thay một entry có thể khiến nhiều tham chiếu phải được cập nhật đồng bộ.

**Java Class-File API đã ổn định từ JDK 24 qua JEP 484 và tiếp tục là API chuẩn trong JDK 27.** API tự quản lý phần lớn việc tạo/tái sử dụng constant pool entry, ánh xạ lại index, tính lại vị trí label và sinh stack map khi cần. Người viết transform vẫn phải giữ đúng luồng điều khiển, operand stack, loại dữ liệu và các phụ thuộc mà API không thể suy ra.

## 1. Bức tranh tổng thể của class file

Một class file có các phần chính sau:

| Thành phần | Chứa gì | Liên quan đến việc ghi/biến đổi |
|---|---|---|
| Header | Magic number, minor version, major version | Xác định định dạng và phiên bản class file |
| Constant pool | Hằng số, tên lớp, tên trường/phương thức, descriptor, method handle, dynamic constant và dynamic call site | Instruction và nhiều attribute tham chiếu entry qua index |
| Class/member metadata | Access flags, tên lớp, superclass, interfaces, fields, methods | Có thể tham chiếu constant pool và các attribute |
| Code attribute | Bytecode, max stack, max locals, exception table và các attribute con | Label, branch, handler, local-variable metadata và stack map phải khớp code array |
| BootstrapMethods | Bootstrap method handle và các đối số của bootstrap | Được dùng bởi `CONSTANT_InvokeDynamic` và `CONSTANT_Dynamic` |

Class-File API mô hình hóa các cấu trúc này bằng `ClassModel`, `MethodModel`, `CodeModel`, `Attribute` và các loại `PoolEntry`. Các model là mô tả bất biến; builder tạo class file mới từ các element. Vì constant pool và code array có nhiều tham chiếu chéo, không nên tự sửa byte array hoặc tự thay index bằng số nguyên khi đang transform.

## 2. Constant pool dùng để làm gì?

Constant pool là bảng entry được đánh chỉ số trong mỗi class file. Nó không chỉ chứa literal như số hoặc chuỗi. Các entry còn mô tả:

- Tên lớp, interface và package.
- Tên trường, tên phương thức cùng descriptor của chúng.
- Tham chiếu tới field, method và interface method.
- Method handle và method type.
- Hằng số động (`CONSTANT_Dynamic`) và lời gọi động (`CONSTANT_InvokeDynamic`).
- Các giá trị nguyên thủy, chuỗi và những hằng số có thể nạp lên operand stack.

Ví dụ, instruction `invokevirtual` không chứa trực tiếp chuỗi `java/lang/String.length`. Nó tham chiếu một entry `CONSTANT_Methodref`; entry này lại liên kết đến entry mô tả class và entry `NameAndType`. Khi biến đổi class file, thay đổi index của một entry có thể ảnh hưởng instruction và attribute đang tham chiếu nó.

Một số quy tắc cần nhớ:

- Index `0` không phải entry hợp lệ. Các index thực tế nằm trong khoảng `[1, size())`.
- `LongEntry` và `DoubleEntry` chiếm hai vị trí trong bảng. Vị trí kế tiếp của chúng là slot không sử dụng được.
- `ConstantPool.size()` là cận trên loại trừ của index hợp lệ, không phải số lượng entry có thể duyệt.
- `PoolEntry.width()` cho biết entry chiếm một hay hai slot.
- `ConstantPool` còn cung cấp bảng bootstrap method thông qua `bootstrapMethodCount()` và `bootstrapMethodEntry(index)`.

Không nên duyệt constant pool bằng cách giả định mọi số nguyên từ `1` đến `size() - 1` đều có entry. Iterator của `ConstantPool` bỏ qua slot không sử dụng, nên ít lỗi hơn việc tự duyệt index.

## 3. Đọc constant pool bằng Class-File API

`ClassModel.constantPool()` cung cấp view chỉ đọc của constant pool. Các entry được nạp theo nhu cầu (lazy inflation): khi parse class file, API chưa cần phân tích sâu toàn bộ entry. Nội dung và symbolic descriptor chỉ được đánh giá khi code truy cập đến chúng. Vì vậy, một class file lỗi có thể chỉ phát sinh `IllegalArgumentException` tại lúc gọi accessor, không nhất thiết ngay ở lệnh `parse`.

Ví dụ đọc entry và bảng bootstrap method:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.constantpool.ConstantPool;
import java.lang.classfile.constantpool.PoolEntry;

public final class InspectConstantPool {
    public static void main(String[] args) throws IOException {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        ConstantPool pool = model.constantPool();

        for (PoolEntry entry : pool) {
            System.out.printf(
                    "#%d tag=%d width=%d %s%n",
                    entry.index(), entry.tag(), entry.width(), entry);
        }

        System.out.println(
                "Bootstrap methods: " + pool.bootstrapMethodCount());
        for (int i = 0; i < pool.bootstrapMethodCount(); i++) {
            System.out.println(pool.bootstrapMethodEntry(i));
        }
    }
}
~~~

Truyền đường dẫn một file `.class` làm đối số. Iterator bỏ qua slot không sử dụng sau `long` hoặc `double`. Mỗi `PoolEntry` cho biết index, tag và width; các kiểu con như `ClassEntry`, `MethodRefEntry`, `NameAndTypeEntry`, `Utf8Entry` cung cấp thông tin có cấu trúc hơn.

Nếu chỉ cần so sánh một tên UTF-8, có thể dùng `Utf8Entry.equalsString("run")` thay vì gọi `stringValue()` rồi tạo một `String` chỉ để so sánh. Tương tự, các phương thức `matches(...)` trên symbolic entry giúp kiểm tra descriptor mà không cần giải mã toàn bộ biểu diễn khi không cần.

## 4. ConstantPoolBuilder tự tạo và tái sử dụng entry

Khi ghi class file, thông thường không cần tự quản lý index constant pool. `ClassFileBuilder.constantPool()` cung cấp `ConstantPoolBuilder`; các factory nhận symbolic information như `ClassDesc`, `MethodTypeDesc`, `ConstantDesc` hoặc `DynamicCallSiteDesc` sẽ tự tạo các entry phụ thuộc cần thiết và tái sử dụng entry phù hợp nếu đã có.

`ConstantPoolBuilder` có hai đặc điểm quan trọng:

- **Append-only:** entry mới được thêm vào cuối bảng, index mới tăng dần; API không chèn entry mới vào giữa để làm dịch index cũ.
- **Idempotent:** gọi factory với thông tin tương đương sẽ trả về entry phù hợp đã có thay vì tạo bản trùng không cần thiết.

Ví dụ tạo tham chiếu tới lớp `String` và phương thức `length()`:

~~~java
import java.lang.classfile.constantpool.ClassEntry;
import java.lang.classfile.constantpool.ConstantPoolBuilder;
import java.lang.classfile.constantpool.MethodRefEntry;
import java.lang.constant.ClassDesc;
import java.lang.constant.ConstantDescs;
import java.lang.constant.MethodTypeDesc;

public final class BuildPoolEntries {
    public static void main(String[] args) {
        ConstantPoolBuilder pool = ConstantPoolBuilder.of();
        ClassDesc stringType = ClassDesc.of("java.lang.String");

        ClassEntry stringClass = pool.classEntry(stringType);
        MethodRefEntry lengthMethod = pool.methodRefEntry(
                stringType,
                "length",
                MethodTypeDesc.of(ConstantDescs.CD_int));

        // Entry tương đương được tái sử dụng trong cùng builder.
        ClassEntry sameStringClass = pool.classEntry(stringType);

        System.out.println(stringClass.index());
        System.out.println(lengthMethod.index());
        System.out.println(
                stringClass.index() == sameStringClass.index());
    }
}
~~~

Factory `methodRefEntry` tạo cả các entry phụ thuộc như class entry và name-and-type entry. Cách làm này tránh phải tự tạo từng entry rồi tự nối các index. Khi xây dựng instruction hoặc attribute, nên ưu tiên factory nhận symbolic descriptor; chỉ dùng overload nhận `PoolEntry` khi đã có entry hợp lệ và thực sự cần kiểm soát ở mức thấp.

Một entry lấy từ constant pool khác có thể là *alien entry* đối với builder đang hoạt động. API tự chuyển entry đó sang constant pool đích, tái sử dụng entry tương đương nếu có hoặc thêm entry mới. Việc chuyển đổi có thể làm instruction được mã hóa bằng dạng tương đương khác, nhưng không làm thay đổi hành vi class file. Vì vậy, không lưu hoặc giả định một index cũ vẫn giữ nguyên sau khi đổi builder.

## 5. Constant pool khi transform: SHARED_POOL và NEW_POOL

Khi gọi `ClassFile.transformClass`, API cần quyết định constant pool của class kết quả được tạo như thế nào. JDK 27 có hai lựa chọn:

| Option | Cách hoạt động | Khi phù hợp |
|---|---|---|
| `SHARED_POOL` | Mặc định. Tạo pool mới mở rộng từ pool của class gốc, giữ nguyên index của các entry cũ | Transform giữ lại nhiều method, field và attribute; ưu tiên tốc độ và sao chép dữ liệu gốc theo lô |
| `NEW_POOL` | Tạo pool mới từ đầu, các entry được thêm lại theo nội dung class kết quả | Transform loại bỏ nhiều thành phần và muốn tránh mang theo nhiều entry không còn được tham chiếu |

Ví dụ:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;

ClassModel original = ClassFile.of().parse(inputPath);
ClassTransform keepAll = (builder, element) -> builder.with(element);

// Mặc định dùng SHARED_POOL.
byte[] sharedPoolResult =
        ClassFile.of().transformClass(original, keepAll);

// Tạo pool mới và ánh xạ lại các tham chiếu cần thiết.
byte[] newPoolResult = ClassFile.of(
        ClassFile.ConstantPoolSharingOption.NEW_POOL)
        .transformClass(original, keepAll);
~~~

`SHARED_POOL` giữ index cũ nên API có thể bulk-copy nhiều cấu trúc chưa bị thay đổi, giảm thời gian parse và ghi lại. Đổi lại, nếu transform xóa nhiều method hoặc attribute, các constant pool entry cũ không còn được dùng vẫn có thể tồn tại trong file kết quả.

`NEW_POOL` tránh giữ các entry không còn được tham chiếu, nhưng phải xây dựng lại bảng và cập nhật các index liên quan. Không có lựa chọn nào luôn tốt hơn; hãy chọn theo quy mô thay đổi và mục tiêu của transform.

**Không dùng index constant pool như một định danh ổn định giữa hai phiên bản class file.** Khi dùng `NEW_POOL`, index có thể thay đổi. Ngay cả với `SHARED_POOL`, entry mới vẫn được thêm vào cuối và các entry alien phải được chuyển đổi. Hãy giữ symbolic descriptor hoặc `PoolEntry` trong phạm vi builder phù hợp, để API quản lý ánh xạ.

## 6. Dynamic constant, invokedynamic và BootstrapMethods

Constant pool còn có hai loại entry đặc biệt:

- `ConstantDynamicEntry` biểu diễn `CONSTANT_Dynamic`, thường gọi là *condy*. Giá trị được tính bởi bootstrap method khi JVM cần nạp hằng số.
- `InvokeDynamicEntry` biểu diễn `CONSTANT_InvokeDynamic`, thường gọi là *indy*. Entry mô tả một dynamic call site có bootstrap method và method descriptor.

Cả hai đều tham chiếu `BootstrapMethodEntry`. Bootstrap method table là cấu trúc riêng được truy cập qua `ConstantPool`, không phải một dãy entry thông thường trong constant pool. Một `InvokeDynamicEntry` có `nameAndType` chứa method descriptor; `ConstantDynamicEntry` dùng field descriptor.

Các cơ chế này là một phần ổn định của định dạng class file, không phải tính năng preview của JDK 27. Lambda expression, method reference và một số cơ chế ngôn ngữ/runtime có thể được compiler biểu diễn bằng `invokedynamic`; không nên giả định mỗi lambda luôn tương ứng một object hoặc một chuỗi entry đơn giản trong constant pool.

Khi transform, đừng chỉ sao chép một `InvokeDynamicEntry` mà bỏ quên bootstrap method hoặc các đối số của nó. Sử dụng `ConstantPoolBuilder.bsmEntry(...)`, `invokeDynamicEntry(...)` hoặc `constantDynamicEntry(...)` với symbolic descriptor phù hợp để API dựng đủ cấu trúc tham chiếu.

## 7. StackMapTable là gì?

`StackMapTable` là attribute nằm trong `Code` attribute của method. Nó mô tả trạng thái kiểu của local variables và operand stack tại các điểm trong luồng điều khiển. JVM dùng các frame này để xác minh bytecode bằng type checking mà không phải suy diễn lại toàn bộ mọi đường đi từ đầu method.

Một stack map frame chứa:

- `target`: label tại đầu basic block mà frame mô tả.
- `locals`: kiểu xác minh của các local variable tại vị trí đó.
- `stack`: kiểu của các giá trị trên operand stack tại vị trí đó.

Thông thường, frame cần có tại các branch target và đầu exception handler. Frame đầu tiên của method được suy ra từ method descriptor và trạng thái ban đầu; các frame trong `StackMapTable` mô tả những điểm tiếp theo. Với class file từ major version 50 trở lên, nếu `StackMapTable` không xuất hiện thì JVM hiểu như một bảng ngầm có zero frame entry; điều đó không có nghĩa mọi bytecode có branch đều có thể bỏ frame tùy ý.

Stack map không phải dữ liệu runtime được cập nhật mỗi lần method chạy. Đây là metadata tĩnh giúp verifier kiểm tra rằng các đường điều khiển nối vào cùng một điểm có trạng thái stack và local-variable hợp lệ.

## 8. Class-File API tự sinh hoặc tái sử dụng stack map

`StackMapTableAttribute` là derived property của `Code` attribute. Nó không được phát ra trong traversal thông thường của `CodeModel`; API tính toán nó khi ghi class file. Nếu cần đọc stack map có sẵn, hãy truy cập attribute tường minh:

~~~java
import java.lang.classfile.Attributes;
import java.lang.classfile.MethodModel;
import java.lang.classfile.attribute.CodeAttribute;
import java.lang.classfile.attribute.StackMapFrameInfo;

static void printStackMaps(MethodModel method) {
    CodeAttribute code =
            method.findAttribute(Attributes.code()).orElseThrow();

    code.findAttribute(Attributes.stackMapTable()).ifPresent(table -> {
        for (StackMapFrameInfo frame : table.entries()) {
            System.out.printf(
                    "target=%s locals=%s stack=%s%n",
                    frame.target(), frame.locals(), frame.stack());
        }
    });
}
~~~

API có ba `StackMapsOption`:

| Option | Hành vi |
|---|---|
| `STACK_MAPS_WHEN_REQUIRED` | Mặc định. Tái sử dụng stack map cũ nếu code array và exception handlers vẫn tương thích; nếu không, tự sinh lại |
| `GENERATE_STACK_MAPS` | Buộc chạy quá trình sinh stack map, kể cả khi có thể tái sử dụng frame cũ |
| `DROP_STACK_MAPS` | Không sinh stack map tự động; người dùng phải cung cấp `StackMapTableAttribute` phù hợp khi bytecode cần frame |

Ví dụ buộc API sinh lại stack map sau transform:

~~~java
ClassFile classFile = ClassFile.of(
        ClassFile.StackMapsOption.GENERATE_STACK_MAPS);

byte[] transformed = classFile.transformClass(original, keepAll);
~~~

`STACK_MAPS_WHEN_REQUIRED` thường là lựa chọn thích hợp cho transform thông thường. Khi code array hoặc exception table thay đổi, frame cũ có thể không còn đúng; API sẽ chạy bộ sinh frame thay vì giữ metadata không tương thích. `GENERATE_STACK_MAPS` hữu ích khi muốn kiểm tra rõ quá trình sinh frame và fail sớm nếu dữ liệu đầu vào không hỗ trợ.

`DROP_STACK_MAPS` dành cho tình huống nâng cao như giữ nguyên dead code hoặc tự xây dựng stack map. Nếu method có branch hoặc exception handler mà không có frame hợp lệ, class file có thể thất bại khi JVM verify. Khi dùng option này, phải thêm stack map thủ công vào `CodeBuilder`; nếu chỉ muốn loại bỏ metadata, không được nhầm rằng JVM sẽ tự suy diễn mọi trạng thái cho bytecode hiện đại.

## 9. Dead code và giới hạn của stack map generation

Một đoạn code có thể trở nên unreachable sau `goto`, `return` hoặc `athrow`. Stack map generator cần biết trạng thái kiểu ở đầu mỗi basic block; code unreachable không có trạng thái hợp lệ để suy ra từ đường chạy trước đó.

`ClassFile.DeadCodeOption` có hai lựa chọn:

| Option | Hành vi |
|---|---|
| `PATCH_DEAD_CODE` | Mặc định. Thay unreachable code bằng dummy code và tạo dummy stack map hợp lệ cho phần đã vá |
| `KEEP_DEAD_CODE` | Giữ nguyên bytecode unreachable để bảo toàn hình dạng class file; stack map generation có thể thất bại |

Nếu cần giữ dead code, API hướng dẫn kết hợp `KEEP_DEAD_CODE` với `DROP_STACK_MAPS` và cung cấp `StackMapTableAttribute` riêng vượt qua verifier. Đây là tình huống chuyên biệt; không nên chọn cấu hình này cho transform thông thường chỉ để tránh sửa code unreachable.

API không thể tự sinh stack map nếu method chứa unreachable code mà trạng thái kiểu không xác định, hoặc legacy jump-subroutine instructions như `jsr`, `jsr_w`, `ret`. Các opcode này thuộc cơ chế subroutine cũ của bytecode; không nên tạo bytecode mới dựa trên chúng. Nếu gặp class file cũ có các lệnh này, cần xử lý có chủ đích thay vì giả định stack map generator sẽ tự khắc phục.

## 10. ClassHierarchyResolver và kiểu tham chiếu trong frame

Để sinh stack map, API phải biết quan hệ kế thừa giữa các kiểu tham chiếu xuất hiện trên operand stack và local variables. Ví dụ, khi hai nhánh đưa hai kiểu con khác nhau vào cùng một điểm nối, verifier cần kiểu chung phù hợp theo hệ thống kiểu JVM.

Mặc định, `ClassHierarchyResolver.defaultResolver()` dùng reflection qua system class loader. Resolver này có thể không tìm thấy lớp chỉ tồn tại trong application class loader, plugin loader hoặc môi trường instrumentation; nó cũng có thể tải lớp hệ thống mà agent không muốn tải.

Khi tạo hoặc transform class file có kiểu ngoài system class loader, hãy cung cấp resolver phù hợp qua `ClassFile.ClassHierarchyResolverOption.of(...)`. JDK 27 có các lựa chọn như:

- `ClassHierarchyResolver.ofClassLoading(loader)` dùng class loader cụ thể.
- `ClassHierarchyResolver.ofResourceParsing(loader)` đọc metadata từ class file resource mà không cần nạp class.
- `ClassHierarchyResolver.ofResourceParsing(function)` cho phép ứng dụng tự ánh xạ `ClassDesc` sang `InputStream`.
- `ClassHierarchyResolver.of(interfaces, classToSuperClass)` dùng metadata hierarchy đã có.
- `resolver.orElse(other)` ghép resolver dự phòng khi resolver đầu không biết một kiểu.

Ví dụ sử dụng resource parsing từ class loader của ứng dụng:

~~~java
ClassHierarchyResolver resolver =
        ClassHierarchyResolver.ofResourceParsing(applicationClassLoader);

ClassFile classFile = ClassFile.of(
        ClassFile.ClassHierarchyResolverOption.of(resolver),
        ClassFile.StackMapsOption.STACK_MAPS_WHEN_REQUIRED);
~~~

Resolver phải cung cấp được thông tin cho mọi class và interface mà quá trình sinh stack map hoặc verify gặp phải, bao gồm component type của array. Nếu không phân giải được một kiểu cần thiết, quá trình ghi class file có thể thất bại với `IllegalArgumentException`.

## 11. Những việc API tự xử lý khi ghi class file

Ngoài constant pool và stack map, Class-File API còn tự quản lý nhiều liên kết cấu trúc:

| Công việc | Hỗ trợ của API | Điều người viết transform cần chú ý |
|---|---|---|
| Tạo constant pool entry | Tạo hoặc tái sử dụng entry từ symbolic information | Ưu tiên `ClassDesc`, `MethodTypeDesc`, `ConstantDesc` thay cho tự tính index |
| Chuyển entry giữa pool | Chuyển alien entry sang pool đích và tái sử dụng entry tương đương | Không giữ raw index qua nhiều builder |
| Chia sẻ pool khi transform | `SHARED_POOL` hoặc `NEW_POOL` | Chọn theo lượng cấu trúc được giữ hoặc loại bỏ |
| Label và offset | Tính lại vị trí label, BCI và các tham chiếu do API quản lý | Giữ đúng `LabelTarget` và không dùng offset cũ |
| Nhánh ngắn | `FIX_SHORT_JUMPS` tự mở rộng nhánh khi offset vượt giới hạn; mặc định được bật | Dùng `FAIL_ON_SHORT_JUMPS` nếu muốn fail-fast và kiểm soát hình dạng bytecode |
| Stack map | Tái sử dụng frame tương thích hoặc sinh lại theo option | Giữ control flow và cung cấp hierarchy resolver phù hợp |
| Dead code | `PATCH_DEAD_CODE` vá code unreachable khi sinh frame | Chỉ chọn `KEEP_DEAD_CODE` khi có lý do và kế hoạch tự cung cấp frame |
| Attribute có dependency đã biết | Tái tính index và tham chiếu do API theo dõi | Đừng xóa label hoặc entry mà attribute còn phụ thuộc |
| Attribute không rõ dependency | Có thể giữ hoặc loại bỏ theo `AttributesProcessingOption` | Kiểm tra attribute riêng nếu transform đổi cấu trúc mà API không theo dõi |

### Attribute không phải lúc nào cũng tự cập nhật được

Mặc định `PASS_ALL_ATTRIBUTES` giữ lại các attribute gốc. Nhiều attribute chỉ phụ thuộc vào constant pool index hoặc label; API theo dõi các dữ liệu này và có thể tái tính index khi ghi. Tuy nhiên, một số attribute như type annotations có thể phụ thuộc vào dữ liệu cấu trúc tùy ý, chẳng hạn index của một interface trong danh sách interfaces. Nếu transform thay đổi danh sách đó, API không thể luôn chứng minh nội dung attribute cũ còn đúng.

`AttributesProcessingOption` cung cấp:

- `PASS_ALL_ATTRIBUTES`: giữ tất cả attribute như cũ.
- `DROP_UNKNOWN_ATTRIBUTES`: bỏ attribute có dependency stability là `UNKNOWN` trong transform.
- `DROP_UNSTABLE_ATTRIBUTES`: bỏ attribute có dependency stability là `UNSTABLE` hoặc mức rủi ro cao hơn.

Chọn option không thể thay thế việc hiểu metadata của framework hoặc compiler. Nếu class file có custom attribute quan trọng, hãy đăng ký mapper phù hợp hoặc tự kiểm tra rằng transform không làm mất tính đúng đắn của attribute đó.

## 12. Một quy trình transform có cấu hình và verify

Ví dụ sau đọc class file, giữ nguyên các element bằng một transform identity, để API tự quản lý constant pool và stack map theo mặc định, rồi xác minh class file đầu ra:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;

public final class RewriteClassFile {
    public static void main(String[] args) throws IOException {
        ClassFile classFile = ClassFile.of(
                ClassFile.ConstantPoolSharingOption.SHARED_POOL,
                ClassFile.StackMapsOption.STACK_MAPS_WHEN_REQUIRED,
                ClassFile.DeadCodeOption.PATCH_DEAD_CODE);

        ClassModel original = classFile.parse(Path.of(args[0]));
        byte[] rewritten = classFile.transformClass(
                original, ClassTransform.ACCEPT_ALL);
        List<VerifyError> errors = classFile.verify(rewritten);

        if (!errors.isEmpty()) {
            throw new IllegalStateException(
                    "Class file verification failed: " + errors);
        }

        System.out.println("Class file transformed and verified.");
    }
}
~~~

`ClassTransform.ACCEPT_ALL` chuyển nguyên vẹn mọi element sang builder. Ví dụ minh họa cách cấu hình các hỗ trợ tự động trong một lần ghi lại class file. Trong transform thực tế, thay `ACCEPT_ALL` bằng `ClassTransform` hoặc `CodeTransform` của ứng dụng. Sau đó, `verify` trả về danh sách `VerifyError`; danh sách rỗng nghĩa là không phát hiện lỗi verification trong lần kiểm tra đó.

`verify` không chứng minh transform giữ đúng ý nghĩa nghiệp vụ, không xác nhận mọi linkage sẽ thành công trong môi trường chạy và không thay thế test tích hợp. Nó là một bước kiểm tra cấu trúc/type verification cần có trước khi nạp hoặc phát hành class file đã biến đổi.

## 13. API ổn định và các ví dụ preview cũ

Class-File API đã trải qua hai vòng preview trước khi trở thành API chuẩn:

| JDK | JEP | Trạng thái |
|---|---:|---|
| Java 22 | [JEP 457](https://openjdk.org/jeps/457) | Preview lần đầu |
| Java 23 | [JEP 466](https://openjdk.org/jeps/466) | Preview lần thứ hai |
| Java 24 | [JEP 484](https://openjdk.org/jeps/484) | Hoàn tất, API ổn định |
| Java 25–27 | — | Tiếp tục ổn định trong module `java.base` |

Trên JDK 24 trở lên, dùng trực tiếp `java.lang.classfile`, `java.lang.classfile.constantpool` và các package con; không cần `--enable-preview` hoặc `--add-modules`.

Một số ví dụ cũ trong JDK 22/23 dùng component preview như `java.lang.classfile.components.CodeStackTracker` để theo dõi operand stack và tính max stack. Không dùng chúng như API hiện hành của JDK 27. Với code hiện tại, hãy dùng stack map generation ổn định qua `ClassFile.StackMapsOption`, `ClassFile.DeadCodeOption` và `ClassHierarchyResolver` theo nhu cầu.

Không xây dựng bytecode mới dựa trên `jsr`, `jsr_w` hoặc `ret`. Đây là legacy jump-subroutine instructions, không phù hợp với stack map generation hiện đại và có thể khiến quá trình tự sinh stack map thất bại.

## 14. Nguyên tắc áp dụng

- Khi đọc constant pool, dùng `ClassModel.constantPool()` và iterator thay vì giả định mọi index đều có entry.
- Dùng `Utf8Entry.equalsString()` hoặc `PoolEntry.matches(...)` khi chỉ cần so sánh symbolic information.
- Khi ghi class file, ưu tiên symbolic factory methods để API tạo và tái sử dụng entry phụ thuộc.
- Dùng `SHARED_POOL` cho transform giữ lại nhiều thành phần; cân nhắc `NEW_POOL` khi xóa nhiều nội dung và muốn loại entry không còn dùng.
- Không lưu raw constant pool index hoặc BCI để dùng lại sau transform.
- Dùng `STACK_MAPS_WHEN_REQUIRED` trong hầu hết trường hợp; bật `GENERATE_STACK_MAPS` khi cần ép sinh frame để kiểm tra.
- Chỉ dùng `DROP_STACK_MAPS` khi có thể tự cung cấp stack map hợp lệ.
- Xử lý dead code có chủ đích; hiểu rằng `PATCH_DEAD_CODE` có thể thay unreachable code bằng dummy code.
- Cung cấp `ClassHierarchyResolver` nếu class hierarchy không thể được tìm thấy qua system class loader mặc định.
- Giữ branch target, exception handler và label nhất quán để stack map generator có đủ thông tin.
- Chọn `AttributesProcessingOption` theo yêu cầu tương thích của custom attribute; không giả định mọi metadata đều được API hiểu.
- Chạy `ClassFile.verify()` và kiểm thử class file đã transform trong môi trường class loader/module thực tế.

## Kết luận

Constant pool và stack map là hai phần có nhiều tham chiếu chéo trong class file. Class-File API giảm đáng kể công việc thủ công bằng cách tạo/tái sử dụng pool entry, ánh xạ lại index, giữ hoặc tái tạo stack map, xử lý dead code và mở rộng nhánh ngắn. Cơ chế mặc định `SHARED_POOL`, `STACK_MAPS_WHEN_REQUIRED` và `PATCH_DEAD_CODE` phù hợp với phần lớn transform thông thường. Khi class hierarchy, unreachable code hoặc custom attribute vượt khỏi thông tin API theo dõi, người viết transform phải cung cấp dữ liệu hoặc chính sách phù hợp và xác minh kết quả.

## Tài liệu tham khảo

- [JEP 484 — Class-File API (Final), JDK 24](https://openjdk.org/jeps/484)
- [JEP 466 — Class-File API (Second Preview), JDK 23](https://openjdk.org/jeps/466)
- [JEP 457 — Class-File API (Preview), JDK 22](https://openjdk.org/jeps/457)
- [Java SE 27 API — package java.lang.classfile.constantpool](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/package-summary.html)
- [Java SE 27 API — ConstantPool](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/ConstantPool.html)
- [Java SE 27 API — ConstantPoolBuilder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/constantpool/ConstantPoolBuilder.html)
- [Java SE 27 API — ClassFile.ConstantPoolSharingOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.ConstantPoolSharingOption.html)
- [Java SE 27 API — StackMapTableAttribute](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/attribute/StackMapTableAttribute.html)
- [Java SE 27 API — StackMapFrameInfo](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/attribute/StackMapFrameInfo.html)
- [Java SE 27 API — ClassFile.StackMapsOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html)
- [Java SE 27 API — ClassFile.DeadCodeOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.DeadCodeOption.html)
- [Java SE 27 API — ClassHierarchyResolver](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassHierarchyResolver.html)
- [Java SE 27 API — ClassFile.ClassHierarchyResolverOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.ClassHierarchyResolverOption.html)
- [Java SE 27 API — ClassFile.ShortJumpsOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.ShortJumpsOption.html)
- [Java SE 27 API — ClassFile.AttributesProcessingOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.AttributesProcessingOption.html)
- [Oracle Java 24 JVM Guide — Class-File API](https://docs.oracle.com/en/java/javase/24/vm/jvm-apis.html)
