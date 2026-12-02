# Địa chỉ bộ nhớ, con trỏ và tham chiếu ở mức khái niệm

## 1. Vì sao cần hiểu địa chỉ, con trỏ và tham chiếu?

Một chương trình xử lý dữ liệu không chỉ cần biết **giá trị là gì**, mà đôi khi còn phải biết **giá trị đang nằm ở đâu**, **ai được phép truy cập**, **nó còn tồn tại bao lâu** và **hai tên có đang dùng chung dữ liệu hay không**.

Hãy xem hai trường hợp Python:

~~~python
x = 10
y = x
x = 20
print(y)  # 10

a = [10]
b = a
a[0] = 20
print(b)  # [20]
~~~

Trường hợp đầu, `int` là đối tượng bất biến nên việc gán lại `x` không sửa giá trị mà `y` đang chỉ tới. Trường hợp sau, `a` và `b` cùng tham chiếu đến một **đối tượng list có thể thay đổi**, nên việc sửa list qua `a` được quan sát qua `b`.

Ở tầng thấp hơn, một chương trình C có thể thao tác trực tiếp với **con trỏ**:

~~~c
int value = 10;
int *p = &value;
*p = 20;
/* value bây giờ là 20 */
~~~

Ở đây `p` chứa một giá trị con trỏ dùng để **chỉ tới đối tượng `value`**; `*p` biểu diễn đối tượng tại vị trí con trỏ hợp lệ ấy.

Những ví dụ này dẫn đến các câu hỏi trung tâm của bài học:

- **Địa chỉ bộ nhớ (memory address)** là gì?
- **Con trỏ (pointer)** chứa gì và cho phép làm gì?
- **Tham chiếu (reference)** có phải lúc nào cũng giống con trỏ không?
- Vì sao nhiều tên có thể nhìn thấy cùng một thay đổi?
- Tại sao chương trình có thể lỗi khi dùng địa chỉ sau khi dữ liệu đã hết thời gian sống?
- Khi nào cần `malloc`, `free`, garbage collector hoặc cơ chế ownership?
- Những khái niệm này liên quan thế nào tới mảng, danh sách liên kết, bộ đệm mạng và hệ điều hành?

Bài thuộc chương **Chương trình và bộ nhớ** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Người học sẽ kết nối biểu diễn thông tin, kiểu dữ liệu, cấu trúc dữ liệu, thuật toán, chi phí truy cập, cách hệ điều hành quản lý bộ nhớ và những lỗi an toàn thường gặp.

### 1.1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân biệt **giá trị, biến, đối tượng, vùng lưu trữ, địa chỉ và liên kết tên**.
2. Đọc cú pháp `&`, `*`, `T *p` trong C theo ngữ cảnh.
3. Giải thích `p` khác `*p` và cập nhật qua con trỏ ảnh hưởng đối tượng gốc thế nào.
4. Hiểu mảng lưu liên tiếp và phép tính địa chỉ theo **kiểu phần tử**.
5. Phân biệt con trỏ `NULL`, con trỏ chưa khởi tạo và con trỏ treo.
6. Nhận ra điều kiện **vòng đời, phạm vi, quyền sở hữu, truy cập hợp lệ**.
7. Phân biệt **C pointer**, **C++ reference**, **Python object reference**, **Java/JavaScript reference-like semantics** mà không đánh đồng.
8. Trình bày khái niệm stack, heap, bộ nhớ ảo và garbage collection.
9. Phân tích những lỗi phổ biến như out-of-bounds, use-after-free, double free, aliasing và data race.
10. Giải thích vì sao địa chỉ trong tiến trình không thể tùy tiện gửi qua mạng hoặc lưu vào DB để dùng về sau.

### 1.2. Mức độ trừu tượng của bài

Bài tập trung vào **mô hình khái niệm**. Các sơ đồ địa chỉ như `1000`, `1004` chỉ là **địa chỉ giả định để tính toán**, không phải địa chỉ thực tế được hứa hẹn khi chương trình chạy. Chúng ta sẽ phân biệt rõ:

- **Ngữ nghĩa ngôn ngữ**: điều gì được C, C++ hoặc Python bảo đảm.
- **Mô hình máy cơ bản**: CPU, byte, địa chỉ, vùng nhớ.
- **Chi tiết triển khai**: stack, heap, địa chỉ ảo, cache, bộ cấp phát, tối ưu compiler.

Không phải mọi đối tượng trong mọi ngôn ngữ đều nằm tại một ô RAM trực tiếp có thể lấy địa chỉ từ chương trình.

## 2. Bộ nhớ: từ bit, byte đến vùng có địa chỉ

Máy tính lưu dữ liệu bằng các trạng thái vật lý được diễn giải thành **bit**; nhóm bit thường được tổ chức thành **byte** và những đơn vị có địa chỉ.

Trong mô hình **byte-addressable memory**, mỗi byte có một vị trí đánh địa chỉ. Một đối tượng rộng nhiều byte chiếm một **vùng địa chỉ** liên tiếp với độ lớn phụ thuộc kiểu và cách biểu diễn.

~~~text
Địa chỉ giả định      Nội dung byte
-----------------     -------------
1000                  [ 00101100 ]
1001                  [ 00000000 ]
1002                  [ 00000000 ]
1003                  [ 00000000 ]
1004                  [ 11110000 ]
1005                  [ 00000001 ]
...
~~~

Ta có thể tưởng tượng:

\[
Memory:Address\longrightarrow Byte
\]

nhưng mô hình này mới mô tả **nội dung byte**, chưa chứa tất cả quy tắc về kiểu, quyền truy cập, lifetime, địa chỉ ảo, alignment hoặc sự hợp lệ của con trỏ.

### 2.1. Địa chỉ là “vị trí”, không phải “giá trị đang lưu”

Ví dụ minh họa một ô mang số nguyên:

~~~text
     Địa chỉ        Đối tượng chứa giá trị
      1000  ----->  [ 42 ]
~~~

- **1000** là một địa chỉ giả định.
- **42** là giá trị mà đối tượng tại địa chỉ đó đang biểu diễn.
- Con trỏ tới đối tượng mang thông tin cho phép truy cập **vị trí đối tượng**, không có nghĩa con trỏ chính là số 42.

Nếu đối tượng được cập nhật từ 42 thành 50, địa chỉ của chính đối tượng vẫn có thể không đổi trong vòng đời của nó, dù **nội dung** đã thay đổi.

### 2.2. Một giá trị có thể chiếm nhiều byte

Trên nhiều nền tảng thực tế, `int` có kích thước 4 byte; nhưng tiêu chuẩn C **không bắt buộc `int` luôn đúng 4 byte**. Ta phải dùng `sizeof(int)` để biết số byte theo môi trường C tương ứng.

Khi một đối tượng kiểu `T` có kích thước `w=sizeof(T)` byte và bắt đầu ở `B`, nó thường bao phủ `w` byte thuộc object representation. Với mảng `T` liên tiếp, các phần tử có khoảng cách `w` byte.

### 2.3. Endianness: thứ tự byte không đồng nghĩa địa chỉ khác nhau

Giả sử một số nguyên nhiều byte có biểu diễn hex `0x12345678` trong mô hình 4 byte:

- **Big-endian** thường đặt byte trọng số cao `0x12` tại địa chỉ thấp nhất.
- **Little-endian** thường đặt byte trọng số thấp `0x78` tại địa chỉ thấp nhất.

~~~text
Địa chỉ        B      B+1    B+2    B+3
Big-endian     12     34     56     78
Little-endian  78     56     34     12
~~~

Cùng một số nguyên và **cùng vùng nhớ** có thể có thứ tự byte khác nhau theo định dạng máy. Khi làm việc với dữ liệu nhị phân, tệp và mạng, phải tuân thủ **byte order** được đặc tả, không suy từ cách in số nguyên.

### 2.4. Bộ nhớ có địa chỉ không có nghĩa địa chỉ nào cũng đọc được

Địa chỉ có thể thuộc vùng:

- Chưa được ánh xạ cho tiến trình.
- Không cho phép đọc hoặc ghi.
- Đã được giải phóng hoặc chưa có đối tượng hợp lệ.
- Đang chứa dữ liệu của đối tượng khác/kiểu khác.

Một con trỏ có dạng bit trông giống địa chỉ chưa đủ để phép truy cập là hợp lệ. **Quy tắc tồn tại đối tượng, kiểu, quyền và biên** quan trọng không kém địa chỉ số học.

## 3. Giá trị, tên, biến và địa chỉ: bốn ý niệm khác nhau

Xét C:

~~~c
int score = 90;
~~~

Trong mô hình học tập:

~~~text
Tên nguồn: score
              |
              v
Đối tượng int ở địa chỉ giả định B
              |
              v
          [ giá trị 90 ]
~~~

- `score` là tên trong mã.
- `int` là kiểu của đối tượng.
- `90` là giá trị ban đầu.
- **Địa chỉ của đối tượng** là một thông tin khác, có thể lấy qua `&score` khi cách dùng hợp lệ.

Trong Python:

~~~python
score = 90
~~~

mô hình phù hợp hơn là một **binding**:

~~~text
Tên score ------> Đối tượng số nguyên biểu diễn 90
~~~

Không được đồng nhất tên Python với một ô nhớ kiểu `int` của C. Runtime Python có thể lưu tham chiếu, quản lý đối tượng và tối ưu hóa theo cách riêng.

### 3.1. Phạm vi tên khác thời gian sống đối tượng

**Scope** trả lời “đoạn mã nào có thể nhắc đến tên này?”. **Lifetime** trả lời “đối tượng còn tồn tại hợp lệ tới khi nào?”.

Một đối tượng heap được trả về từ hàm có thể tiếp tục tồn tại khi tên cục bộ trong hàm không còn. Ngược lại, một con trỏ có thể còn tồn tại như giá trị trong chương trình nhưng **đối tượng mà nó từng chỉ tới đã hết lifetime**.

### 3.2. Cơ chế lưu vật lý không phải lúc nào cũng hiển thị

Trình biên dịch có thể:

- Đặt một biến trong thanh ghi thay vì luôn có ô RAM riêng.
- Loại bỏ một biến trung gian qua tối ưu hóa.
- Thay thế phép tính bằng hằng số nếu giữ nguyên hành vi.
- Đưa hoặc tái tổ chức dữ liệu theo quy tắc ABI và runtime.

Vì thế câu “mọi biến đều luôn nằm trên stack tại một địa chỉ cố định” là **sai**. Mô hình địa chỉ đặc biệt hữu ích cho các **đối tượng có vùng lưu trữ có thể lấy địa chỉ**, nhưng không phản ánh mọi biến trung gian trong mã tối ưu.

## 4. Con trỏ trong C: một giá trị dùng để chỉ tới đối tượng hoặc hàm

Trong C, **con trỏ** là một kiểu giá trị có thể chỉ tới đối tượng hoặc hàm, hoặc mang những trạng thái đặc biệt khác theo quy tắc ngôn ngữ.

Ví dụ:

~~~c
#include <stdio.h>

int main(void) {
    int value = 42;
    int *p = &value;

    printf("value = %d\n", value);  /* 42 */
    printf("*p = %d\n", *p);        /* 42 */

    *p = 50;
    printf("value = %d\n", value);  /* 50 */

    return 0;
}
~~~

### 4.1. Ba cách đọc ký hiệu quan trọng

| Ký hiệu | Ngữ cảnh | Cách hiểu |
| --- | --- | --- |
| `int *p;` | Khai báo | `p` là biến con trỏ tới `int` |
| `&value` | Biểu thức | Lấy địa chỉ của đối tượng `value` |
| `p` | Biểu thức | Giá trị con trỏ, dùng để chỉ tới một đối tượng phù hợp |
| `*p` | Biểu thức giải tham chiếu | Truy cập đối tượng tại đích của `p` nếu hợp lệ |
| `*p = 50;` | Phép gán | Ghi 50 vào đối tượng được `p` chỉ tới |
| `&p` | Biểu thức | Lấy địa chỉ **của chính biến con trỏ `p`** |

Dấu `*` trong `int *p` là **cú pháp khai báo con trỏ**. Dấu `*` trong `*p` là **toán tử giải tham chiếu** (*dereference*). Chúng xuất hiện cùng ký hiệu nhưng có vai trò khác nhau tùy vị trí.

### 4.2. Sơ đồ hai đối tượng khác nhau

~~~text
Đối tượng value (int)                Đối tượng p (int *)
địa chỉ giả định: 1000               địa chỉ giả định: 3000
+-------------------+                +-------------------+
| giá trị: 42        | <------------  | giá trị: &value    |
+-------------------+      p         +-------------------+

&value : địa chỉ của value
p      : giá trị con trỏ tới value
*p     : đối tượng value (truy cập qua p)
&p     : địa chỉ của chính biến p
~~~

**Chính con trỏ `p` cũng là một đối tượng** (trong ví dụ, biến cục bộ `p`) và có thể có địa chỉ riêng `&p`. Vì vậy không được lẫn `p` với `&p` hoặc `*p`.

### 4.3. In địa chỉ đúng cách trong C

~~~c
#include <stdio.h>

int main(void) {
    int value = 42;
    int *p = &value;

    printf("address of value: %p\n", (void *)&value);
    printf("pointer p:        %p\n", (void *)p);
    printf("address of p:     %p\n", (void *)&p);

    return 0;
}
~~~

Trong C, định dạng `%p` của `printf` yêu cầu đối số `void *`; việc ép kiểu tới `(void *)` trong ví dụ dùng cho **con trỏ đối tượng**. Cách trình bày địa chỉ bằng chuỗi hex hay ký hiệu khác **phụ thuộc triển khai**; không được dùng con số in ra làm kết luận địa chỉ mọi lần chạy đều như nhau.

### 4.4. Con trỏ là một giá trị có kiểu

