# Reflection, MethodHandle và quyền truy cập tại runtime

Java cung cấp hai cơ chế quan trọng để làm việc với thành viên lớp khi chương trình đang chạy: **Reflection** và **MethodHandle**. Reflection cho phép khám phá lớp, trường, phương thức, constructor và annotation thông qua metadata runtime. MethodHandle cung cấp một tham chiếu có kiểu đến thao tác như gọi phương thức, đọc trường hoặc tạo đối tượng, với quy trình kiểm tra quyền truy cập thông qua đối tượng Lookup.

Hai cơ chế này chịu ảnh hưởng của quy tắc truy cập Java và hệ thống module JPMS. Một thành viên có thể tồn tại trong class file và được tìm thấy bằng reflection nhưng vẫn không thể truy cập sâu nếu package của module khai báo chưa được mở. Hiểu rõ sự khác nhau giữa exports, opens, quyền truy cập ngôn ngữ và quyền của Lookup giúp xây dựng framework, dependency injection, serializer, plugin và công cụ chẩn đoán runtime mà không phụ thuộc vào giả định sai về quyền truy cập.

## Mục tiêu

Sau bài học, bạn có thể:

- Dùng Reflection để khám phá lớp, trường, phương thức, constructor và annotation.
- Phân biệt truy cập theo quy tắc Java với khả năng bật quyền truy cập sâu.
- Giải thích vai trò của JPMS exports, opens và các tùy chọn dòng lệnh liên quan.
- Dùng MethodHandles.Lookup để tạo MethodHandle cho thao tác phù hợp.
- Phân biệt thời điểm kiểm tra quyền của Reflection và MethodHandle.
- Chọn cơ chế phù hợp cho framework và xử lý lỗi truy cập runtime có hệ thống.

## 1. Reflection dùng để làm gì?

Reflection là API cho phép chương trình kiểm tra và tương tác với cấu trúc lớp khi chạy. Các API chính nằm trong gói java.lang và java.lang.reflect.

Từ một đối tượng Class, chương trình có thể:

- Lấy tên lớp, lớp cha, interface và modifier.
- Liệt kê trường, phương thức và constructor.
- Đọc annotation và thông tin generic còn được lưu trong class file.
- Đọc hoặc ghi giá trị trường.
- Gọi phương thức và tạo instance.
- Kiểm tra các thuộc tính như bridge, synthetic, varargs và quyền truy cập.

Ví dụ khám phá một lớp:

~~~java
import java.lang.reflect.Field;
import java.lang.reflect.Method;

public class InspectType {
    public static void main(String[] args) {
        Class<?> type = java.util.ArrayList.class;

        System.out.println("name = " + type.getName());
        System.out.println("superclass = " + type.getSuperclass());

        for (Field field : type.getDeclaredFields()) {
            System.out.println("field: " + field);
        }

        for (Method method : type.getDeclaredMethods()) {
            System.out.println("method: " + method);
        }
    }
}
~~~

Reflection đặc biệt hữu ích khi framework không biết trước lớp cụ thể sẽ được ứng dụng cung cấp. Ví dụ, dependency injection có thể tìm constructor phù hợp; serializer có thể duyệt các trường; test framework có thể tìm phương thức mang annotation; plugin loader có thể kiểm tra interface mà lớp triển khai.

### 1.1. getMethods và getDeclaredMethods

Các API có tên gần giống nhau nhưng phạm vi khác nhau:

| API | Kết quả |
|---|---|
| getFields() | Các trường public của lớp và những lớp cha/interface liên quan theo quy tắc reflection |
| getDeclaredFields() | Các trường được khai báo trực tiếp trong lớp, gồm cả private và package-private |
| getMethods() | Các phương thức public của lớp và những phương thức public được kế thừa |
| getDeclaredMethods() | Các phương thức được khai báo trực tiếp trong lớp, gồm cả phương thức không public |
| getConstructors() | Các constructor public được khai báo trong lớp |
| getDeclaredConstructors() | Tất cả constructor được khai báo trực tiếp trong lớp |

