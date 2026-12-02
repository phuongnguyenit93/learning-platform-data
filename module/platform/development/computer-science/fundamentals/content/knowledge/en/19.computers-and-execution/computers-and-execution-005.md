# Thanh ghi, cache và tháp phân cấp bộ nhớ

## 1. Vì sao một phép đọc dữ liệu có thể nhanh hoặc chậm rất khác nhau?

Xét hai chương trình cùng tính tổng một triệu số nguyên. Cả hai đều có thể thực hiện số phép cộng gần như nhau, nhưng thời gian thực tế lại khác nhau rõ rệt nếu một chương trình đọc dữ liệu **liên tiếp** còn chương trình kia truy cập **rải rác** trong vùng nhớ lớn.

Lý do là CPU không làm việc với một “bộ nhớ” duy nhất có tốc độ đồng đều. Máy tính sử dụng **tháp phân cấp bộ nhớ** (*memory hierarchy*) gồm các tầng có quy mô, chi phí, tốc độ và chức năng khác nhau:

~~~text
           Gần đơn vị thực thi, dung lượng thường nhỏ
                         +-----------------+
                         | Thanh ghi CPU   |
                         +-----------------+
                                 |
                         +-----------------+
                         | Cache L1        |
                         +-----------------+
                                 |
                         +-----------------+
                         | Cache L2        |
                         +-----------------+
                                 |
                         +-----------------+
                         | Cache L3 / LLC  |
                         +-----------------+
                                 |
                         +-----------------+
                         | RAM chính       |
                         +-----------------+
                                 |
                         +-----------------+
                         | SSD / HDD       |
                         +-----------------+
           Xa CPU hơn, dung lượng thường lớn hơn
~~~

Đây là **sơ đồ khái niệm**, không phải cam kết mọi CPU có đúng ba cấp cache, mọi cấp luôn được tra cứu theo cùng thứ tự, hoặc SSD/HDD được CPU đọc trực tiếp như RAM. Trên nhiều hệ thống, CPU còn có cache chỉ lệnh và cache dữ liệu riêng, các cache dùng chung, bộ đệm ghi, TLB, bộ nhớ đồ họa và cơ chế phân trang/phục hồi dữ liệu từ lưu trữ.

Bài thuộc chương **Máy tính và thực thi** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Chủ đề kết nối tư duy thuật toán, cấu trúc dữ liệu và phân tích chi phí với cách chương trình thật vận hành trên CPU, hệ điều hành, mạng, cơ sở dữ liệu và những bài toán xử lý dữ liệu.

### 1.1. Những câu hỏi bài học giải đáp

- Thanh ghi có khác biến trong ngôn ngữ lập trình như thế nào?
- Vì sao CPU cần L1, L2, L3 trong khi đã có RAM?
- *Cache hit*, *cache miss*, *cache line* và *locality* nghĩa là gì?
- Hai thuật toán có cùng độ phức tạp O(n) có thể khác nhau về tốc độ ra sao?
- *Latency* khác *bandwidth* như thế nào?
- Tại sao nhiều lõi có thể tranh chấp cùng một cache line dù cập nhật hai biến khác nhau?
- TLB, địa chỉ ảo, page fault và page cache của hệ điều hành nằm ở đâu trong bức tranh?
- Khi nào nên chọn mảng, danh sách liên kết, chia khối dữ liệu hoặc thay layout cấu trúc?
- Làm thế nào kiểm tra một giả thuyết tối ưu cache mà không tự đánh lừa bằng benchmark?

### 1.2. Mục tiêu sau bài học

Người học có thể:

1. Phân biệt **thanh ghi, cache CPU, RAM và lưu trữ bền vững**.
2. Giải thích vai trò của **dung lượng, độ trễ, băng thông và tính cục bộ truy cập**.
3. Mô phỏng tra cứu một cache đơn giản bằng **tag, index, offset**, nhận biết hit/miss.
4. Tính **thời gian truy cập trung bình giả định** bằng một mô hình đơn giản.
5. Đọc ví dụ **truy cập mảng theo hàng/cột**, **pointer chasing** và **blocking/tiling**.
6. Phân biệt **cache coherence** với **đồng bộ hóa chương trình**.
7. Mô tả **TLB, page fault, page cache, NUMA** ở mức khái niệm.
8. Thiết kế phép đo hiệu năng đáng tin cậy trước khi kết luận thuật toán nào nhanh hơn.

## 2. Một tháp phân cấp: nhanh, nhỏ, đắt và chậm, lớn, rẻ

Không có một loại bộ nhớ nào đồng thời tối ưu được mọi yếu tố: **tốc độ, dung lượng, giá thành mỗi bit, điện năng, khả năng lưu bền và khoảng cách vật lý**.

Thông thường các tầng gần CPU có dung lượng nhỏ hơn nhưng thời gian truy cập nhanh hơn; các tầng thấp hơn có dung lượng lớn và chi phí mỗi byte thấp hơn, đổi lại phải chấp nhận độ trễ cao hơn.

| Tầng | Vai trò phổ biến | Tính chất chủ đạo |
| --- | --- | --- |
| **Thanh ghi (register)** | Giữ toán hạng, kết quả trung gian, địa chỉ, trạng thái CPU | Rất gần đơn vị thực thi; số lượng/khả năng truy cập hữu hạn |
| **L1 cache** | Lưu một phần dữ liệu và/hoặc lệnh đang dùng gần đây | Nhỏ, ưu tiên độ trễ thấp; thường gần mỗi lõi |
| **L2 cache** | Lưu tập dữ liệu lớn hơn L1 | Dung lượng thường lớn hơn, độ trễ thường cao hơn L1 |
| **L3 / LLC** | Tầng cache lớn hơn, có thể dùng chung nhiều lõi | Giúp giảm truy cập RAM; kiến trúc chia sẻ tùy CPU |
| **RAM / DRAM** | Chứa dữ liệu và mã của tiến trình đang hoạt động | Lớn hơn cache nhưng truy cập thường chậm hơn nhiều |
| **SSD / HDD** | Lưu file, chương trình, dữ liệu bền vững | Dung lượng lớn, truy cập qua tầng lưu trữ/I/O |
| **Lưu trữ xa** | Dữ liệu mạng, đối tượng, cơ sở dữ liệu từ xa | Thêm giao thức mạng, hàng đợi, dịch vụ và độ trễ biến thiên |

**Không có một số nanô-giây hay kích thước cố định đúng cho mọi loại máy.** Một số CPU di động, máy chủ, GPU, CPU nhúng hoặc kiến trúc mới có tổ chức rất khác. Khi tối ưu cho một máy cụ thể, cần dựa trên tài liệu phần cứng và số đo phù hợp.

### 2.1. Một phép đọc có thể được phục vụ ở nhiều tầng

Giả sử CPU cần giá trị `a[i]`:

1. CPU xác định địa chỉ hiệu dụng từ biểu thức truy cập.
2. Phần cứng tra cứu nơi chứa dữ liệu, có thể bao gồm L1 và các tầng cache thấp hơn.
3. Nếu đã có bản sao hợp lệ gần CPU, dữ liệu được cung cấp mà không cần truy cập RAM.
4. Nếu thiếu ở những tầng cache phù hợp, yêu cầu có thể đi tới DRAM.
5. Nếu trang địa chỉ ảo chưa ở trạng thái có thể truy cập, hệ điều hành có thể phải xử lý page fault; trong một số trường hợp dữ liệu còn phải được nạp từ lưu trữ.

Không phải mọi bước trên xảy ra **tuần tự một cách đơn giản** trong CPU hiện đại. Bộ xử lý có thể thực thi ngoài thứ tự, gửi nhiều yêu cầu bộ nhớ đồng thời, dự đoán, tiền nạp và sử dụng buffer. Tuy vậy, mô hình tầng giúp hiểu tại sao **cùng một lệnh tải dữ liệu** có chi phí phụ thuộc vị trí và trạng thái dữ liệu.

### 2.2. Tháp phân cấp che giấu khác biệt tốc độ

Một mục tiêu quan trọng là tạo cảm giác cho chương trình rằng có thể truy cập **một không gian địa chỉ lớn**, trong khi phần cứng tự giữ những phần dữ liệu được dùng nhiều ở tầng nhanh. Khi tập dữ liệu có tính cục bộ tốt, một cache nhỏ có thể phục vụ phần lớn truy cập.

Nếu mọi lần đọc đều phải đi thẳng tới RAM hoặc SSD, CPU có thể phải chờ rất nhiều, làm giảm mức độ sử dụng các đơn vị tính toán.

## 3. Thanh ghi CPU: nơi toán hạng và trạng thái thực thi được sử dụng

**Thanh ghi (register)** là những ô lưu trữ nằm trong kiến trúc thực thi của CPU. Chúng được dùng để giữ số, địa chỉ, bit trạng thái, dữ liệu vector và kết quả trung gian phục vụ các lệnh.

Ví dụ giả lập:

~~~text
R1 = 7
R2 = 5
R3 = R1 + R2
=> R3 = 12
~~~

Đây là **mã minh họa**, không phải tập lệnh chính thức của một CPU nào. Ý tưởng là một phép cộng có thể lấy các toán hạng từ thanh ghi và ghi kết quả về một thanh ghi.

### 3.1. Thanh ghi kiến trúc và thanh ghi vật lý

Một bộ xử lý thường phân biệt:

- **Thanh ghi kiến trúc (architectural registers):** những thanh ghi mà tập lệnh ISA định nghĩa và chương trình mã máy có thể nhắc đến theo quy tắc kiến trúc.
- **Thanh ghi vật lý (physical registers):** tài nguyên nội bộ mà vi kiến trúc có thể dùng để triển khai thực thi, đặc biệt với *register renaming*.
- **Thanh ghi chuyên biệt:** ví dụ con trỏ lệnh/program counter, con trỏ ngăn xếp hoặc thanh ghi trạng thái theo kiến trúc.
- **Thanh ghi vector/SIMD:** giữ một nhóm phần tử để thực hiện các thao tác song song trên dữ liệu trong một lệnh, tùy ISA.

Đừng lấy số lượng thanh ghi nhìn thấy trong assembly để khẳng định đó là **toàn bộ** ô lưu vật lý mà CPU có.

### 3.2. Biến ở ngôn ngữ cấp cao không đồng nghĩa một thanh ghi

~~~c
int a = 7;
int b = 5;
int result = a + b;
~~~

Tùy trình biên dịch, mức tối ưu và ngữ cảnh, `a`, `b`, `result` có thể:

- Được giữ trong thanh ghi.
- Có vùng lưu trữ ở stack hoặc nơi khác.
- Bị thay bằng hằng số hoặc kết quả tính trực tiếp.
- Không có ô lưu vật lý riêng trong phiên bản mã máy đã tối ưu.

Một biến trong mã nguồn là khái niệm **ngôn ngữ**, còn thanh ghi là tài nguyên **máy thực thi**.

### 3.3. Kiến trúc load/store và lệnh truy cập bộ nhớ

Một số ISA theo kiểu **load/store** yêu cầu dữ liệu từ bộ nhớ được nạp vào thanh ghi trước khi nhiều phép toán số học có thể sử dụng nó:

~~~text
LOAD  R1, [address_of_a]
LOAD  R2, [address_of_b]
ADD   R3, R1, R2
STORE [address_of_result], R3
~~~

Các ISA khác có thể hỗ trợ những lệnh kết hợp toán hạng bộ nhớ; vi kiến trúc còn có thể phân rã lệnh thành các thao tác nội bộ. Vì vậy mô hình này giải thích **vai trò thanh ghi**, không phải mô tả chính xác mọi CPU x86/ARM/RISC-V.

### 3.4. Thanh ghi có nhanh vô hạn không?

Không. Đọc/ghi thanh ghi vẫn có chi phí phụ thuộc đường dữ liệu, cổng đọc/ghi, phụ thuộc lệnh, pipeline và kiểu toán hạng. Một số thao tác vector hoặc lệnh phụ thuộc tuần tự vẫn bị giới hạn thông lượng và độ trễ.

Mệnh đề hợp lý là: **thanh ghi là nơi làm việc rất gần đơn vị thực thi**, không phải “truy cập bằng 0 chu kỳ”.

## 4. Vì sao thanh ghi không đủ: register pressure và spilling

Giả sử một vòng lặp cần giữ nhiều biến trung gian đồng thời. CPU chỉ có một lượng hữu hạn thanh ghi phù hợp, nên trình biên dịch phải phân bổ chúng.

**Register pressure** là áp lực khi số giá trị cần giữ sống đồng thời lớn so với tài nguyên thanh ghi sẵn có.

### 4.1. Spilling

Nếu không thể giữ tất cả giá trị trong thanh ghi, trình biên dịch có thể phải **spill** một số giá trị ra bộ nhớ tạm, thường ở vùng stack theo ABI/triển khai:

~~~text
Giá trị trung gian V
       |
       | thiếu thanh ghi phù hợp
       v
Lưu V xuống một vị trí stack (spill)
       |
       | cần dùng V sau đó
       v
Nạp lại V vào thanh ghi (reload)
~~~

Spilling thêm thao tác bộ nhớ. Nhưng không được kết luận mỗi spill luôn buộc truy cập DRAM: vùng stack được dùng thường có thể nằm trong cache.

### 4.2. Ví dụ trực giác

~~~c
double f(double a, double b, double c, double d) {
    double x = a + b;
    double y = c + d;
    return x * y;
}
~~~

Đoạn mã nhỏ này thường dễ giữ giá trị trong thanh ghi, nhưng không có **bảo đảm** mọi bản dịch mã máy sẽ làm vậy.

Trong một hàm có hàng trăm giá trị còn sống và nhiều biểu thức vector, khả năng spill thường đáng quan tâm hơn. Compiler có thể dùng các tối ưu như **phân tích lifetime, tái sử dụng thanh ghi, vector hóa hoặc tính lại biểu thức**.

### 4.3. Ngăn xếp lời gọi và calling convention

Khi gọi hàm, **calling convention/ABI** quy định những đối số và giá trị trả về có thể đi qua thanh ghi nào, thanh ghi nào cần giữ qua lời gọi, và khi nào cần dùng stack.

Không phải “mỗi tham số chắc chắn được đẩy xuống stack”. Nhiều ABI hiện đại truyền một số đối số qua thanh ghi để giảm thao tác bộ nhớ.

### 4.4. Liên hệ tới thiết kế thuật toán

Tách một thuật toán thành nhiều hàm nhỏ có thể giúp rõ ràng, nhưng đôi khi làm tăng chi phí gọi hàm nếu không inline. Ngược lại, cố gộp một khối quá lớn có thể tăng register pressure và làm compiler khó tối ưu.

**Chưa đo thì chưa thể khẳng định** biến thể nào nhanh hơn. Hiểu thanh ghi giúp đặt giả thuyết, còn compiler output và benchmark mới giúp kiểm tra trên workload thực tế.