~~~c
int score = 90;
int *p = &score;
~~~

Kiểu `int *` nói rằng `p` được dùng làm con trỏ tới `int`. Nó hướng dẫn trình biên dịch việc diễn giải `*p`, phép toán con trỏ và quy tắc truy cập, nhưng **không tự xác nhận `p` đang chỉ tới đối tượng còn sống**.

Một con trỏ chỉ hợp lệ cho thao tác cụ thể nếu toàn bộ điều kiện về **đối tượng, lifetime, alignment, kiểu và miền địa chỉ** đều thỏa.

## 5. p khác *p: theo dõi phép gán qua địa chỉ

Xét:

~~~c
int a = 10;
int b = 20;

int *p = &a;
*p = 15;
p = &b;
*p = 25;
~~~

Bảng lần vết:

| Bước | `a` | `b` | `p` chỉ tới | Hiệu ứng |
| --- | ---: | ---: | --- | --- |
| Khởi tạo | 10 | 20 | Chưa có | Hai đối tượng `int` |
| `p = &a` | 10 | 20 | `a` | Lưu đích truy cập |
| `*p = 15` | 15 | 20 | `a` | **Sửa `a`**, không đổi `p` |
| `p = &b` | 15 | 20 | `b` | **Đổi đích của `p`**, không sửa `a` hay `b` |
| `*p = 25` | 15 | 25 | `b` | **Sửa `b`** |

Sơ đồ:

~~~text
Sau p=&a:        p ------> a[10]    b[20]
Sau *p=15:       p ------> a[15]    b[20]
Sau p=&b:        a[15]    p ------> b[20]
Sau *p=25:       a[15]    p ------> b[25]
~~~

**Quy tắc cốt lõi:**

- `p = &b` đổi **giá trị của con trỏ `p`**, tức đích mà nó trỏ tới.
- `*p = 25` đổi **nội dung đối tượng đang được `p` chỉ tới**.

Phân biệt hai thao tác này giúp hiểu hàng loạt lỗi liên quan đến danh sách liên kết, bộ đệm, con trỏ làm tham số và quản lý tài nguyên.

### 5.1. Aliasing: nhiều con trỏ tới cùng đối tượng

~~~c
int value = 5;
int *p = &value;
int *q = &value;

*p = 8;
/* value == 8 và *q == 8 */
~~~

`p` và `q` **alias**: cùng trỏ tới `value`. Khi `*p=8` làm thay đổi đối tượng, việc đọc qua `q` cũng quan sát giá trị mới trong mô hình tuần tự không có các sửa đổi khác.

Khả năng chia sẻ dữ liệu là hữu ích, nhưng cũng đòi hỏi biết **ai có thể sửa** và liệu các con trỏ còn hợp lệ hay không.

### 5.2. Pointer equality là so sánh con trỏ, không so sánh nội dung

~~~c
int a = 7, b = 7;
int *p = &a, *q = &b;

/* *p == *q là đúng: hai giá trị int đều bằng 7. */
/* p == q là sai: hai con trỏ chỉ tới hai đối tượng a và b khác nhau. */
~~~

Nếu cần so sánh **giá trị của dữ liệu**, dùng `*p == *q` khi cả hai phép truy cập hợp lệ. Nếu cần biết hai con trỏ có chỉ tới cùng vị trí hay không, dùng `p == q` theo quy tắc so sánh con trỏ.

Không được tự suy rằng mọi cặp con trỏ đều có **thứ tự lớn/nhỏ có ý nghĩa**; so sánh thứ tự chỉ được định nghĩa trong những tình huống nhất định, như các vị trí của cùng một mảng.

## 6. Con trỏ có kiểu, kích thước và yêu cầu alignment

Giả sử:

~~~c
int i = 5;
double d = 2.5;

int *pi = &i;
double *pd = &d;
~~~

`pi` và `pd` có kiểu khác nhau. Khi giải tham chiếu:

- `*pi` diễn giải đối tượng kiểu `int`.
- `*pd` diễn giải đối tượng kiểu `double`.

Không thể lấy một giá trị địa chỉ bất kỳ và tùy tiện dùng `double *` để đọc dữ liệu thực tế là `int`. Những quy tắc **effective type / strict aliasing**, alignment và lifetime có thể khiến hành vi trở thành không xác định nếu vi phạm.

### 6.1. sizeof(T) và kích thước con trỏ là hai đại lượng

~~~c
#include <stdio.h>

int main(void) {
    printf("sizeof(int) = %zu\n", sizeof(int));
    printf("sizeof(int*) = %zu\n", sizeof(int *));
    printf("sizeof(double) = %zu\n", sizeof(double));
    return 0;
}
~~~

Kết quả **phụ thuộc nền tảng**. Trên nhiều nền tảng 64-bit phổ biến, `sizeof(int*)` có thể bằng 8, `sizeof(int)` thường bằng 4; nhưng **không phải bảo đảm cho mọi C implementation**.

Đặc biệt, con trỏ tới hàm, con trỏ tới đối tượng và các loại con trỏ đặc biệt không được coi là luôn có cùng kích thước hoặc biểu diễn trên mọi kiến trúc chỉ vì một ví dụ máy cá nhân cho ra như vậy.

### 6.2. Alignment là yêu cầu về vị trí lưu trữ

Một kiểu có thể yêu cầu đối tượng của nó bắt đầu tại địa chỉ phù hợp với **alignment**. Ví dụ minh họa: nếu một loại cần alignment 4 byte, các địa chỉ giả định `1000`, `1004` phù hợp trong mô hình đơn giản, còn `1001` thì không.

Ép một con trỏ byte lệch sang `int *` rồi giải tham chiếu có thể vi phạm alignment và dẫn tới hành vi không xác định. Nếu cần giải mã một số nguyên từ byte buffer theo định dạng giao thức, nên dùng thao tác đọc byte hoặc sao chép bytes sang đối tượng hợp lệ theo quy tắc ngôn ngữ và byte order, thay vì cast tùy tiện.

### 6.3. Không nhầm khả năng biểu diễn địa chỉ với RAM vật lý

Một tiến trình có **không gian địa chỉ ảo**; độ rộng con trỏ không đơn giản bằng “máy đang cắm bao nhiêu RAM”. Địa chỉ ảo có thể được ánh xạ vào RAM, tệp, vùng thiết bị hoặc chưa được ánh xạ, tùy hệ điều hành.

## 7. Mảng và phép toán con trỏ: di chuyển theo phần tử, không theo byte tùy tiện

Với mảng C:

~~~c
int a[4] = {10, 20, 30, 40};
int *p = a;

int x = p[0];      /* 10 */
int y = *(p + 2);  /* 30 */
~~~

Trong nhiều **biểu thức**, tên mảng `a` được chuyển thành con trỏ tới phần tử đầu tiên `&a[0]`. Vì thế `p=a` làm `p` trỏ tới `a[0]`.

### 7.1. Công thức địa chỉ phần tử

Với một mảng các phần tử kiểu `T` có kích thước `w=sizeof(T)` và địa chỉ phần tử đầu là `B`, mô hình địa chỉ:

\[
\operatorname{addr}(a[i])=B+i\cdot w,\quad 0\le i<n.
\]

Giả sử `sizeof(int)=4` byte và `B=1000`:

| Biểu thức | Địa chỉ giả định | Giá trị |
| --- | ---: | ---: |
| `a[0]` | 1000 | 10 |
| `a[1]` | 1004 | 20 |
| `a[2]` | 1008 | 30 |
| `a[3]` | 1012 | 40 |

`p+2` **không phải** cộng 2 byte vào địa chỉ con trỏ `int *`. Nó di chuyển theo **hai phần tử `int`**, tương ứng 8 byte trong mô hình này.

### 7.2. a[i] và *(a+i)

Với `i` hợp lệ và điều kiện truy cập thỏa mãn:

~~~c
a[i]
*(a + i)
~~~

có cùng cách truy cập phần tử trong C. Điều này là cơ sở để hiểu “truy cập theo chỉ số O(1)” ở mô hình RAM: tính độ lệch chỉ số rồi đọc phần tử, **không phải duyệt các phần tử trước**.

Tuy nhiên, phép đọc `a[i]` hợp lệ chỉ khi `i` nằm trong miền có đối tượng tương ứng; công thức địa chỉ không tự hợp pháp hóa một chỉ số ngoài mảng.

### 7.3. One-past-the-end: được dùng làm mốc, không được giải tham chiếu

~~~c
int a[4] = {10, 20, 30, 40};
int *begin = a;
int *end = a + 4;

for (int *p = begin; p != end; ++p) {
    /* *p hợp lệ khi p trỏ tới một trong bốn phần tử */
}
~~~

C cho phép hình thành con trỏ **ngay sau phần tử cuối** trong các trường hợp hợp lệ để làm mốc kết thúc. Nhưng:

~~~c
/* Không được đọc *(a + 4): đây là one-past-the-end. */
~~~

Một con trỏ one-past **không phải con trỏ trỏ tới một phần tử thứ năm**. Việc giải tham chiếu nó là hành vi không xác định.

### 7.4. Chỉ số âm không có nghĩa “phần tử cuối” như Python

~~~c
int a[3] = {10, 20, 30};
/* a[-1] không lấy phần tử cuối; truy cập này nằm trước a[0]. */
~~~

Trong Python, `items[-1]` là cách hợp lệ để lấy phần tử cuối của list không rỗng. Nhưng không được áp dụng quy tắc đó cho C. Muốn lấy phần tử cuối của mảng C có `n>0`, dùng `a[n-1]`.

### 7.5. Pointer arithmetic bị giới hạn theo đối tượng mảng

Các phép `p+i` hoặc `p-q` chỉ có ngữ nghĩa được bảo đảm trong những miền và điều kiện của **cùng đối tượng mảng** (bao gồm one-past trong những trường hợp cho phép). Không nên cộng một số lớn vào con trỏ rồi giả định có thể đọc bộ nhớ “liền sau” như một vùng dữ liệu hợp lệ của chương trình.

Hiệu hai con trỏ thuộc cùng mảng có kiểu `ptrdiff_t` (được khai báo trong `<stddef.h>`) và được tính theo **số phần tử**, không phải số byte. Kích thước mảng và kết quả phép trừ cũng phải nằm trong những giới hạn mà kiểu này biểu diễn được.

### 7.6. a và &a không cùng kiểu dù có thể in giống địa chỉ

~~~c
int a[4] = {10, 20, 30, 40};

int *p = a;           /* con trỏ tới phần tử đầu */
int (*whole)[4] = &a; /* con trỏ tới cả mảng bốn int */
~~~

- `p+1` dịch tới phần tử `a[1]`.
- `whole+1` dịch qua **cả một đối tượng mảng `int[4]`** trong phép toán con trỏ hợp lệ tương ứng.

Địa chỉ biểu diễn ban đầu có thể giống nhau, nhưng **kiểu con trỏ quyết định ý nghĩa phép toán**.

## 8. Con trỏ NULL, con trỏ chưa khởi tạo và con trỏ treo

Ba khái niệm sau thường bị nhầm là “con trỏ rỗng”:

1. **Null pointer:** giá trị con trỏ đặc biệt, không trỏ tới một đối tượng/hàm hợp lệ.
2. **Uninitialized pointer:** biến con trỏ chưa được khởi tạo; đọc hoặc dùng giá trị không xác định của nó có thể dẫn tới lỗi nghiêm trọng.
3. **Dangling pointer:** giá trị con trỏ từng chỉ tới một đối tượng, nhưng đối tượng đã hết lifetime hoặc vùng nhớ bị giải phóng.

### 8.1. Null pointer

~~~c
#include <stddef.h>

int main(void) {
    int *p = NULL;

    if (p != NULL) {
        /* Chỉ giải tham chiếu nếu đã có con trỏ hợp lệ phù hợp. */
        (void)*p;
    }

    return 0;
}
~~~

`NULL` là một cách viết **null pointer constant** được định nghĩa bởi thư viện/tiêu chuẩn C. Phép kiểm tra `p != NULL` giúp tránh **giải tham chiếu con trỏ null**, nhưng **không đủ** để kết luận con trỏ bất kỳ khác null còn hợp lệ.

### 8.2. Con trỏ chưa khởi tạo

~~~c
void bad(void) {
    int *p;
    /* Không được dùng *p ở đây: p chưa có giá trị con trỏ xác định. */
}
~~~

Đừng xem con trỏ chưa khởi tạo là “chắc chắn bằng NULL”. Nó có thể có giá trị không xác định và cách dùng có thể gây hành vi không xác định.

### 8.3. Con trỏ treo

~~~c
#include <stdlib.h>

int main(void) {
    int *p = malloc(sizeof *p);
    if (p == NULL) {
        return 1;
    }

    *p = 42;
    free(p);

    /* Không dùng *p sau free: vùng được cấp phát đã hết lifetime. */
    return 0;
}
~~~

Sau `free(p)`, **đối tượng vùng cấp phát không còn hợp lệ**. Con trỏ `p` không tự chuyển thành `NULL` chỉ vì `free` đã được gọi. Không được kiểm tra `p != NULL` rồi suy rằng `*p` an toàn.

Đặt `p = NULL` sau `free(p)` đôi khi giúp tránh việc vô ý tái sử dụng **chính biến p**, nhưng không sửa các **alias khác** đang giữ giá trị trỏ tới vùng đã giải phóng.

### 8.4. Kiểm tra “p != NULL” không phải chứng minh an toàn

Trước khi đọc `*p`, cần biết:

- `p` trỏ tới đúng một đối tượng còn sống và có thể truy cập.
- Địa chỉ đáp ứng alignment của kiểu.
- Phép truy cập tuân quy tắc kiểu/const/aliasing.
- Vùng nhớ có quyền truy cập cần thiết.
- Không có data race hoặc điều kiện đồng thời làm mất hiệu lực dữ liệu.