Các phương thức getDeclared... không tự trả về thành viên được kế thừa. Kết quả liệt kê cũng không có thứ tự ổn định được bảo đảm; không nên dựa vào vị trí phần tử trong mảng để nhận diện một thành viên.

Ví dụ, getDeclaredMethod tìm phương thức được khai báo trực tiếp:

~~~java
Method method = type.getDeclaredMethod("calculate", int.class, int.class);
~~~

Đối số kiểu phải khớp với kiểu tham số đã khai báo. Với phương thức không có tham số, truyền một mảng Class rỗng hoặc không truyền đối số kiểu.

### 1.2. Reflection nhìn thấy gì từ generic?

Class file có thể giữ metadata generic trong Signature attribute. Reflection vì vậy có thể cung cấp cả kiểu đã xóa và kiểu generic:

~~~java
Field field = Repository.class.getDeclaredField("items");

System.out.println(field.getType());
System.out.println(field.getGenericType());
~~~

getType() trả về kiểu runtime đã xóa. getGenericType() có thể trả về ParameterizedType, TypeVariable, WildcardType hoặc GenericArrayType tùy khai báo.

Thông tin generic phản ánh khai báo trong class file. Nó không cho phép xác định chắc chắn kiểu phần tử thực tế của một object collection bất kỳ sau khi object được tạo.

## 2. Quyền truy cập Java và Reflection

Java có bốn mức truy cập thành viên phổ biến:

| Mức truy cập | Phạm vi ngôn ngữ |
|---|---|
| public | Có thể truy cập từ nơi phù hợp nếu lớp và module cho phép |
| protected | Trong cùng package hoặc theo quan hệ kế thừa với các ràng buộc của Java |
| package-private | Trong cùng package |
| private | Trong phạm vi lớp khai báo, cùng các quy tắc truy cập đặc biệt của lớp lồng nhau/nestmate |

Reflection không làm biến mất các quy tắc này. Việc lấy được đối tượng Field hoặc Method từ getDeclaredField/getDeclaredMethod không đồng nghĩa chương trình đã có quyền đọc hoặc gọi thành viên đó.

Ví dụ:

~~~java
class Account {
    private String email = "user@example.test";

    private void refresh() {
        System.out.println("refreshing");
    }
}
~~~

Chương trình có thể tìm trường private:

~~~java
Field field = Account.class.getDeclaredField("email");
~~~

Nhưng thao tác field.get(account) vẫn chịu kiểm tra truy cập. Nếu caller không có quyền truy cập thành viên theo quy tắc Java, thao tác có thể ném IllegalAccessException.

## 3. Bật quyền truy cập sâu với AccessibleObject

Field, Method và Constructor kế thừa từ AccessibleObject. API này cung cấp cơ chế yêu cầu bỏ qua một phần kiểm tra truy cập ngôn ngữ thông thường:

- canAccess(receiver) kiểm tra caller hiện tại có thể truy cập thành viên với receiver đã cho hay không.
- trySetAccessible() thử bật quyền truy cập sâu và trả về true hoặc false.
- setAccessible(true) yêu cầu bật quyền truy cập sâu; nếu module không cho phép, thao tác có thể ném InaccessibleObjectException.

Ví dụ:

~~~java
import java.lang.reflect.Field;

public class ReadPrivateField {
    public static String readEmail(Account account)
            throws ReflectiveOperationException {
        Field field = Account.class.getDeclaredField("email");

        if (!field.trySetAccessible()) {
            throw new IllegalAccessException(
                    "Package chứa Account chưa mở cho module gọi");
        }

        return (String) field.get(account);
    }
}
~~~

Đoạn mã chỉ thành công nếu caller có thể bật quyền truy cập sâu theo quy tắc module và runtime. Trong một ứng dụng classpath đơn giản, điều này thường dễ thực hiện hơn. Với named module, package khai báo Account có thể phải được mở cho module của caller.

### 3.1. canAccess và receiver

