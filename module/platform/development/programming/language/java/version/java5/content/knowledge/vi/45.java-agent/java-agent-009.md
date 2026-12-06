# Giới hạn thay đổi cấu trúc lớp khi định nghĩa lại

## 1. Redefinition trong Java Instrumentation

Java Instrumentation cho phép agent thay thế định nghĩa bytecode của một class đã được JVM nạp. Cơ chế này hữu ích cho profiling, quan sát runtime, hot patch có kiểm soát và một số công cụ hỗ trợ phát triển.

API chính là `Instrumentation.redefineClasses(ClassDefinition...)`. Agent cung cấp class đang tồn tại và bytecode mới của chính class đó. JVM kiểm tra định nghĩa mới, sau đó áp dụng nếu runtime hỗ trợ và class đáp ứng các giới hạn redefinition.

Redefinition không phải cơ chế thay thế tùy ý cấu trúc object đang tồn tại. JVM phải giữ tương thích với instance đã được tạo, field layout, quan hệ kế thừa và các frame đang chạy. Vì vậy, phạm vi thay đổi chủ yếu là phần triển khai method cùng một số metadata của class.

## 2. Những gì có thể thay đổi

Trong phạm vi JVM cho phép, định nghĩa mới có thể thay đổi:

- Bytecode bên trong thân method và constructor.
- Constant pool được dùng bởi class.
- Một số class-file attributes và metadata không làm thay đổi schema của class.
- Nội dung method để sửa lỗi hoặc thêm instrumentation logic.

Ví dụ, method `calculateTotal()` có thể được thay bằng implementation mới nhưng vẫn giữ nguyên tên, kiểu trả về, tham số và modifier của method đó.

Redefinition không tạo một class mới có cùng tên. Nó cập nhật định nghĩa của class đã nạp trong JVM hiện tại; các object hiện có vẫn là instance của cùng class identity.

## 3. Những thay đổi cấu trúc bị giới hạn

Redefinition và retransformation không cho phép thay đổi tùy ý schema của class. Các thay đổi sau thường bị từ chối:

| Thay đổi | Được phép khi redefine/retransform? | Lý do |
| --- | --- | --- |
| Thay thân method nhưng giữ signature | Có, nếu bytecode mới hợp lệ | Không đổi schema member |
| Thêm field | Không | Làm thay đổi layout/state của instance hoặc class |
| Xóa field | Không | Instance và code đã nạp có thể còn phụ thuộc field |
| Đổi tên field | Không | Là thay đổi cấu trúc member |
| Thêm method | Không | Làm thay đổi schema class |
| Xóa method | Không | Call site và class khác có thể còn tham chiếu |
| Đổi tên method | Không | Là thay đổi cấu trúc member |
| Đổi kiểu tham số hoặc kiểu trả về | Không | Thay đổi method descriptor |
| Đổi kiểu field | Không | Thay đổi field descriptor |
| Đổi superclass hoặc danh sách interface | Không | Làm thay đổi quan hệ kiểu và dispatch |
| Đổi modifier làm thay đổi schema | Không | Có thể làm thay đổi quyền truy cập và hợp đồng class |

Một thay đổi source nhỏ vẫn có thể là thay đổi schema. Ví dụ thêm một overload method hoặc thêm field `private` cũng không trở thành hợp lệ chỉ vì code bên ngoài không truy cập trực tiếp member đó.

## 4. Ví dụ: thay implementation nhưng giữ nguyên schema

Giả sử class ban đầu:

~~~java
package com.example.billing;

public class PriceCalculator {
    public int total(int unitPrice, int quantity) {
        return unitPrice * quantity;
    }
}
~~~

Một phiên bản thay thế có thể sửa cách tính nhưng giữ nguyên:

- Tên class `com.example.billing.PriceCalculator`.
- Superclass và interface.
- Tên method `total`.
- Kiểu tham số `int, int`.
- Kiểu trả về `int`.
- Modifier của class và method.
- Danh sách field và method.

Ví dụ thay thân method để kiểm tra dữ liệu:

~~~java
public int total(int unitPrice, int quantity) {
    if (unitPrice < 0 || quantity < 0) {
        throw new IllegalArgumentException("Negative input");
    }
    return unitPrice * quantity;
}
~~~