Một con trỏ khác null vẫn có thể vi phạm bất kỳ điều kiện nào trong số đó.

## 9. Truyền con trỏ vào hàm: truy cập đối tượng ở phía gọi

Trong C, các đối số thông thường được **truyền theo giá trị**. Khi truyền một con trỏ, **giá trị con trỏ được sao chép** vào tham số của hàm. Nhưng cả bản sao và con trỏ ban đầu có thể chỉ tới cùng một đối tượng.

### 9.1. Truyền int theo giá trị

~~~c
#include <stdio.h>

void increment_local(int n) {
    n += 1;
}

int main(void) {
    int count = 5;
    increment_local(count);
    printf("%d\n", count); /* 5 */
    return 0;
}
~~~

`n` là một tham số có giá trị ban đầu 5. Phép `n+=1` đổi **biến cục bộ n**, không sửa `count` trong `main`.

### 9.2. Truyền địa chỉ để hàm sửa đối tượng gốc

~~~c
#include <stdio.h>

void increment_target(int *target) {
    if (target != NULL) {
        *target += 1;
    }
}

int main(void) {
    int count = 5;
    increment_target(&count);
    printf("%d\n", count); /* 6 */
    return 0;
}
~~~

Trong lời gọi `increment_target(&count)`:

1. `&count` tạo giá trị con trỏ tới `count`.
2. Tham số `target` nhận **bản sao của giá trị con trỏ** ấy.
3. `*target += 1` truy cập **đối tượng count** và tăng từ 5 lên 6.

Đây không phải C “truyền biến theo tham chiếu” theo cú pháp ngôn ngữ C. C vẫn **truyền theo giá trị**; chỉ là **giá trị được truyền lần này là một con trỏ**.

### 9.3. Hoán đổi hai số bằng con trỏ

~~~c
#include <stdio.h>

void swap_ints(int *left, int *right) {
    int tmp = *left;
    *left = *right;
    *right = tmp;
}

int main(void) {
    int a = 7;
    int b = 12;

    swap_ints(&a, &b);
    printf("%d %d\n", a, b); /* 12 7 */
    return 0;
}
~~~

Hàm yêu cầu **hai con trỏ hợp lệ trỏ tới các đối tượng `int` có thể ghi**. Nếu `left==right` và cả hai trỏ tới một `int` hợp lệ, thuật toán vẫn giữ nguyên giá trị đối tượng đó. Nếu bất kỳ con trỏ nào không hợp lệ, không được giải tham chiếu.

### 9.4. const T *: hàm chỉ được đọc qua đường này

~~~c
int sum_array(const int *data, size_t n) {
    int sum = 0;
    for (size_t i = 0; i < n; ++i) {
        sum += data[i];
    }
    return sum;
}
~~~

Trong đoạn minh họa, tham số `const int *data` không cho phép hàm gán `data[0]=...` **qua chính con trỏ đó**. Hàm vẫn cần tiền điều kiện: vùng `data` có ít nhất `n` phần tử hợp lệ, tổng không tràn `int` có dấu, và dữ liệu không bị thay đổi cạnh tranh theo cách không hợp lệ.

**`const` không chứng minh toàn bộ đối tượng bất biến toàn cục**: một đường tham chiếu không-const khác tới đối tượng ban đầu vốn không const có thể tồn tại và sửa nó theo các điều kiện ngôn ngữ.

## 10. Con trỏ tới con trỏ: khi muốn thay chính giá trị con trỏ

Trong `void change(int *p)`, tham số `p` là **một bản sao**. Lệnh `p=&other` trong hàm chỉ đổi bản sao đó, không đổi con trỏ ở phía gọi.

~~~c
#include <stdio.h>

void redirect_local(int *p, int *other) {
    p = other;         /* chỉ đổi tham số cục bộ p */
    (void)p;
}

int main(void) {
    int a = 1, b = 2;
    int *p = &a;

    redirect_local(p, &b);
    printf("%d\n", *p); /* 1: p ở main vẫn trỏ tới a */
    return 0;
}
~~~

Muốn hàm cập nhật **chính biến con trỏ** ở bên gọi, có thể truyền **địa chỉ của biến con trỏ**, tức dùng con trỏ tới con trỏ:

~~~c
#include <stdio.h>

void redirect(int **destination, int *new_target) {
    *destination = new_target;
}

int main(void) {
    int a = 1, b = 2;
    int *p = &a;

    redirect(&p, &b);
    printf("%d\n", *p); /* 2: p giờ trỏ tới b */
    return 0;
}
~~~

### 10.1. Đọc từng tầng sao

~~~text
a            : đối tượng int
p            : biến kiểu int *, trỏ tới int
&p           : địa chỉ của biến p, kiểu int **
*(&p)        : chính biến p, kiểu int *
**(&p)       : đối tượng a/b mà p đang trỏ tới, kiểu int
~~~

Mỗi mức `*` bổ sung một bước giải tham chiếu trong một chuỗi con trỏ hợp lệ. Nhưng không nên học mẹo “hai sao luôn an toàn nếu có hai mũi tên”: cả **hai lần giải tham chiếu** cần đích còn sống, đúng kiểu và hợp lệ.

### 10.2. Một ứng dụng: cấp phát và trả con trỏ qua tham số ra

~~~c
#include <stdlib.h>

int make_number(int **out) {
    if (out == NULL) {
        return 0;
    }

    int *p = malloc(sizeof *p);
    if (p == NULL) {
        return 0;
    }

    *p = 42;
    *out = p;
    return 1;
}

int main(void) {
    int *value = NULL;

    if (!make_number(&value)) {
        return 1;
    }

    /* Dùng *value khi con trỏ còn hợp lệ. */
    free(value);
    value = NULL;
    return 0;
}
~~~

Hàm đặt địa chỉ vùng cấp phát vào **biến con trỏ `value` của bên gọi** qua `*out=p`. Nó không được ghi `*out` nếu `out==NULL`.

Đây chỉ là ví dụ về kỹ thuật truyền `T **`; trong API sản xuất cần mô tả **ai sở hữu vùng mới, phải giải phóng lúc nào và điều gì xảy ra nếu thất bại**.

## 11. Cấp phát động: malloc, free và trách nhiệm quản lý lifetime

Khi kích thước dữ liệu chỉ biết lúc chạy hoặc cần dữ liệu sống lâu hơn một block cục bộ, chương trình C có thể dùng bộ cấp phát động.

### 11.1. Một vòng đời cấp phát hợp lệ

~~~c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    size_t n = 5;
    int *values = malloc(n * sizeof *values);

    if (values == NULL) {
        return 1;
    }

    for (size_t i = 0; i < n; ++i) {
        values[i] = (int)(i + 1);
    }

    for (size_t i = 0; i < n; ++i) {
        printf("%d\n", values[i]);
    }

    free(values);
    values = NULL;
    return 0;
}
~~~

Các bước:

1. `malloc` yêu cầu vùng đủ lớn cho `n` phần tử `int`.
2. Trả một giá trị con trỏ tới vùng cấp phát nếu thành công; nếu không, trả `NULL`.
3. Vùng bộ nhớ từ `malloc` **chưa có giá trị `int` được khởi tạo** bằng chính lời gọi ấy; ví dụ ghi các phần tử trước khi đọc.
4. Dùng vùng theo kiểu, alignment và kích thước hợp lệ.
5. `free` trả vùng cấp phát về bộ quản lý bộ nhớ.
6. Không dùng lại bất kỳ con trỏ treo nào trỏ tới vùng sau `free`.

### 11.2. Vì sao dùng sizeof *values?

~~~c
int *values = malloc(n * sizeof *values);
~~~

Dạng này gắn kích thước với **kiểu mà `values` trỏ tới**. Nếu về sau đổi kiểu con trỏ, phép `sizeof *values` tự phản ánh kiểu đích mới, giảm nguy cơ cấp phát thiếu so với viết cứng số `4` hoặc một `sizeof` không khớp.

Trong C, giá trị `void *` do `malloc` trả được chuyển thành con trỏ đối tượng thích hợp khi gán mà không cần ép kiểu tường minh. Những chi tiết này khác với `new`/`delete` của C++.

### 11.3. Tránh tràn kích thước khi cấp phát

Biểu thức `n * sizeof *values` có thể **tràn kiểu số nguyên `size_t`** trước khi tới `malloc` nếu `n` rất lớn.

Một cách kiểm tra khái niệm:

~~~c
#include <stdint.h>
#include <stdlib.h>

int *allocate_ints(size_t n) {
    if (n == 0) {
        return NULL; /* quy ước API này không cấp phát mảng rỗng */
    }

    if (n > SIZE_MAX / sizeof(int)) {
        return NULL; /* tránh tràn khi nhân */
    }

    return malloc(n * sizeof(int));
}
~~~

Bộ gọi vẫn phải xử lý lỗi cấp phát và dùng đúng độ dài `n`. `SIZE_MAX` là giới hạn `size_t` ở những môi trường C hỗ trợ theo header tương ứng. Quy tắc xử lý `malloc(0)` có thể phụ thuộc triển khai, nên ví dụ tự đặt quy ước n=0 trả `NULL` cho rõ.

### 11.4. Các lỗi quản lý heap phổ biến

| Lỗi | Mô tả | Hậu quả tiềm ẩn |
| --- | --- | --- |
| **Memory leak** | Mất mọi đường dẫn tới vùng đã cấp phát nhưng chưa giải phóng | RAM tăng, tài nguyên cạn |
| **Use-after-free** | Dùng con trỏ sau khi vùng đã được `free` | Undefined behavior, lỗi an toàn |
| **Double free** | Giải phóng cùng một allocation lần nữa | Undefined behavior |
| **Invalid free** | `free` một con trỏ không phải giá trị hợp lệ trả bởi allocator tương ứng | Undefined behavior |
| **Out-of-bounds** | Truy cập trước/sau vùng đã cấp phát | Undefined behavior |
| **Uninitialized read** | Đọc dữ liệu trước khi được khởi tạo hợp lệ | Giá trị không xác định hoặc UB tùy trường hợp |
| **Allocation size overflow** | Kích thước nhân bị tràn, cấp phát vùng quá nhỏ | Có thể dẫn tới ghi ngoài giới hạn |

**Bộ cấp phát có thể phát hiện một số lỗi trong một lần chạy, nhưng không phải mọi hành vi sai đều tự gây crash.** Một chương trình có UB vẫn có thể có vẻ hoạt động bình thường trong một cấu hình, rồi hỏng khi tối ưu hóa, đổi compiler hoặc dữ liệu.

## 12. Vòng đời đối tượng: automatic, static và allocated storage

Trong C, **storage duration** giúp xác định vùng lưu trữ tồn tại trong khoảng nào.

### 12.1. Automatic storage duration

~~~c
int *dangerous(void) {
    int local = 42;
    return &local; /* trả địa chỉ đối tượng sẽ hết lifetime */
}
~~~

`local` có **automatic storage duration**. Khi lời gọi kết thúc, đối tượng cục bộ không còn sống; con trỏ địa chỉ `&local` không còn được dùng để giải tham chiếu hợp lệ.

Một số compiler sẽ cảnh báo. **Không được** suy từ việc vùng stack cũ “vẫn còn chứa 42” rằng con trỏ trả về là hợp lệ.

### 12.2. Static storage duration

~~~c
int *persistent_counter(void) {
    static int count = 0;
    return &count;
}
~~~

`count` có **static storage duration**, nên tồn tại trong suốt thời gian chạy của chương trình theo ngữ nghĩa C tương ứng. Địa chỉ `&count` không trở nên treo chỉ vì một lời gọi `persistent_counter` kết thúc.

Nhưng `count` là **trạng thái dùng chung giữa các lần gọi**. Nếu nhiều luồng cập nhật đồng thời mà không đồng bộ, vẫn có thể có data race.

### 12.3. Allocated storage duration

~~~c
#include <stdlib.h>

int *create_value(void) {
    int *p = malloc(sizeof *p);
    if (p != NULL) {
        *p = 42;
    }
    return p;
}
~~~

Nếu thành công, vùng được cấp phát tiếp tục tồn tại cho đến khi được giải phóng đúng cách, **không bị giới hạn bởi thời gian lời gọi `create_value`**. Chính bên gọi hoặc chủ sở hữu theo hợp đồng phải gọi `free` khi không dùng nữa.

### 12.4. Scope và lifetime không tương đương

| Trường hợp | Scope của tên | Lifetime của dữ liệu |
| --- | --- | --- |
| `int local=42;` trong hàm | Tên nhìn thấy trong phạm vi phù hợp của hàm | Dữ liệu automatic hết khi rời phạm vi/thời điểm quy định |
| `static int count;` trong hàm | Tên cục bộ của hàm | Đối tượng tồn tại suốt chương trình |
| Vùng trả bởi `malloc` | Con trỏ có tên ở đâu tùy khai báo | Vùng tồn tại đến khi `free` hợp lệ |
| Đối tượng Python được return | Tên cục bộ có thể hết phạm vi | Đối tượng có thể sống tiếp nhờ tham chiếu bên ngoài |

**Không được dùng scope của tên để tự suy tuổi thọ vùng dữ liệu.**

## 13. Stack, heap, static data: mô hình thường gặp, không phải luật vật lý bắt buộc

Một tiến trình điển hình có thể có những vùng địa chỉ ảo với chức năng khác nhau:

~~~text
    Không gian địa chỉ ảo (SƠ ĐỒ KHÁI NIỆM)
    +-----------------------------------+
    | mã máy / vùng chỉ thực thi         |
    +-----------------------------------+
    | dữ liệu tĩnh, global, BSS         |
    +-----------------------------------+
    | vùng cấp phát động / heap         |
    |  (allocator quản lý)              |
    +-----------------------------------+
    | vùng memory mapped / thư viện     |
    +-----------------------------------+
    | stack / các frame lời gọi         |
    +-----------------------------------+