## 5. L1, L2, L3: những cache gần CPU

**Cache** là tầng lưu giữ **bản sao dữ liệu hoặc lệnh** từ một tầng khác nhằm phục vụ truy cập nhanh hơn trong tương lai.

Một cách phân chia thường gặp:

- **L1:** nhỏ, gần lõi, thường có L1D (*data cache*) và L1I (*instruction cache*) riêng.
- **L2:** lớn hơn L1, có thể là cache thống nhất dữ liệu/lệnh tùy kiến trúc.
- **L3 hoặc last-level cache (LLC):** thường lớn và có thể phục vụ nhiều lõi, nhưng cách chia sẻ vật lý khác nhau giữa các bộ xử lý.

Không phải CPU nào cũng có L3. Một số có thêm L4, cache trên chip nhiều tầng khác hoặc cấu trúc riêng cho GPU/accelerator.

### 5.1. Một sơ đồ CPU đa lõi khái niệm

~~~text
           CPU / SoC
+-----------------------------------+
| Core 0          Core 1            |
| +------------+  +------------+    |
| | Registers  |  | Registers  |    |
| | L1I / L1D  |  | L1I / L1D  |    |
| | L2         |  | L2         |    |
| +------------+  +------------+    |
|           \        /              |
|        LLC (có thể chia sẻ)        |
+-------------------+---------------+
                    |
            Memory controller
                    |
                   DRAM
~~~

Đây là **một thiết kế minh họa**. Trên máy thực, L2 có thể được chia sẻ giữa các lõi, LLC có thể chia lát (*sliced*), và cache không nhất thiết inclusive hoặc exclusive theo cùng một quy tắc.

### 5.2. Cache instruction và cache data

**L1I** giữ các khối lệnh được thực thi gần đây; **L1D** giữ dữ liệu được đọc/ghi. Việc tách hai loại này có thể giảm tranh chấp tài nguyên truy cập giữa hoạt động lấy lệnh và tải/lưu dữ liệu.

Vòng lặp nhỏ có thể tận dụng **locality của lệnh**. Một chương trình có số nhánh/đường mã rất lớn có thể chịu áp lực instruction cache, ngay cả khi phần dữ liệu rất nhỏ.

### 5.3. Bao hàm giữa các tầng không phải luật chung

Một số thiết kế dùng quan hệ **inclusive** (dữ liệu trong tầng gần có thể có bản sao ở tầng xa hơn), **exclusive** (giảm trùng lặp) hoặc **non-inclusive/non-exclusive**. Điều này ảnh hưởng dung lượng hữu dụng, coherence và eviction.

Với người mới, điều quan trọng là biết cache nhiều tầng **hợp tác để giảm truy cập chậm**, không giả định tất cả L1/L2/L3 đều chứa những bản sao giống nhau theo một sơ đồ duy nhất.

## 6. Cache line: CPU thường mang về một khối, không chỉ một byte

Khi chương trình đọc một byte hoặc một `int`, nhiều cache CPU hoạt động với đơn vị quản lý gọi là **cache line**: một khối byte liên tiếp có kích thước cố định đối với tầng/kiến trúc đó.

**64 byte** là kích thước cache line rất phổ biến trên nhiều CPU hiện đại, nhưng **không phải hằng số cho mọi thiết bị**.

Ví dụ giả định cache line dài 64 byte:

~~~text
Line bắt đầu tại địa chỉ byte 0x1000
+---------------------------------------------------------------+
| byte 0 ... byte 63                                            |
+---------------------------------------------------------------+
  ^                 ^                     ^
  |                 |                     |
  địa chỉ 0x1000    0x1010                0x103F
~~~

Nếu CPU đọc một phần tử trong line, nó có thể nạp **cả line** vào cache. Các phần tử lân cận sau đó có cơ hội được phục vụ nhanh, tạo lợi ích của **tính cục bộ theo không gian**.

### 6.1. Địa chỉ nằm ở line nào?

Với kích thước line `L` byte, địa chỉ byte `A` thuộc line có số:

\[
line(A)=\left\lfloor\frac{A}{L}\right\rfloor.
\]

Độ lệch trong line là:

\[
offset(A)=A\bmod L.
\]

Ví dụ `L=64`, `A=136`:

\[
line(136)=\lfloor136/64\rfloor=2,
\qquad offset(136)=8.
\]

Line số 2 trong mô hình đánh địa chỉ từ 0 bao phủ byte 128 đến 191; địa chỉ 136 ở độ lệch byte 8.

### 6.2. Một line có thể chứa nhiều phần tử

Nếu `sizeof(int)=4` byte và phần tử được đặt đúng alignment trong line, một line 64 byte có thể chứa tối đa:

\[
64/4=16
\]

phần tử `int` liên tiếp, khi không bị phân tách qua biên line và không có padding chen giữa.

Một lần tải line có thể hữu ích cho nhiều phép đọc phần tử khi ta duyệt mảng liên tiếp. Nhưng nếu chỉ dùng một `int` trong mỗi line rồi bỏ qua 60 byte còn lại, phần lớn băng thông chuyển dữ liệu cho line có thể không phục vụ tính toán.

### 6.3. Line là đơn vị chia sẻ và coherence

Trong nhiều hệ thống CPU, giao thức coherence theo dõi trạng thái ở **mức cache line**, không phải từng biến riêng lẻ. Đó là lý do hai biến nằm cạnh nhau có thể tranh chấp cache line ngay cả khi hai luồng không ghi cùng một biến (*false sharing*).

## 7. Locality: điều gì khiến cache thực sự hữu dụng?

**Locality** mô tả xu hướng chương trình truy cập lại dữ liệu/lệnh vừa dùng hoặc truy cập những địa chỉ gần nhau.

Hai loại nền tảng:

- **Temporal locality (cục bộ theo thời gian):** sử dụng lại cùng dữ liệu trong khoảng thời gian gần.
- **Spatial locality (cục bộ theo không gian):** sử dụng những dữ liệu nằm gần nhau trong không gian địa chỉ.

### 7.1. Temporal locality

~~~python
weights = [2, 3, 5, 7]
for _ in range(1000):
    total = weights[0] + weights[1]
~~~

Về mặt logic, chương trình đọc đi đọc lại hai phần tử đầu. Nếu môi trường phù hợp và dữ liệu chưa bị đẩy khỏi cache, những lần truy cập sau có khả năng gặp **cache hit**.

Lưu ý mã Python có chi phí interpreter/đối tượng và có thể được tối ưu/điều phối khác; ví dụ chỉ minh họa **mẫu truy cập**, không phải đo trực tiếp số L1 hit.

### 7.2. Spatial locality

~~~c
long long sum(const int *a, size_t n) {
    long long result = 0;
    for (size_t i = 0; i < n; ++i) {
        result += a[i];
    }
    return result;
}
~~~

Mẫu đọc `a[0],a[1],a[2],...` có tính liên tiếp. Khi cache nạp một line, nhiều phần tử tiếp theo có thể đã ở trong line đó.

Hàm giả định `a` trỏ tới ít nhất `n` phần tử `int` hợp lệ. Trên một số nền tảng, `long long` có thể tràn nếu dữ liệu/tổng đủ lớn; bài học này giả định tổng nằm trong miền biểu diễn để tập trung vào truy cập.

### 7.3. Một mẫu có locality kém

~~~text
Đọc a[0]
Đọc a[500000]
Đọc a[17]
Đọc a[900000]
Đọc a[3]
...
~~~

Nếu các phần tử phân tán trong nhiều line khác nhau và ít được dùng lại, mỗi lần truy cập có thể gây tải một line mới. **Địa chỉ gần nhau về mặt logic** (như node kế tiếp trong linked list) không nhất thiết gần nhau **về địa chỉ vật lý/ảo**.

### 7.4. Locality của lệnh

Một vòng lặp sử dụng vài lệnh lặp đi lặp lại có thể có **instruction locality** tốt. Một chương trình nhảy qua nhiều đoạn mã hoặc gọi hàm đa hình phân tán có thể gây nhiều instruction cache miss hơn.

Độ phức tạp tính toán truyền thống không tự diễn đạt tất cả chi phí **nạp lệnh** và **di chuyển dữ liệu**.

## 8. Cache hit, cache miss và mô hình thời gian trung bình

Một truy cập cache có thể:

- **Hit:** dữ liệu/lệnh cần thiết đã có trong tầng cache phù hợp và hợp lệ.
- **Miss:** tầng cache đó chưa thể cung cấp yêu cầu, nên cần tìm/nhận dữ liệu từ tầng khác hoặc xử lý thêm.

Các chỉ số quan trọng:

\[
hitRate=\frac{hits}{accesses},
\qquad
missRate=\frac{misses}{accesses}.
\]

Trong một phép phân loại đơn giản không có tình huống phụ:

\[
hitRate+missRate=1.
\]

Cần chỉ rõ **tầng nào**: miss rate của L1D không giống miss rate của LLC; một miss của L1 vẫn có thể được L2 phục vụ rất nhanh so với RAM.

### 8.1. AMAT: Average Memory Access Time

Một mô hình nhập môn:

\[
AMAT=HitTime+MissRate\times MissPenalty.
\]

Trong đó:

- `HitTime` là thời gian tra cứu/hit của tầng đang xét.
- `MissRate` là tỷ lệ miss tại tầng ấy.
- `MissPenalty` là **thời gian bổ sung** để xử lý miss theo mô hình.

**Ví dụ giả định**, không phải thông số của một CPU cụ thể:

- L1 hit time = 1 ns.
- L1 miss rate = 5%.
- Miss penalty trung bình = 20 ns.

Khi đó:

\[
AMAT=1+0.05\times20=2\text{ ns}.
\]

Mặc dù 95% truy cập hit ở L1, số ít miss vẫn đóng góp đáng kể vào thời gian trung bình.

### 8.2. AMAT nhiều tầng

Một mô hình thứ bậc đơn giản có thể viết:

\[
AMAT=t_{L1}+m_{L1}\bigl(t_{L2}+m_{L2}P_{L2}\bigr).
\]

Trong đó `m_{L2}` được hiểu là **tỷ lệ miss có điều kiện khi đã tới L2** (local miss rate). Nếu `m_{L2}` là tỷ lệ miss trên **toàn bộ** yêu cầu từ CPU thì không thể thế trực tiếp vào biểu thức ấy mà không đổi định nghĩa.

Ví dụ giả định:

- `t_{L1}=1` ns.
- `m_{L1}=0.10`.
- `t_{L2}=4` ns.
- `m_{L2}=0.20` trên những yêu cầu tới L2.
- `P_{L2}=50` ns.

Khi đó:

\[
AMAT=1+0.10(4+0.20\times50)=2.4\text{ ns}.
\]

Đây là mô hình **truy cập nối tiếp, trung bình, không xét chồng lấp**, dùng để luyện suy luận. CPU thật có thể có memory-level parallelism, prefetch, pipeline, write buffers và nhiều truy cập đồng thời; AMAT một mình không dự đoán chính xác thời gian chạy của chương trình.

### 8.3. Miss rate thấp chưa bảo đảm chương trình nhanh

Một chương trình có miss rate 1% nhưng mỗi miss chặn một chuỗi phụ thuộc dài có thể chậm hơn chương trình miss rate cao hơn nhưng tải dữ liệu **song song** và chồng lấp công việc hữu ích.

Vì vậy, cần phân biệt **mức độ cache miss**, **chi phí mỗi miss**, **số yêu cầu đồng thời** và **mức độ phụ thuộc dữ liệu**.

## 9. Bên trong cache: tag, set, way và offset

Một cache cần trả lời: **khối bộ nhớ chứa địa chỉ A hiện có trong cache không, và nếu có thì nằm ở đâu?**

Một mô hình thông dụng là **set-associative cache**:

- Cache chia thành nhiều **set** (tập).
- Mỗi set chứa một số vị trí **way**.
- Mỗi way có thể chứa một **cache line** kèm thông tin như tag, valid bit và trạng thái điều khiển.
- Một địa chỉ được ánh xạ tới một set; trong set ấy, tag giúp nhận diện line tương ứng.

### 9.1. Phân rã địa chỉ

Trong một ví dụ đơn giản dùng địa chỉ byte và số set là lũy thừa của 2:

~~~text
Địa chỉ byte
+--------------------+-------------+------------+
|        TAG         | SET INDEX   | BYTE OFFSET|
+--------------------+-------------+------------+
              tìm set        vị trí trong line
~~~

Nếu:

- Kích thước line `L=64=2^6` byte ⇒ offset cần 6 bit.
- Cache có `S=64=2^6` set ⇒ index cần 6 bit.
- Các bit còn lại trong mô hình địa chỉ của cache ⇒ tag.

Với một **địa chỉ khối** là `block=floor(A/L)`:

\[
set(A)=block\bmod S,
\]

\[
tag(A)=\left\lfloor\frac{block}{S}\right\rfloor.
\]

Trong ví dụ này, bộ giải mã xác định set từ chỉ số khối, rồi so tag của những way hợp lệ trong set đó. **Thực tế một số CPU dùng chỉ số/ánh xạ phức tạp hơn**, nhất là ở LLC và với địa chỉ ảo/vật lý.

### 9.2. Ví dụ tính dung lượng và số set

Giả sử cache có:

- Dung lượng **dữ liệu**: 32 KiB.
- Kích thước line: 64 B.
- Độ kết hợp (*associativity*): 8-way.

Số line dữ liệu:

\[
N_{lines}=\frac{32\times1024}{64}=512.
\]

Số set:

\[
S=\frac{512}{8}=64.
\]

Lưu ý phép tính chỉ xét **dung lượng chứa dữ liệu**, chưa cộng metadata (tag, trạng thái), mạch so sánh và overhead phần cứng.

### 9.3. Tính set và tag cho hai địa chỉ

Theo ánh xạ đơn giản trên:

- `A=0`: block 0, set 0, tag 0.
- `B=32768`: block 512, set `512 mod 64=0`, tag 8.

Hai line ở hai địa chỉ cách nhau 32 KiB **cùng ánh xạ tới set 0**. Nếu cache là 8-way, tối đa tám line khác nhau cùng set có thể hiện diện đồng thời trong mô hình; line thứ chín cùng set có thể buộc một line khác rời cache theo chính sách thay thế.

### 9.4. Direct-mapped và fully associative

| Cấu hình | Một block có thể đặt ở đâu? | Điểm đánh đổi |
| --- | --- | --- |
| **Direct-mapped (1-way)** | Một vị trí thuộc đúng một set | Tra cứu đơn giản, dễ bị conflict |
| **N-way set associative** | Một trong N way của set tương ứng | Cân bằng độ linh hoạt, năng lượng và chi phí |
| **Fully associative** | Bất kỳ line nào trong cache | Giảm một số conflict, nhưng tra cứu/chọn vị trí phức tạp hơn |