canAccess nhận đối tượng đích đối với thành viên instance. Với thành viên static, truyền null:

~~~java
Field instanceField = Account.class.getDeclaredField("email");
boolean instanceAllowed = instanceField.canAccess(account);

Field staticField = Settings.class.getDeclaredField("region");
boolean staticAllowed = staticField.canAccess(null);
~~~

Truyền receiver không phù hợp có thể gây IllegalArgumentException. canAccess kiểm tra quyền truy cập ở thời điểm gọi; nó không tự bật quyền truy cập sâu.

### 3.2. setAccessible không phải quyền bỏ qua mọi ranh giới

Trong cùng module, mã có thể bật quyền truy cập sâu theo các điều kiện của API. Giữa các module, quyền này phụ thuộc vào cách package được mở.

Với thành viên trong package của module khác, việc bật quyền truy cập sâu thường chỉ được phép nếu package đó được mở cho module của caller. Nếu điều kiện không thỏa mãn:

- trySetAccessible() trả về false.
- setAccessible(true) có thể ném InaccessibleObjectException.

Việc gọi setAccessible(true) không biến một package chưa mở thành package mở và không thay đổi module descriptor.

### 3.3. InaccessibleObjectException và IllegalAccessException

Hai exception này thường xuất hiện ở các giai đoạn khác nhau:

| Exception | Tình huống |
|---|---|
| IllegalAccessException | Một thao tác reflection như Field.get, Method.invoke hoặc Constructor.newInstance không có quyền truy cập cần thiết |
| InaccessibleObjectException | Không thể bật quyền truy cập sâu bằng setAccessible(true) do ràng buộc truy cập, thường liên quan đến module |

Nếu trySetAccessible() trả về false, nên báo rõ lớp, thành viên và package/module đang thiếu quyền. Không nên bắt lỗi rồi âm thầm bỏ qua, vì framework có thể tiếp tục chạy với trạng thái dữ liệu thiếu hoặc không nhất quán.

## 4. JPMS: readability, exports và opens

Java Platform Module System (JPMS) bổ sung ranh giới module vào mô hình truy cập. Trong named module, một package có thể được khai báo là xuất ra cho module khác, hoặc mở ra để cho phép reflection sâu.

Ba khái niệm cần phân biệt:

- **Readability:** module caller có quan hệ đọc module chứa API đích hay không.
- **Exports:** package được công khai để mã module khác dùng các kiểu và thành viên public theo quy tắc ngôn ngữ.
- **Opens:** package được mở cho reflection runtime sâu, kể cả việc truy cập các thành viên không public khi các điều kiện khác cho phép.

### 4.1. exports cho truy cập API thông thường

Giả sử module model có:

~~~java
module com.example.model {
    exports com.example.model.api;
}
~~~

Module ứng dụng khai báo phụ thuộc:

~~~java
module com.example.app {
    requires com.example.model;
}
~~~

Ứng dụng có thể dùng các kiểu public trong package com.example.model.api theo quy tắc truy cập Java. Package nội bộ không được exports sẽ không trở thành API thông thường cho module khác.

Exports không có nghĩa tất cả trường private trong package đều có thể được framework đọc bằng reflection. Nó công khai API theo quy tắc truy cập thông thường, không cấp quyền truy cập sâu vào mọi thành viên.

### 4.2. opens cho reflection sâu

Nếu framework cần đọc trường private trong package nội bộ, module có thể mở package cho đúng module framework:

~~~java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.orm;
}
~~~

Trong ví dụ này:

- com.example.model.api là API được xuất cho truy cập thông thường.
- com.example.model.internal được mở cho module com.example.orm để framework có thể thực hiện deep reflection theo các điều kiện của Java.

Opens không tự công khai package cho mã nguồn khác dùng trực tiếp. Nó chủ yếu cấp quyền truy cập reflective ở runtime.

### 4.3. open module

Một module có thể được khai báo là open module để mở tất cả package của nó cho reflection sâu:

~~~java
open module com.example.model {
    exports com.example.model.api;
}
~~~