~~~

**Không** suy rằng sơ đồ này mô tả chính xác thứ tự địa chỉ hay hướng phát triển trên mọi hệ điều hành, CPU và ABI. ASLR, thư viện được nạp động, vùng mmap và runtime có thể làm layout khác nhau.

### 13.1. Stack dùng cho điều gì?

Trong nhiều ABI, **call stack** chứa các frame cho lời gọi hàm, địa chỉ quay về, một số biến cục bộ hoặc dữ liệu tạm. Nhưng compiler có thể giữ biến trong thanh ghi, inline hàm hoặc tối ưu hóa khác.

Một biến khai báo trong hàm **không mặc nhiên có địa chỉ stack hữu hình** ở mọi chương trình tối ưu. “Stack” hữu ích như một mô hình quản lý lời gọi và thời gian sống, không phải bảo đảm mọi lệnh đều ghi một ô RAM trên stack.

### 13.2. Heap có phải một vùng duy nhất tăng lên không?

Không nhất thiết. Bộ cấp phát có thể quản lý nhiều arena, vùng mmap, free list, slab hoặc các cấu trúc riêng tùy runtime/hệ điều hành. Một lời gọi `malloc` không bắt buộc khiến một “con trỏ heap” duy nhất tăng đều.

Các vùng heap cũng được nhìn qua **địa chỉ ảo** của tiến trình; chi tiết ánh xạ xuống bộ nhớ vật lý do hệ điều hành và phần cứng quản lý.

### 13.3. Một đối tượng trên heap có thể có lifetime ngắn

Heap không đồng nghĩa “sống mãi”. Vùng từ `malloc` có thể được giải phóng ngay sau một phép tính. Ngược lại, một đối tượng static có thể tồn tại suốt chương trình mà không cần malloc.

**Vòng đời** phụ thuộc quy tắc lưu trữ và sở hữu, không phải duy nhất tên gọi stack/heap.

## 14. Struct, địa chỉ trường và phép toán ->

Một `struct` chứa nhiều trường có tên. Con trỏ tới `struct` giúp truy cập các trường thông qua cùng một đối tượng.

~~~c
#include <stdio.h>

struct Student {
    int id;
    int score;
};

int main(void) {
    struct Student s = {101, 8};
    struct Student *p = &s;

    printf("%d\n", p->score);  /* 8 */
    p->score = 9;
    printf("%d\n", s.score);   /* 9 */

    return 0;
}
~~~

### 14.1. Dấu chấm và mũi tên

- `s.score` truy cập trường `score` trên đối tượng `s`.
- `(*p).score` trước tiên giải tham chiếu `p` rồi lấy trường.
- `p->score` là cách viết gọn tương đương với `(*p).score` khi `p` hợp lệ.

Dấu ngoặc trong `(*p).score` là quan trọng bởi toán tử truy cập thành viên có ưu tiên cao hơn toán tử `*` trong biểu thức; `*p.score` không có cùng ý nghĩa.

### 14.2. Padding và alignment làm kích thước struct khó đoán

~~~c
struct Example {
    char flag;
    int count;
};
~~~

Không được khẳng định `sizeof(struct Example) == sizeof(char)+sizeof(int)` trên mọi nền tảng. Compiler có thể thêm **padding** để đảm bảo alignment của trường và của đối tượng.

Muốn biết độ lệch byte của trường trong C, có thể dùng `offsetof(struct Example, count)` từ `<stddef.h>` theo điều kiện của macro này. Đừng tự đoán offset bằng cách cộng kích thước trường.

### 14.3. Sơ đồ struct không có nghĩa các trường nằm trên các vùng độc lập

~~~text
struct Student s
+-------------------------+
| id     | score          |
+-------------------------+
  ^            ^
  |            |
  &s.id        &s.score
~~~

Các trường thường thuộc **một đối tượng struct** có layout được ngôn ngữ/ABI xác định. Địa chỉ từng trường là địa chỉ **các subobject**, không phải một allocation tách riêng cho mỗi trường.

## 15. const và kiểu con trỏ: bảo vệ giá trị hay bảo vệ đích?

Cú pháp C sau thường khiến người mới học nhầm:

~~~c
int x = 10, y = 20;

const int *p = &x;  /* con trỏ tới int chỉ đọc qua p */
int *const q = &x;  /* con trỏ q không được đổi đích */
const int *const r = &x; /* vừa cố định q-like binding, vừa chỉ đọc qua r */
~~~

### 15.1. Bảng cách đọc

| Khai báo | Có thể đổi con trỏ để trỏ nơi khác? | Có thể gán `*p=...` qua con trỏ? |
| --- | --- | --- |
| `int *p` | Có | Có, nếu đích hợp lệ và có thể ghi |
| `const int *p` | Có | Không, qua chính con trỏ này |
| `int *const p` | Không sau khởi tạo | Có, nếu đối tượng đích hợp lệ |
| `const int *const p` | Không | Không, qua chính con trỏ này |

Ví dụ:

~~~c
int x = 10, y = 20;

const int *p = &x;
p = &y;    /* hợp lệ */
/* *p = 30;  không hợp lệ: sửa int qua const int* */

int *const q = &x;
*q = 30;   /* hợp lệ: sửa x */
/* q = &y;  không hợp lệ: không gán lại q */
~~~

**Ghi nhớ:** `const int *p` không hứa “mọi alias đến x đều bị cấm sửa”, và `int *const p` không hứa “x không thể thay đổi”. Một thứ quản lý **đường truy cập**, một thứ quản lý **giá trị của chính biến con trỏ**.

### 15.2. Chú ý với đối tượng thật sự khai báo const

Nếu một đối tượng được định nghĩa là `const int x=5`, cố tình cast bỏ const rồi **ghi** vào đối tượng đó là hành vi không xác định theo C. Không được dùng cast để né hợp đồng bất biến.

## 16. Tham chiếu C++: một alias theo ngữ nghĩa ngôn ngữ

C++ có **reference type** như `int&`, ngoài pointer `int*`. Reference và pointer liên quan nhưng **không đồng nhất**.

~~~cpp
#include <iostream>

int main() {
    int x = 10;
    int& ref = x;

    ref = 20;
    std::cout << x << "\n"; // 20
}
~~~

`ref` là một **tên tham chiếu** tới đối tượng `x`. Gán `ref=20` cập nhật `x`, không đổi “đích” của `ref`.

### 16.1. Con trỏ và tham chiếu C++ khác nhau ở đâu?

| Tính chất | `int* p` | `int& ref` |
| --- | --- | --- |
| Cách khởi tạo | Có thể bằng `nullptr` hoặc địa chỉ hợp lệ | Lvalue reference phải được khởi tạo khi khai báo trong trường hợp này |
| Thao tác truy cập giá trị | `*p` | `ref` dùng như đối tượng đích |
| Đổi đích sau khởi tạo | Có thể gán con trỏ khác | Gán `ref = y` là **gán giá trị cho đối tượng đích**, không rebind |
| Biểu diễn vật lý | Giá trị con trỏ có representation | Có thể được cài bằng địa chỉ, nhưng ngôn ngữ **không buộc mọi reference có cùng layout như pointer** |
| Rủi ro dangling | Có nếu đối tượng chết | **Cũng có** nếu reference còn được dùng sau lifetime của đích |
| Kiểm tra null | `p == nullptr` | Reference hợp lệ không có trạng thái null được định nghĩa như pointer |

### 16.2. Gán qua reference không đổi đối tượng được tham chiếu

~~~cpp
int x = 10;
int y = 99;
int& ref = x;

ref = y; // cập nhật x bằng giá trị của y; ref vẫn là alias của x
~~~

Sau đó `x=99`, `y=99`, và `ref` vẫn tham chiếu `x`. Đừng đọc câu `ref=y` theo nghĩa “tham chiếu giờ trỏ tới y”.

### 16.3. const reference và lifetime

~~~cpp
#include <string>

void show(const std::string& text) {
    // Có thể đọc text qua tham chiếu; không sửa qua text.
}
~~~

`const std::string&` thường được dùng để nhận đối tượng lớn mà không phải sao chép. Tuy nhiên, tham chiếu cần trỏ tới đối tượng còn sống trong suốt thời gian dùng.

C++ có những **quy tắc kéo dài lifetime** của temporary khi bind reference trong một số biểu thức; các quy tắc này có nhiều ngoại lệ, nên không được suy rằng “mọi temporary được tham chiếu đều sống mãi”.

### 16.4. Rvalue reference và move

C++ còn có `T&&` (rvalue reference), dùng trong move semantics/perfect forwarding. Nó **không chỉ là con trỏ hai sao**, cũng không phải “tham chiếu trỏ tới địa chỉ” theo nghĩa C. Ở mức nhập môn, chỉ cần biết C++ phân biệt một số loại reference để biểu đạt cách dùng giá trị và tối ưu chuyển tài nguyên; cần học thêm khi bước sang quản lý sở hữu C++.

## 17. Ownership và RAII: ai có trách nhiệm giải phóng?

Một con trỏ cho biết một cách **truy cập dữ liệu**, nhưng riêng kiểu `T*` trong C không tự trả lời ai đang **sở hữu vùng nhớ** và ai phải giải phóng nó.

Những mô hình thường gặp:

- **Unique ownership:** một chủ sở hữu chính giữ trách nhiệm giải phóng.
- **Shared ownership:** nhiều chủ sở hữu có thể kéo dài lifetime cho tới khi không còn chủ nào.
- **Borrowing:** dùng một tài nguyên trong giới hạn cho phép mà không sở hữu nó.
- **Automatic memory management:** runtime kiểm soát thu hồi, thường dựa trên khả năng còn được tham chiếu hoặc cơ chế liên quan.

### 17.1. RAII trong C++

**RAII (Resource Acquisition Is Initialization)** gắn tài nguyên với thời gian sống của đối tượng quản lý. Khi đối tượng RAII bị hủy theo luồng thông thường, destructor thực hiện dọn tài nguyên.

~~~cpp
#include <iostream>
#include <memory>

int main() {
    auto value = std::make_unique<int>(42);

    std::cout << *value << "\n"; // 42
    // unique_ptr giải phóng đối tượng khi bị hủy.
}
~~~

`std::unique_ptr<int>` biểu diễn một kiểu **sở hữu độc quyền** tới đối tượng `int` được cấp phát phù hợp. Khi đường đi có ngoại lệ, destructor vẫn có thể chạy trong quá trình stack unwinding thông thường, tránh quên `delete`.

### 17.2. shared_ptr và weak_ptr

~~~cpp
#include <memory>

int main() {
    auto owner = std::make_shared<int>(42);
    std::shared_ptr<int> other = owner;
    std::weak_ptr<int> observer = owner;

    if (auto locked = observer.lock()) {
        // *locked hợp lệ trong thời gian locked còn giữ shared ownership.
    }
}
~~~

- `shared_ptr` dùng cơ chế đếm sở hữu để quản lý nhiều chủ sở hữu.
- `weak_ptr` không tự kéo dài lifetime bằng một phần sở hữu mạnh.
- Khi các đối tượng giữ `shared_ptr` theo **chu kỳ**, bộ đếm có thể không về 0 dù không còn đường dùng bên ngoài; `weak_ptr` có thể giúp phá chu kỳ.
- `observer.lock()` thử tạo một `shared_ptr` còn hợp lệ hoặc trả rỗng nếu đối tượng đã hết lifetime.

### 17.3. Sở hữu file/socket khác sở hữu RAM

RAII cũng hữu ích với khóa, tệp, socket và handle hệ thống. Tuy nhiên, đóng tài nguyên khi rời scope **không đồng nghĩa** dữ liệu đã được commit thành công, sao lưu hay đồng bộ bền vững. Quản lý bộ nhớ chỉ là một phần của **hợp đồng tài nguyên**.

## 18. Rust: borrowing và kiểm tra lifetime

Rust dùng mô hình **ownership, borrowing và lifetimes** để ngăn nhiều lỗi truy cập bộ nhớ ở thời điểm biên dịch trong **safe code**.

~~~rust
fn length_of(text: &String) -> usize {
    text.len()
}

fn main() {
    let message = String::from("xin chao");
    let n = length_of(&message);
    println!("{}", n);
    println!("{}", message);
}
~~~

`&message` cung cấp một **shared reference** để đọc. Hàm `length_of` không nhận ownership của `message`.

### 18.1. Mượn để sửa

~~~rust
fn add_mark(text: &mut String) {
    text.push('!');
}

fn main() {
    let mut message = String::from("Hi");
    add_mark(&mut message);
    println!("{}", message); // Hi!
}
~~~

`&mut` thể hiện một **mutable reference** với các quy tắc mượn hạn chế việc có những đường đọc/ghi xung đột trong thời gian sử dụng. Không có nghĩa “mỗi đối tượng chỉ được có đúng một con trỏ trong toàn chương trình”; nhiều shared references vẫn có thể hợp lệ.

### 18.2. Tham chiếu tới biến cục bộ đã chết bị từ chối

Ví dụ **không biên dịch trong Rust an toàn**:

~~~rust
// KHÔNG HỢP LỆ:
// fn bad<'a>() -> &'a String {
//     let s = String::from("local");
//     &s
// }
~~~

`s` hết lifetime khi hàm kết thúc, nên không thể trả một reference sống lâu hơn đối tượng đích. Rust cũng hỗ trợ **raw pointers** và `unsafe` cho hệ thống; các thao tác unsafe không tự được bảo đảm an toàn nếu người viết vi phạm bất biến.

### 18.3. Ký hiệu giống nhau không đồng nghĩa ngữ nghĩa giống nhau