Tăng associativity không có nghĩa cache luôn nhanh hơn trong mọi bài toán: tra cứu, tiêu thụ năng lượng, pipeline và khả năng mở rộng cũng cần xét.

## 10. Ba nguyên nhân cache miss kinh điển và những nguyên nhân khác

Một cách phân loại giáo khoa thường gọi là **3C**:

1. **Compulsory miss (cold miss):** lần đầu truy cập một khối dữ liệu khi chưa được mang vào cache đang xét.
2. **Capacity miss:** cache không đủ chỗ cho toàn bộ tập dữ liệu cần lưu để tái sử dụng.
3. **Conflict miss:** dù tổng dung lượng có thể đủ, nhiều khối cùng ánh xạ vào những vị trí/set giới hạn và đẩy nhau ra.

Trong máy đa lõi còn có miss do **coherence invalidation**, và thực tế những chỉ số từ bộ đếm phần cứng có thể phân loại khác với mô hình 3C lý tưởng.

### 10.1. Compulsory miss

Duyệt một mảng lớn lần đầu có thể phải nạp các line chưa có trong cache. Nếu chỉ đọc một lần rồi không bao giờ quay lại, việc tăng cache chưa chắc giúp giảm đáng kể lượng dữ liệu phải chuyển, dù cơ chế prefetch có thể che giấu một phần độ trễ.

### 10.2. Capacity miss

Giả sử tập dữ liệu cần tái sử dụng gồm 64 MiB nhưng cache được xét chỉ có vài MiB dữ liệu hữu dụng. Khi chạy nhiều vòng trên toàn bộ tập ấy, không thể kỳ vọng **mọi line của cả tập** cùng tồn tại trong cache.

Lưu ý tổng dung lượng cache không tự bằng *working set* hữu dụng: metadata, set mapping, chia sẻ với tác vụ khác và chính sách thay thế đều có thể tác động.

### 10.3. Conflict miss

Giả sử cache direct-mapped có hai vùng dữ liệu liên tục được truy cập, nhưng các địa chỉ tương ứng luôn ánh xạ tới cùng một set. Hai line có thể **đuổi nhau khỏi cache**:

~~~text
A (set 0) -> cache chứa A
B (set 0) -> B thay A
A (set 0) -> A thay B
B (set 0) -> B thay A
...
~~~

Đó là **thrashing do conflict** trong mô hình đơn giản. Đổi layout/stride, thêm padding hợp lý hoặc tăng associativity có thể giảm một số dạng conflict.

### 10.4. Coherence miss

Một lõi khác có thể ghi vào line khiến bản sao của lõi đang xét bị đánh dấu không hợp lệ. Truy cập tiếp theo có thể cần nhận bản sao hợp lệ theo giao thức coherence, kể cả khi chương trình từng đọc line đó gần đây.

Không nên xếp mọi miss do giao tiếp đa lõi vào đúng một trong ba nhóm 3C mà không nói rõ mô hình phân loại.

## 11. Chính sách thay thế: line nào bị đẩy ra?

Khi một set đã đầy mà cần nhận line mới, cache chọn một line hiện có để thay thế (*eviction*).

Một số chính sách khái niệm:

- **LRU (least recently used):** ưu tiên đẩy line ít được dùng gần đây nhất.
- **Pseudo-LRU:** gần đúng LRU với phần cứng điều khiển ít phức tạp hơn.
- **FIFO:** thay theo thứ tự line đi vào, không nhất thiết theo lần sử dụng gần nhất.
- **Random / adaptive policies:** chọn ngẫu nhiên hoặc dựa trên tín hiệu/tập mẫu để tối ưu tình huống nhất định.

### 11.1. Ví dụ LRU giả định

Cache chỉ chứa hai line. Chuỗi truy cập:

~~~text
A, B, A, C, B
~~~

Nếu cache ban đầu rỗng và thay thế theo LRU:

| Truy cập | Hit/miss | Nội dung cache sau truy cập | Giải thích |
| --- | --- | --- | --- |
| A | Miss | A | Nạp A |
| B | Miss | A, B | Nạp B |
| A | Hit | B, A | A trở thành line mới dùng nhất |
| C | Miss | A, C | Đẩy B (ít dùng gần đây) |
| B | Miss | C, B | Đẩy A |

Tổng: **1 hit, 4 miss**. Đây là mô hình hoàn toàn kết hợp có đúng hai line để luyện bài; không phải dự đoán mọi cache CPU thực sử dụng LRU chính xác.

### 11.2. Tại sao chính sách thay thế phức tạp?

Bộ đệm nhỏ có thể theo dõi thứ tự gần đúng khá dễ. Với cache lớn và nhiều way, phần cứng phải cân bằng **độ trễ, silicon, năng lượng và hit rate**. Một số workload quét tuần tự có thể khiến LRU thuần thay thế những dữ liệu đáng giữ; chính sách thích nghi có thể cho kết quả tốt hơn.

Bởi vậy benchmark cache phải xét **mẫu truy cập và vi kiến trúc**, không chỉ lý luận “LRU là tối ưu”.

## 12. Prefetch: mang dữ liệu tới trước khi chương trình yêu cầu

**Prefetching** là quá trình cố đưa dữ liệu/lệnh tới một tầng lưu trữ nhanh hơn **trước thời điểm cần dùng thực sự**.

### 12.1. Hardware prefetcher

Nếu CPU nhận ra mẫu đọc:

~~~text
A[0], A[1], A[2], A[3], A[4], ...
~~~

nó có thể dự đoán line tiếp theo sẽ cần và yêu cầu nạp trước. Khi chương trình đến line ấy, dữ liệu có thể đã sẵn trong cache, giảm thời gian chờ lộ ra.

Các prefetcher thực có nhiều thuật toán: tuần tự, stride, stream hoặc phương pháp riêng của bộ xử lý. Không phải mọi CPU hỗ trợ cùng một loại.

### 12.2. Prefetch không đồng nghĩa miễn phí

Prefetch sai có thể:

- Chiếm băng thông bộ nhớ.
- Đẩy line hữu ích ra khỏi cache.
- Tăng hoạt động phần cứng và năng lượng.
- Tạo thêm yêu cầu không dùng đến.

Mẫu truy cập ngẫu nhiên có phụ thuộc kiểu pointer chasing thường khó dự đoán hơn duyệt mảng tuyến tính.

### 12.3. Software prefetch

Một số compiler/ISA cung cấp chỉ dẫn hoặc hàm nội tại cho phần mềm yêu cầu prefetch địa chỉ có thể cần sau. Những chỉ dẫn này thường là **hint** với chi tiết phụ thuộc kiến trúc; không được coi là cách chữa mọi cache miss.

Trước khi thêm prefetch thủ công, nên xem trình biên dịch và hardware prefetcher đã làm gì và liệu thao tác thêm có cải thiện **thời gian thực tế** không.

## 13. Chính sách ghi: write-through, write-back và write allocate

Cache không chỉ phục vụ lệnh đọc. Khi CPU **ghi** vào địa chỉ, dữ liệu có thể tồn tại ở nhiều tầng dưới dạng bản sao, nên cần chính sách cập nhật.

### 13.1. Write-through

Trong mô hình **write-through**, một thao tác ghi làm thay đổi bản sao cache và còn được chuyển tới tầng tiếp theo theo chính sách thiết kế.

Ưu điểm thường xét: dễ duy trì nhất quán giữa những tầng liên quan; đổi lại có thể làm tăng lưu lượng ghi xuống tầng thấp, dù bộ đệm ghi có thể giúp che giấu độ trễ.

### 13.2. Write-back

Trong mô hình **write-back**, cache có thể giữ một line đã sửa dưới trạng thái *dirty* và chỉ chuyển phần thay đổi xuống tầng thấp khi cần, ví dụ lúc eviction hoặc theo cơ chế coherence.

~~~text
CPU STORE
    |
    v
Line ở cache: dirty
    |
    | về sau, theo chính sách write-back
    v
Tầng dưới nhận dữ liệu đã cập nhật
~~~

Điều này có thể giảm số lượt ghi xuống RAM khi một line được sửa nhiều lần. Nhưng nó cũng cho thấy **một lệnh store hoàn tất ở góc nhìn CPU không có nghĩa byte ấy đã được ghi bền vững ra SSD**.

### 13.3. Write-allocate và no-write-allocate

Với một **write miss**, cache có thể:

- **Write-allocate:** mang line vào cache rồi thực hiện ghi.
- **No-write-allocate:** chuyển ghi qua tầng thích hợp mà không nhất thiết cấp line mới trong tầng đó.

Một số CPU còn có **non-temporal stores** để giảm ô nhiễm cache ở những workload streaming. Chi tiết bảo đảm và tác động phụ thuộc ISA.

### 13.4. Cache policy khác tính bền vững dữ liệu

Các chính sách này xử lý chuyển dữ liệu giữa những tầng phần cứng. Chúng **không thay thế** giao thức ghi tệp hoặc giao dịch cơ sở dữ liệu.

Một giá trị trong cache CPU, cache của hệ điều hành hay bộ đệm điều khiển SSD có thể chưa bền vững trước mất điện. Để nói dữ liệu đã được lưu an toàn cần hợp đồng **fsync/flush/barrier/transaction** phù hợp với hệ thống, không chỉ biết “cache đã hit”.

## 14. RAM / DRAM: bộ nhớ chính có cấu trúc riêng

**RAM** trong nhiều máy tính hiện đại là DRAM dùng để giữ dữ liệu của các tiến trình đang hoạt động. CPU thường truy cập qua **memory controller**, kênh bộ nhớ, chip, bank và row theo tổ chức phần cứng.

### 14.1. Không phải RAM là một bảng ô đồng đều về thời gian

Một truy cập DRAM có thể phụ thuộc:

- Trang/row DRAM thích hợp đang mở hay phải chuyển row.
- Yêu cầu bộ nhớ khác đang chờ.
- Phân bổ giữa các kênh/bank.
- Tốc độ và timing bộ nhớ.
- Chính sách memory controller.
- Tranh chấp giữa các lõi và thiết bị.

Một số mô hình phân biệt **row buffer hit** với truy cập cần kích hoạt row mới. Vì vậy ngay cả khi **đều miss cache và tới RAM**, độ trễ của hai truy cập có thể khác.

### 14.2. Dung lượng RAM khác băng thông RAM

Có thêm RAM giúp giữ tập dữ liệu lớn hơn trong bộ nhớ chính thay vì phải thay trang hoặc đọc lại lưu trữ. Nó **không tự động** tăng băng thông RAM hay giảm latency từng truy cập nếu CPU/memory controller và cấu hình không đổi.

Ngược lại, thêm kênh bộ nhớ hoặc dùng RAM có đặc tính khác có thể tăng băng thông, nhưng **không giải quyết** mọi điểm nghẽn do chuỗi phụ thuộc truy cập ngẫu nhiên.

### 14.3. RAM volatile và lưu trữ persistent

DRAM thông thường là bộ nhớ **volatile**: mất nội dung khi không còn nguồn điện duy trì. SSD/HDD hướng tới lưu bền dữ liệu. Một chương trình thường thao tác file qua API hệ điều hành; nội dung file được đưa qua các buffer và trang nhớ trong RAM, chứ không được đưa trực tiếp vào thanh ghi như một ô DRAM bình thường.

## 15. Latency và bandwidth: hai trục đo không thể thay cho nhau

**Latency (độ trễ)** là thời gian từ khi yêu cầu một dữ liệu đến khi dữ liệu cần thiết sẵn sàng cho người dùng yêu cầu, trong một mô hình đo xác định.

**Bandwidth (băng thông)** là lượng dữ liệu có thể chuyển trong một đơn vị thời gian, thường biểu diễn byte/s hoặc GB/s.

### 15.1. Ví dụ trực giác: xe chở hàng

- **Latency:** thời gian chiếc xe đầu tiên tới nơi.
- **Bandwidth:** số hàng mà đoàn xe có thể giao mỗi giây khi hoạt động ổn định.

Một hệ thống có thể có latency đầu tiên cao nhưng throughput/bandwidth lớn nếu chuyển dữ liệu theo lô liên tục. Ngược lại, một đường rất gần có latency nhỏ nhưng chỉ chuyển được ít dữ liệu mỗi giây.

### 15.2. Workload giới hạn bởi latency

~~~text
Đọc node A
   |
   +-- từ A mới biết địa chỉ node B
          |
          +-- từ B mới biết địa chỉ node C
                 |
                 +-- ...
~~~

Đây là **pointer chasing**: địa chỉ của lần đọc tiếp theo phụ thuộc kết quả lần đọc trước. Nếu mỗi node nằm trên một line khác và nhiều lần miss, CPU khó đưa ra nhiều yêu cầu độc lập cùng lúc.

Chương trình có thể tốn thời gian **chờ từng kết quả**, dù băng thông RAM tổng thể chưa bị dùng hết.

### 15.3. Workload giới hạn bởi bandwidth

~~~text
Duyệt 1 GiB dữ liệu liên tục,
mỗi byte xử lý rất ít phép tính.
~~~

Khi CPU có thể phát sinh nhiều yêu cầu tải độc lập và prefetch hiệu quả, thời gian có thể bị chi phối bởi **lượng byte phải chuyển** trên mỗi giây.

Ví dụ lý tưởng:

\[
time\ge\frac{bytesTransferred}{effectiveBandwidth}.
\]

Nếu một workload bắt buộc chuyển 1 GiB (theo quy ước `1\ GiB=2^{30}` byte) và băng thông **hữu dụng** là 20 GiB/s, cận chuyển dữ liệu thuần:

\[
time\ge\frac{1}{20}\text{ s}=0.05\text{ s}.
\]

Kết quả thực tế còn gồm tính toán, khởi động, ghi, giới hạn CPU, tranh chấp và việc băng thông hữu dụng có thực sự duy trì được hay không.

### 15.4. Memory-level parallelism (MLP)

CPU có thể quản lý **nhiều yêu cầu bộ nhớ độc lập** đồng thời để che giấu một phần latency. Vòng lặp đọc những địa chỉ đã biết có thể tạo MLP; chuỗi pointer chasing phụ thuộc thường có ít cơ hội hơn.

Không nên lấy `latencyRAM × sốLầnĐọc` để tính thời gian chương trình nếu các lần đọc có thể chồng lấp. Đây cũng là lý do AMAT một truy cập không đủ dự đoán runtime toàn bài.

## 16. Locality và cách duyệt mảng hai chiều trong C

Một mảng C:

~~~c
int matrix[ROWS][COLS];
~~~

được lưu theo **row-major order**: các phần tử cùng hàng nằm liền nhau theo chỉ số cột, rồi chuyển sang hàng tiếp theo.

Mô hình địa chỉ phần tử:

\[
addr(matrix[i][j])=B+(i\cdot COLS+j)\cdot sizeof(int)
\]