Đây là phạm vi mở rộng hơn opens theo từng package. Chỉ nên dùng khi module thực sự cần cho phép framework truy cập sâu trên diện rộng; mở từng package cho module cụ thể giúp giới hạn quyền tốt hơn.

### 4.4. Module trên classpath

Các lớp chạy trên classpath thuộc unnamed module của class loader tương ứng. Unnamed module có cách công khai package rộng hơn named module và thường ít gặp rào cản deep reflection do JPMS. Khi chuyển thư viện từ classpath sang module path, hành vi truy cập có thể thay đổi vì package bắt đầu chịu quy tắc exports và opens của named module.

Đây là nguyên nhân phổ biến khiến một framework cũ hoạt động khi chạy trên classpath nhưng gặp lỗi InaccessibleObjectException sau khi ứng dụng chuyển sang module path hoặc dùng JDK có encapsulation mạnh hơn.

## 5. Tùy chọn dòng lệnh để điều chỉnh ranh giới module

Khi chưa thể sửa module descriptor của thư viện, JVM có một số tùy chọn hỗ trợ triển khai hoặc chuyển đổi:

| Tùy chọn | Tác dụng |
|---|---|
| --add-reads | Bổ sung quan hệ readability giữa hai module |
| --add-exports | Xuất một package cho module đích ở runtime |
| --add-opens | Mở một package cho deep reflection từ module đích |

Ví dụ:

~~~bash
java --add-opens com.example.model/com.example.model.internal=com.example.orm -m com.example.app/com.example.app.Main
~~~

Tùy chọn --add-opens có dạng:

~~~text
--add-opens source.module/package=target.module
~~~

Nó mở package được chỉ định từ source module cho target module. Đây là quyền runtime, không sửa module-info.class trong JAR gốc.

Ví dụ khác:

~~~bash
java --add-exports java.base/sun.nio.ch=ALL-UNNAMED -jar legacy-tool.jar
~~~

Đây là ví dụ mở một package nội bộ cho unnamed module để hỗ trợ một ứng dụng cũ. API nội bộ của JDK không phải hợp đồng ổn định; phụ thuộc vào chúng có thể gây lỗi khi nâng cấp JDK. Ưu tiên API công khai hoặc cập nhật thư viện để không cần tùy chọn mở rộng này.

Các tùy chọn này không nên được thêm hàng loạt chỉ để làm biến mất lỗi. Hãy xác định chính xác source module, package, target module và thao tác cần thực hiện. Dùng phạm vi nhỏ nhất cần thiết.

## 6. MethodHandle là gì?

MethodHandle là một đối tượng có kiểu đại diện cho một thao tác có thể gọi, chẳng hạn:

- Gọi phương thức instance hoặc static.
- Gọi constructor.
- Đọc hoặc ghi trường instance/static.
- Thực hiện một số thao tác chuyển tiếp hoặc kết hợp handle.

MethodHandle nằm trong gói java.lang.invoke. Khác với Method trong Reflection, MethodHandle có một MethodType xác định kiểu tham số và kiểu trả về. JVM có thể tối ưu lời gọi dựa trên kiểu này và các thông tin liên quan.

MethodHandle không tự động có quyền truy cập mọi thành viên. Quyền được kiểm tra khi tạo handle thông qua MethodHandles.Lookup.

## 7. MethodHandles.Lookup và quyền truy cập

Lookup là đối tượng đại diện cho quyền truy cập của một ngữ cảnh gọi. Nó quyết định thành viên nào có thể được tìm thấy và biến thành MethodHandle.

### 7.1. MethodHandles.lookup()

lookup() trả về Lookup gắn với lớp gọi phương thức này. Lookup thường có quyền truy cập tương ứng với vị trí mã nguồn gọi, bao gồm khả năng truy cập thành viên private trong chính lớp đó.

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class HandleExample {
    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        var lengthHandle = lookup.findVirtual(
                String.class,
                "length",
                MethodType.methodType(int.class)
        );

        int length = (int) lengthHandle.invokeExact("runtime");
        System.out.println(length);
    }
}
~~~