`&` trong Rust, `&` trong C lấy địa chỉ và `&` trong C++ reference declaration có vai trò khác nhau theo ngôn ngữ/ngữ cảnh. Khi học nhiều ngôn ngữ, phải **đọc quy tắc của từng hệ kiểu**, không sao chép trực tiếp một mẹo cú pháp.

## 19. Python: tên, đối tượng và tham chiếu

Python thường được giải thích bằng mô hình **tên liên kết tới đối tượng**, khác với biến `int` có địa chỉ rõ trong C.

~~~python
a = [1, 2]
b = a
a.append(3)

print(a)        # [1, 2, 3]
print(b)        # [1, 2, 3]
print(a is b)   # True
~~~

Sơ đồ:

~~~text
Tên a ----+
          |
          v
       List L1: [1, 2, 3]
          ^
          |
Tên b ----+
~~~

### 19.1. Rebinding khác mutation

~~~python
a = [1, 2]
b = a
a = [3, 4]

print(a)  # [3, 4]
print(b)  # [1, 2]
~~~

Gán lại tên `a` với list mới không tự sửa list cũ mà `b` đang tham chiếu.

### 19.2. Equality và identity

~~~python
a = [1, 2]
b = [1, 2]
c = a

print(a == b)  # True: nội dung bằng nhau
print(a is b)  # False: hai đối tượng khác nhau
print(a is c)  # True: cùng đối tượng
~~~

`==` biểu đạt quan hệ **bằng nhau theo kiểu dữ liệu**; `is` kiểm tra **cùng đối tượng**. Không nên dùng `is` để so sánh giá trị số nguyên/chuỗi, vì runtime có thể intern hoặc tái sử dụng đối tượng trong những trường hợp nhất định.

### 19.3. id() không phải hợp đồng trả địa chỉ RAM

~~~python
items = []
print(id(items))
~~~

`id(items)` trả một định danh nguyên ổn định và duy nhất **trong lifetime của đối tượng** theo hợp đồng Python. Ở CPython, nó thường liên quan địa chỉ object, nhưng không có bảo đảm mọi Python runtime dùng địa chỉ RAM làm `id`. Không thể lấy `id(items)+8` rồi giải tham chiếu như một `int*` C trong Python thông thường.

### 19.4. Python list và mảng C khác layout

Một `list` Python thường chứa **mảng tham chiếu tới đối tượng**, không trực tiếp dãy `int` C có kích thước bằng nhau. Vì thế `a[i]` vẫn thường truy cập O(1), nhưng các đối tượng `int` mà list trỏ tới không bắt buộc nằm sát nhau trong RAM.

### 19.5. Truyền tham số Python: call by sharing

~~~python
def mutate(items):
    items.append(9)

def replace(items):
    items = [0]

data = [1]
mutate(data)
replace(data)

print(data)  # [1, 9]
~~~

Tham số `items` là một tên cục bộ liên kết tới đối tượng được truyền. `append` sửa list chia sẻ, còn `items=[0]` chỉ gán lại tên cục bộ trong `replace`.

Đừng mô tả Python như có hai cơ chế truyền tham số khác nhau cho `int` và `list`: sự khác biệt quan sát chủ yếu đến từ **tính mutable và dạng thao tác**.

## 20. Tham chiếu đối tượng Java và JavaScript

### 20.1. Java: tham chiếu truyền theo giá trị

~~~java
class Box {
    int value;
}

class Demo {
    static void update(Box box) {
        box.value = 9;
    }

    public static void main(String[] args) {
        Box a = new Box();
        a.value = 1;

        Box b = a;
        update(b);

        System.out.println(a.value); // 9
    }
}
~~~

`a` và `b` cùng tham chiếu một đối tượng `Box`. `update` nhận **bản sao giá trị tham chiếu**, nên thay trường `box.value` ảnh hưởng cùng đối tượng. Nếu trong hàm viết `box=new Box();` thì không thay liên kết biến `a` hoặc `b` ở bên gọi.

Java không cho pointer arithmetic thô trên tham chiếu đối tượng trong code ứng dụng thông thường; GC và runtime quản lý địa chỉ thực tế.

### 20.2. JavaScript: binding và object mutable

~~~javascript
const a = { score: 7 };
const b = a;

b.score = 9;
console.log(a.score); // 9
~~~

Hai binding tham chiếu cùng object. Ngược lại:

~~~javascript
let a = { score: 7 };
const b = a;
a = { score: 10 };
console.log(b.score); // 7
~~~

Gán lại `a` không thay `b`. `const` trong JavaScript cấm **rebinding**, nhưng **không tự làm object bất biến**:

~~~javascript
const student = { score: 7 };
student.score = 9; // hợp lệ
~~~

### 20.3. Primitive khác object

~~~javascript
let x = 5;
let y = x;
x = 9;
console.log(y); // 5
~~~

Với primitive số, gán lại `x` không thay `y`. Với object mutable, thay thuộc tính có thể quan sát qua mọi alias. Đây là mô hình tham chiếu cấp ngôn ngữ, **không phải cho phép cộng địa chỉ và đọc byte như C**.

## 21. Garbage collection và reachability

Một runtime quản lý bộ nhớ tự động có thể dùng **khả năng truy cập từ những root** hoặc cơ chế khác để xác định đối tượng cần giữ.

~~~text
Root runtime (global, frame, ...)
        |
        +------> Object A ----> Object B

Object C <----------> Object D
 (không còn đường từ root tới C/D)
~~~

Với bộ GC truy vết, nếu `C` và `D` không còn reachable, cả hai có thể được thu hồi dù chúng tham chiếu lẫn nhau.

### 21.1. Reference counting và chu trình

Trong reference counting, mỗi đối tượng theo dõi số tham chiếu được tính tới nó. Khi về 0, nó có thể được giải phóng. Nếu hai đối tượng tham chiếu lẫn nhau, số đếm có thể không về 0 dù đã mất mọi đường từ bên ngoài.

CPython thường kết hợp reference counting với một bộ thu gom chu trình; những runtime Python khác có thể dùng chiến lược khác.

### 21.2. Có GC vẫn có thể rò rỉ bộ nhớ theo nghĩa nghiệp vụ

Nếu một cache hoặc event listener giữ tham chiếu tới đối tượng không còn cần thiết, đối tượng vẫn có thể **reachable** và không được thu hồi. Đó là **retention leak** hoặc memory leak logic, dù không quên gọi `free`.

GC cũng không tự:

- Khóa những cập nhật cạnh tranh.
- Đóng file và socket đúng thời điểm bắt buộc.
- Rollback giao dịch DB.
- Giữ cho hai alias không sửa cùng dữ liệu.

### 21.3. Không dựa vào thời điểm GC chạy

Một đối tượng không còn dùng ở scope hiện tại không nhất thiết được thu hồi **ngay lập tức** trong mọi runtime. Với tài nguyên ngoài RAM, hãy dùng cơ chế quản lý tường minh như `with` của Python hoặc `try-with-resources` của Java, thay vì dựa vào finalizer chạy đúng thời điểm.

## 22. Aliasing và tối ưu hóa chương trình

**Aliasing** là việc nhiều con trỏ hoặc đường truy cập có thể chỉ tới cùng một đối tượng.

~~~c
int x = 1;
int *p = &x;
int *q = &x;
*p = 5;
/* *q == 5 nếu đọc hợp lệ trong chương trình tuần tự */
~~~

### 22.1. Hai tham số có thể alias

~~~c
void update(int *a, int *b) {
    *a = 10;
    *b = 20;
}
~~~

Nếu `a==b` và đích có thể ghi hợp lệ, sau hàm giá trị tại đích bằng **20**. Nếu trỏ tới hai đối tượng riêng, một đối tượng là 10, đối tượng kia là 20.

Vì thế chữ ký `void update(int*,int*)` không đủ xác định trạng thái sau hàm nếu không biết **quan hệ alias của đối số**.

### 22.2. Compiler phải giữ hành vi của chương trình hợp lệ

Tối ưu hóa không được tùy tiện giả định hai đường truy cập không alias nếu ngôn ngữ cho phép chúng alias. C/C++ có quy tắc kiểu và aliasing cụ thể, C có `restrict` trong những điều kiện thích hợp để diễn đạt lời hứa về không alias. Nếu lời hứa bị vi phạm, chương trình có thể mất bảo đảm ngữ nghĩa.

### 22.3. Tính bất biến giúp giảm trạng thái chia sẻ khó hiểu

Nếu một cấu trúc dữ liệu không bị sửa qua đường tham chiếu khác trong khi hàm đang đọc, lập luận tính đúng và tối ưu thường dễ hơn. Nhưng `const int *` chỉ hạn chế sửa **qua con trỏ ấy** theo luật C; nó không chứng minh mọi alias khác không thể sửa đối tượng gốc vốn mutable.

## 23. Những lỗi an toàn bộ nhớ quan trọng nhất

| Lỗi | Ý nghĩa | Ví dụ điển hình |
| --- | --- | --- |
| **Out-of-bounds** | Truy cập ngoài giới hạn mảng | `a[n]` trong mảng có `n` phần tử |
| **Use-after-free** | Dùng vùng đã `free` | `*p` sau `free(p)` |
| **Dangling reference** | Dùng tham chiếu sau lifetime đích | Trả `&local` từ hàm C |
| **Double free** | Giải phóng một allocation thêm lần nữa | `free(p); free(p);` |
| **Invalid free** | Giải phóng con trỏ sai nguồn/địa chỉ | `free(&local)` |
| **Null dereference** | Giải tham chiếu con trỏ null | `*p` khi `p=NULL` |
| **Uninitialized access** | Đọc con trỏ/giá trị chưa được khởi tạo hợp lệ | `int *p; *p=1;` |
| **Misalignment** | Truy cập sai alignment của kiểu | Cast con trỏ byte lệch rồi đọc `int` |
| **Type aliasing violation** | Truy cập qua kiểu không được phép | Dùng con trỏ kiểu bất tương thích để đọc object |
| **Data race** | Đọc/ghi cạnh tranh trái quy tắc đồng bộ | Hai luồng sửa cùng `int` thường |

### 23.1. Crash không phải dấu hiệu duy nhất của lỗi

Một chương trình C có undefined behavior có thể **không crash** trong một lần chạy. Điều đó không chứng minh hợp lệ. Thay đổi bộ biên dịch, mức tối ưu, dữ liệu hoặc layout bộ nhớ có thể khiến lỗi hiện ra theo cách khác.

### 23.2. Bộ nhớ tái sử dụng không làm con trỏ treo sống lại

Sau `free`, allocator có thể sử dụng lại **cùng địa chỉ số học** cho một allocation mới. Việc thấy hai địa chỉ in ra giống nhau không tự làm con trỏ cũ trở nên hợp lệ: quy tắc lifetime, provenance và quyền truy cập vẫn cần được đáp ứng.

### 23.3. Các lớp bảo vệ

- **Hệ kiểu và ngôn ngữ:** borrow checking, bounds checking, lifetime rule.
- **API:** con trỏ đi kèm độ dài, quyền sở hữu được mô tả rõ.
- **Kiểm thử/build:** AddressSanitizer, UndefinedBehaviorSanitizer, static analysis, fuzzing.
- **Hệ điều hành/phần cứng:** bảo vệ trang, quyền bộ nhớ, ASLR.
- **Thiết kế:** giảm mutable aliasing, dùng container an toàn, quản lý tài nguyên tập trung.

Không một lớp đơn lẻ nào thay thế tất cả lớp khác. Ví dụ ASLR giúp giảm khả năng khai thác một số lỗi nhưng **không sửa nguyên nhân out-of-bounds trong code**.

## 24. Bộ nhớ ảo: địa chỉ của tiến trình không nhất thiết là địa chỉ vật lý

Hệ điều hành hiện đại thường cung cấp cho mỗi tiến trình một **không gian địa chỉ ảo**.

~~~text
Tiến trình A: địa chỉ ảo 0x1000 --> bảng trang A --> frame vật lý X
Tiến trình B: địa chỉ ảo 0x1000 --> bảng trang B --> frame vật lý Y
~~~

Hai tiến trình có thể dùng **cùng một số địa chỉ ảo** mà truy cập hai vùng RAM khác nhau, hoặc được hệ điều hành cấu hình chia sẻ trang trong trường hợp phù hợp.

### 24.1. MMU, page table và TLB

- **MMU** phối hợp phần cứng/bảng trang để dịch địa chỉ ảo và áp quyền truy cập.
- **Page table** xác định trang ảo được ánh xạ tới đâu và có thể mang thông tin quyền.
- **TLB** giúp cache những kết quả dịch địa chỉ thường dùng.
- **Page fault** có thể là sự kiện hợp lệ để OS nạp/cấp trang, hoặc biểu hiện của truy cập trái phép dẫn tới lỗi tiến trình.

Vì vậy một page fault **không mặc nhiên đồng nghĩa bug con trỏ**.

### 24.2. ASLR và địa chỉ giữa các lần chạy

**ASLR (Address Space Layout Randomization)** có thể thay vị trí ảo của nhiều vùng trong những lần chạy khác nhau. Allocator, thư viện và ngữ cảnh runtime cũng ảnh hưởng layout. Không được hardcode một địa chỉ in từ lần chạy trước rồi dùng lại như thể đó là địa chỉ bền vững của cùng đối tượng.

### 24.3. Cache và độ phức tạp

Trong mô hình RAM, đọc `a[i]` theo chỉ số hợp lệ thường O(1); trên máy thật, cache miss, TLB miss, page fault hoặc locality khiến độ trễ tuyệt đối khác nhau. **Big-O** và **hiệu năng bộ nhớ thực tế** là hai góc nhìn bổ sung.

## 25. Không gửi con trỏ thô qua mạng hoặc dùng làm ID trong DB

Giả sử chương trình C có:

~~~c
int value = 42;
int *p = &value;
~~~