với `i,j` hợp lệ và các điều kiện layout cần thiết.

### 16.1. Duyệt theo hàng

~~~c
long long total = 0;

for (size_t i = 0; i < ROWS; ++i) {
    for (size_t j = 0; j < COLS; ++j) {
        total += matrix[i][j];
    }
}
~~~

Vòng trong tăng `j`, nên các lần truy cập có xu hướng đi qua địa chỉ **liên tiếp**. Đây là mẫu thuận lợi cho spatial locality và hardware prefetch.

### 16.2. Duyệt theo cột

~~~c
long long total = 0;

for (size_t j = 0; j < COLS; ++j) {
    for (size_t i = 0; i < ROWS; ++i) {
        total += matrix[i][j];
    }
}
~~~

Vòng trong tăng `i`, khiến mỗi bước dịch khoảng `COLS*sizeof(int)` byte. Nếu hàng đủ rộng và tập dữ liệu lớn, mỗi bước có thể chạm một cache line khác, làm locality kém hơn.

### 16.3. Cùng Big-O, khác hành vi bộ nhớ

Cả hai vòng lặp thăm `ROWS×COLS` phần tử, nên **độ phức tạp thời gian đếm phần tử** đều:

\[
O(ROWS\cdot COLS).
\]

Nhưng chi phí cache có thể khác do **thứ tự truy cập**, kích thước ma trận, cache line, prefetch và mức tối ưu hóa.

**Không kết luận cứng rằng vòng theo hàng luôn nhanh hơn mọi trường hợp.** Với ma trận nhỏ vừa cache, compiler vector hóa/interchange, hoặc loại phần lớn phép tính nếu thấy kết quả không được dùng, khác biệt có thể nhỏ hoặc biến mất. Cần benchmark code thật có kết quả quan sát được.

### 16.4. Ngôn ngữ/thư viện có layout khác

Một số thư viện hỗ trợ **column-major**, tiled layout hoặc view với stride tùy ý. Trước khi tối ưu, cần biết **layout dữ liệu vật lý và stride**, không chỉ hình thức hai chỉ số trong mã.

## 17. Mảng và danh sách liên kết: cùng O(n), khác chi phí truy cập

Xét hai cách lưu `n` số:

- **Mảng liên tiếp:** các phần tử nằm cạnh nhau theo layout của kiểu mảng.
- **Danh sách liên kết:** các node chứa giá trị và con trỏ tới node tiếp theo; vị trí node có thể phân tán.

### 17.1. Mảng

~~~text
A: [10][20][30][40][50]...
     ↑   ↑   ↑   ↑
   Các phần tử liền kề trong vùng mảng
~~~

Duyệt từ đầu đến cuối có spatial locality tốt, dễ prefetch và có ít overhead pointer cho mỗi phần tử.

### 17.2. Danh sách liên kết

~~~text
Node A(value=10, next) --+
                          v
                     Node B(value=20, next) --+
                                               v
                                          Node C(value=30)
~~~

Địa chỉ node tiếp theo chỉ được biết sau khi đọc con trỏ `next` của node hiện tại, và các node không cần nằm liền nhau.

### 17.3. Phân tích hai tầng

Ở mô hình thuật toán:

- Duyệt cả mảng: O(n).
- Duyệt cả linked list: O(n).

Ở mô hình phần cứng:

- Mảng thường có **line utilization** tốt và nhiều yêu cầu prefetch/đọc độc lập.
- Linked list có thể chịu **pointer chasing**, nhiều cache miss và overhead con trỏ/allocator.
- Một linked list cấp phát node thành các vùng gần nhau hoặc được gom khối có thể cải thiện locality.
- Nếu thao tác cần chèn/xóa sau một node đã biết, linked list có thể có ưu thế về số bước cập nhật cấu trúc, dù chi phí bộ nhớ khác.

**Lựa chọn cấu trúc dữ liệu** cần xét cả độ phức tạp thuật toán và chi phí bộ nhớ thực tế.

## 18. Working set: bộ dữ liệu nào thực sự cần được giữ gần CPU?

**Working set** là tập những khối dữ liệu/lệnh mà chương trình thường truy cập trong một **cửa sổ thời gian** hoặc giai đoạn xử lý. Khái niệm này giúp giải thích vì sao hiệu năng có thể thay đổi đột ngột khi kích thước dữ liệu vượt một tầng cache.

### 18.1. Một ví dụ tái sử dụng

Giả sử một vòng lặp đọc đi đọc lại toàn bộ một mảng:

~~~text
Mảng A: 16 KiB
L1D hữu dụng cho workload: giả định 32 KiB
=> A có cơ hội nằm gọn trong cache nếu các điều kiện mapping phù hợp.

Mảng B: 64 MiB
LLC hữu dụng: giả định 8 MiB
=> Không thể giữ toàn bộ B trong LLC cùng lúc.
~~~

Đây là các con số **giả định** để luyện suy luận. Trong thực tế, cache còn phục vụ stack, biến khác, mã lệnh (ở những tầng thống nhất), những lõi khác và có thể không đạt đúng dung lượng dữ liệu danh nghĩa cho một ứng dụng.

### 18.2. Working set không phải tổng dữ liệu cấp phát

Một ứng dụng cấp phát 1 GiB nhưng ở mỗi thời điểm chỉ truy cập lại một cửa sổ 16 KiB có thể khai thác cache rất tốt. Ngược lại, một ứng dụng chỉ cấp phát vài MiB nhưng nhảy qua nhiều địa chỉ xung đột set có thể gặp miss cao.

**Tập dữ liệu được chạm và tái sử dụng** quan trọng hơn một con số tổng RAM đã cấp phát.

### 18.3. Locality theo pha

Một thuật toán có thể đi qua nhiều giai đoạn:

1. Đọc dữ liệu nguồn tuần tự.
2. Xây một bảng ánh xạ.
3. Truy vấn ngẫu nhiên vào bảng.
4. Ghi kết quả tuần tự.

Mỗi giai đoạn có working set và mẫu truy cập khác nhau. Khi benchmark, nên nhận biết giai đoạn nào chi phối thời gian; tối ưu duyệt tuần tự có thể không giúp nếu phần truy vấn ngẫu nhiên mới là nút thắt.

## 19. Blocking / tiling: chia bài toán để tái sử dụng dữ liệu trong cache

**Blocking** hoặc **tiling** là kỹ thuật chia dữ liệu/vòng lặp thành những khối vừa phải để **tăng số lần sử dụng lại dữ liệu trước khi nó rời cache**.

### 19.1. Trực giác với ma trận

Một phép tính ma trận lớn có thể cần dùng cùng hàng hoặc cột rất nhiều lần. Nếu duyệt không thuận lợi, chương trình có thể nạp lại cùng các line qua nhiều vòng.

Chia thành các **ô vuông nhỏ (tiles)**:

~~~text
Ma trận lớn
+---------+---------+---------+
| Tile 0  | Tile 1  | Tile 2  |
+---------+---------+---------+
| Tile 3  | Tile 4  | Tile 5  |
+---------+---------+---------+
| Tile 6  | Tile 7  | Tile 8  |
+---------+---------+---------+
~~~

Đối với nhiều thuật toán, xử lý hết một tile trước khi chuyển tile tiếp giúp những line đang dùng được truy cập lại nhiều lần trong khoảng thời gian ngắn.

### 19.2. Ví dụ hoán vị ma trận (transpose) theo khối

Giả sử ma trận vuông `N×N` được lưu row-major trong mảng `float` liên tiếp và kết quả được ghi sang một vùng **riêng, không alias**:

~~~c
#include <stddef.h>

void transpose_blocked(
    size_t n,
    size_t block,
    const float *src,
    float *dst
) {
    if (block == 0) {
        return;
    }

    for (size_t i0 = 0; i0 < n; i0 += block) {
        size_t iEnd = n - i0 < block ? n : i0 + block;

        for (size_t j0 = 0; j0 < n; j0 += block) {
            size_t jEnd = n - j0 < block ? n : j0 + block;

            for (size_t i = i0; i < iEnd; ++i) {
                for (size_t j = j0; j < jEnd; ++j) {
                    dst[j * n + i] = src[i * n + j];
                }
            }
        }
    }
}
~~~

Đây là **mã minh họa cho kích thước có kiểm soát**: giả định `n*n*sizeof(float)` không tràn `size_t`, các vùng `src` và `dst` hợp lệ, không chồng lấp, `block>0` và việc tăng `i0 += block`, `j0 += block` không tràn. Khi nhận kích thước từ dữ liệu ngoài, API thật cần kiểm tra tràn và điều kiện vùng đệm đầy đủ. Có thể chọn cách viết bước tăng an toàn hơn hoặc quy định `block≤n` theo hợp đồng.

**Ý tưởng locality:** xử lý các nhóm chỉ số gần nhau giúp giới hạn khu vực dữ liệu được truy cập ở mỗi giai đoạn. Với transpose, bản gốc đọc liên tục theo hàng nhưng ghi sang cột; tiling có thể giảm lượng line bị thay thế trước khi được dùng tiếp.

### 19.3. Block size không có một giá trị tối ưu chung

Nếu tile quá nhỏ, chương trình tốn nhiều overhead vòng lặp và có thể không sử dụng hết vector/đơn vị truy cập. Nếu tile quá lớn, working set không còn vừa cache, làm mất lợi ích.

Kích thước tile tốt phụ thuộc:

- Kích thước và associativity của cache.
- Kích thước phần tử, stride và alignment.
- Số luồng, cách phân bố dữ liệu giữa lõi.
- Bộ tối ưu hóa, vectorization và prefetch.
- Kích thước ma trận và kiểu phép toán.

Cần **đo nhiều lựa chọn tile** trên dữ liệu đại diện thay vì ghi cứng “32 luôn nhanh nhất” hoặc “bằng đúng dung lượng L1”.

### 19.4. Độ phức tạp tính toán có thể giữ nguyên

Transpose vẫn chạm tới khoảng `N²` phần tử, nên số phép xử lý chính vẫn O(N²). Tiling chủ yếu thay đổi **mẫu di chuyển dữ liệu giữa các tầng**, không làm biến phép toán N² thành O(N).

Đây là minh họa quan trọng: tối ưu dữ liệu có thể cải thiện đáng kể hiệu năng ngay cả khi không thay đổi Big-O.

## 20. Array of Structures và Structure of Arrays

Cách **bố trí thuộc tính** trong bộ nhớ có thể ảnh hưởng số cache line phải tải.

Giả sử mỗi học viên có mã định danh, điểm và cờ hoàn thành.

### 20.1. Array of Structures (AoS)

~~~c
struct Student {
    int id;
    float score;
    int completed;
};

struct Student students[1000];
~~~

Layout khái niệm:

~~~text
[id0 score0 completed0][id1 score1 completed1][id2 score2 completed2]...
~~~

AoS thuận tiện khi ta thường xử lý **toàn bộ các trường của từng bản ghi**. Trường của một học viên nằm tương đối gần nhau, dù cấu trúc có thể có padding theo ABI.

### 20.2. Structure of Arrays (SoA)

~~~c
struct Students {
    int id[1000];
    float score[1000];
    int completed[1000];
};
~~~

Layout:

~~~text
id:        [id0][id1][id2]...
score:     [s0 ][s1 ][s2 ]...
completed: [c0 ][c1 ][c2 ]...
~~~

Nếu một thuật toán chỉ tính **trung bình `score`** của nhiều học viên, SoA cho phép đọc một vùng điểm liên tiếp mà không phải mang theo những trường khác trong cùng các line của AoS.

### 20.3. Đánh đổi thiết kế

| Mẫu truy cập | AoS thường thuận lợi khi | SoA thường thuận lợi khi |
| --- | --- | --- |
| Xử lý một bản ghi đầy đủ | Các trường cần dùng gần nhau | Có thể cần tải từ nhiều mảng |
| Quét riêng một thuộc tính | Có thể nạp cả trường không dùng | Thuộc tính liên tiếp |
| SIMD/vectorization | Phụ thuộc layout và gather/scatter | Thường dễ vector hóa mỗi trường |
| Thêm/xóa bản ghi | Một struct có thể dễ quản lý theo đối tượng | Phải giữ các mảng đồng bộ theo chỉ số |
| Thao tác có điều kiện phức tạp | Có thể dễ biểu diễn logic | Có thể thuận cho xử lý theo cột/batch |

Không có lựa chọn luôn tối ưu. Cơ sở dữ liệu cũng có phép so sánh gần với tư duy **row store vs column store**, nhưng cấu trúc chỉ mục, nén dữ liệu, I/O và truy vấn còn làm bài toán phức tạp hơn.

## 21. SIMD, vectorization và locality

**SIMD (Single Instruction, Multiple Data)** cho phép một số lệnh xử lý nhiều phần tử dữ liệu bằng đơn vị vector theo ISA phù hợp.

Ví dụ khái niệm:

~~~text
A:      [1, 2, 3, 4]
B:      [5, 6, 7, 8]
          vector add
Result: [6, 8, 10, 12]
~~~

Một vòng lặp trên mảng liên tiếp thường thuận lợi cho việc tạo thao tác vector hơn một vòng phải theo con trỏ node rải rác.

### 21.1. Vectorization không chỉ phụ thuộc cache

Để compiler vector hóa an toàn và hiệu quả, còn cần xem:

- Phụ thuộc dữ liệu giữa các lượt lặp.
- Aliasing giữa các vùng đọc/ghi.
- Kiểu dữ liệu và độ chính xác số học.
- Alignment, stride, độ dài mảng và xử lý phần dư.
- ISA, compiler và cờ tối ưu.

Tính cục bộ tốt **không tự đảm bảo** vòng lặp được vector hóa. Ngược lại, vectorization hiệu quả có thể tăng nhu cầu băng thông, khiến phần xử lý chuyển từ giới hạn tính toán sang giới hạn bộ nhớ.

### 21.2. Arithmetic intensity

Một đại lượng hữu ích trong mô hình *roofline*:

\[
AI=\frac{\text{số phép toán số học}}
          {\text{số byte dữ liệu chuyển ở tầng được xét}}.
\]

Nếu một kernel làm rất ít phép toán cho mỗi byte phải đọc/ghi, nó có thể bị giới hạn bởi băng thông; nếu tái sử dụng dữ liệu tốt và làm nhiều phép toán trên mỗi byte, nó có cơ hội bị giới hạn bởi thông lượng tính toán.

**AI phụ thuộc tầng và cách đếm byte**: byte giữa DRAM và LLC không nhất thiết bằng byte giữa L1 và thanh ghi. Việc định nghĩa phép toán cũng phải nhất quán, chẳng hạn tính floating-point operations trong một kernel số học.

## 22. Bộ nhớ ảo và TLB: địa chỉ CPU dùng còn phải được dịch

Chương trình người dùng thường sử dụng **địa chỉ ảo (virtual address)**. Hệ điều hành/phần cứng quản lý ánh xạ tới các trang và frame bộ nhớ vật lý, cùng quyền truy cập.