findVirtual tìm phương thức instance và nhận MethodType mô tả kiểu tham số cùng kiểu trả về. Trong ví dụ, String.length không có tham số và trả về int.

### 7.2. publicLookup()

publicLookup() cung cấp Lookup với quyền public hạn chế. Nó phù hợp khi chỉ cần truy cập thành viên public của kiểu public trong package được export phù hợp. Nó không phải cách để truy cập thành viên private hoặc package-private.

### 7.3. privateLookupIn()

privateLookupIn(targetClass, lookup) tạo một Lookup có quyền private trong targetClass nếu điều kiện module và quyền truy cập được đáp ứng. Khi đi qua ranh giới named module, caller module phải đọc target module và package của target phải được mở cho caller module.

Điều này có nghĩa opens trong module descriptor có thể cần thiết khi framework ở một module khác muốn tạo MethodHandle đến thành viên private.

Lookup được tạo ra là một capability có quyền truy cập cụ thể. Không nên chia sẻ một private Lookup hoặc các handle có quyền mạnh hơn mức mà bên nhận cần.

## 8. Tìm và tạo MethodHandle

MethodHandles.Lookup cung cấp nhiều phương thức find... cho các loại thành viên:

| API | Thao tác |
|---|---|
| findVirtual | Tìm phương thức instance có dispatch động |
| findStatic | Tìm phương thức static |
| findSpecial | Tìm phương thức được gọi theo ngữ nghĩa đặc biệt, ví dụ lời gọi super |
| findConstructor | Tìm constructor |
| findGetter | Tạo handle đọc trường instance |
| findSetter | Tạo handle ghi trường instance |
| findStaticGetter | Tạo handle đọc trường static |
| findStaticSetter | Tạo handle ghi trường static |

MethodType mô tả kiểu của handle. Ví dụ:

~~~java
MethodType type = MethodType.methodType(
        String.class,
        String.class,
        int.class
);
~~~

MethodType trên mô tả phương thức nhận String và int, trả về String.

### 8.1. Tạo handle cho phương thức static

~~~java
class TextTools {
    static String repeat(String text, int count) {
        return text.repeat(count);
    }
}

MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandle repeat = lookup.findStatic(
        TextTools.class,
        "repeat",
        MethodType.methodType(
                String.class,
                String.class,
                int.class
        )
);

String result = (String) repeat.invoke("JVM", 2);
~~~

Lookup phải có quyền truy cập phương thức. Nếu phương thức không public, quyền của lookup class, package, module và modifier của thành viên sẽ quyết định có tìm được handle hay không.

### 8.2. Tạo handle cho trường

~~~java
class UserProfile {
    public String name;
}

MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandle getter = lookup.findGetter(
        UserProfile.class,
        "name",
        String.class
);
MethodHandle setter = lookup.findSetter(
        UserProfile.class,
        "name",
        String.class
);

UserProfile user = new UserProfile();
setter.invoke(user, "Minh");
String name = (String) getter.invoke(user);
~~~

Kiểu tham số của getter bao gồm receiver UserProfile và kiểu trả về String. Setter nhận receiver cùng giá trị String và trả về void.

### 8.3. Tạo handle đến thành viên private qua privateLookupIn

Ví dụ dưới đây giả định package chứa Account được mở cho module của caller:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup callerLookup = MethodHandles.lookup();
MethodHandles.Lookup privateLookup =
        MethodHandles.privateLookupIn(Account.class, callerLookup);

MethodHandle emailGetter = privateLookup.findGetter(
        Account.class,
        "email",
        String.class
);

String email = (String) emailGetter.invokeExact(account);
~~~

Nếu package không mở hoặc caller module không có quan hệ readability cần thiết, privateLookupIn có thể thất bại với IllegalAccessException. Việc biết tên trường không đủ để có quyền truy cập nó.

## 9. invokeExact và invoke

MethodHandle có hai phương thức gọi quan trọng:

- invokeExact yêu cầu kiểu tại call site khớp chính xác với MethodType của handle.
- invoke cho phép JVM áp dụng một số chuyển đổi kiểu theo quy tắc asType để thích nghi kiểu call site với kiểu của handle.

Đây là các phương thức signature-polymorphic. Kiểu tham số và kiểu trả về tại vị trí gọi được compiler ghi vào descriptor bytecode của lời gọi.

Ví dụ:

~~~java
MethodHandle length = MethodHandles.lookup().findVirtual(
        String.class,
        "length",
        MethodType.methodType(int.class)
);

int exact = (int) length.invokeExact("JVM");
int adapted = (int) length.invoke("JVM");
~~~

Với invokeExact, cast kiểu trả về int là một phần quan trọng của kiểu call site. Nếu call site yêu cầu kiểu Object hoặc dùng một kiểu tham số khác với MethodType, lời gọi có thể ném WrongMethodTypeException.

invoke có khả năng thích nghi kiểu rộng hơn, nhưng các chuyển đổi vẫn phải hợp lệ. Nó không tự biến một kiểu không tương thích thành kiểu hợp lệ.

### 9.1. Kiểm tra quyền và kiểm tra kiểu xảy ra ở đâu?

Với MethodHandle được tạo bằng Lookup:

1. Lookup kiểm tra quyền truy cập khi tìm thành viên và tạo handle.
2. Nếu tạo handle thành công, handle mang theo quyền đã được cấp.
3. Mỗi lần invoke/invokeExact kiểm tra tính tương thích kiểu của call site theo quy tắc tương ứng.
4. Việc gọi đích thực hiện theo ngữ nghĩa của handle.

Vì vậy, MethodHandle có thể được xem như một capability: ai giữ handle có thể thực hiện thao tác mà handle đại diện, trong giới hạn kiểu và trạng thái của đối tượng đích.

## 10. Reflection và MethodHandle khác nhau thế nào?

| Khía cạnh | Reflection | MethodHandle |
|---|---|---|
| Đối tượng đại diện | Method, Field, Constructor | MethodHandle |
| Mô tả kiểu | Metadata của thành viên; tham số truyền qua Object[] trong nhiều API | MethodType rõ ràng |
| Kiểm tra quyền | Khi thao tác reflection; có thể yêu cầu bật quyền sâu qua AccessibleObject | Khi tạo handle thông qua Lookup |
| Gọi phương thức | Method.invoke(receiver, args...) | invoke hoặc invokeExact |
| Xử lý exception từ đích | Method.invoke thường bọc exception đích trong InvocationTargetException | Exception đích được ném trực tiếp theo kiểu của handle |
| Kiểu dữ liệu | Thường có boxing/unboxing và Object | Kiểu tĩnh, có thể dùng primitive trực tiếp |
| Kết hợp thao tác | Chủ yếu khám phá và gọi thành viên | Có thể lọc, ghép, đổi kiểu và kết hợp handle |
| Trường hợp thường dùng | Công cụ khám phá, annotation, framework dựa trên metadata | Cơ chế gọi động có kiểu, adapter, dispatch và tối ưu runtime |

Không nên kết luận MethodHandle luôn nhanh hơn Reflection trong mọi chương trình. Hiệu năng phụ thuộc JDK, cách dùng, mức độ ổn định của call site, warmup và khả năng tối ưu của JIT. Chọn theo ngữ nghĩa, mô hình quyền truy cập và khả năng bảo trì trước; chỉ tối ưu sau khi đo workload đại diện.

### 10.1. Khác biệt về exception

Reflection:

~~~java
try {
    method.invoke(target, arguments);
} catch (InvocationTargetException e) {
    Throwable original = e.getCause();
    // Xử lý exception do phương thức đích ném ra
}
~~~

MethodHandle:

~~~java
try {
    handle.invokeExact(target);
} catch (Throwable error) {
    // Exception từ thao tác đích được truyền trực tiếp
}
~~~

Các lời gọi invoke và invokeExact khai báo có thể ném Throwable, vì vậy mã gọi thường cần xử lý hoặc khai báo phù hợp.