Gửi bytes biểu diễn `p` sang máy khác không có nghĩa máy kia truy cập được `value`. Giá trị con trỏ thuộc **ngữ cảnh tiến trình, không gian địa chỉ, kiểu và lifetime** thích hợp; máy nhận có ngữ cảnh riêng.

### 25.1. Gửi dữ liệu cần serialization

Thay vì gửi một pointer, hệ thống nên gửi **giá trị và quan hệ** theo định dạng giao thức:

~~~text
Dữ liệu logic: student_id=101, score=8

JSON minh họa:
{"student_id":101,"score":8}
~~~

Bên nhận giải mã thành object mới và quản lý địa chỉ của chính nó. Địa chỉ object ở hai máy không cần và thường không giống nhau.

### 25.2. ID bền vững khác địa chỉ RAM

`student_id` trong cơ sở dữ liệu là định danh **logic**. Con trỏ trỏ tới một đối tượng chỉ tồn tại trong một ngữ cảnh runtime. Lưu địa chỉ `p` vào DB không tự tạo một khóa dùng được sau khi khởi động lại tiến trình. Cũng không được coi `id(obj)` của Python là khóa ngoại bền vững.

### 25.3. Serialize danh sách liên kết

~~~text
Node A: value=5, next ----> Node B
Node B: value=9, next ----> NULL
~~~

Khi lưu thành file hoặc gửi qua mạng, cần lưu **giá trị và quan hệ** (ví dụ thứ tự node hoặc ID), không sao chép con trỏ `next` thô rồi dùng lại ở tiến trình khác.

Đây là liên hệ quan trọng giữa **con trỏ, cấu trúc dữ liệu, biểu diễn thông tin và thiết kế hệ thống phân tán**.

## 26. Con trỏ làm nền tảng của danh sách liên kết và cây

Một **danh sách liên kết đơn (singly linked list)** gồm các node. Mỗi node giữ dữ liệu và một liên kết tới node kế tiếp.

~~~text
head
 |
 v
+---------+     +---------+     +---------+
| 5 | next|---->| 9 | next|---->|12 | NULL|
+---------+     +---------+     +---------+
~~~

Các node không cần nằm liên tiếp trong RAM như phần tử của một mảng C. Mối quan hệ trước–sau được biểu diễn bằng **con trỏ `next`**, không phải địa chỉ kế tiếp theo công thức `B+i×w`.

### 26.1. Cài đặt minh họa bằng C

~~~c
#include <stdio.h>
#include <stdlib.h>

struct Node {
    int value;
    struct Node *next;
};

int main(void) {
    struct Node *first = malloc(sizeof *first);
    if (first == NULL) {
        return 1;
    }

    struct Node *second = malloc(sizeof *second);
    if (second == NULL) {
        free(first);
        return 1;
    }

    first->value = 5;
    first->next = second;
    second->value = 9;
    second->next = NULL;

    for (struct Node *p = first; p != NULL; p = p->next) {
        printf("%d\n", p->value);
    }

    free(second);
    free(first);
    return 0;
}
~~~

Kết quả hai dòng:

~~~text
5
9
~~~

Ở đây:

- `first` và `second` trỏ tới **hai allocation riêng**.
- `first->next=second` tạo liên kết logic giữa các node.
- `second->next=NULL` chỉ ra kết thúc danh sách.
- Vòng `for` di chuyển theo **liên kết next**, không theo `p+1`.
- Cuối cùng cả hai allocation đều được giải phóng đúng một lần.

### 26.2. Độ phức tạp và tính cục bộ

Với `n` node:

- Truy cập node đầu qua `head`: O(1).
- Tìm phần tử thứ `i`: thường O(i), tối đa O(n) vì phải đi theo liên kết.
- Duyệt toàn danh sách: O(n).
- Chèn một node **sau một node đã biết**: có thể O(1) nếu có node mới và đủ điều kiện cập nhật hợp lệ.
- Tìm vị trí chèn hoặc xóa theo **giá trị**: có thể cần O(n) để tìm.

Danh sách liên kết giúp cập nhật liên kết ở một số vị trí mà không dời cả khối phần tử, nhưng thường tốn thêm **bộ nhớ con trỏ** và có tính cục bộ cache kém hơn mảng liên tiếp.

### 26.3. Lỗi khi giải phóng danh sách

Một kiểu lỗi:

~~~c
/* Ví dụ logic sai, không được dùng:
for (struct Node *p = head; p != NULL; p = p->next) {
    free(p);
}
*/
~~~

Sau `free(p)`, phần `p=p->next` sẽ cố đọc từ node đã giải phóng → **use-after-free**.

Cách đúng là lưu `next` trước khi giải phóng:

~~~c
struct Node *p = head;

while (p != NULL) {
    struct Node *next = p->next;
    free(p);
    p = next;
}
~~~

Hàm này giả định danh sách có các node cấp phát riêng bằng allocator phù hợp, không có chu kỳ và người gọi sở hữu chúng. Nếu nhiều cấu trúc cùng trỏ tới các node hoặc danh sách có chu kỳ, cần hợp đồng ownership khác.

### 26.4. Cây và đồ thị cũng là các quan hệ tham chiếu

Một node cây nhị phân có thể chứa `left` và `right` trỏ tới các node con. Một đồ thị có thể lưu danh sách các tham chiếu/ID đỉnh kề. **Con trỏ biểu diễn cạnh liên kết trong bộ nhớ**, nhưng khi serialize, ta thường cần chuyển cạnh thành **ID logic hoặc chỉ số**, không ghi con trỏ thô.

## 27. Buffer và byte: từ địa chỉ tới dữ liệu giao thức

Một **buffer** là một vùng lưu trữ dùng để chứa dữ liệu trong khi đọc, ghi hoặc truyền thông. Ví dụ một gói mạng có thể biểu diễn độ dài bằng **hai byte big-endian** ở đầu, sau đó là payload.

~~~text
Byte index:     0        1       2       3        ...
             +--------+--------+--------+--------+
Nội dung:    | len_hi | len_lo | payload byte ... |
             +--------+--------+--------+--------+
~~~

Muốn đọc an toàn:

1. Biết **địa chỉ/đường truy cập tới buffer**.
2. Biết **độ dài buffer thực tế**.
3. Kiểm tra buffer có đủ byte cho header.
4. Giải mã độ dài theo định dạng giao thức.
5. Kiểm tra payload có đủ số byte theo header.
6. Chỉ sau đó mới truy cập payload.

### 27.1. Ví dụ C giải mã header

~~~c
#include <stddef.h>
#include <stdint.h>

int parse_packet(
    const uint8_t *buf,
    size_t n,
    size_t *payload_length
) {
    if (buf == NULL || payload_length == NULL || n < 2) {
        return 0;
    }

    size_t length = ((size_t)buf[0] << 8) | (size_t)buf[1];

    if (length > n - 2) {
        return 0;
    }

    *payload_length = length;
    return 1;
}
~~~

Trong ví dụ này:

- `n` là **số byte có thể đọc**, không phải một địa chỉ.
- Kiểm tra `n<2` xảy ra **trước khi đọc `buf[0]` và `buf[1]`**.
- Ép mỗi byte sang `size_t` trước phép dịch trái.
- `length > n-2` chỉ được tính sau khi biết `n≥2`, tránh vấn đề trừ trên số không dấu khi `n<2`.
- Hàm trả 0 nếu dữ liệu không hợp lệ, không đọc payload.
- API phía gọi còn phải bảo đảm `buf` trỏ tới vùng có ít nhất `n` byte thực sự hợp lệ; một phép so sánh với `NULL` không chứng minh điều đó.

### 27.2. Endianness và layout phải theo giao thức

Nếu hai byte độ dài là `0x01`, `0x02`, big-endian biểu diễn:

\[
length=1\cdot256+2=258.
\]

Không nên cast thẳng `buf` sang `uint16_t*` rồi đọc, vì có thể vi phạm **alignment**, đọc theo endian của CPU thay vì endian giao thức, hoặc vi phạm quy tắc truy cập kiểu. Cách giải mã byte rõ ràng giúp dễ kiểm soát hơn.

### 27.3. Pointer + length là một cặp thông tin quan trọng

Một con trỏ thô không tự biết buffer dài bao nhiêu. API kiểu:

~~~c
void process(const unsigned char *data, size_t length);
~~~

giúp truyền riêng:

- `data`: điểm bắt đầu vùng dữ liệu.
- `length`: số byte được phép đọc theo hợp đồng.

Trong những ngôn ngữ hiện đại, một **slice/span** có thể đóng gói con trỏ và độ dài thành giao diện thống nhất, giúp tránh nhiều lỗi biên. Nhưng dù có slice, vẫn cần hiểu lifetime và quyền sở hữu của vùng dữ liệu nền.

## 28. Đồng thời: nhiều con trỏ tới một ô không làm cập nhật thành nguyên tử

Giả sử có hai luồng cùng cập nhật một biến:

~~~text
counter = 0

Luồng A đọc 0
Luồng B đọc 0
Luồng A tính 1 rồi ghi 1
Luồng B tính 1 rồi ghi 1

Trạng thái cuối quan sát có thể là 1 trong mô hình thao tác ghép.
~~~

Mỗi lần đọc/ghi riêng lẻ có thể có chi phí hằng số, nhưng thao tác **đọc–sửa–ghi** không tự trở thành một cập nhật nguyên tử.

### 28.1. Trong C/C++, data race có thể là undefined behavior

Nếu các luồng truy cập một đối tượng không-atomic, ít nhất một luồng ghi, không có quan hệ đồng bộ phù hợp, **data race** trong C/C++ dẫn tới undefined behavior. Không được bảo đảm rằng kết quả chỉ có thể là 1 hoặc 2 như mô hình xen kẽ đơn giản.

### 28.2. Atomic counter trong C11

~~~c
#include <stdatomic.h>

atomic_int counter = ATOMIC_VAR_INIT(0);

void increment(void) {
    atomic_fetch_add_explicit(
        &counter,
        1,
        memory_order_relaxed
    );
}
~~~

Với mục tiêu **đếm số lần tăng nguyên tử độc lập**, `memory_order_relaxed` có thể phù hợp vì nó bảo đảm tính nguyên tử của phép cập nhật trên `counter` mà không áp đặt các quan hệ thứ tự mạnh hơn cho dữ liệu khác.

Không được suy rằng `relaxed` đủ để đồng bộ một cấu trúc gồm nhiều trường với bất biến liên quan. Trong những trường hợp ấy, có thể cần mutex hoặc một giao thức atomic với memory ordering phù hợp.

### 28.3. Hệ thống nhiều tiến trình cần đồng bộ ở đúng tầng

Một mutex trong một tiến trình không tự khóa dữ liệu được thay đổi bởi nhiều instance trên các máy khác. Nếu biến logic là **số dư trong DB**, có thể cần một transaction, ràng buộc và cơ chế cập nhật nguyên tử ở tầng lưu trữ.

Khái niệm địa chỉ và con trỏ giúp hiểu **chia sẻ bộ nhớ trong một ngữ cảnh**, nhưng hệ thống phân tán phải dùng **định danh logic, thông điệp và giao thức** để phối hợp.

## 29. Debug con trỏ: quan sát giá trị, đích, lifetime và quyền

Khi thấy lỗi liên quan đến bộ nhớ, đừng chỉ hỏi “p có bằng NULL không?”. Hãy đặt chuỗi câu hỏi:

1. **Con trỏ được tạo từ đâu?** `&local`, `malloc`, phần tử mảng, API ngoài?
2. **Nó có được khởi tạo hợp lệ không?**
3. **Đích đã bị giải phóng hoặc hết scope/lifetime chưa?**
4. **Con trỏ có nằm trong phạm vi đối tượng/mảng không?**
5. **Kiểu và alignment có phù hợp không?**
6. **Có alias nào khác đang sửa vùng dữ liệu không?**
7. **Có thread khác đang đọc/ghi mà thiếu đồng bộ không?**
8. **Ai sở hữu tài nguyên và ai được phép free?**
9. **Độ dài buffer và kích thước cấp phát đã được kiểm tra tràn chưa?**

### 29.1. Sơ đồ trace có giá trị hơn một địa chỉ hex

Ví dụ:

~~~text
Thời điểm t0:
  owner p ---> Block B (còn sống)
  alias q ---/

Thời điểm t1:
  free(p) --> Block B hết lifetime

Thời điểm t2:
  q vẫn là alias cũ --> không được đọc *q
~~~

Thông tin quan trọng là **lifetime của Block B**, không phải giá trị hex mà `p` hoặc `q` tình cờ in ra.

### 29.2. Công cụ thường dùng

- **Debugger (gdb, lldb, Visual Studio):** quan sát call stack, biến, con trỏ, vùng bộ nhớ và thời điểm crash.
- **AddressSanitizer:** hỗ trợ phát hiện nhiều lỗi như out-of-bounds và use-after-free trong các build hỗ trợ.
- **UndefinedBehaviorSanitizer:** hỗ trợ phát hiện một số dạng hành vi không xác định khi có instrumentation.
- **Valgrind/Memcheck trên môi trường hỗ trợ:** hỗ trợ kiểm tra truy cập bộ nhớ và rò rỉ.
- **Static analyzer:** cố gắng phát hiện đường dùng chưa khởi tạo, lifetime không hợp lệ hoặc lỗi con trỏ trước khi chạy.
- **Fuzzing:** cung cấp nhiều đầu vào khó đoán để kích hoạt đường lỗi, đặc biệt hữu ích cho parser và buffer.

Không một công cụ nào chứng minh **mọi chương trình đều an toàn** chỉ vì không có cảnh báo trong một lần chạy. Kết quả phụ thuộc đường thực thi, công cụ, build và dữ liệu.

### 29.3. Khi nào phải coi đầu vào là không tin cậy?