Điểm cốt lõi là thay đổi implementation bên trong method mà không thay đổi tên, descriptor hoặc cấu trúc class. Nếu cần phát hiện overflow, có thể thêm logic tương ứng nhưng phải dùng API phù hợp với phiên bản JDK mục tiêu.

## 5. Vì sao JVM không cho thêm field hoặc method?

Một object có thể đã được tạo từ lâu và đang được nhiều thread sử dụng. JVM đã cấp phát vùng nhớ theo layout của class tại thời điểm định nghĩa được nạp. Nếu redefine thêm field instance, JVM phải thay đổi layout của mọi object hiện có hoặc tạo ra một quy tắc truy cập phức tạp cho object cũ và mới.

Thêm/xóa method cũng có thể ảnh hưởng:

- Method resolution của bytecode đã được biên dịch.
- Call site, reflection và framework metadata.
- Override/dispatch trong hệ thống kế thừa.
- Các class khác đã được verify và liên kết với định nghĩa hiện tại.

Vì vậy, API chuẩn đặt giới hạn schema để giữ tính nhất quán của class identity và các object đang tồn tại.

## 6. Instance và static state không được khởi tạo lại

Khi redefine một class:

- Các instance hiện có vẫn tồn tại và giữ state hiện tại.
- Giá trị static field hiện tại được giữ nguyên.
- Class initializer `<clinit>` không được chạy lại chỉ vì redefine.
- Constructor không được gọi lại trên các instance đang tồn tại.

Ví dụ, nếu `PriceCalculator` có static counter, redefine method không làm counter tự reset về giá trị ban đầu. Nếu logic mới cần thay đổi state, hãy thiết kế một API migration rõ ràng và thực hiện bằng code ứng dụng có kiểm soát.

Không dùng class redefinition như một cách reset singleton hoặc tái tạo object graph.

## 7. Các stack frame đang chạy

Nếu một thread đang thực thi method của class tại thời điểm redefine, frame đang hoạt động tiếp tục chạy bytecode cũ. Những lần gọi method mới sau khi redefinition được áp dụng sẽ dùng implementation mới.

Điều này có nghĩa trong một khoảng thời gian ngắn, cùng một class có thể có:

- Frame đang chạy từ implementation trước.
- Lời gọi method mới đi vào implementation sau.

Ứng dụng không nên giả định mọi thread chuyển sang implementation mới cùng một thời điểm logic. Khi thay đổi hành vi có ảnh hưởng đến invariant hoặc protocol, cần phối hợp rollout ở cấp ứng dụng, ví dụ chặn nhận request mới, chờ tác vụ cũ hoàn tất rồi mới redefine.

## 8. Redefine và retransform khác nhau thế nào?

Instrumentation có hai cơ chế liên quan nhưng không đồng nhất:

| Cơ chế | API | Mục đích |
| --- | --- | --- |
| Redefinition | `redefineClasses()` | Cung cấp trực tiếp bytecode mới cho các class đã nạp |
| Retransformation | `retransformClasses()` | Yêu cầu JVM tạo lại định nghĩa class đã nạp qua pipeline transformer theo quy tắc retransformation |

Redefinition có từ Java 5. Retransformation và capability tương ứng được bổ sung từ Java 6.

Với retransformation, JVM chạy lại các transformer có đăng ký retransformation-capable; đầu vào và kết quả của các transformer không hỗ trợ retransformation được xử lý theo quy tắc API. Agent không nên giả định đây là thao tác gọi lại mọi transformer giống hệt từ đầu.

Cả hai cơ chế đều chịu giới hạn thay đổi cấu trúc class. Chọn API theo mục tiêu:

- Có sẵn bytecode thay thế và muốn áp dụng trực tiếp: cân nhắc redefine.
- Muốn JVM chạy lại pipeline transformer cho class đã nạp: cân nhắc retransform.

## 9. Khai báo capability trong manifest

Agent muốn redefine class phải yêu cầu capability trong manifest:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.agent.PatchAgent
Can-Redefine-Classes: true
~~~

Agent muốn retransform class phải yêu cầu capability tương ứng:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.agent.PatchAgent
Can-Retransform-Classes: true
~~~

Chỉ khai báo capability thật sự cần. Capability phải được yêu cầu khi JVM nạp agent; không thể tùy ý bật sau khi `premain` đã chạy.