~~~text
Địa chỉ ảo do chương trình dùng
            |
            v
   TLB / cơ chế dịch địa chỉ
            |
            v
   Bảng trang (page table)
            |
            v
 Địa chỉ vật lý / quyền truy cập
            |
            v
      Cache / DRAM
~~~

Sơ đồ đơn giản này không nhằm khẳng định TLB lookup luôn phải hoàn tất trước mọi hoạt động cache trên mọi CPU; một số thiết kế thực hiện các bước song song và có cache dùng **virtual index / physical tag**.

### 22.1. TLB là cache của thông tin ánh xạ địa chỉ

**TLB (Translation Lookaside Buffer)** lưu những mục dịch địa chỉ ảo–vật lý đã dùng gần đây để tránh phải duyệt cấu trúc bảng trang lặp đi lặp lại.

- **TLB hit:** thông tin dịch thích hợp có sẵn.
- **TLB miss:** cần thực hiện thêm công việc dịch địa chỉ, ví dụ page-table walk bằng phần cứng hoặc xử lý theo kiến trúc/hệ điều hành.

**TLB miss khác data-cache miss.** TLB phục vụ việc **dịch địa chỉ**; L1D/L2/LLC phục vụ **nội dung dữ liệu**.

### 22.2. Trang và độ lệch trong trang

Với kích thước trang giả định `P=4096` byte, địa chỉ `A` có:

\[
pageNumber=\left\lfloor\frac{A}{4096}\right\rfloor,\quad
pageOffset=A\bmod4096.
\]

Ví dụ `A=5000`:

\[
pageNumber=1,\qquad pageOffset=904.
\]

**4 KiB** là kích thước trang thông dụng nhưng không phải hằng số của mọi môi trường. Hệ thống có thể hỗ trợ trang lớn hơn (*huge pages*) theo điều kiện kiến trúc và OS.

### 22.3. TLB reach và tập dữ liệu

Nếu TLB có thể giữ `N` ánh xạ trang kích thước `P`, một đại lượng trực giác gọi là **TLB reach**:

\[
reach\approx N\cdot P.
\]

Ví dụ giả định TLB chứa 64 mục ánh xạ trang 4 KiB:

\[
reach=64\times4\text{ KiB}=256\text{ KiB}.
\]

Đây chỉ là phép tính dung lượng ánh xạ lý tưởng; hoạt động thật còn tùy associativity, những TLB cấp khác, quyền truy cập, kiểu trang và mẫu sử dụng.

### 22.4. Truy cập rải rác qua nhiều trang

Một chương trình đọc một phần tử ở **mỗi trang khác nhau** trong một tập rất lớn có thể chịu áp lực TLB hơn so với duyệt một vùng liên tiếp, ngay cả khi mỗi phần tử cần rất ít phép tính.

Vì vậy locality có nhiều cấp: **locality trong line**, **locality trong trang**, và **locality giữa các tầng lưu trữ**.

## 23. Page fault: từ việc cấp trang tới nạp dữ liệu từ lưu trữ

Một **page fault** là sự kiện phát sinh khi một truy cập địa chỉ ảo cần xử lý bổ sung ở cơ chế phân trang: ví dụ trang chưa có ánh xạ hợp lệ tại thời điểm đó hoặc truy cập vi phạm quyền.

Không phải mọi page fault đều là lỗi chương trình.

### 23.1. Minor và major fault theo mô hình OS phổ biến

- Một **minor page fault** có thể được xử lý mà không cần đọc dữ liệu từ thiết bị lưu trữ, chẳng hạn thiết lập ánh xạ tới một trang đã có sẵn hoặc cấp trang mới theo chính sách OS.
- Một **major page fault** thường đòi hoạt động I/O để có dữ liệu trang, ví dụ từ tệp hoặc swap.

Tên và số liệu cụ thể phụ thuộc OS. Không phải mọi major fault đều nhất thiết từ SSD, và không thể suy một con số latency cố định.

### 23.2. Mô hình truy cập tệp được memory-map

Một chương trình có thể map tệp thành vùng địa chỉ ảo. Khi truy cập trang chưa resident:

~~~text
CPU đọc địa chỉ ảo của mapped file
                |
                v
       Không có trang sẵn thích hợp
                |
                v
          Page fault
                |
                v
    Hệ điều hành nạp/truy cập dữ liệu
                |
                v
       Trang được ánh xạ hợp lệ
                |
                v
       Lệnh có thể tiếp tục
~~~

Dữ liệu có thể đã có trong page cache hoặc cần I/O. Thời gian đọc có thể cao hơn nhiều so với L1 miss thông thường nếu phải đi tới lưu trữ.

### 23.3. Page fault hợp lệ khác segmentation fault

Một **page fault** có thể được OS xử lý bình thường. **Segmentation fault** là biểu hiện lỗi mà OS gửi tới tiến trình trên một số hệ Unix-like khi truy cập bộ nhớ không được phép và không được phục hồi theo cơ chế phù hợp.

Dùng cùng một chữ “fault” không có nghĩa hai hiện tượng tương đương. Hơn nữa một truy cập sai theo ngữ nghĩa C/C++ không phải lúc nào cũng gây segmentation fault; undefined behavior có thể không crash.

## 24. Cache CPU khác page cache của hệ điều hành

Hai khái niệm cùng có chữ **cache** nhưng phục vụ tầng rất khác nhau:

| Khái niệm | Đối tượng cache | Quản lý chính | Đơn vị điển hình |
| --- | --- | --- | --- |
| **CPU cache (L1/L2/L3)** | Cache line chứa lệnh/dữ liệu bộ nhớ | Phần cứng CPU, giao thức coherence | Các line, thường hàng chục byte |
| **TLB** | Bản dịch địa chỉ ảo–vật lý | Phần cứng/OS phối hợp | Mục ánh xạ trang |
| **OS page cache** | Nội dung trang của tệp và dữ liệu I/O liên quan | Kernel / cơ chế hệ điều hành | Trang, thường KiB |
| **Application cache** | Kết quả tính toán/truy vấn do app chọn giữ | Ứng dụng/thư viện | Object, key-value, record... |
| **Database buffer pool** | Trang dữ liệu/chỉ mục của DB | Hệ quản trị cơ sở dữ liệu | Trang DB theo thiết kế |
| **SSD controller cache** | Dữ liệu/metadata trong thiết bị | Firmware/thiết bị | Đơn vị tùy thiết bị |

### 24.1. Ví dụ đọc cùng một tệp hai lần

Lần đầu đọc file lớn, OS có thể phải đọc từ SSD/HDD và giữ một phần nội dung trong page cache. Lần đọc sau có thể được phục vụ từ **RAM qua page cache**, không nhất thiết phải truy cập thiết bị lưu trữ.

Nhưng CPU vẫn cần mang các line từ những trang RAM ấy vào cache CPU khi chương trình thực hiện load. **Page-cache hit không đồng nghĩa toàn bộ dữ liệu đã ở L1**.

### 24.2. fsync không phải “xóa cache CPU”

Một ứng dụng ghi file có thể được OS đệm trong RAM. Những API như `fsync` trên hệ thống thích hợp được dùng để yêu cầu đồng bộ dữ liệu/metadata theo hợp đồng hệ điều hành, filesystem và thiết bị.

Khái niệm này khác với **cache hit/miss của CPU**. Khi cần bảo đảm dữ liệu bền vững, phải xét cả OS, filesystem, thiết bị, power-loss protection và giao thức transaction; không được đồng nhất việc lệnh store đã trả về với việc dữ liệu chắc chắn sống qua mất điện.

### 24.3. Database cache là một tầng nữa

DBMS có thể lưu các trang dữ liệu trong buffer pool của riêng nó. Một truy vấn có thể:

1. Hit cache kết quả của ứng dụng.
2. Nếu không, truy vấn DB.
3. DB hit buffer pool hoặc phải đọc trang từ OS/storage.
4. CPU vẫn dùng cache L1/L2/L3 khi xử lý kết quả.

Các tầng này có chính sách, phạm vi và mục tiêu riêng. Khi quan sát hiệu năng, phải xác định **cache nào đang hit/miss** để tránh tối ưu nhầm.

## 25. SSD/HDD, swap và khoảng cách giữa RAM và lưu trữ

**SSD** và **HDD** lưu dữ liệu bền vững trong điều kiện vận hành bình thường, nhưng phương thức truy cập khác RAM:

- Thiết bị có command queue, controller và giao thức I/O.
- SSD thường có truy cập ngẫu nhiên tốt hơn HDD cơ học, nhưng latency/throughput còn tùy công nghệ và tải.
- HDD có chi phí di chuyển đầu đọc và độ trễ quay đối với truy cập vật lý.
- OS có thể dùng **swap** hoặc cơ chế tương tự để chuyển dữ liệu bộ nhớ không hoạt động ra lưu trữ khi áp lực RAM cao.

### 25.1. Swap không phải L4 cache thông thường

Trong một số sơ đồ phổ thông, SSD/HDD được vẽ dưới RAM như tầng thấp nhất. Điều đó **không có nghĩa CPU tự động đọc SSD theo một lệnh load bình thường** giống cách tìm L1→L2→L3→RAM.

Để lấy dữ liệu từ thiết bị, hệ điều hành, driver, controller, DMA và cơ chế I/O đóng vai trò riêng. Swap/page fault có thể tạo cảm giác trang bộ nhớ được “nạp lại”, nhưng chi phí và ngữ nghĩa rất khác cache line.

### 25.2. Thrashing ở mức phân trang

Nếu working set trang của các tiến trình lớn hơn lượng RAM hữu dụng và OS phải liên tục chuyển trang ra/vào lưu trữ, hệ thống có thể rơi vào **page thrashing**.

Đây **khác** cache conflict thrashing ở L1/L2: cả hai là hiện tượng thay thế dữ liệu liên tục, nhưng tầng, đơn vị dữ liệu và quy mô độ trễ khác nhau rất nhiều.

### 25.3. Dung lượng lưu trữ nhiều không làm thuật toán RAM nhanh hơn

Một ổ SSD lớn hơn có thể chứa thêm dữ liệu, nhưng không tự tăng cache L1 hay giảm miss DRAM của thuật toán. Cần xác định nơi nút thắt diễn ra: CPU, cache, RAM, page cache, SSD, mạng hay DB.

## 26. Cache coherence: nhiều lõi cùng giữ bản sao dữ liệu

Trong CPU đa lõi, mỗi lõi có thể giữ **bản sao của cùng một cache line** ở cache riêng. Khi lõi A ghi một giá trị, những bản sao ở lõi B có thể phải được cập nhật trạng thái hoặc đánh dấu không hợp lệ theo **giao thức coherence**.

~~~text
Ban đầu RAM: x = 10

Core A                         Core B
Đọc x=10                       Đọc x=10
L1A có bản sao                 L1B có bản sao

Core A ghi x=20
          |
          v
   Coherence protocol
          |
    Bản sao của B có thể bị invalidated
          |
    Core B đọc lại theo giao thức
          v
    Nhận bản sao hợp lệ
~~~

Sơ đồ đơn giản hóa: dữ liệu có thể đi giữa cache các lõi hoặc thông qua những tầng khác, không nhất thiết phải ghi xuống DRAM sau mỗi store.

### 26.1. Mô hình MESI

Một mô hình nổi tiếng có bốn trạng thái đối với **cache line**:

| Trạng thái | Ý nghĩa khái quát |
| --- | --- |
| **M — Modified** | Bản sao đã sửa, chưa nhất thiết ghi về tầng dưới |
| **E — Exclusive** | Bản sao sạch với trạng thái độc quyền |
| **S — Shared** | Bản sao sạch có thể xuất hiện ở nhiều cache |
| **I — Invalid** | Bản sao không được dùng như dữ liệu hợp lệ |

Các CPU có thể dùng giao thức **MESI, MOESI, MESIF** hoặc thiết kế khác. Bảng trên chỉ là mô hình nhập môn, không dự đoán từng thông điệp bus ở mọi kiến trúc.

### 26.2. Coherence khác memory consistency

- **Coherence** điều phối những bản sao của **cùng một vị trí/line**.
- **Memory consistency / ordering** xác định những **thứ tự đọc–ghi** ở nhiều địa chỉ mà các luồng được phép quan sát.

Coherence không tự biến `x += 1` thành thao tác nguyên tử hoặc chứng minh chương trình đa luồng đúng. Những yêu cầu đồng bộ vẫn cần **atomic, mutex và happens-before** theo mô hình ngôn ngữ.

### 26.3. Coherence miss

Nếu lõi khác ghi line, một lõi từng đọc line đó có thể phải nhận dữ liệu hợp lệ lại ở truy cập tiếp theo. Đây là một nguồn miss/trao đổi line **liên quan coherence**, không hoàn toàn giống compulsory/capacity/conflict miss trong mô hình cache một lõi đơn giản.

## 27. False sharing: hai biến khác nhau vẫn tranh chấp một cache line

**False sharing** xảy ra khi hai lõi ghi **các biến logic khác nhau** nhưng hai biến thuộc cùng một line mà giao thức coherence quản lý.

~~~text
Một line 64 B giả định:
+-------------------------+-------------------------+
| counter_A               | counter_B               |
+-------------------------+-------------------------+
          ^                           ^
          |                           |
     Core 0 ghi                   Core 1 ghi
~~~

Dù `counter_A` và `counter_B` không phải một biến, mỗi lần ghi có thể khiến quyền sử dụng line chuyển giữa các lõi, làm tăng lưu lượng coherence và giảm throughput.

### 27.1. Ví dụ C++ với hai atomic riêng

~~~cpp
#include <atomic>
#include <cstdint>

struct Counters {
    std::atomic<std::int64_t> a{0};
    std::atomic<std::int64_t> b{0};
};

// Giả sử:
// Thread A chỉ thực hiện a.fetch_add(1, std::memory_order_relaxed);
// Thread B chỉ thực hiện b.fetch_add(1, std::memory_order_relaxed).
~~~

Hai atomic riêng có thể giúp tránh data race trên hai bộ đếm, **nhưng không loại trừ false sharing** nếu chúng nằm chung cache line.

### 27.2. Padding và alignment

Một cách thiết kế khi cần tách line:

~~~cpp
struct alignas(64) PaddedCounter {
    std::atomic<std::int64_t> value{0};
};

struct SeparateCounters {
    PaddedCounter a;
    PaddedCounter b;
};
~~~

`alignas(64)` minh họa ý tưởng **đặt dữ liệu xa nhau hơn**. Nó không tự bảo đảm tách line trên mọi máy nếu line thực tế khác, hoặc layout có ràng buộc khác. C++ có `std::hardware_destructive_interference_size` khi môi trường hỗ trợ; vẫn cần đo và kiểm tra.

### 27.3. False sharing và true sharing