Các kích thước hoặc chỉ số đến từ gói mạng, file, request web, cơ sở dữ liệu hoặc thư viện ngoài đều cần validation theo **hợp đồng và biên giới tin cậy**. Không được để một trường `length` do người gửi khai tự động quyết định có bao nhiêu byte thật trong buffer.

### 29.4. Các phép tính kích thước phải an toàn trước khi truy cập

Giả sử cần kiểm tra một vùng con `[offset,offset+count)` trong buffer dài `size`. Nếu mọi biến là số nguyên không âm dạng có giới hạn, có thể kiểm tra:

\[
offset\le size\quad\land\quad count\le size-offset.
\]

Cách này tránh phải tính `offset+count` trước khi biết tổng có thể bị tràn kiểu.

## 30. Ca tích hợp: vòng đời một bộ đệm dữ liệu trong dịch vụ

Giả sử dịch vụ cần nhận một thông điệp dài `n` byte, giải mã, cập nhật bản ghi học viên rồi trả kết quả.

### 30.1. Các tầng cần phân biệt

~~~text
Client gửi payload bytes
        |
        v
Hệ điều hành nhận bytes vào buffer mạng
        |
        v
Parser đọc buffer + length, kiểm tra header
        |
        v
Tạo cấu trúc logic StudentUpdate
        |
        v
Kiểm tra quyền và quy tắc nghiệp vụ
        |
        v
Giao dịch cơ sở dữ liệu
        |
        v
Serialize response thành bytes
        |
        v
Gửi response qua mạng
~~~

Trong sơ đồ này:

- **Con trỏ** phù hợp cho truy cập buffer trong tiến trình hoặc tương tác API mức thấp.
- **Độ dài và chỉ số** bảo đảm không đọc ra ngoài buffer.
- **Đối tượng/bản ghi** biểu diễn dữ liệu ở tầng nghiệp vụ.
- **student_id** là định danh logic; không phải địa chỉ một object.
- **Transaction** đảm bảo quy tắc nhất quán lưu bền theo điều kiện thiết kế.
- **Serialization** chuyển dữ liệu logic thành byte phù hợp giao thức.
- **Ownership/lifetime** bảo đảm buffer không bị giải phóng trước khi parser cần đọc.

### 30.2. Bảng trách nhiệm

| Thành phần | Dữ liệu giữ | Rủi ro chính |
| --- | --- | --- |
| Network buffer | Byte có độ dài xác định | Đọc ngoài giới hạn, dữ liệu chưa đủ |
| Parser | Con trỏ/slice tới buffer | Dùng sau khi buffer hết lifetime |
| Đối tượng bản ghi | ID, điểm, trạng thái | Bị sửa qua alias không mong muốn |
| Database repository | Kết nối, transaction | Lost update, rollback sai, lỗi I/O |
| Serializer | Byte output | Byte order, chiều dài, định dạng |
| Event handler | Callback có môi trường | Giữ tài nguyên quá lâu hoặc gọi sau teardown |

### 30.3. Bất biến minh họa

Trong thời gian xử lý buffer, có thể yêu cầu:

\[
0\le offset\le length,
\]

\[
0\le fieldLength\le length-offset.
\]

Trong thời gian giữ một con trỏ `p` đến vùng dữ liệu, cần bất biến ở mức tài nguyên:

> Vùng mà `p` cần truy cập **còn sống**, có quyền truy cập phù hợp, và kích thước/kiểu đúng theo hợp đồng.

Trong nghiệp vụ có thể có bất biến khác, như `0≤score≤10` hoặc học viên không được ghi nhận hoàn thành trùng. Đừng nhầm **memory safety** với **business correctness**: một chương trình không đọc ngoài mảng vẫn có thể ghi sai dữ liệu nếu logic nghiệp vụ sai.

## 31. Bài tập có lời giải

Hãy tự dự đoán kết quả hoặc lập sơ đồ địa chỉ **trước khi đọc phần lời giải**. Các ví dụ C được hiểu trong mô hình tuần tự với con trỏ hợp lệ, trừ khi bài chỉ rõ lỗi.

### Bài 1. Địa chỉ khác giá trị

**Đề:** Một đối tượng `int x` có giá trị 35, địa chỉ giả định là 1000. `&x` và `x` mô tả hai thông tin nào?

**Lời giải:** `x` biểu diễn **giá trị 35** khi đọc thông thường. `&x` là **giá trị con trỏ chỉ tới đối tượng x**, tương ứng địa chỉ giả định 1000. Không được thay thế `&x` bằng số nguyên 35.

### Bài 2. Con trỏ và giải tham chiếu

**Đề:**

~~~c
int x = 7;
int *p = &x;
*p = 11;
~~~

Giá trị `x` sau cùng là bao nhiêu?

**Lời giải:** **11**. `p` trỏ tới `x` và `*p=11` ghi vào chính đối tượng `x`.

### Bài 3. Đổi đích con trỏ

**Đề:**

~~~c
int a = 2, b = 9;
int *p = &a;
*p = 5;
p = &b;
*p = 12;
~~~

`a` và `b` cuối cùng là bao nhiêu?

**Lời giải:** `a=5`, `b=12`. `p=&b` đổi **đích trỏ**, không đưa giá trị `a` trở lại 2.

### Bài 4. Aliasing

**Đề:**

~~~c
int value = 3;
int *p = &value;
int *q = &value;
*q = 8;
~~~

`*p` bằng bao nhiêu?

**Lời giải:** **8**, vì hai con trỏ chỉ tới cùng một đối tượng `value`.

### Bài 5. Hai đối tượng có giá trị bằng nhau

**Đề:**

~~~c
int x = 5, y = 5;
int *a = &x, *b = &y;
~~~

Phép `*a==*b` và `a==b` có cùng kết quả không?

**Lời giải:** Không. `*a==*b` đúng vì hai giá trị `int` bằng 5. `a==b` sai vì hai con trỏ chỉ tới hai đối tượng khác nhau.

### Bài 6. Kích thước con trỏ

**Đề:** Có thể kết luận `sizeof(int*)=8` từ việc máy được giới thiệu là “64-bit” không?

**Lời giải:** Không nên kết luận nếu không xác định ABI/implementation. Nhiều môi trường 64-bit phổ biến có con trỏ đối tượng 8 byte, nhưng các bảo đảm về kích thước/biểu diễn con trỏ tùy triển khai.

### Bài 7. Địa chỉ phần tử mảng

**Đề:** Mảng `int` có địa chỉ phần tử đầu giả định `B=2000`, `sizeof(int)=4`. Địa chỉ `a[3]` là bao nhiêu?

**Lời giải:**

\[
2000+3\cdot4=2012.
\]

Đây là tính toán **theo mô hình giả định**, không phải địa chỉ chắc chắn của một lần chạy thật.

### Bài 8. Pointer arithmetic

**Đề:** `int *p` trỏ tới `a[1]`. Biểu thức `p+2` trỏ tới đâu nếu `a` đủ dài?

**Lời giải:** `a[3]`, vì `p+2` dịch **hai phần tử `int`**, không phải hai byte. Điều kiện là phép toán vẫn nằm trong miền con trỏ hợp lệ của cùng mảng.

### Bài 9. One-past-the-end

**Đề:** Với `int a[4]`, có thể tạo `a+4` không? Có thể đọc `*(a+4)` không?

**Lời giải:** Có thể tạo **con trỏ one-past** trong trường hợp hợp lệ để làm mốc. **Không** được giải tham chiếu nó; không tồn tại phần tử `a[4]` hợp lệ.

### Bài 10. Chỉ số âm

**Đề:** Vì sao `items[-1]` của Python và `a[-1]` của C không tương đương?

**Lời giải:** List Python định nghĩa chỉ số âm từ cuối dãy, còn C không có quy tắc này. `a[-1]` trước phần tử đầu của mảng C, không phải cách hợp lệ lấy phần tử cuối.

### Bài 11. Truyền theo giá trị trong C

**Đề:**

~~~c
void change(int x) {
    x = 100;
}

int main(void) {
    int n = 5;
    change(n);
    return 0;
}
~~~

`n` sau lời gọi là bao nhiêu?

**Lời giải:** `n=5`. Hàm thay **bản sao tham số `x`**, không thay biến bên gọi.

### Bài 12. Truyền con trỏ trong C

**Đề:**

~~~c
void change(int *p) {
    *p = 100;
}

int main(void) {
    int n = 5;
    change(&n);
    return 0;
}
~~~

`n` cuối cùng là bao nhiêu?

**Lời giải:** `n=100` vì hàm ghi vào đối tượng qua con trỏ trỏ tới `n`.

### Bài 13. Thay đổi chính biến con trỏ

**Đề:** Trong hàm `void redirect(int *p)`, lệnh `p=&x` có đổi giá trị con trỏ `p` ở phía gọi không?

**Lời giải:** Không. `p` trong hàm là **bản sao**. Nếu muốn hàm thay biến con trỏ bên gọi, cần thiết kế như truyền `int **` hoặc trả về con trỏ mới rồi gán ở phía gọi.

### Bài 14. malloc và dữ liệu chưa khởi tạo

**Đề:** Vừa gọi `int *p=malloc(sizeof *p)` thành công, có thể coi `*p` chắc chắn bằng 0 không?

**Lời giải:** **Không**. `malloc` cấp phát vùng bộ nhớ nhưng không khởi tạo phần tử `int` thành 0. Cần ghi giá trị hợp lệ trước khi đọc; hoặc dùng cơ chế cấp phát có quy tắc khởi tạo phù hợp như `calloc` khi thực sự cần zero-initialized bytes theo hợp đồng.

### Bài 15. Use-after-free

**Đề:**

~~~c
int *p = malloc(sizeof *p);
if (p != NULL) {
    *p = 7;
    free(p);
    /* Nếu đọc *p tại đây thì sao? */
}
~~~

**Lời giải:** Đọc `*p` sau `free` là **use-after-free**, dẫn tới undefined behavior. Việc in địa chỉ của `p` thấy “giống ban đầu” không làm vùng cũ sống lại.

### Bài 16. Con trỏ null và con trỏ chưa khởi tạo

**Đề:** `int *p=NULL;` và `int *q;` trong một hàm C có đồng nghĩa không?

**Lời giải:** Không. `p` được khởi tạo bằng **null pointer**. `q` chưa khởi tạo nên không có giá trị con trỏ được xác định để dùng. Không được mặc định `q==NULL`.

### Bài 17. Trả địa chỉ biến cục bộ

**Đề:**

~~~c
int *bad(void) {
    int x = 7;
    return &x;
}
~~~

Tại sao kết quả không được sử dụng để đọc số 7 sau khi hàm trả?

**Lời giải:** `x` có automatic storage duration, hết lifetime khi hàm kết thúc. Con trỏ trả về không còn chỉ tới một đối tượng `int` sống hợp lệ. Việc giải tham chiếu gây undefined behavior, dù vùng nhớ vật lý tình cờ vẫn chứa bit của số 7.

### Bài 18. static trong hàm

**Đề:**

~~~c
int *counter(void) {
    static int n = 0;
    n += 1;
    return &n;
}
~~~

Nếu gọi `counter()` hai lần tuần tự, đối tượng `n` có được tạo lại về 0 mỗi lần không?

**Lời giải:** Không. `n` có static storage duration; được khởi tạo theo quy tắc một lần và giữ trạng thái qua các lần gọi. Sau hai lần gọi, `n=2`, trong giả định không có lời gọi khác.

### Bài 19. Reference C++

**Đề:**

~~~cpp
int a = 3;
int b = 8;
int& r = a;
r = b;
~~~

`r` có “chuyển sang trỏ b” không?

**Lời giải:** Không. `r=b` **gán giá trị b cho a**, nên `a=8`. `r` vẫn là alias của `a`. Đây là khác biệt lớn với `int *p` có thể được gán `p=&b` để đổi đích.

### Bài 20. Python aliasing

**Đề:**

~~~python
a = [1]
b = a
a.append(2)
a = [9]
print(b)
~~~

**Lời giải:** In `[1,2]`. `append` sửa list cũ mà `b` cùng trỏ tới. Lệnh `a=[9]` sau đó gán lại tên `a` với list mới, không sửa `b`.

### Bài 21. JavaScript const

**Đề:**

~~~javascript
const record = { score: 5 };
record.score = 9;
console.log(record.score);
~~~

Có lỗi chỉ vì `record` là `const` không?

**Lời giải:** Không. In `9`. `const` ngăn gán lại binding `record`, không cấm sửa thuộc tính của object được tham chiếu.

### Bài 22. Garbage collection và chu kỳ

**Đề:** Hai đối tượng chỉ còn tham chiếu qua lại, không còn đường từ root của runtime. Chúng có chắc “không thể thu hồi” không?

**Lời giải:** Không. Một bộ GC **truy vết** có thể nhận ra cả hai không còn reachable và thu hồi. Một hệ chỉ dùng reference counting thuần có thể gặp vấn đề chu kỳ, cần cơ chế bổ sung.

### Bài 23. Danh sách liên kết và độ phức tạp

**Đề:** Tại sao lấy phần tử thứ `i` của linked list không tự là O(1) như truy cập mảng C `a[i]`?

**Lời giải:** Các node có thể nằm rải rác; địa chỉ node thứ `i` không suy trực tiếp từ `B+i×w`. Thường phải đi theo các con trỏ `next` qua `i` bước → O(i).

### Bài 24. Buffer có đủ dữ liệu không?

**Đề:** Buffer dài `n=6` byte, header dài 2 byte, payload được khai dài 5 byte. Có đủ dữ liệu không?

**Lời giải:** Không. Số byte payload sẵn có là `n−2=4`, nhỏ hơn 5. Parser phải từ chối trước khi đọc 5 byte, kể cả giá trị con trỏ buffer khác null.

### Bài 25. Địa chỉ qua mạng