## 10. Kiểm tra khả năng và class có thể sửa

Trước khi thực hiện thao tác, kiểm tra capability và khả năng sửa class:

~~~java
import java.lang.instrument.Instrumentation;

static void checkRedefinition(
        Instrumentation instrumentation,
        Class<?> targetClass) {

    if (!instrumentation.isRedefineClassesSupported()) {
        throw new UnsupportedOperationException(
                "JVM does not support class redefinition");
    }

    if (!instrumentation.isModifiableClass(targetClass)) {
        throw new IllegalArgumentException(
                "Target class is not modifiable: "
                + targetClass.getName());
    }
}
~~~

`isRedefineClassesSupported()` kiểm tra JVM có hỗ trợ capability hay không. `isModifiableClass()` kiểm tra class cụ thể có thể được redefine/retransform theo runtime hiện tại hay không.

Hai phép kiểm tra này không bảo đảm bytecode mới sẽ hợp lệ. JVM vẫn phải xác minh class file và các giới hạn schema khi thực hiện thao tác.

## 11. Ví dụ gọi redefineClasses

`ClassDefinition` kết hợp đối tượng `Class<?>` đang nạp với byte array của class file thay thế:

~~~java
import java.lang.instrument.ClassDefinition;
import java.lang.instrument.Instrumentation;
import java.lang.instrument.UnmodifiableClassException;

static void redefine(
        Instrumentation instrumentation,
        Class<?> targetClass,
        byte[] replacementBytes)
        throws Exception {

    if (!instrumentation.isRedefineClassesSupported()) {
        throw new UnsupportedOperationException(
                "Redefinition is not supported");
    }
    if (!instrumentation.isModifiableClass(targetClass)) {
        throw new UnmodifiableClassException(
                targetClass.getName());
    }

    ClassDefinition definition =
            new ClassDefinition(targetClass, replacementBytes);
    instrumentation.redefineClasses(
            new ClassDefinition[] { definition });
}
~~~

`replacementBytes` phải là bytecode của đúng class tương ứng, có binary name khớp với `targetClass` và đáp ứng các ràng buộc schema. Trong ứng dụng thật, lấy bytecode từ artifact đã được xác minh; không nhận class bytes tùy ý từ request hoặc nguồn không tin cậy.

Ví dụ dùng `throws Exception` để tập trung vào API chính. Code production nên xử lý cụ thể `ClassNotFoundException`, `UnmodifiableClassException`, lỗi đọc artifact và lỗi định dạng/verification.

## 12. Những lỗi có thể gặp

| Lỗi | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `UnsupportedOperationException` | JVM không hỗ trợ capability hoặc capability chưa được yêu cầu | Kiểm tra manifest và support flag |
| `UnmodifiableClassException` | Class không được phép sửa trong runtime này | Kiểm tra `isModifiableClass()` và loại class |
| `ClassFormatError` | Bytecode thay thế sai định dạng | Kiểm tra class file và compiler target |
| `VerifyError` | Bytecode không vượt qua verifier | Kiểm tra stack map/frame và type flow |
| `NoClassDefFoundError` | Bytecode tham chiếu type không có trong runtime | Kiểm tra dependency và class loader |
| `ClassNotFoundException` | Class được định danh trong định nghĩa không thể tìm thấy theo yêu cầu | Kiểm tra class identity và artifact |
| `LinkageError` | Định nghĩa mới xung đột với trạng thái liên kết hiện có | So sánh schema và dependency |
| `IllegalArgumentException` | Đối số, class definition hoặc tập class không hợp lệ | Kiểm tra từng `ClassDefinition` |

Khi một lần gọi redefine nhiều class thất bại, không thiết kế ứng dụng dựa trên giả định một phần class đã được cập nhật. API áp dụng tập định nghĩa như một thao tác; nếu thất bại, xử lý như một lần cập nhật không thành công và xác minh trạng thái theo công cụ/runtime phù hợp.

## 13. Tập nhiều class và tính nhất quán

`redefineClasses()` nhận một mảng `ClassDefinition`. Điều này hữu ích khi nhiều class có thay đổi method body cần được áp dụng cùng một lần thao tác.

Trước khi gửi mảng:

- Xác nhận từng class hỗ trợ modification.
- Xác nhận bytecode của từng class khớp đúng binary name.
- Kiểm tra quan hệ phụ thuộc giữa các class.
- Giữ schema của từng class tương thích.
- Test toàn bộ tập class trong runtime tương đương.

Không chia một thay đổi logic phụ thuộc lẫn nhau thành nhiều lần redefine rời rạc nếu ứng dụng có thể quan sát trạng thái trung gian. Dù thao tác API có tính chất áp dụng tập định nghĩa, nó không thay thế transaction nghiệp vụ hoặc coordination giữa các thread.

## 14. Class nào thường không thể sửa?

Một số loại class không thể redefine trong nhiều runtime, chẳng hạn:

- Primitive class.
- Array class.
- Class mà JVM báo không modifiable.
- Một số class nền tảng hoặc class đặc biệt bị implementation loại trừ.

Không hardcode danh sách class bị cấm theo suy đoán. Dùng `isModifiableClass()` trên đúng JVM mục tiêu và xử lý trường hợp không hỗ trợ.

## 15. Transformer và giới hạn schema

`ClassFileTransformer` có thể biến đổi bytecode khi class được nạp. Với class chưa được định nghĩa lần đầu, transformer có thể tạo class file theo thiết kế agent, miễn là bytecode hợp lệ và đáp ứng verifier.

Với class đã được nạp, retransformation/redefinition chịu giới hạn schema nghiêm ngặt. Một transformer có thể hoạt động khi load-time nhưng thất bại khi được gọi lại cho class đã nạp nếu nó cố thêm field hoặc method.

Do đó:

- Tách logic transform load-time khỏi logic transform retransformation nếu cần.
- Đăng ký transformer retransformation-capable chỉ khi có nhu cầu.
- Không giả định transformer có thể thêm field vào class đã nạp.
- Kiểm thử riêng class load mới, redefine và retransform.

## 16. Chiến lược thay đổi thiết kế khi cần thêm state hoặc method

Nếu bản sửa cần thêm field hoặc method, hãy xem lại thiết kế thay vì cố vượt giới hạn redefinition:

- Đặt state mới trong một registry bên ngoài, ví dụ map gắn với object identity, nếu lifecycle và memory retention được kiểm soát.
- Dùng một collaborator/service mới và điều hướng lời gọi qua API đã tồn tại.
- Tạo phiên bản class mới và chuyển dần nơi khởi tạo sang phiên bản đó.
- Restart process theo rollout có kiểm soát nếu thay đổi schema là bắt buộc.

Registry ngoài object có thể gây memory leak nếu giữ reference mạnh đến object đã chết. Nếu dùng `WeakHashMap`, cần hiểu equality/hashCode và semantics của key; không dùng giải pháp này như một cách tự động an toàn cho mọi object.

Với thay đổi cấu trúc lớn, triển khai version mới của ứng dụng và restart thường dễ kiểm soát hơn việc cố hot-redefine.

## 17. Quy trình an toàn trước khi redefine

1. Xác định class mục tiêu và binary name.
2. Kiểm tra capability redefine và `isModifiableClass()`.
3. Lấy bytecode mới từ artifact đã review và xác minh digest.
4. So sánh schema cũ/mới: field, method, descriptor, modifier, superclass và interfaces.
5. Kiểm tra verifier, dependency và compatibility trên JDK đích.
6. Thực hiện trong staging với workload đại diện.
7. Xác định cách xử lý request/frame đang chạy và state hiện tại.
8. Theo dõi exception, latency, linkage error và hành vi sau khi áp dụng.
9. Nếu thất bại, giữ process ở trạng thái an toàn theo runbook; không thử fallback sang bytecode khác không được duyệt.

Redefinition là thao tác runtime nhạy cảm. Chỉ cho phép agent đã xác minh thực hiện, giới hạn class/package mục tiêu và ghi nhận release ID của bytecode thay thế.