- **True sharing:** nhiều luồng thực sự cần sửa/đọc cùng dữ liệu logic.
- **False sharing:** các biến logic khác nhau nhưng chia sẻ đơn vị coherence.

Padding có chi phí bộ nhớ và có thể giảm spatial locality khi đọc tuần tự. Chỉ thêm padding khi có **bằng chứng false sharing đáng kể**, không áp dụng đại trà.

### 27.4. Tích lũy cục bộ thay cho bộ đếm chung

Một chiến lược song song thường hiệu quả hơn là mỗi luồng giữ bộ đếm riêng rồi **hợp nhất ở cuối**. Cách này có thể giảm cả contention và false sharing nếu các bộ đếm được bố trí hợp lý, nhưng phải xét overhead hợp nhất và tính đúng của phép gộp.

## 28. Atomic, lock và tính đúng chương trình đa luồng

Một cache tối ưu chỉ hữu ích khi kết quả chương trình vẫn **đúng**.

### 28.1. Read–modify–write có thể bị xen kẽ

~~~text
counter = 0
Luồng A đọc 0
Luồng B đọc 0
Luồng A ghi 1
Luồng B ghi 1
~~~

Mô hình thao tác ghép này minh họa **lost update**. Trong C/C++, nếu những luồng thực sự truy cập cạnh tranh cùng một biến không-atomic mà thiếu đồng bộ, chương trình có thể có **undefined behavior**, không chỉ nhận giá trị 1 hoặc 2.

### 28.2. Mutex

~~~cpp
#include <mutex>

std::mutex mu;
int counter = 0;

void increment() {
    std::lock_guard<std::mutex> guard(mu);
    ++counter;
}
~~~

Nếu mọi đường truy cập tranh chấp đến `counter` tuân cùng mutex, các lần cập nhật được đồng bộ theo hợp đồng. Không được bảo vệ riêng một hàm mà bỏ các đường đọc/ghi khác không đồng bộ.

### 28.3. Atomic

~~~cpp
#include <atomic>

std::atomic<int> counter{0};

void increment() {
    counter.fetch_add(1, std::memory_order_relaxed);
}
~~~

Với một bộ đếm độc lập không dùng để **công bố dữ liệu khác**, `memory_order_relaxed` có thể phù hợp vì cung cấp cập nhật nguyên tử. Nếu bộ đếm tham gia giao thức với nhiều trường dữ liệu, cần xét **memory ordering** phù hợp, không dùng relaxed theo thói quen.

### 28.4. volatile không thay atomic/mutex

Trong C/C++, `volatile` có công dụng riêng nhưng **không phải phương pháp đồng bộ đa luồng tổng quát**. Cache coherence của phần cứng cũng không chữa một chương trình đã vi phạm memory model của ngôn ngữ.

## 29. NUMA: khoảng cách tới RAM không phải lúc nào cũng đều nhau

**NUMA (Non-Uniform Memory Access)** là mô hình máy mà truy cập RAM có thể có độ trễ/băng thông khác nhau tùy lõi CPU chạy ở đâu và vùng RAM được cấp phát tại node nào.

~~~text
NUMA node 0                        NUMA node 1
+--------------------+             +--------------------+
| CPU cores          |             | CPU cores          |
| RAM local          |             | RAM local          |
+---------+----------+             +---------+----------+
          |                                  |
          +--------- Interconnect -----------+
                       |
                  remote access
~~~

### 29.1. Local và remote memory

Một luồng trên node 0 có thể đọc RAM local thuận lợi hơn RAM thuộc node 1. Đặc điểm thực tế phụ thuộc topology và tải. Một số máy không có NUMA rõ rệt; không nên áp hướng dẫn NUMA của máy chủ đa socket cho mọi laptop.

### 29.2. Data placement và first touch

Một số hệ điều hành có chính sách cấp trang dựa vào **first touch**. Nếu một luồng ở node 0 khởi tạo toàn bộ mảng nhưng các luồng node 1 chủ yếu xử lý mảng đó, có thể phát sinh nhiều truy cập remote.

Các hướng tối ưu có điều kiện:

- Chia dữ liệu theo luồng/node cần dùng.
- Khởi tạo dữ liệu tại những luồng phù hợp.
- Giảm di chuyển luồng giữa các node nếu đo thấy ảnh hưởng.
- Cân nhắc CPU affinity/memory policy trên nền tảng hỗ trợ.

### 29.3. Big-O không tự phản ánh NUMA

Một thuật toán quét `n` phần tử vẫn O(n), dù nhiều trang nằm trên node từ xa. Nhưng **hằng số thời gian, bandwidth và khả năng mở rộng số luồng** có thể thay đổi.

## 30. Đo hiệu năng: không chỉ xem đồng hồ

Những chỉ số thường dùng để tìm nút thắt:

| Chỉ số | Nó giúp hỏi điều gì? |
| --- | --- |
| Wall-clock time | Người dùng chờ bao lâu? |
| CPU cycles | Có bao nhiêu chu kỳ theo bộ đếm được chọn? |
| Instructions retired | Có bao nhiêu lệnh kiến trúc hoàn tất? |
| IPC / CPI | CPU hoàn tất bao nhiêu lệnh trên mỗi chu kỳ? |
| L1D cache misses | Tải dữ liệu nào không được L1D phục vụ? |
| LLC misses | Tải nào đi qua tầng cache cuối? |
| Memory bandwidth | Có bao nhiêu byte/s qua tầng bộ nhớ được đo? |
| TLB misses | Có thiếu thông tin dịch địa chỉ không? |
| Page faults / swap I/O | OS có phải xử lý nhiều trang/đọc lưu trữ không? |
| Branch misses | Có phải nhiều lần dự đoán nhánh sai không? |
| Context switches | OS có chuyển tác vụ thường xuyên không? |
| Allocation count | Có quá nhiều cấp phát đối tượng nhỏ không? |

### 30.1. CPI và IPC

\[
CPI=\frac{cycles}{instructions},
\qquad
IPC=\frac{instructions}{cycles}.
\]

Nếu hai phép đếm dùng **cùng phạm vi và định nghĩa**, `CPI×IPC≈1`. Nhưng số chu kỳ có thể là core cycles hay reference cycles, và việc so trực tiếp giữa CPU khác kiến trúc cần thận trọng.

### 30.2. Số cache miss nhiều không nhất thiết chậm

Một workload streaming có thể có nhiều LLC misses nhưng sử dụng RAM bandwidth hiệu quả nhờ prefetch và MLP. Ngược lại linked list có thể có số miss ít hơn nhưng bị chặn bởi chuỗi phụ thuộc đọc tuần tự.

Cần xem cả **stall cycles, bandwidth, độ song song và loại công việc**. Không thể chỉ dựa một bộ đếm “cache misses” chung để kết luận.

### 30.3. Hardware counters phụ thuộc CPU

Các sự kiện PMU có định nghĩa, phạm vi và cách đếm khác nhau theo vi kiến trúc. Công cụ cũng có thể multiplex các bộ đếm khi không đủ tài nguyên quan sát đồng thời. Luôn ghi **CPU, hệ điều hành, định nghĩa event và phương pháp đo**.

## 31. Benchmark có kiểm soát: từ giả thuyết đến kết luận

Trước khi tối ưu cache, cần một **giả thuyết có thể kiểm chứng**, ví dụ:

> “Với ma trận lớn hơn LLC và cùng kiểu dữ liệu, duyệt row-major theo hàng có thể nhanh hơn duyệt theo cột trên CPU đang xét.”

### 31.1. Đảm bảo hai phiên bản tính cùng kết quả

- So checksum/kết quả cuối.
- Kiểm tra tràn số nguyên hoặc sai số float do đổi thứ tự tính.
- Kiểm tra các vòng có xử lý đúng cùng phần tử không.
- Tránh compiler tối ưu bỏ toàn bộ công việc vì kết quả không được dùng.
- Giữ cùng phiên bản compiler, flags và nền tảng.

### 31.2. Warm cache và cold cache trả lời hai câu hỏi khác nhau

- **Warm:** dữ liệu có thể đã được mang vào các tầng cache từ lần chạy trước.
- **Cold:** muốn khảo sát hành vi khi dữ liệu chưa sẵn tại tầng đang xét.

Một lời so sánh tốc độ không nên vô tình đo một phiên bản warm và phiên bản kia cold. Việc cưỡng bức “làm lạnh” cache cũng có chi phí và có thể làm thay đổi môi trường, cần quy trình rõ.

### 31.3. Đo lặp và ghi phân bố

Nguồn nhiễu thường gặp: task nền, CPU frequency scaling, thermal throttling, JIT warm-up, GC, allocator, NUMA, page fault, cache của hệ điều hành, DB và I/O.

Nên đo **nhiều lần**, báo trung vị/phân bố, input size và độ biến thiên, không chỉ chọn lần chạy nhanh nhất.

### 31.4. Benchmark là một thí nghiệm

~~~text
Giả thuyết: access pattern A nhanh hơn B.

Thiết kế:
  1. Đặt input và output tương đương.
  2. Lặp kích thước nhỏ, vừa, lớn.
  3. Biên dịch hai biến thể với cùng điều kiện.
  4. Đo warm/cold tách biệt khi cần.
  5. Kiểm tra kết quả để tránh DCE.
  6. Đo wall time và counter liên quan.
  7. Lặp để xem phân bố.
  8. Báo cáo cấu hình và điều kiện.
  9. Chỉ kết luận cho workload đã thử.
~~~

**Không được khẳng định** một thứ tự vòng lặp hoặc tile size luôn nhanh hơn chỉ vì nghe hợp lý. Cách bố trí dữ liệu, compiler và CPU cụ thể quyết định kết quả.

## 32. Công cụ kiểm tra và những giới hạn của chúng

Một số nhóm công cụ giúp quan sát:

- **Hardware profiler / PMU:** `perf` (Linux khi được hỗ trợ), profiler CPU của hệ điều hành hoặc nhà cung cấp.
- **Disassembler / compiler reports:** xem vectorization, loads/stores, register allocation và spills.
- **Memory profiler:** phân bổ heap, object lifetime, fragmentation.
- **OS monitoring:** page faults, RSS, swap, scheduler, I/O.
- **DB diagnostics:** buffer pool, index usage, số trang đọc, kế hoạch truy vấn.
- **Network diagnostics:** độ trễ, retransmission, băng thông và queue.
- **Benchmark framework:** warm-up, đo nhiều lần và thống kê.

### 32.1. Mẫu quan sát và cách đặt giả thuyết

| Triệu chứng | Giả thuyết cần kiểm tra tiếp |
| --- | --- |
| L1 misses cao, LLC misses thấp | Working set có thể nằm ở L2/LLC nhưng không vừa L1 |
| LLC misses cao, DRAM bandwidth cao | Có thể bị giới hạn bởi lượng dữ liệu chuyển từ RAM |
| Bandwidth thấp, pointer chasing chậm | Có thể bị giới hạn bởi latency và phụ thuộc địa chỉ |
| Page faults/swap tăng mạnh | Có thể gặp áp lực RAM hoặc vấn đề phân trang |
| Nhiều luồng chậm hơn một luồng | Có thể contention, false sharing, NUMA hoặc overhead |
| CPU rảnh, request chậm | Có thể đang chờ DB/mạng/I/O thay vì cache CPU |

Các dòng trên là **hướng chẩn đoán**, không phải kết luận chắc chắn từ một số đo đơn lẻ.

### 32.2. Cache và side channel

Thời gian truy cập có thể tiết lộ **dấu vết hành vi** qua những kênh phụ (*side channels*) trong một số ngữ cảnh. Một chương trình mật mã hoặc hệ thống nhạy cảm có thể cần cách thiết kế không làm lộ thông tin bí mật qua mẫu truy cập/timing.

Ở mức nền tảng, điều cần nhớ là **tối ưu hit rate không tự bảo đảm an toàn thông tin**. Cần dùng thư viện chuyên biệt và đánh giá bảo mật phù hợp khi xử lý dữ liệu bí mật.

## 33. Ca tổng hợp: vì sao xử lý điểm học viên chậm?

Giả sử một nền tảng học tập cần tính điểm trung bình của hàng triệu bản ghi mỗi ngày. Dịch vụ nhận yêu cầu qua mạng, truy vấn các bản ghi từ DB, rồi tính toán và trả kết quả.

Đường đi đơn giản:

~~~text
Client yêu cầu thống kê
          |
          v
 Network stack + API handler
          |
          v
  Database query / buffer pool
          |
          v
  Kết quả trong RAM của dịch vụ
          |
          v
  CPU duyệt dữ liệu, dùng cache
          |
          v
  Serialize + gửi response
~~~

Một request chậm có thể do **bất kỳ tầng nào**: mạng, truy vấn DB, đọc SSD, cấp phát nhiều object, page fault, TLB, CPU cache, phép toán nặng hoặc khóa đồng thời.

### 33.1. Phiên bản A: danh sách đối tượng có nhiều trường

Giả sử dữ liệu được lưu ở phía ứng dụng dưới dạng:

~~~python
records = [
    {"id": "S1", "name": "An", "score": 7.5, "completed": True},
    {"id": "S2", "name": "Binh", "score": 8.0, "completed": False},
    # ... rất nhiều bản ghi
]
~~~

Để tính trung bình điểm, mã:

~~~python
def average_score(records):
    total = 0.0
    for row in records:
        total += row["score"]
    return total / len(records) if records else None
~~~

Dễ hiểu và phù hợp với nhiều bài toán. Nhưng mỗi phần tử Python là một dictionary, có tham chiếu tới các đối tượng con và metadata runtime. Khi số bản ghi rất lớn, cách biểu diễn này có thể có **nhiều truy cập gián tiếp và overhead bộ nhớ** so với một mảng số thực liên tiếp.

**Không suy rằng Python list of dict luôn chậm hơn mọi lựa chọn khác.** Nó có lợi về tính linh hoạt và có thể đủ nhanh cho workload thực tế. Muốn tối ưu cần biết biểu diễn dữ liệu, tỷ lệ thời gian DB/network và các thư viện đang dùng.

### 33.2. Phiên bản B: làm việc trên cột điểm liên tiếp

Một hệ thống có thể dùng một **mảng số thực liên tiếp** hoặc định dạng columnar để tính điểm mà không liên tục truy cập các trường không cần thiết.

~~~text
AoS: [id,name,score,completed][id,name,score,completed]...
SoA: scores = [7.5][8.0][...]
~~~

Các lợi ích tiềm năng:

- Tăng **spatial locality** cho cột điểm.
- Giảm byte của các trường không liên quan được mang vào cache.
- Thuận hơn cho SIMD/vectorization trên CPU hỗ trợ.
- Có thể giảm overhead object nếu thư viện dùng dạng số học native.