## 11. Reflection và MethodHandle trong môi trường module

Khi framework chạy trong named module và truy cập một lớp thuộc module khác, cần kiểm tra ba lớp điều kiện:

1. Caller có thể nhìn thấy module và kiểu đích theo quan hệ module phù hợp hay không.
2. Package có được export cho truy cập API thông thường hay open cho deep reflection hay không.
3. Thành viên có đáp ứng quy tắc public/protected/package-private/private và quyền của Lookup hay không.

Ví dụ, module model:

~~~java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.entity to com.example.orm;
}
~~~

Module ORM:

~~~java
module com.example.orm {
    requires com.example.model;
}
~~~

Framework ORM có thể dùng reflection sâu hoặc privateLookupIn để truy cập thành viên private trong package com.example.model.entity theo các điều kiện được mở. Một module khác chỉ cần API công khai nên chỉ dùng package com.example.model.api.

Nếu module entity không được mở cho ORM:

- Reflection có thể tìm thấy Field bằng getDeclaredField nhưng trySetAccessible() trả về false.
- setAccessible(true) có thể ném InaccessibleObjectException.
- privateLookupIn có thể thất bại với IllegalAccessException.

Đây là lỗi cấu hình ranh giới module, không phải lỗi do tên trường hoặc tên phương thức sai.

## 12. Quy trình chẩn đoán lỗi truy cập runtime

Khi Reflection hoặc MethodHandle thất bại, hãy kiểm tra theo trình tự:

1. Ghi lại tên lớp, tên thành viên, modifier và package khai báo.
2. Xác định lớp thuộc named module hay unnamed module; ghi lại tên module của caller và target.
3. Kiểm tra module descriptor: requires, exports và opens.
4. Với reflection, kiểm tra canAccess và kết quả trySetAccessible; phân biệt IllegalAccessException với InaccessibleObjectException.
5. Với MethodHandle, xác định Lookup được tạo ở lớp nào, còn những quyền gì và có đủ quyền với target hay không.
6. Nếu dùng privateLookupIn, xác nhận caller module đọc target module và target package mở cho caller.
7. Nếu cần tùy chọn tạm thời, dùng --add-opens hoặc --add-exports đúng package và đúng module đích.
8. Ưu tiên sửa module descriptor hoặc cập nhật framework để dùng API công khai khi có thể; tránh mở toàn bộ module nếu chỉ một package cần truy cập.

Thông báo lỗi thường chứa tên module và package bị chặn. Giữ nguyên thông báo đầy đủ khi chẩn đoán vì nó giúp xác định chính xác chiều mở package.

## 13. Lưu ý khi thiết kế framework

Reflection và MethodHandle là công cụ mạnh nhưng làm tăng mức phụ thuộc của framework vào cấu trúc lớp của ứng dụng. Một số nguyên tắc giúp hệ thống ổn định hơn:

- Ưu tiên constructor, method hoặc API public được thiết kế cho extension trước khi truy cập private field.
- Nếu cần deep reflection, tài liệu hóa package nào cần opens và module framework nào cần được cấp quyền.
- Dùng trySetAccessible để xử lý trường hợp quyền không được cấp một cách có chủ đích.
- Không yêu cầu người dùng mở tất cả package của module nếu chỉ một package nội bộ cần thiết.
- Chỉ tạo private Lookup ở thành phần cần quyền đó; tránh phát tán Lookup mạnh hoặc MethodHandle riêng tư không cần thiết.
- Cache metadata hoặc handle khi phù hợp, nhưng lưu ý class loader và vòng đời của lớp để tránh giữ class loader không còn dùng được.
- Lọc bridge hoặc synthetic method khi liệt kê API nguồn nếu mục tiêu của framework yêu cầu; giữ lại chúng khi cần phân tích dispatch thực tế.
- Kiểm tra trên cả classpath và module path nếu thư viện tuyên bố hỗ trợ hai chế độ triển khai.