## 18. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Thêm field private rồi redefine | Field mới vẫn làm thay đổi schema | Dùng state ngoài object hoặc phát hành class version mới |
| Thêm overload method | Đây là thay đổi schema method | Giữ signature hiện có hoặc restart với artifact mới |
| Đổi kiểu trả về | Method descriptor thay đổi | Tạo API version mới |
| Đổi superclass/interface | Thay đổi quan hệ kiểu và dispatch | Triển khai class version mới |
| Nghĩ static initializer chạy lại | Redefinition không khởi tạo lại class | Thiết kế migration state riêng |
| Nghĩ frame đang chạy chuyển ngay sang bytecode mới | Active frame tiếp tục bytecode cũ | Phối hợp drain request hoặc chấp nhận chuyển tiếp có kiểm soát |
| Bỏ qua `isModifiableClass()` | Một số class không thể sửa | Kiểm tra trước và xử lý không hỗ trợ |
| Dùng redefine khi muốn chạy lại transformer | Hai API có semantics khác nhau | Chọn `retransformClasses()` khi cần pipeline transformer |
| Coi transformer load-time và retransformation giống nhau | Giới hạn schema của class đã nạp khác với class đang load | Test riêng từng lifecycle |
| Tin rằng redefine là rollback toàn ứng dụng | API chỉ tác động định nghĩa class trong JVM | Có artifact/version trước và runbook rollback |

## 19. Bài tập tự kiểm tra

### Bài 1: Thay thân method

Có thể thay implementation của method mà giữ nguyên tên, tham số và kiểu trả về không?

**Đáp án:** Có, nếu bytecode hợp lệ, class modifiable và JVM hỗ trợ redefinition.

### Bài 2: Thêm field

Vì sao thêm một field private vẫn không được phép khi redefine?

**Đáp án:** Field là một phần schema class. Quyền truy cập private không làm thay đổi layout/state trở thành hợp lệ.

### Bài 3: Static initializer

Redefine class có chạy lại `<clinit>` và reset static field không?

**Đáp án:** Không. Giá trị static hiện tại được giữ và class initializer không tự chạy lại.

### Bài 4: Active frame

Một thread đang chạy method tại thời điểm redefine sẽ dùng bytecode nào để hoàn tất frame đó?

**Đáp án:** Frame đang hoạt động tiếp tục bytecode cũ; lời gọi mới sau khi áp dụng dùng implementation mới.

### Bài 5: Redefine và retransform

Khi nào nên chọn retransform thay vì redefine?

**Đáp án:** Khi muốn JVM chạy lại pipeline transformer có hỗ trợ retransformation cho class đã nạp.

### Bài 6: Capability

Manifest không yêu cầu `Can-Redefine-Classes: true`. Agent có thể tự bật capability này trong premain không?

**Đáp án:** Không. Capability phải được yêu cầu khi JVM nạp agent và runtime phải hỗ trợ.

### Bài 7: Class modifiable

Kiểm tra API nào trước khi sửa một class cụ thể?

**Đáp án:** `Instrumentation.isModifiableClass(targetClass)`, cùng với `isRedefineClassesSupported()` hoặc `isRetransformClassesSupported()` tùy thao tác.

### Bài 8: Cần thêm state

Một bản sửa cần thêm field để lưu state mới. Hướng xử lý phù hợp là gì?

**Đáp án:** Dùng state ngoài object với lifecycle được kiểm soát, collaborator/API mới hoặc phát hành class version mới và restart có kế hoạch.

## 20. Tài liệu đối chiếu

- [Java SE 25 API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): redefineClasses, retransformClasses, capability và giới hạn class modification.
- [Java SE 25 API — ClassDefinition](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html): cặp class đã nạp và bytecode định nghĩa mới.
- [Java SE 25 API — UnmodifiableClassException](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/UnmodifiableClassException.html): class không thể redefine hoặc retransform.
- [Java SE 25 API — ClassFileTransformer](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): contract của transformer và retransformation.
- [JVMTI Specification — RedefineClasses](https://docs.oracle.com/en/java/javase/25/docs/specs/jvmti.html#RedefineClasses): các giới hạn cấu trúc và hành vi của class redefinition.

**Ghi nhớ:** Redefinition cho phép thay đổi implementation trong khi giữ nguyên schema class. Không thêm, xóa hoặc đổi tên field/method; không đổi descriptor hay quan hệ kế thừa. Instance và static state hiện tại được giữ, frame đang chạy tiếp tục bytecode cũ. Kiểm tra capability, modifiability và bytecode đã xác minh trước khi áp dụng.