Nhưng chuyển đổi từ bản ghi DB sang một mảng mới có **chi phí**. Nếu mỗi request chỉ tính tổng một lần trên tập nhỏ, chi phí chuyển đổi có thể lớn hơn lợi ích.

### 33.3. Phiên bản C: giảm dữ liệu phải chuyển

Nếu DB hỗ trợ phép tính tổng hợp phù hợp, thay vì tải hàng triệu bản ghi về ứng dụng để tính:

~~~sql
SELECT AVG(score)
FROM lesson_result
WHERE course_id = ?;
~~~

DB có thể xử lý aggregation theo kế hoạch và kiểu dữ liệu của nó, trả **một kết quả nhỏ** qua mạng thay vì toàn bộ các bản ghi.

Tối ưu này làm thay đổi **vị trí tính toán và lượng dữ liệu chuyển**, không chỉ cache CPU. Tùy chỉ mục, phân vùng, thống kê và buffer pool, DB vẫn phải đọc một lượng dữ liệu lớn; kế hoạch thực tế cần được kiểm tra.

### 33.4. Bảng xác định nút thắt

| Quan sát | Có thể thử kiểm tra |
| --- | --- |
| Thời gian chủ yếu chờ truy vấn | Query plan, chỉ mục, DB buffer pool, lock, I/O |
| Network chuyển rất nhiều bản ghi | Có thể aggregate/filter tại DB trước |
| CPU ứng dụng cao, RAM bandwidth cao | Layout dữ liệu, streaming, SIMD, giảm byte phải đọc |
| CPU ứng dụng chờ loads với bandwidth thấp | Pointer chasing, object layout, cache/TLB miss |
| Nhiều request đồng thời suy giảm | Lock contention, false sharing, NUMA, DB connection pool |
| Thời gian lần đầu lớn, lần sau nhỏ | Page cache/DB buffer pool/JIT/warm-up có thể ảnh hưởng |
| RAM tăng dù request đã xong | Cache hoặc object còn được giữ, memory leak logic |

### 33.5. Phương án thực nghiệm

1. Đo latency end-to-end của request.
2. Phân tách thời gian mạng, DB và xử lý ứng dụng.
3. Kiểm tra hai biến thể có **cùng quy tắc nghiệp vụ**, cùng dữ liệu và cùng precision.
4. Nếu xử lý CPU chiếm phần lớn thời gian, thử layout dữ liệu mới.
5. Nếu DB/network chiếm phần lớn, thử giảm dữ liệu di chuyển.
6. Đo nhiều lần trong cả tình huống warm/cold liên quan.
7. Dùng performance counters để kiểm tra giả thuyết cache, không chỉ suy từ mã.

**Bài học:** tháp phân cấp bộ nhớ là một phần của đường thực thi hệ thống. Tối ưu đúng tầng có thể hiệu quả hơn nhiều so với thay một vòng lặp nhỏ trong phần không đáng kể của thời gian xử lý.

## 34. Bài tập có lời giải

Các bài tập dưới đây dùng **giả định được nêu cụ thể**, không viện dẫn thông số cố định của một CPU thật.

### Bài 1. Sắp xếp các tầng

**Đề:** Xếp thanh ghi, L1, L2, RAM, SSD theo một tháp khái niệm từ gần đơn vị thực thi tới tầng lưu trữ.

**Lời giải:** Thanh ghi → L1 → L2 → RAM → SSD. Đây là mô hình **đơn giản hóa**; CPU có thể có L3/LLC và các tầng khác. SSD không được CPU tra cứu trực tiếp như một L1 miss thông thường.

### Bài 2. Register hay biến?

**Đề:** Với `int x=7;` trong C, có thể kết luận `x` chắc chắn nằm ở một thanh ghi không?

**Lời giải:** Không. Compiler có thể dùng register, stack, thay bằng hằng hoặc tối ưu loại bỏ, tùy ngữ nghĩa và ngữ cảnh.

### Bài 3. Kích thước cache line

**Đề:** Một line có 64 B, mỗi phần tử `int` giả định 4 B. Có tối đa bao nhiêu phần tử `int` liền nhau chứa trọn trong một line nếu bắt đầu đúng biên?

**Lời giải:**

\[
64/4=16.
\]

Các phần tử phải cùng nằm trọn line, không có padding và layout phù hợp.

### Bài 4. Line và offset

**Đề:** Với line size 64 B, địa chỉ byte 150 thuộc line số nào tính từ địa chỉ 0, offset bao nhiêu?

**Lời giải:**

\[
line=\lfloor150/64\rfloor=2,\quad offset=150\bmod64=22.
\]

Line số 2 bao phủ byte 128–191.

### Bài 5. Số line

**Đề:** Cache có dung lượng dữ liệu 32 KiB và line 64 B. Có bao nhiêu line dữ liệu?

**Lời giải:**

\[
32\times1024/64=512.
\]

Chưa tính tag và metadata.

### Bài 6. Số set

**Đề:** Cũng cache 32 KiB, line 64 B nhưng 8-way. Có bao nhiêu set?

**Lời giải:**

\[
512/8=64.
\]

Mỗi set có tối đa 8 way để chứa các line được ánh xạ tới nó trong mô hình.

### Bài 7. Set index

**Đề:** Cache 64 set, line 64 B. Địa chỉ 32768 có set index bao nhiêu trong mô hình modulo đơn giản?

**Lời giải:** `block=32768/64=512` và `set=512 mod 64=0`. Nó có thể conflict với line ở địa chỉ 0 vì hai block cùng set, nếu dùng ánh xạ mô hình đã nêu.

### Bài 8. Compulsory miss

**Đề:** Lần đầu đọc một mảng chưa có line trong cache đang xét có thể xảy ra miss loại nào?

**Lời giải:** **Compulsory/cold miss**. Prefetch có thể mang line vào trước lệnh load, nên ở cấp counter thật lệnh ấy có thể hit; mô hình 3C đơn giản phân loại nguyên nhân cần đưa dữ liệu vào cache lần đầu.

### Bài 9. Conflict miss

**Đề:** Cache direct-mapped 2 vị trí, A và B luôn ánh xạ cùng vị trí. Duyệt `A,B,A,B` khi cache ban đầu rỗng có bao nhiêu hit nếu không prefetch?

**Lời giải:** **0 hit, 4 miss** trong mô hình. Hai line liên tục đẩy nhau ra.

### Bài 10. LRU

**Đề:** Cache fully associative dung lượng hai line, chính sách LRU, ban đầu rỗng. Chuỗi `A,B,A,C,B` có bao nhiêu hit?

**Lời giải:** `A` miss, `B` miss, `A` hit, `C` miss đẩy B, `B` miss đẩy A. Tổng **1 hit, 4 miss**.

### Bài 11. Hit rate

**Đề:** Một tầng cache có 950 hits trong 1000 accesses. Hit rate và miss rate là bao nhiêu?

**Lời giải:** Hit rate = `950/1000=95%`, miss rate = `5%` trong mô hình mỗi access được phân loại hit hoặc miss.

### Bài 12. AMAT một tầng

**Đề:** `HitTime=1 ns`, `MissRate=0.05`, `MissPenalty=20 ns`. AMAT bằng bao nhiêu?

**Lời giải:**

\[
AMAT=1+0.05\cdot20=2\text{ ns}.
\]

Số liệu mang tính giả định.

### Bài 13. AMAT hai tầng

**Đề:** `tL1=1 ns`, `mL1=0.1`, `tL2=4 ns`, `mL2=0.2` là miss rate có điều kiện ở L2, `P_L2=50 ns`. Tính AMAT trong mô hình truy cập nối tiếp.

**Lời giải:**

\[
1+0.1(4+0.2\cdot50)=2.4\text{ ns}.
\]

Nếu `mL2` được định nghĩa khác, công thức phải điều chỉnh.

### Bài 14. Temporal locality

**Đề:** Vòng lặp dùng lại cùng mảng 1 KiB nhiều lần; đó là loại locality nào?

**Lời giải:** **Temporal locality**, vì cùng các địa chỉ được sử dụng lại gần nhau theo thời gian. Duyệt mảng liên tiếp còn có **spatial locality**.

### Bài 15. Spatial locality

**Đề:** Duyệt `a[0],a[1],a[2],...` ở mảng C liên tiếp thường khai thác loại locality gì?

**Lời giải:** **Spatial locality**, vì các phần tử gần nhau về địa chỉ nên một line có thể phục vụ nhiều lần đọc liên tiếp.

### Bài 16. Row-major và column-major

**Đề:** Trong C, với ma trận `matrix[R][C]` row-major, vòng trong tăng `j` hay `i` thuận lợi hơn cho duyệt địa chỉ liên tiếp?

**Lời giải:** Thường là tăng **`j`** khi biểu thức truy cập `matrix[i][j]`, vì các phần tử trong cùng hàng liền nhau. Nhưng hiệu năng cuối còn phụ thuộc compiler/cache/độ lớn dữ liệu.

### Bài 17. Cùng Big-O

**Đề:** Hai cách duyệt ma trận đều thăm `R×C` phần tử. Nếu một cách có locality kém hơn, chúng có thể vẫn cùng O(RC) không?

**Lời giải:** **Có.** Big-O đếm xu hướng lượng công việc; cache miss làm thay đổi thời gian thực tế, hệ số và chi phí di chuyển dữ liệu.

### Bài 18. Linked list

**Đề:** Vì sao duyệt linked list có thể chậm hơn mảng dù cùng O(n)?

**Lời giải:** Node có thể rải rác và cần đọc con trỏ `next` trước khi biết node kế tiếp. Điều này làm giảm spatial locality, tăng overhead con trỏ và có thể giới hạn memory-level parallelism.

### Bài 19. Tiling

**Đề:** Blocking thường giảm số phép nhân/cộng theo bậc Big-O hay chủ yếu giảm chi phí di chuyển dữ liệu?

**Lời giải:** Thường chủ yếu cải thiện **locality và tái sử dụng dữ liệu**, không đổi bậc phép tính chính. Ví dụ transpose vẫn cần khoảng N² lần xử lý phần tử.

### Bài 20. AoS và SoA

**Đề:** Nếu cần tính tổng riêng cột điểm từ hàng triệu bản ghi có nhiều trường, SoA có lợi thế gì?

**Lời giải:** Các điểm có thể nằm **liên tiếp**, giảm byte từ trường không dùng được tải cùng line và thuận cho vector hóa; nhưng có chi phí chuyển layout và không phải luôn nhanh hơn cho mọi truy vấn.

### Bài 21. Latency và bandwidth

**Đề:** Vì sao một chương trình pointer chasing có thể chậm dù đo RAM bandwidth thấp?

**Lời giải:** Mỗi địa chỉ phụ thuộc dữ liệu đọc trước, khiến CPU khó phát sinh nhiều yêu cầu độc lập. Workload có thể **latency-bound** thay vì bandwidth-bound.

### Bài 22. Cận băng thông lý tưởng

**Đề:** Cần chuyển 1 GiB dữ liệu với băng thông hữu dụng 20 GiB/s. Thời gian chuyển thuần tối thiểu là bao nhiêu trong mô hình?

**Lời giải:**

\[
1/20=0.05\text{ s}.
\]

Không có nghĩa chương trình tổng thể chắc chắn chạy trong 0,05 giây.

### Bài 23. TLB

**Đề:** Một TLB chứa bản dịch trang. TLB miss có giống data cache miss không?

**Lời giải:** Không. **TLB miss** cần dịch địa chỉ thêm; **data cache miss** cần tìm/nạp nội dung dữ liệu từ tầng khác. Hai hiện tượng có thể xảy ra độc lập hoặc phối hợp.

### Bài 24. TLB reach

**Đề:** TLB 64 mục ánh xạ trang 4 KiB. Reach lý tưởng là bao nhiêu?

**Lời giải:** `64×4 KiB=256 KiB`, trong mô hình đơn giản. Dung lượng thực dùng còn phụ thuộc mapping, associativity, page size và tầng TLB khác.

### Bài 25. Page fault

**Đề:** Mọi page fault có nghĩa chương trình bị segmentation fault không?

**Lời giải:** **Không.** OS có thể xử lý page fault hợp lệ để cấp/nạp một trang; fault do vi phạm quyền có thể dẫn đến lỗi tiến trình.

### Bài 26. Page cache

**Đề:** File được đọc lần hai từ OS page cache. Có thể kết luận tất cả byte của file đã ở L1D không?

**Lời giải:** Không. OS page cache thường giữ trang file trong **RAM**; CPU cache L1D có dung lượng nhỏ và cơ chế riêng.

### Bài 27. Write-back

**Đề:** Lệnh ghi thành công vào cache CPU write-back có chứng minh dữ liệu đã bền vững trên SSD không?

**Lời giải:** Không. Write-back CPU chỉ là một tầng. Độ bền cần hợp đồng OS/filesystem/device và thao tác đồng bộ hoặc transaction phù hợp.

### Bài 28. False sharing

**Đề:** Hai luồng ghi hai biến atomic khác nhau nhưng nằm cùng cache line. Có thể chậm do coherence không?

**Lời giải:** Có, do **false sharing**. Tránh data race trên từng biến không tự loại bỏ chi phí line chuyển quyền.

### Bài 29. NUMA

**Đề:** Một luồng chạy trên node 1, nhưng toàn bộ dữ liệu được đặt ở RAM node 0. Điều gì có thể xảy ra?

**Lời giải:** Có thể tăng **truy cập remote**, độ trễ hoặc tranh chấp interconnect so với dữ liệu local. Mức ảnh hưởng phụ thuộc topology và workload, cần đo.

### Bài 30. Benchmark

**Đề:** Một phiên bản nhanh hơn trong một lần chạy, nhưng kết quả không được dùng ở đâu. Có thể kết luận nó tốt hơn không?

**Lời giải:** Chưa. Compiler có thể loại bỏ phép tính; phải giữ output quan sát được, đối chiếu tính đúng, đo nhiều lần và kiểm soát warm/cold, compiler, CPU, kích thước dữ liệu.