MethodHandle có thể được truyền cho thành phần khác như một capability. Khi trao một handle, hãy xem xét bên nhận có thực sự cần quyền gọi thao tác đó hay không.

## 14. Ví dụ tổng hợp: một framework đọc trường cấu hình

Giả sử framework cần đọc trường private của lớp cấu hình do ứng dụng cung cấp. Với Reflection:

~~~java
Field field = AppConfig.class.getDeclaredField("endpoint");
if (!field.trySetAccessible()) {
    throw new IllegalStateException(
            "Module ứng dụng phải mở package cấu hình cho framework");
}

String endpoint = (String) field.get(config);
~~~

Với MethodHandle:

~~~java
MethodHandles.Lookup lookup = MethodHandles.privateLookupIn(
        AppConfig.class,
        MethodHandles.lookup()
);

MethodHandle getter = lookup.findGetter(
        AppConfig.class,
        "endpoint",
        String.class
);

String endpoint = (String) getter.invokeExact(config);
~~~

Trong cả hai trường hợp, package chứa AppConfig phải cho phép quyền truy cập sâu từ module framework. Khác biệt là Reflection thực hiện thao tác thông qua Field và trạng thái accessible của nó; MethodHandle tạo một handle có kiểu với quyền được kiểm tra khi tạo.

Nếu framework chỉ cần giá trị qua API, phương án tốt hơn thường là cung cấp getter public hoặc interface cấu hình. Khi đó, ứng dụng không phải mở package nội bộ cho framework.

## 15. Những nhầm lẫn thường gặp

1. **“getDeclaredField tìm được trường nghĩa là đọc được trường.”** Không đúng. Tìm metadata và có quyền truy cập là hai bước riêng.
2. **“setAccessible(true) luôn bỏ qua private.”** Không đúng. JPMS có thể chặn deep reflection nếu package không mở cho caller.
3. **“exports và opens giống nhau.”** Không đúng. exports công khai API theo quy tắc truy cập thông thường; opens cho phép deep reflection ở runtime.
4. **“Mở package cho một module đồng nghĩa mọi module đều truy cập được.”** Không đúng. Qualified opens có thể giới hạn module nhận quyền.
5. **“MethodHandles.lookup() luôn có quyền private với mọi lớp.”** Không đúng. Lookup gắn với ngữ cảnh gọi và quyền của nó bị giới hạn bởi lớp, package và module.
6. **“privateLookupIn chỉ cần biết tên lớp.”** Không đúng. Khi đi qua ranh giới named module, còn cần readability và package mở cho caller.
7. **“MethodHandle kiểm tra quyền private ở mỗi lần gọi.”** Thông thường quyền truy cập được kiểm tra khi tạo handle qua Lookup; handle đã tạo mang quyền đó.
8. **“MethodHandle luôn nhanh hơn Reflection.”** Không thể khẳng định chung. Cần đo trên JDK và workload thực tế.
9. **“Unnamed module và named module có cùng chính sách encapsulation.”** Không đúng. Named module áp dụng ranh giới exports/opens rõ ràng; unnamed module có cách công khai package rộng hơn.

## Kết luận

Reflection cho phép khám phá và thao tác với cấu trúc lớp tại runtime. MethodHandle cung cấp các thao tác có kiểu, được tạo thông qua quyền của MethodHandles.Lookup. Cả hai đều chịu ảnh hưởng của modifier Java và ranh giới module; việc tìm được một thành viên không tự động cấp quyền truy cập nó.

Trong JPMS, exports phục vụ truy cập API thông thường, còn opens cấp quyền deep reflection cho package được chỉ định. Reflection dùng AccessibleObject để kiểm tra hoặc yêu cầu bật quyền truy cập sâu; MethodHandle kiểm tra quyền khi tạo handle qua Lookup. Khi thiết kế framework hoặc điều tra lỗi runtime, hãy xác định đúng caller module, target module, package, modifier và loại quyền cần thiết. Ưu tiên API công khai và chỉ mở package trong phạm vi nhỏ nhất cần dùng.