**Đề:** Máy A gửi số nguyên thu được từ việc in địa chỉ đối tượng của A cho máy B. Máy B có thể cast số ấy thành con trỏ và đọc cùng đối tượng không?

**Lời giải:** Không có bảo đảm và không được làm như vậy. Địa chỉ thuộc ngữ cảnh tiến trình A; B phải nhận **dữ liệu đã serialize** và tạo đối tượng riêng, hoặc dùng một cơ chế chia sẻ bộ nhớ có hợp đồng riêng được thiết lập rõ ràng.

### Bài 26. Đồng thời và atomicity

**Đề:** Hai luồng C cùng thực hiện `counter++` trên một biến `int` không atomic, không đồng bộ. Có thể khẳng định kết quả cuối chỉ là 1 hoặc 2 không?

**Lời giải:** Không. Trong C, dữ liệu bị truy cập cạnh tranh như thế có thể tạo **data race và undefined behavior**. Muốn một bộ đếm chia sẻ an toàn, dùng atomic phù hợp hoặc cơ chế đồng bộ; thứ tự bộ nhớ còn phụ thuộc dữ liệu khác cần phối hợp.

### Bài 27. Memory leak logic trong ngôn ngữ có GC

**Đề:** Một ứng dụng Java giữ tất cả các kết quả truy vấn trong một `Map` global và không xóa bao giờ. Có thể tăng RAM dù có GC không?

**Lời giải:** Có. Những đối tượng còn reachable qua map không được xem là rác chỉ vì ứng dụng không dùng chúng nữa. Cần giới hạn cache, eviction hoặc thay thiết kế lưu trữ.

### Bài 28. Chi phí đọc một phần tử

**Đề:** Một mảng `int` có `n` phần tử lưu liên tiếp. Tại sao truy cập `a[i]` hợp lệ được tính O(1) trong mô hình RAM nhưng không bảo đảm mọi lần đọc đúng cùng độ trễ thực tế?

**Lời giải:** Công thức địa chỉ và thao tác đọc số phần tử cố định không tăng theo `n`. Nhưng cache, TLB, page fault, layout và contention có thể làm độ trễ tuyệt đối khác nhau.

## 32. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Địa chỉ của đối tượng chính là giá trị đối tượng.” | Địa chỉ xác định vị trí/đường truy cập; giá trị là nội dung được biểu diễn. |
| “Mọi biến đều là một ô RAM trên stack.” | Compiler/runtime có thể dùng thanh ghi, heap, static, tối ưu hóa khác. |
| “Trên máy 64-bit, mọi kiểu con trỏ luôn dài 8 byte.” | Đó là quy ước phổ biến ở một số ABI, không phải quy luật mọi implementation. |
| “Con trỏ trong C chỉ là một số nguyên có thể cộng tùy ý.” | Con trỏ có kiểu, giới hạn phép toán, lifetime, alignment và quy tắc truy cập. |
| “`p` và `*p` giống nhau.” | `p` là giá trị con trỏ; `*p` là truy cập đối tượng tại đích của `p`. |
| “`p=&x` làm thay đổi nội dung x.” | Nó đổi giá trị con trỏ `p`, không tự sửa `x`. |
| “`*p=x` đổi đích con trỏ p.” | Nó gán vào đối tượng được `p` chỉ tới. |
| “Hai con trỏ khác tên chắc chắn trỏ hai đối tượng khác.” | Chúng có thể alias cùng đối tượng. |
| “`p!=NULL` nghĩa là `*p` an toàn.” | Pointer có thể dangling, sai kiểu, sai alignment hoặc ngoài biên. |
| “`malloc` luôn điền số 0 vào vùng cấp phát.” | `malloc` không khởi tạo vùng cấp phát thành 0. |
| “`free(p)` tự đặt mọi alias thành null.” | `free` kết thúc lifetime vùng; các alias cũ không tự đổi. |
| “Trả `&local` từ hàm C là an toàn nếu số vẫn nằm trên stack.” | Lifetime local đã kết thúc, dereference không hợp lệ. |
| “Mọi dữ liệu trên heap sống mãi.” | Vùng cấp phát có lifetime tới lúc giải phóng hoặc do runtime quản lý. |
| “Tham chiếu C++ luôn được cài đúng như một con trỏ vật lý.” | Ngôn ngữ quy định ngữ nghĩa reference, không buộc một layout cố định. |
| “Reference C++ không thể dangling.” | Reference cũng có thể dangling nếu đích hết lifetime. |
| “Python `id()` là địa chỉ RAM có thể dùng như con trỏ C.” | `id` là định danh đối tượng; ý nghĩa vật lý phụ thuộc implementation. |
| “Python list chứa trực tiếp mọi `int` liên tiếp như mảng C.” | List thường chứa tham chiếu tới đối tượng, không phải dãy `int` C. |
| “JavaScript `const` khiến object bất biến.” | Nó ngăn rebinding, không tự ngăn sửa thuộc tính. |
| “Có GC thì không bao giờ rò rỉ bộ nhớ.” | Cache/global có thể giữ những đối tượng không còn cần thiết reachable mãi. |
| “Lưu pointer vào DB là lưu ID đối tượng bền vững.” | Pointer có lifetime và không gian địa chỉ; ID logic là khái niệm khác. |
| “Segfault là hình thức duy nhất của undefined behavior.” | UB có thể không crash, cho kết quả sai hoặc thay đổi theo build. |
| “Con trỏ cho phép truy cập nhanh nên linked list tìm phần tử thứ i là O(1).” | Phải theo `next` từng node, thường O(i). |
| “Đã dùng khóa trong một process thì DB được đồng bộ giữa mọi server.” | Đồng bộ phải áp dụng ở tầng dữ liệu và phạm vi chia sẻ thực tế. |

## 33. Checklist khi thiết kế code làm việc với bộ nhớ

Trước khi dùng con trỏ, tham chiếu hoặc một object chia sẻ, hãy tự hỏi:

1. **Loại giá trị gì?** Số nguyên, object reference, pointer, C++ reference, slice hay handle?
2. **Có phân biệt địa chỉ và nội dung không?** `p` khác `*p`.
3. **Con trỏ được khởi tạo hợp lệ chưa?**
4. **Đích hiện còn sống không?** Có `free`, rời scope hoặc callback muộn không?
5. **Đích có đúng kiểu và alignment không?**
6. **Vùng dữ liệu có kích thước bao nhiêu?** Pointer có đi kèm length/capacity hợp lệ?
7. **Chỉ số có nằm trong miền hợp lệ không?** Có tính sai n−1/n không?
8. **Các phép tính offset/length/size có thể tràn không?**
9. **Có con trỏ one-past không?** Có vô tình giải tham chiếu?
10. **Ai sở hữu tài nguyên?** Ai chịu trách nhiệm giải phóng, khi nào?
11. **Ai chỉ được borrow?** Lifetime của borrow có vượt đích không?
12. **Có alias khác cùng truy cập đối tượng không?**
13. **Gán lại tên và mutation có bị nhầm nhau không?**
14. **Dữ liệu cần sao chép nông hay sâu?** Có object con chia sẻ không?
15. **Có cập nhật đồng thời không?** Cần atomic/lock hay giao dịch DB?
16. **Tài nguyên có cần giải phóng đúng thời điểm không?** Có RAII/context manager phù hợp?
17. **Có bộ GC không?** Có cache/listener giữ object không cần thiết?
18. **Có đang phụ thuộc vào địa chỉ cụ thể hoặc layout stack/heap không?**
19. **Có truyền dữ liệu qua tiến trình/máy không?** Cần serialize và ID logic thay pointer?
20. **Đã kiểm tra dữ liệu không tin cậy trước khi đọc byte chưa?**
21. **Đã phân biệt memory safety với logic nghiệp vụ chưa?**
22. **Đã xem xét công cụ debug/sanitizer/static analysis phù hợp chưa?**
23. **Đã thử ca biên không?** n=0, n=1, n lớn, lỗi cấp phát, input cắt cụt.
24. **Có hiểu bảo đảm ngôn ngữ đang dùng không?** C, C++, Rust, Python, Java không giống nhau.
25. **Đã viết hợp đồng rõ về ownership, lifetime, input và lỗi chưa?**

## 34. Thuật ngữ quan trọng

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Bit** | Đơn vị thông tin nhị phân |
| **Byte** | Đơn vị lưu trữ gồm `CHAR_BIT` bit trong C, thường 8 bit trên nền tảng phổ biến |
| **Address** | Vị trí được dùng để định vị vùng bộ nhớ trong một mô hình địa chỉ |
| **Virtual address** | Địa chỉ mà tiến trình sử dụng dưới cơ chế dịch/bảo vệ bộ nhớ |
| **Physical address** | Vị trí ở tầng bộ nhớ vật lý/hệ thống |
| **Pointer** | Giá trị con trỏ dùng để chỉ tới đối tượng/hàm hoặc trạng thái đặc biệt |
| **Pointee** | Đối tượng mà một con trỏ hợp lệ chỉ tới |
| **Dereference** | Truy cập đích của con trỏ qua toán tử/thiết chế thích hợp |
| **Address-of operator** | Toán tử lấy địa chỉ, ví dụ `&x` trong C |
| **Pointer arithmetic** | Phép dịch con trỏ theo phần tử trong miền được phép |
| **One-past-the-end** | Con trỏ ngay sau phần tử cuối, dùng làm mốc nhưng không giải tham chiếu |
| **Null pointer** | Giá trị con trỏ không trỏ tới một đối tượng/hàm |
| **Dangling pointer** | Con trỏ liên hệ tới đối tượng đã hết lifetime |
| **Alias / aliasing** | Nhiều đường truy cập có thể cùng chỉ tới một đối tượng |
| **Alignment** | Điều kiện căn chỉnh địa chỉ phù hợp với kiểu |
| **Padding** | Byte đệm có thể được chèn trong layout để đáp ứng ràng buộc |
| **Object representation** | Cách một đối tượng được biểu diễn bằng byte/bits |
| **Byte order** | Thứ tự byte của dữ liệu nhiều byte như big-endian/little-endian |
| **Scope** | Phạm vi mã mà một tên có thể được tra cứu |
| **Lifetime** | Khoảng thời gian đối tượng/tài nguyên tồn tại hợp lệ |
| **Storage duration** | Phân loại quy tắc thời gian lưu trữ như automatic/static/allocated trong C |
| **Stack frame** | Ngữ cảnh lưu trữ/thực thi của lời gọi hàm theo mô hình ABI/runtime |
| **Heap** | Vùng/tài nguyên được quản lý bởi bộ cấp phát động |
| **malloc/free** | API C cấp phát/giải phóng bộ nhớ động |
| **Ownership** | Quy tắc ai có quyền/trách nhiệm quản lý vòng đời tài nguyên |
| **Borrowing** | Dùng tài nguyên mà không sở hữu theo hợp đồng được xác định |
| **Reference** | Khái niệm tham chiếu có ngữ nghĩa khác nhau theo ngôn ngữ |
| **RAII** | Gắn vòng đời tài nguyên với vòng đời đối tượng quản lý |
| **Garbage collection** | Quản lý thu hồi đối tượng tự động theo cơ chế runtime |
| **Reachability** | Khả năng truy cập đối tượng từ các gốc được xét |
| **Reference counting** | Theo dõi số tham chiếu sở hữu để hỗ trợ quản lý lifetime |
| **Memory safety** | Tính hợp lệ của truy cập bộ nhớ theo biên, lifetime, kiểu và quyền |
| **Undefined behavior** | Trường hợp tiêu chuẩn ngôn ngữ không đặt bảo đảm hành vi |
| **Data race** | Xung đột truy cập bộ nhớ thiếu đồng bộ theo mô hình |
| **MMU / TLB** | Cơ chế phần cứng hỗ trợ dịch và cache ánh xạ địa chỉ |
| **ASLR** | Cơ chế ngẫu nhiên hóa layout địa chỉ để tăng khả năng chống một số kiểu khai thác |
| **Serialization** | Chuyển dữ liệu logic thành định dạng có thể lưu/truyền và khôi phục |

## 35. Tổng kết: địa chỉ có ích khi đi cùng quy tắc hợp lệ

**Địa chỉ bộ nhớ** giúp hiểu dữ liệu có vị trí và vùng lưu trữ. **Con trỏ** cung cấp một cách nhắc đến đối tượng hoặc hàm theo vị trí/quan hệ bộ nhớ; trong C, ta dùng `&` để lấy địa chỉ và `*` để truy cập đích hợp lệ. **Tham chiếu** ở C++, Python, Java, JavaScript và Rust có những ngữ nghĩa khác nhau, nên không được coi tất cả đều chỉ là một số địa chỉ có thể tự do cộng trừ.

Khả năng dùng chung vùng dữ liệu giúp xây dựng **mảng, linked list, cây, buffer, callback và các hệ thống xử lý dữ liệu lớn**. Nhưng cùng khả năng đó đòi hỏi hiểu **kiểu, chỉ số, alignment, aliasing, lifetime và ownership**. Một con trỏ chỉ tới đúng địa chỉ số học vẫn có thể là con trỏ treo hoặc bị dùng sai cách.

Trong hệ thống thực tế, nhiều lớp bảo đảm phối hợp với nhau: API đi kèm độ dài, kiểm tra đầu vào, RAII hoặc GC/borrowing, đồng bộ khi có nhiều tác vụ, định dạng serialization khi qua mạng và transaction khi ghi DB. Hiểu những khác biệt này là bước quan trọng để đi từ thao tác trên biến sang thiết kế **phần mềm đúng đắn, an toàn bộ nhớ và sử dụng tài nguyên hiệu quả**.

Tư duy cần giữ sau bài học là: **một địa chỉ cho biết nơi ta muốn truy cập; một hợp đồng về kiểu, biên, thời gian sống và quyền truy cập mới quyết định ta có được phép truy cập nơi ấy hay không**.