## 35. Những ngộ nhận phổ biến cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Máy tính chỉ có RAM và ổ đĩa.” | CPU còn có thanh ghi, nhiều tầng cache, TLB và bộ đệm khác. |
| “Thanh ghi là tên biến của C/Python.” | Thanh ghi là tài nguyên CPU; compiler quyết định cách ánh xạ giá trị từ mã nguồn. |
| “Mọi biến cục bộ luôn được đẩy vào stack.” | Compiler có thể giữ trong thanh ghi, tối ưu bỏ hoặc tổ chức khác. |
| “L1, L2 và L3 luôn nằm theo cùng một sơ đồ ở mọi CPU.” | Số tầng, dung lượng, chính sách bao hàm và cách chia sẻ phụ thuộc kiến trúc. |
| “Dữ liệu được đọc một byte thì cache chỉ mang đúng một byte.” | Nhiều cache quản lý theo **line**, thường mang cả khối. |
| “Cache line luôn dài đúng 64 B.” | 64 B phổ biến nhưng không phải hằng số của mọi bộ xử lý. |
| “Có 32 KiB L1 nghĩa là chương trình luôn dùng đủ 32 KiB tùy ý.” | Set mapping, associativity, dữ liệu khác và replacement làm dung lượng hữu dụng thay đổi. |
| “Cache miss luôn phải đọc từ RAM.” | L1 miss có thể hit L2/LLC; trên một số kiến trúc dữ liệu còn chuyển từ cache lõi khác. |
| “Cache hit rate cao chứng minh chương trình luôn nhanh.” | Còn latency của miss, MLP, instruction throughput, branch và các tầng I/O. |
| “AMAT một số trung bình cho biết chính xác runtime.” | AMAT là mô hình; CPU có thể chồng lấp truy cập và chạy ngoài thứ tự. |
| “LRU chính xác được dùng trong mọi cache CPU.” | Có nhiều chính sách, gồm pseudo-LRU và những cơ chế thích nghi. |
| “Prefetch luôn giúp nhanh hơn.” | Prefetch sai gây tốn bandwidth và đẩy dữ liệu hữu ích khỏi cache. |
| “Write-back nghĩa là đã ghi xuống ổ SSD.” | Write-back cache CPU khác bảo đảm lưu bền của file/DB. |
| “Độ trễ thấp và băng thông cao là cùng một chỉ số.” | Latency đo thời gian một yêu cầu; bandwidth đo lượng dữ liệu/giây. |
| “Hai thuật toán O(n) phải nhanh như nhau.” | Hằng số, locality, vectorization và cache miss có thể khác. |
| “Có hai vòng lặp lồng nhau thì luôn O(n²).” | Cần đếm tổng bước; hai con trỏ chỉ tăng có thể tổng O(n). |
| “Ma trận C luôn nên duyệt theo cột.” | Mảng C row-major thường thuận lợi khi duyệt theo hàng để đọc liên tiếp. |
| “Linked list tìm node thứ i O(1) vì mỗi node có con trỏ.” | Thường phải theo liên kết tới vị trí i, tốn O(i). |
| “Blocking làm mất bậc O(n²) của phép xử lý n² phần tử.” | Tiling thường cải thiện di chuyển dữ liệu, không đổi số phần tử phải xử lý. |
| “AoS luôn chậm hơn SoA.” | Phụ thuộc trường được dùng và mẫu truy cập; AoS tốt khi cần nhiều trường của mỗi record. |
| “Có TLB nghĩa là mọi dữ liệu đã ở cache CPU.” | TLB cache **bản dịch địa chỉ**, không phải nội dung dữ liệu. |
| “TLB miss chắc chắn gây đọc SSD.” | TLB miss có thể chỉ cần page-table walk trong RAM. |
| “Page fault luôn là lỗi chương trình.” | OS thường xử lý page fault hợp lệ, như cấp/nạp trang. |
| “OS page cache và L1D là một.” | OS giữ trang file trong RAM; L1D quản lý cache line gần CPU. |
| “Có thêm dung lượng SSD thì mọi ứng dụng nhanh hơn.” | Không tự thay cache, DRAM bandwidth hoặc thuật toán. |
| “Cache coherence bảo đảm `counter++` an toàn đa luồng.” | Cần atomic, lock và memory ordering phù hợp. |
| “Hai biến atomic khác nhau không thể tranh chấp.” | Có thể false sharing ở mức cache line. |
| “Padding 64 B luôn tốt.” | Có chi phí RAM, có thể giảm locality và không phù hợp mọi line size. |
| “RAM local và remote luôn có cùng thời gian truy cập.” | NUMA có thể tạo độ trễ/băng thông khác nhau. |
| “Số cache misses cao đủ kết luận nút thắt.” | Cần xem latency, bandwidth, parallelism và loại miss/counter. |
| “Thử một lần nhanh hơn là tối ưu chắc chắn.” | Cần kiểm thử tính đúng và benchmark lặp có điều kiện kiểm soát. |
| “Tối ưu cache CPU sẽ chữa request chậm do DB/mạng.” | Phải xác định tầng chi phối thời gian end-to-end trước. |

## 36. Checklist phân tích hiệu năng theo tháp bộ nhớ

Khi một đoạn chương trình chậm, hãy dùng checklist sau:

1. **Mục tiêu là gì?** Giảm latency một request, tăng throughput, tiết kiệm RAM hay giảm năng lượng?
2. **Đã xác nhận tính đúng chưa?** Hai bản tối ưu có cho cùng kết quả và điều kiện biên không?
3. **Đang đo tầng nào?** CPU, cache, DRAM, page fault, SSD, DB hay mạng?
4. **Đã xác định input/workload đại diện chưa?** Kích thước nhỏ, vừa, lớn và phân bố dữ liệu ra sao?
5. **CPU có đang bận thực sự không?** Hay nhiều thời gian đang chờ I/O?
6. **Bài toán latency-bound hay bandwidth-bound?** Có chuỗi phụ thuộc tải hay stream lớn?
7. **Working set là bao nhiêu?** Nó vừa L1, L2/LLC hay vượt RAM?
8. **Cache line đã được dùng hiệu quả chưa?** Có đọc phần tử liên tiếp hay bỏ phí phần lớn line?
9. **Có temporal locality không?** Dữ liệu được dùng lại trong lúc còn khả năng resident?
10. **Có spatial locality không?** Địa chỉ được truy cập gần nhau?
11. **Có conflict hoặc capacity miss đáng kể không?** Có layout/stride gây xung đột set?
12. **Có false sharing không?** Các luồng ghi biến khác nhau nhưng cùng line?
13. **Có true contention không?** Nhiều luồng thực sự tranh chấp một counter hoặc lock?
14. **Kiểu dữ liệu/layout có phù hợp không?** AoS, SoA, array, linked list, pointer chasing?
15. **Có thể blocking/tiling không?** Một khối vừa cache có giúp tái sử dụng dữ liệu?
16. **Compiler có vector hóa không?** Có phụ thuộc dữ liệu/aliasing cản trở không?
17. **Có register pressure/spills không?** Có thể đọc compiler report hoặc disassembly?
18. **Có áp lực TLB/page fault không?** Truy cập rải rác qua nhiều trang?
19. **Có ảnh hưởng NUMA không?** Luồng và trang RAM có được đặt gần nhau không?
20. **Prefetch đã hoạt động tốt chưa?** Thêm thủ công có thật sự giúp, hay làm ô nhiễm cache?
21. **Đã phân biệt OS page cache với CPU cache chưa?**
22. **Có tác động của DB buffer pool, file cache, application cache không?**
23. **Có đo bandwidth và counters cùng thời gian chạy không?** Event có đáng tin trên CPU này?
24. **Warm/cold đã được tách đúng chưa?** Có vô tình đo cache đã được làm nóng?
25. **Có nhiễu OS, nhiệt, JIT, GC, allocator không?** Đã lặp nhiều lần?
26. **Kết quả có quan sát được không?** Compiler có loại bỏ phép tính?
27. **Tính bền vững dữ liệu có bị ảnh hưởng không?** Không bỏ flush/transaction chỉ để chạy nhanh.
28. **Đồng bộ có còn đúng không?** Không thay atomic/lock bằng đọc/ghi thường.
29. **Giới hạn áp dụng của kết luận là gì?** CPU, dữ liệu, compiler và tải nào?
30. **Đã chọn đúng tối ưu ở tầng chi phối chưa?** Giảm truyền mạng/DB có thể quan trọng hơn vài cache miss ở ứng dụng.

## 37. Thuật ngữ cốt lõi

| Thuật ngữ | Định nghĩa ngắn |
| --- | --- |
| **Memory hierarchy** | Tổ chức nhiều tầng lưu trữ với chi phí, dung lượng và tốc độ khác nhau |
| **Register** | Tài nguyên lưu trữ rất gần đơn vị thực thi của CPU |
| **ISA** | Tập lệnh kiến trúc mà phần mềm máy nhìn thấy |
| **Register allocation** | Phân bổ giá trị chương trình vào các thanh ghi phù hợp |
| **Register pressure** | Áp lực do nhiều giá trị cần giữ sống hơn tài nguyên thanh ghi |
| **Spilling** | Đưa giá trị tạm khỏi thanh ghi, thường tới bộ nhớ, rồi nạp lại khi cần |
| **Cache** | Tầng lưu bản sao dữ liệu/lệnh để phục vụ truy cập nhanh hơn |
| **L1I/L1D** | Cache lệnh/cache dữ liệu tầng 1 |
| **L2 / L3 / LLC** | Các tầng cache sau L1, với tổ chức phụ thuộc vi kiến trúc |
| **Cache line** | Đơn vị khối dữ liệu được cache quản lý/trao đổi |
| **Tag** | Thông tin nhận diện block trong vị trí/set cache |
| **Set** | Nhóm các way mà một block được ánh xạ tới |
| **Way** | Một vị trí line trong một set của set-associative cache |
| **Associativity** | Số way có thể chứa các block ánh xạ vào cùng set |
| **Cache hit** | Tầng cache đang xét phục vụ được yêu cầu |
| **Cache miss** | Tầng cache đang xét không thể phục vụ trực tiếp yêu cầu |
| **Miss rate** | Tỷ lệ yêu cầu miss trên tập yêu cầu được định nghĩa |
| **AMAT** | Thời gian truy cập bộ nhớ trung bình trong mô hình cụ thể |
| **Compulsory miss** | Miss do chưa đưa khối vào cache trong tình huống cold |
| **Capacity miss** | Miss liên quan giới hạn dung lượng của cache |
| **Conflict miss** | Miss do các block tranh vị trí/set ánh xạ |
| **Coherence miss** | Miss/liên quan invalidation do phối hợp cache nhiều lõi |
| **Eviction** | Đẩy một line khỏi cache theo chính sách |
| **LRU** | Thay line ít dùng gần đây nhất theo mô hình |
| **Prefetch** | Nạp trước dữ liệu/lệnh dự đoán sẽ được dùng |
| **Write-through** | Ghi được chuyển qua tầng cache tới tầng thấp theo chính sách |
| **Write-back** | Giữ bản sao sửa đổi và chuyển xuống tầng thấp về sau |
| **Dirty line** | Line chứa thay đổi chưa đồng bộ xuống tầng thấp theo chính sách |
| **Temporal locality** | Tái sử dụng dữ liệu gần nhau về thời gian |
| **Spatial locality** | Truy cập dữ liệu gần nhau về địa chỉ |
| **Working set** | Tập dữ liệu/lệnh thường được dùng trong một giai đoạn |
| **Latency** | Thời gian một yêu cầu chờ tới khi dữ liệu cần sẵn sàng |
| **Bandwidth** | Lượng dữ liệu chuyển được mỗi đơn vị thời gian |
| **MLP** | Memory-level parallelism: số yêu cầu bộ nhớ độc lập có thể chồng lấp |
| **DRAM** | Bộ nhớ chính động trong nhiều hệ thống hiện đại |
| **Row-major** | Layout mảng đa chiều với phần tử cùng hàng liền nhau |
| **Stride** | Khoảng cách chỉ số/địa chỉ giữa những lần truy cập liên tiếp |
| **Blocking / tiling** | Chia bài toán thành khối để tăng tái sử dụng dữ liệu gần CPU |
| **AoS / SoA** | Array of Structures / Structure of Arrays |
| **SIMD** | Một lệnh thực hiện thao tác trên nhiều phần tử dữ liệu |
| **Arithmetic intensity** | Số phép toán trên một lượng byte dữ liệu chuyển ở tầng đo |
| **TLB** | Cache của thông tin dịch địa chỉ ảo–vật lý |
| **Page table** | Cấu trúc hỗ trợ ánh xạ trang ảo–vật lý và quyền truy cập |
| **Page fault** | Sự kiện cần xử lý bổ sung tại cơ chế phân trang |
| **Page cache** | Cache nội dung tệp/trang do hệ điều hành quản lý |
| **Swap** | Cơ chế sử dụng lưu trữ cho một phần dữ liệu bộ nhớ theo chính sách OS |
| **Cache coherence** | Phối hợp tính hợp lệ của bản sao dữ liệu giữa các cache |
| **Memory consistency** | Quy tắc thứ tự đọc/ghi có thể quan sát giữa các tác vụ |
| **MESI** | Mô hình coherence Modified, Exclusive, Shared, Invalid |
| **False sharing** | Tranh chấp coherence khi nhiều luồng sửa biến khác nhau cùng line |
| **Atomic operation** | Thao tác có bảo đảm tính nguyên tử trong mô hình được nêu |
| **NUMA** | Kiến trúc truy cập RAM có chi phí phụ thuộc vị trí CPU/vùng nhớ |
| **PMU** | Bộ phận phần cứng cung cấp các counter về sự kiện hiệu năng |
| **CPI / IPC** | Cycles per instruction / instructions per cycle |
| **Benchmark** | Phép đo hiệu năng theo workload và quy trình kiểm soát |

## 38. Tổng kết: thuật toán chạy trên máy thật, không chỉ trong mô hình RAM

**Thanh ghi** là nơi CPU giữ toán hạng và trạng thái xử lý gần đơn vị thực thi. **Cache L1/L2/L3** cố giữ những khối dữ liệu/lệnh được dùng gần đây hoặc có khả năng sắp dùng. **RAM** cung cấp vùng làm việc lớn hơn nhưng thường có chi phí truy cập cao hơn, còn **SSD/HDD** phục vụ lưu trữ thông qua hệ thống I/O và cơ chế quản lý trang.

Ba ý chính cần ghi nhớ:

- **Locality quan trọng:** truy cập liên tiếp và tái sử dụng dữ liệu có thể tận dụng cache line tốt hơn những truy cập rải rác phụ thuộc con trỏ.
- **Latency khác bandwidth:** chuỗi đọc phụ thuộc có thể chậm vì phải chờ từng kết quả; một vòng streaming có thể bị giới hạn bởi số byte chuyển mỗi giây.
- **Đúng tầng mới tối ưu đúng:** cache CPU, TLB, RAM, OS page cache, SSD, DB buffer pool và mạng là những phần khác nhau của hành trình dữ liệu. Sửa layout mảng sẽ ít giúp nếu phần lớn request đang chờ DB.

Phân tích **Big-O** vẫn là công cụ nền tảng để hiểu quy mô thuật toán, nhưng để dự đoán hiệu năng trên máy thật còn cần **cache line, working set, locality, data layout, độ song song, coherence, NUMA và phép đo thực nghiệm có kiểm soát**.

Một nguyên tắc kết thúc bài học: **hãy tối ưu lượng dữ liệu phải di chuyển, vị trí dữ liệu được tái sử dụng và công việc thật sự nằm trên đường chờ, nhưng luôn giữ tính đúng, an toàn đồng thời và hợp đồng lưu bền của hệ thống**.





