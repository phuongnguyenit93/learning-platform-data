# Dự đoán nhánh và ảnh hưởng của dữ liệu đến luồng điều khiển

Cùng một vòng lặp, cùng số phần tử và cùng phép tính, nhưng **thứ tự dữ liệu khác nhau** có thể khiến thời gian chạy khác nhau. Nguyên nhân đôi khi nằm ở cơ chế **dự đoán nhánh** (*branch prediction*): CPU cố gắng dự đoán đường thực thi tiếp theo trước khi biết chắc điều kiện của một nhánh. Khi đoán sai, phần công việc suy đoán phải bị hủy và pipeline phải tiếp tục theo đường đúng.

Trong **Data Oriented Programming (DOP)**, hiệu năng không chỉ phụ thuộc độ phức tạp thuật toán mà còn phụ thuộc **biểu diễn dữ liệu, sự phân bố giá trị, thứ tự duyệt và cách tổ chức công việc theo lô**. Một thiết kế SoA hoặc ECS có thể cho phép xử lý riêng các nhóm dữ liệu, giảm việc lặp lại điều kiện và cải thiện tính cục bộ bộ nhớ. Tuy nhiên, không phải cứ ít `if` là nhanh hơn: CPU, JIT, cache và chi phí chuẩn bị dữ liệu đều tham gia quyết định.

Bài thuộc chương **Mô hình phần cứng**. Ta sẽ học cách dữ liệu ảnh hưởng đến luồng điều khiển, lý do một nhánh có thể dễ hoặc khó dự đoán, cách cân nhắc xử lý có nhánh và ít nhánh, cùng phương pháp đo đúng trên Java 17. Mục tiêu là **giữ hợp đồng dữ liệu rõ ràng, giảm trạng thái biến đổi chia sẻ và chỉ tối ưu khi có bằng chứng**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả nhánh điều kiện, pipeline, thực thi suy đoán và dự đoán sai.
2. Giải thích vì sao **chuỗi kết quả theo thời gian**, không chỉ tỷ lệ true/false, ảnh hưởng khả năng dự đoán.
3. Xây ví dụ hai mảng cùng tập giá trị nhưng thứ tự khác nhau và kiểm tra tính đúng đắn.
4. Phân biệt một biểu thức ít nhánh ở **mã nguồn** với mã máy thực sự do JIT sinh ra.
5. Đánh giá ưu và nhược điểm của branchless computation, phân hoạch dữ liệu, compact và active-set.
6. Liên hệ branch prediction với AoS/SoA, cache locality, ECS archetype, batch processing và SIMD.
7. Thiết kế benchmark không lẫn chi phí sắp xếp, khởi tạo dữ liệu, GC và JIT warmup.
8. Tránh những tối ưu làm sai ngữ nghĩa, đưa phép toán không an toàn ra khỏi nhánh bảo vệ hoặc để lộ dữ liệu bí mật.

## 2. Nhánh trong luồng điều khiển là gì?

Xét một ví dụ tính số học viên đạt điểm:

~~~java
if (score >= 80) {
    passedCount++;
} else {
    failedCount++;
}
~~~

Điều kiện quyết định phần mã nào được thực thi. Ở mức CPU, một nhánh có điều kiện có thể khiến địa chỉ lệnh kế tiếp phụ thuộc vào kết quả của phép so sánh.

Trong khi đó, CPU hiện đại thường xử lý nhiều giai đoạn lệnh chồng lên nhau: nạp lệnh, giải mã, lập lịch, thực thi và hoàn tất ở mức kiến trúc. Một số bộ xử lý còn thực thi lệnh ngoài thứ tự để tận dụng các tài nguyên còn rảnh. Nếu luôn dừng nạp lệnh cho đến khi điều kiện nhánh được giải quyết, CPU có thể làm việc kém hiệu quả.

**Branch predictor** ước lượng đường đi tiếp theo để CPU có thể tiếp tục nạp và xử lý suy đoán.

~~~text
                 Điều kiện: score >= 80
                           |
                      Dự đoán nhánh
                           |
                +----------+----------+
                |                     |
           Đoán TRUE             Đoán FALSE
                |                     |
        Nạp lệnh nhánh A        Nạp lệnh nhánh B
                |                     |
                +----------+----------+
                           |
                  Điều kiện được giải
                           |
            +--------------+--------------+
            |                             |
        Đoán đúng                      Đoán sai
            |                             |
    Giữ công việc hữu ích          Hủy công việc sai
                                  và chuyển sang đúng
                                  đường thực thi
~~~

Sơ đồ trên chỉ mô tả **ý tưởng**, không phải pipeline cụ thể của mọi CPU. Độ sâu suy đoán, cách dự đoán và chi phí khôi phục là đặc trưng của từng vi kiến trúc.

### 2.1. Dự đoán sai không có nghĩa chương trình trả kết quả sai

CPU phải bảo đảm kết quả ở mức kiến trúc tuân theo **điều kiện thực tế**. Đường suy đoán sai không được trở thành kết quả chính thức. Tác động thường thấy là **tốn thời gian và tài nguyên thực thi**, không phải thay đổi giá trị `passedCount` theo phỏng đoán của CPU.

Tuy nhiên, thực thi suy đoán có thể để lại một số dấu vết vi kiến trúc như tác động lên cache. Đó là lý do phần mềm yêu cầu bảo vệ bí mật qua thời gian thực thi phải tuân theo thiết kế bảo mật chuyên biệt; chỉ xóa một từ khóa `if` trong Java **không đủ** để chứng minh mã có thời gian độc lập với bí mật.

### 2.2. Nhánh không chỉ đến từ `if`

| Nguồn điều khiển | Ví dụ | Lưu ý |
| --- | --- | --- |
| `if / else` | `if (active) update();` | Nhánh có điều kiện rõ ràng |
| Vòng lặp | `i < size` | Thường có mẫu lặp dễ học nhưng vẫn cần kiểm tra kết thúc |
| `switch` | Chọn cách xử lý theo loại sự kiện | JIT có thể dùng chuỗi so sánh, bảng nhảy hoặc cấu trúc khác |
| Short-circuit | `valid && authorized` | Vế sau có thể được bỏ qua |
| Gọi hàm động | `handler.apply(event)` | Đích gọi phụ thuộc kiểu hoặc dữ liệu dispatch |
| Trả về từ hàm | `return` | Nhiều CPU có cơ chế dự đoán đích trả về |

**Không có ánh xạ một-một giữa cấu trúc Java và lệnh nhảy ở mã máy**. JIT có thể inline hàm, hợp nhất nhánh, tạo phép chọn có điều kiện không cần đổi luồng điều khiển hoặc vector hóa. Vì vậy, số lượng từ khóa `if` không phải chỉ số trực tiếp của số nhánh phần cứng.

## 3. CPU dự đoán dựa trên những mẫu nào?

Các bộ dự đoán nhánh hiện đại thường dùng một hoặc nhiều nguồn thông tin như lịch sử nhánh gần đây, mối liên hệ giữa các nhánh và bảng dự đoán đích. Chi tiết tùy thiết kế CPU và không phải một hợp đồng cố định mà ứng dụng Java có thể dựa vào.

Điều quan trọng là CPU nhìn thấy một **chuỗi kết quả nhánh động**:

~~~text
T = taken (nhánh được lấy)
F = not taken (nhánh không được lấy)
~~~

Ví dụ một điều kiện thường đúng:

~~~text
T T T T T T T T T F T T T T
~~~

Bộ dự đoán có thể học khuynh hướng đi theo một đường. Nếu một nhánh gần như luôn đi về cùng hướng, nó thường dễ dự đoán hơn một nhánh có kết quả gần như độc lập giữa các lần lặp.

### 3.1. Nhóm các bản ghi theo điều kiện

Một dãy đã nhóm:

~~~text
F F F F F F F F T T T T T T T T
~~~

chỉ có một điểm chuyển từ `F` sang `T`. Nếu các phần tử không bị sắp lại liên tục, CPU có thể có cơ hội nhận diện những đoạn kết quả ổn định.

### 3.2. Dữ liệu xáo trộn gần ngẫu nhiên

~~~text
T F F T T F T F F T F T T F F T
~~~

Với các kết quả gần độc lập và tỷ lệ đúng/sai khoảng một nửa, nhánh có thể khó dự đoán hơn. Khi CPU liên tục chọn sai đường, công việc suy đoán bị hủy nhiều hơn.

**Nhưng tỷ lệ 50/50 tự nó chưa đủ.** Một mẫu xen kẽ có quy luật:

~~~text
T F T F T F T F T F T F
~~~

vẫn có thể được một số predictor học. **Tỷ lệ xuất hiện** của `T/F` và **thứ tự xuất hiện** của chúng là hai tính chất khác nhau.

### 3.3. Cùng tỷ lệ, khác cấu trúc

Hai chuỗi dưới đây đều có 8 lần `T` và 8 lần `F`:

~~~text
A: F F F F F F F F T T T T T T T T
B: T F F T T F T F F T F T T F F T
~~~

Một thí nghiệm có kiểm soát có thể cho thấy chương trình dùng A chạy khác chương trình dùng B. Dù vậy, chỉ từ kết quả thời gian **không được kết luận ngay** nguyên nhân duy nhất là branch predictor: thứ tự dữ liệu còn có thể ảnh hưởng locality, vectorization và mã máy do JIT biên dịch.

## 4. Dữ liệu quyết định đường thực thi

Xét vòng lặp DOP trên một tập sự kiện:

~~~java
long total = 0L;
for (LearningEvent event : events) {
    if (event.active()) {
        total += event.secondsSpent();
    }
}
~~~

Nếu `active` được xếp thành các đoạn dài giống nhau, kết quả điều kiện có cấu trúc khác với khi các bản ghi active và inactive được trộn ngẫu nhiên.

~~~text
Biểu diễn dữ liệu + thứ tự duyệt
                |
                v
     Chuỗi giá trị điều kiện
                |
                v
      Hành vi dự đoán nhánh
                |
                v
 Số lần bỏ công việc suy đoán sai
                |
                v
  Thông lượng và độ trễ quan sát
~~~

Sơ đồ chỉ cho thấy **một mối quan hệ nhân quả có thể có**. Cùng lúc, hệ thống còn chịu ảnh hưởng của:

- Vị trí dữ liệu trong cache và số lần truy cập bộ nhớ.
- Số đối tượng được cấp phát, boxing và garbage collection.
- Số phép cộng hoặc thao tác ghi có điều kiện.
- Độ dài pipeline, phụ thuộc giữa các lệnh và khả năng xử lý song song.
- JIT warmup, inlining, vectorization và các phép biến đổi mã máy.
- Tranh chấp giữa nhiều luồng, I/O hoặc truy vấn dữ liệu phía ngoài.

DOP khuyến khích hiểu **mẫu truy cập tổng thể**, không chỉ tập trung vào một câu lệnh điều kiện.

## 5. Thí nghiệm Java 17: cùng các giá trị, khác thứ tự

Ta xây hai mảng có **cùng một multiset giá trị**: một nửa là `-1`, nửa còn lại là `+1`. Mảng thứ nhất nhóm số âm trước số dương; mảng thứ hai dùng shuffle để thay đổi thứ tự nhưng không thay đổi số lượng hoặc giá trị phần tử.

Đoạn mã dưới đây là chương trình độc lập. Lưu thành `BranchPredictionDemo.java` và chạy trên Java 17 trở lên:

~~~java
import java.util.SplittableRandom;

public final class BranchPredictionDemo {
    private BranchPredictionDemo() {}

    static int[] groupedSigns(int n) {
        if (n <= 0 || (n & 1) != 0) {
            throw new IllegalArgumentException(
                    "n phải dương và chia hết cho 2"
            );
        }

        int[] result = new int[n];
        for (int i = 0; i < n; i++) {
            result[i] = i < n / 2 ? -1 : 1;
        }
        return result;
    }

    static int[] shuffledCopy(int[] input) {
        int[] result = input.clone();
        SplittableRandom random = new SplittableRandom(1729);

        for (int i = result.length - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);

            int temp = result[i];
            result[i] = result[j];
            result[j] = temp;
        }
        return result;
    }

    static long positiveSumBranch(int[] values) {
        long sum = 0L;
        for (int value : values) {
            if (value > 0) {
                sum += value;
            }
        }
        return sum;
    }

    static long positiveSumMax(int[] values) {
        long sum = 0L;
        for (int value : values) {
            sum += Math.max(value, 0);
        }
        return sum;
    }

    static long positiveSumMask(int[] values) {
        long sum = 0L;
        for (int value : values) {
            int signMask = value >> 31;
            int nonNegative = value & ~signMask;
            sum += nonNegative;
        }
        return sum;
    }

    public static void main(String[] args) {
        int[] grouped = groupedSigns(100_000);
        int[] shuffled = shuffledCopy(grouped);

        long a = positiveSumBranch(grouped);
        long b = positiveSumBranch(shuffled);
        long c = positiveSumMax(grouped);
        long d = positiveSumMask(shuffled);

        if (a != 50_000L || a != b || b != c || c != d) {
            throw new AssertionError("Các kết quả phải bằng nhau");
        }

        System.out.println("Tổng dương: " + a);
        System.out.println("Kết quả trùng nhau: " + (a == b));
    }
}
~~~

### 5.1. Thí nghiệm kiểm tra điều gì?

Cả hai mảng có cùng độ dài, cùng số `-1` và `+1`. Hàm `positiveSumBranch` duyệt mỗi phần tử đúng một lần, so sánh cùng điều kiện và cộng những phần tử có giá trị dương. Kết quả đều bằng `50_000`.

Sự khác biệt về thứ tự được giữ cố định bởi việc dùng `SplittableRandom` với một seed đã chọn. Điều này giúp thí nghiệm có thể tái tạo, nhưng **không làm cho một lần đo thời gian trong `main` trở thành benchmark đáng tin**.

Nếu mã máy thực sự có nhánh phụ thuộc vào `value > 0`, sự khác biệt giữa hai chuỗi điều kiện có thể ảnh hưởng branch prediction. Nếu JIT đã loại nhánh hoặc tạo cách tính khác, kỳ vọng đó có thể không xuất hiện.

### 5.2. Hai cách tính thay thế có cùng kết quả

`Math.max(value, 0)` diễn đạt trực tiếp việc chỉ lấy phần không âm:

~~~java
sum += Math.max(value, 0);
~~~

Cách bitwise:

~~~java
int signMask = value >> 31;
int nonNegative = value & ~signMask;
~~~

dựa vào ngữ nghĩa `int` có dấu 32-bit của Java:

- Nếu `value < 0`, dịch phải số học cho `signMask = -1`, nên `value & ~signMask` bằng `0`.
- Nếu `value >= 0`, `signMask = 0`, nên giữ lại `value`.
- Với `Integer.MIN_VALUE`, kết quả vẫn là `0`.

Đây là phép chọn ít nhánh **ở cấp mã nguồn**. Không có cam kết rằng JIT sẽ sinh đúng tập lệnh CPU ta hình dung. `Math.max` có thể đã được tối ưu rất tốt; mẹo bitwise có thể không có lợi và kém dễ đọc hơn.

**Không chuyển công thức một cách máy móc** sang `long`, số thực hoặc điều kiện dựa trên `value - threshold` mà không xem lại giới hạn kiểu. Phép trừ số nguyên có thể tràn, còn so sánh floating-point có các quy tắc riêng về `NaN` và `-0.0`.

## 6. Dự đoán sai ảnh hưởng pipeline thế nào?

Một bộ xử lý có thể đã:

1. Dự đoán nhánh sẽ đi tới đường A.
2. Nạp và giải mã nhiều lệnh thuộc đường A.
3. Cho một số lệnh đó thực thi suy đoán.
4. Mới sau đó xác định kết quả điều kiện thực ra phải đi đường B.

Khi đó, các lệnh ở đường sai phải bị loại khỏi công việc có hiệu lực, rồi CPU khôi phục luồng nạp lệnh theo đường B. Phần thời gian dành cho công việc sai làm giảm lượng công việc hữu ích có thể hoàn thành.

~~~text
Dự đoán: rẽ trái
             |
             v
   Đã làm một phần công việc trái
             |
             v
  Điều kiện thực tế: rẽ phải
             |
             v
    Hủy công việc sai
             |
             v
   Bắt đầu công việc bên phải
~~~

**Không có số chu kỳ phạt cố định** cho mọi CPU và mọi tình huống. Chi phí phụ thuộc vi kiến trúc, độ sâu suy đoán, cách giải quyết điều kiện và các hoạt động độc lập còn có thể tiếp tục. Hơn nữa, nếu bottleneck chính là truy cập bộ nhớ chậm, branch misprediction có thể không giải thích phần lớn thời gian chạy.

### 6.1. Tỷ lệ dự đoán sai và tổng số lần sai khác nhau

| Phương án | Nhánh động | Tỷ lệ sai | Tổng lần sai |
| --- | ---: | ---: | ---: |
| A | 1.000.000 | 2% | 20.000 |
| B | 100.000 | 8% | 8.000 |

B có tỷ lệ sai cao hơn nhưng tổng số lần sai ít hơn. Muốn kết luận hiệu năng, còn cần xem tổng chu kỳ, số lệnh, các thao tác bộ nhớ và chi phí những đường được thực thi.

Tương tự, nếu một tối ưu “branchless” tăng rất nhiều phép tính rồi giảm số branch misses, nó **có thể vẫn chạy chậm hơn**.

## 7. Sắp xếp dữ liệu có làm nhánh dễ đoán hơn?

Nếu sắp dữ liệu theo trường mà điều kiện phụ thuộc:

~~~text
Trước: active = T F T F F T T F
Sau:   active = F F F F T T T T
~~~

vòng lặp kiểm tra `active` sẽ nhìn thấy một chuỗi khác. Khi các giá trị giống nhau nằm thành đoạn dài, một predictor có thể xử lý dễ hơn.

Nhưng chi phí chuẩn bị cần được tính:

- Một vòng lọc tuyến tính thường cần `O(n)` bước.
- Sắp xếp so sánh tổng quát thường cần `O(n log n)` bước.
- Nếu chỉ quét một lần, lợi ích dự đoán nhánh có thể không bù được chi phí sort.
- Nếu quét lại hàng trăm lần, chi phí chuẩn bị có thể được khấu hao.
- Nếu thứ tự dữ liệu mang ý nghĩa nghiệp vụ, sort có thể làm **thay đổi kết quả**.

Nếu mục đích chỉ là tách active/inactive, **partition** có thể đủ mà không cần sắp xếp toàn bộ. Nhưng partition cũng phải có hợp đồng về ổn định thứ tự và chi phí di chuyển.

### 7.1. Công thức điểm hòa vốn

Giả sử:

- `Tp` là thời gian chuẩn bị/nhóm dữ liệu.
- `Ta` là thời gian một lượt xử lý trên dữ liệu gốc.
- `Tb` là thời gian một lượt xử lý trên dữ liệu đã nhóm.
- `k` là số lượt xử lý cùng bộ dữ liệu.

Phương án nhóm có lợi về tổng thời gian khi:

~~~text
Tp + k * Tb < k * Ta
~~~

Nếu `Ta > Tb`, ngưỡng số lượt xử lý là:

~~~text
k > Tp / (Ta - Tb)
~~~

Đây là mô hình quyết định, không phải một định luật đo được sẵn. Các giá trị `Tp`, `Ta` và `Tb` phải được đo trên workload thực tế; bản thân cache và JIT có thể làm chúng thay đổi theo tình huống.

### 7.2. Không được phá hợp đồng để tối ưu thứ tự

Nếu báo cáo cần giữ thứ tự sự kiện theo thời gian, tự ý sắp theo `active` sẽ thay đổi thứ tự đầu ra. Có thể giải quyết bằng cách giữ `originalIndex` hoặc ID, xử lý theo nhóm rồi dựng lại thứ tự, nhưng điều đó lại thêm chi phí và bộ nhớ.

Một thay đổi layout chỉ hợp lệ khi **ngữ nghĩa dữ liệu trước và sau vẫn được bảo toàn**, hoặc khi API đã công bố rằng thứ tự không có ý nghĩa.

## 8. Hot path, cold path và điều kiện hiếm

Hãy xét luồng xử lý sự kiện:

~~~java
if (isValid(event)) {
    aggregate(event);
} else {
    recordValidationError(event);
}
~~~

Nếu hầu hết sự kiện hợp lệ, đường `aggregate` có thể là **hot path**; xử lý lỗi là **cold path**. Một điều kiện thường đúng có thể khá dễ dự đoán, dù vẫn có nhánh.

Một số quyết định thiết kế hợp lý:

1. **Xác thực ở ranh giới:** chuyển dữ liệu ngoài hệ thống thành record hợp lệ trước khi vào vòng tính toán nóng.
2. **Tách lô hợp lệ và lô lỗi:** nếu nhiều system phải xử lý dữ liệu, việc nhóm có thể tránh lặp kiểm tra.
3. **Không lặp lại validation không cần thiết:** nếu tính bất biến đã được bảo đảm bởi owner đáng tin, không phải kiểm tra cùng một phạm vi sau mỗi phép cộng.
4. **Giữ kết quả lỗi có cấu trúc:** không đánh đổi tính đúng đắn hay khả năng đối soát chỉ để tránh nhánh.
5. **Đo khi tỷ lệ dữ liệu lỗi đổi:** workload 1% lỗi và 40% lỗi có thể khác đáng kể về cấp phát, ghi log và xử lý.

Tách hot/cold path không có nghĩa xóa mọi kiểm tra an toàn. Nếu dữ liệu chưa đáng tin, việc bỏ validation có thể tạo lỗi nghiêm trọng hơn nhiều so với vài lần dự đoán sai.

## 9. Branchless: không phải mọi biểu thức ít nhánh đều nhanh

Hai đoạn sau có cùng mục đích:

~~~java
int result;
if (condition) {
    result = a;
} else {
    result = b;
}
~~~

và:

~~~java
int result = condition ? a : b;
~~~

Nhưng toán tử `?:` không **bảo đảm** mã máy không có nhánh. JVM có thể chọn branch, conditional move hoặc cách khác để giữ đúng ngữ nghĩa.

Một phép chọn ít nhánh có thể hữu ích nếu điều kiện rất khó đoán, hai phương án tính toán đều rẻ và compiler thực sự tạo mã hiệu quả. Nhưng nếu nhánh gần như luôn đúng, predictor có thể hoạt động rất tốt; thêm phép tính để tránh nhánh có thể kém hiệu quả hơn.

### 9.1. Không được tính cả hai nhánh khi có tác động phụ

Hai đoạn sau **không tương đương**:

~~~java
// Chỉ thực hiện một phép tính.
if (condition) {
    return computeA();
}
return computeB();
~~~

~~~java
// Thực hiện cả hai phép tính trước khi chọn!
int a = computeA();
int b = computeB();
return condition ? a : b;
~~~

Trong đoạn thứ hai, `computeA` và `computeB` đều chạy. Nếu một hàm ghi database, ném ngoại lệ, truy cập mảng ngoài giới hạn hoặc quá tốn tài nguyên, kết quả/hành vi đã thay đổi.

Ngay cả khi hai hàm thuần túy và luôn trả số, tính cả hai đường có thể tốn CPU hơn một nhánh được dự đoán đúng.

### 9.2. Nhánh bảo vệ có thể là bắt buộc

~~~java
if (index >= 0 && index < values.length) {
    sum += values[index];
}
~~~

Đoạn này kiểm tra tính hợp lệ trước khi đọc mảng. Việc đọc `values[index]` trước rồi dùng bit mask để “bỏ qua” nếu index sai có thể ném ngoại lệ **trước khi** phép chọn xảy ra.

Muốn thay đổi cách tổ chức, có thể lọc các index hợp lệ thành một batch rồi xử lý batch đó. Khi đó phải bảo đảm hành vi đối với index không hợp lệ giống hợp đồng gốc, và đo thêm chi phí lọc.

## 10. Chuyển điều kiện thành biểu diễn dữ liệu

Một hướng DOP quan trọng là **tổ chức dữ liệu để hệ xử lý chỉ nhìn những bản ghi phù hợp**, thay vì liên tục hỏi từng bản ghi có phù hợp hay không.

Giả sử:

~~~text
index:     0  1  2  3  4  5  6  7
active:    T  F  T  F  F  T  T  F
~~~

Thay vì mỗi system duyệt đủ 8 phần tử:

~~~java
for (int i = 0; i < size; i++) {
    if (active[i]) {
        process(i);
    }
}
~~~

một bước chuẩn bị có thể tạo danh sách:

~~~text
activeIndices = [0, 2, 5, 6]
~~~

Sau đó, các system dùng lại:

~~~java
for (int index : activeIndices) {
    process(index);
}
~~~

Vòng thứ hai không cần kiểm tra `active[index]` nữa, vì ràng buộc đã được chuyển sang **cấu trúc của tập đầu vào**.

### 10.1. Xây danh sách chỉ số active bằng Java

~~~java
import java.util.Arrays;

static int[] collectActiveIndices(boolean[] active) {
    int[] temporary = new int[active.length];
    int count = 0;

    for (int i = 0; i < active.length; i++) {
        if (active[i]) {
            temporary[count++] = i;
        }
    }

    return Arrays.copyOf(temporary, count);
}

static double sumActive(
        double[] values, int[] activeIndices
) {
    double sum = 0.0;

    for (int index : activeIndices) {
        sum += values[index];
    }
    return sum;
}
~~~

**Giới hạn:** bước tạo index vẫn dùng điều kiện, cần bộ nhớ tạm và sao chép mảng kết quả. Nếu chỉ tính một lần, phương án quét trực tiếp có thể nhanh hơn.

Danh sách index cũng tạo truy cập gián tiếp `values[index]`. Nếu các vị trí cách xa nhau, locality có thể kém hơn quét tuần tự. Một phương án khác là **compact dữ liệu active** thành vùng dày đặc và chỉ quét vùng này.

### 10.2. So sánh chiến lược lọc

| Chiến lược | Ưu điểm | Chi phí |
| --- | --- | --- |
| Quét toàn bộ với `if` | Đơn giản, không có index phụ | Kiểm tra điều kiện mỗi lượt |
| Danh sách active indices | Tái sử dụng qua nhiều system | Cấp phát index, truy cập gián tiếp |
| Compact dữ liệu active | Quét liên tục, ít phần tử thừa | Di chuyển/copy dữ liệu, cần giữ ánh xạ ID |
| Phân nhóm theo trạng thái | Giảm kiểm tra điều kiện trong hot loop | Duy trì nhóm khi trạng thái đổi |
| Bitset/mask | Biểu diễn điều kiện gọn | Cần phép truy cập/duyệt bit và ánh xạ sang phần tử |

Phân nhóm đặc biệt đáng cân nhắc khi dữ liệu **ít thay đổi trạng thái nhưng được quét nhiều lần**.

## 11. AoS và SoA: layout thay đổi truy cập, không tự sửa predictor

**Array of Structures (AoS)** nhóm các trường của cùng thực thể:

~~~text
Entity(id=101, active=true,  x=1, vx=0.5)
Entity(id=205, active=false, x=5, vx=0.0)
Entity(id=307, active=true,  x=2, vx=1.0)
~~~

**Structure of Arrays (SoA)** nhóm các giá trị cùng trường:

~~~text
ids:     [101, 205, 307]
active:  [ T,   F,   T ]
xs:      [1.0, 5.0, 2.0]
vxs:     [0.5, 0.0, 1.0]
~~~

Nếu hệ thống chỉ cần cột `active` để lọc, SoA có thể tránh đọc những trường không liên quan. Nếu chỉ cập nhật `xs` và `vxs`, mảng primitive liên tiếp tạo mẫu truy cập thuận lợi cho cache và xử lý theo lô.

Nhưng SoA **không tự biến một chuỗi `active` ngẫu nhiên thành dễ dự đoán**. Nếu hot loop vẫn chứa `if (active[i])` và dữ liệu không có mẫu dễ học, nhánh vẫn có thể khó đoán.

Trong Java, `List<EntityRecord>` không mặc nhiên có các trường primitive nằm liền nhau như mảng struct của C. `double[]` tạo một mảng primitive rõ ràng, nhưng vị trí của các mảng khác nhau vẫn do JVM quản lý.

### 11.1. Lợi ích locality có thể che khuất lợi ích predictor

Một phiên bản SoA có thể nhanh hơn AoS vì phải tải ít byte hơn, dù số branch misses không đổi. Ngược lại, compact active data có thể giảm nhánh nhưng tạo nhiều phép ghi và cấp phát.

**Khi thấy một phương án nhanh hơn, đừng chỉ suy luận “do predictor”.** Hãy quan sát đồng thời thống kê cache, tổng lệnh, số nhánh và thời gian.

## 12. ECS: gom entity theo component để bớt nhánh trong hot loop

Trong **Entity–Component–System (ECS)**, một system xử lý các entity có những component cần thiết. Ví dụ system vật lý cần `Position` và `Velocity`:

~~~text
for each entity:
    if hasPosition(entity) && hasVelocity(entity):
        updatePosition(entity)
~~~

Nếu mọi entity cùng được lưu trong một danh sách hỗn hợp, hệ phải kiểm tra sự hiện diện component. Một ECS có thể tổ chức dữ liệu theo **archetype**: nhóm những entity có cùng bộ component.

~~~text
Archetype A: Position + Velocity
    -> xử lý toàn bộ

Archetype B: Position
    -> bỏ qua

Archetype C: Position + Velocity + Health
    -> xử lý toàn bộ
~~~

Hệ thống chọn các archetype phù hợp một lần, rồi quét dữ liệu bên trong mà không cần kiểm tra lại sự hiện diện của component cho từng entity.

Đây là ví dụ chuyển quyết định điều khiển từ **mỗi phần tử** sang **khâu chọn nhóm dữ liệu**.

**Đánh đổi quan trọng:** khi một entity thêm hoặc xóa component, có thể phải di chuyển sang nhóm khác, cập nhật ID-to-index, sao chép dữ liệu và duy trì ánh xạ. Nếu việc thay đổi hình dạng component rất thường xuyên, chi phí đó có thể lấn át lợi ích quét nhanh.

Không phải mọi ECS đều dùng archetype: sparse set, component store độc lập và phép join theo entity ID cũng là các lựa chọn hợp lệ.

## 13. Batch, SIMD và mask

**SIMD** (*Single Instruction, Multiple Data*) cho phép xử lý nhiều phần tử cùng kiểu bằng những lệnh phần cứng thích hợp. Một vòng đơn giản:

~~~java
for (int i = 0; i < count; i++) {
    xs[i] += vxs[i] * dt;
}
~~~

có tính đồng dạng và truy cập tuần tự. Tùy CPU, compiler/JIT và quy tắc số thực, vòng này có thể được vector hóa hoặc tối ưu theo cách khác.

Nếu thêm nhánh:

~~~java
for (int i = 0; i < count; i++) {
    if (active[i]) {
        xs[i] += vxs[i] * dt;
    }
}
~~~

compiler có thể gặp nhiều giới hạn hơn, nhưng không có quy luật “hễ có `if` là không thể SIMD”. Một số kiến trúc hỗ trợ **mask/predication**: cập nhật lane tương ứng với phần tử có điều kiện đúng, các lane khác giữ nguyên.

~~~text
value:  [10, 20, 30, 40]
mask:   [ T,  F,  T,  F]
result: [11, 20, 31, 40]
~~~

Cách thực thi mask và chi phí của nó phụ thuộc phần cứng và compiler. **Không thể suy ra Java sẽ tự dùng SIMD chỉ vì dữ liệu là mảng primitive.**

### 13.1. GPU divergence là khái niệm liên quan nhưng khác cơ chế

Trên GPU, nhiều lane thường thực thi theo nhóm. Khi các lane muốn đi những đường khác nhau, hệ thống có thể phải xử lý **divergence** bằng cách thực thi những đường tương ứng với mask lane.

Dữ liệu được nhóm theo điều kiện có thể giúp giảm divergence trong một số trường hợp. Tuy nhiên, cơ chế dự đoán nhánh của CPU và cơ chế thực thi theo lane của GPU **không phải cùng một thứ**, nên không được đồng nhất kết luận hiệu năng.

## 14. JIT Java và nhánh gián tiếp

Một vòng lặp đa hình:

~~~java
for (Operation operation : operations) {
    operation.apply(state);
}
~~~

có đích gọi phụ thuộc kiểu runtime của từng `operation`. JVM có thể dùng **type profiling**, inline những kiểu phổ biến, devirtualize lời gọi hoặc giữ dispatch động tùy độ đa hình và môi trường chạy.

Nếu dữ liệu có rất nhiều kiểu xen kẽ, khả năng tối ưu có thể khác so với dữ liệu gần như chỉ có một kiểu. Nhưng một vòng lặp với lời gọi ảo **không chắc** có một nhánh mã máy dự đoán sai ở mỗi phần tử. Cần xem profile và mã máy thực tế.

Một thiết kế DOP có thể biểu diễn loại thao tác thành dữ liệu rồi xử lý theo nhóm, nhưng phải cân nhắc:

- Chi phí xây và duy trì nhóm thao tác.
- Độ rõ ràng của hợp đồng miền.
- Kích thước mã sau inline và ảnh hưởng instruction cache.
- Tần suất thay đổi loại thao tác.
- Khả năng truy cập tuần tự vào dữ liệu khi đã nhóm.

**Không chuyển mọi đa hình thành `switch` lớn chỉ vì cho rằng ít nhánh hơn**. Hãy đo workload cụ thể.

## 15. Benchmark trên Java: tách tính đúng đắn khỏi phép đo

Một lần gọi `System.nanoTime()` trong `main` thường chưa đủ. Thời gian có thể chịu ảnh hưởng của:

- JIT warmup và biên dịch lại sau khi thu thập profile.
- Cache đang nóng hay lạnh, và thứ tự chạy các phép thử.
- Garbage collector, scheduler, tần số CPU và các tiến trình khác.
- Dead-code elimination nếu kết quả không được sử dụng.
- Compiler hoisting hoặc constant folding trong những ví dụ quá đơn giản.
- Kích thước mảng so với cache của máy.
- Ngữ nghĩa khác nhau do làm tròn số hoặc loại bỏ kiểm tra.

### 15.1. Chuẩn bị thí nghiệm công bằng

Giả thuyết mẫu:

> Với cùng một multiset số `-1` và `+1`, vòng tính tổng có điều kiện có thay đổi thông lượng khi thứ tự dữ liệu được nhóm hoặc xáo trộn trên một JVM/CPU cụ thể không?

Các bước:

1. Dựng hai mảng từ **cùng tập giá trị**, chỉ khác thứ tự.
2. Chuẩn bị và xáo trộn dữ liệu ngoài vùng đo.
3. Kiểm tra các cách tính trả **cùng kết quả**.
4. Dùng seed cố định để có dữ liệu tái lập; nếu cần, thử thêm nhiều seed.
5. Đo cả kích thước nhỏ vừa cache và kích thước lớn hơn.
6. Dùng nhiều lần warmup, iteration và fork độc lập.
7. Theo dõi compiler, CPU và dữ liệu đầu vào để người khác có thể tái hiện.

### 15.2. Khung JMH

JMH (*Java Microbenchmark Harness*) hỗ trợ chuẩn hóa việc warmup, chạy nhiều vòng và xử lý một số bẫy JIT. Đoạn sau là **khung minh họa**, yêu cầu thư viện JMH được cấu hình riêng. Đặt cùng package với `BranchPredictionDemo` ở mục 5:

~~~java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class PositiveSumBenchmark {
    @Param({"grouped", "shuffled"})
    public String order;

    @Param({"1024", "1000000"})
    public int size;

    private int[] values;

    @Setup(Level.Trial)
    public void prepare() {
        int[] grouped = BranchPredictionDemo.groupedSigns(size);
        values = order.equals("shuffled")
                ? BranchPredictionDemo.shuffledCopy(grouped)
                : grouped;
    }

    @Benchmark
    public long branch() {
        return BranchPredictionDemo.positiveSumBranch(values);
    }

    @Benchmark
    public long maxVersion() {
        return BranchPredictionDemo.positiveSumMax(values);
    }

    @Benchmark
    public long maskVersion() {
        return BranchPredictionDemo.positiveSumMask(values);
    }
}
~~~

Các benchmark trả giá trị để JMH có thể sử dụng, thay vì tính toán rồi bỏ kết quả. Cần cấu hình số fork, thời gian warmup và số lần đo phù hợp; **không** diễn giải một vài số đo nhiễu thành kết luận phổ quát.

### 15.3. Chỉ số nên xem

| Nhóm | Chỉ số/câu hỏi | Vì sao cần |
| --- | --- | --- |
| Đúng đắn | Tổng và dữ liệu đầu vào có giống nhau giữa phiên bản? | Tránh benchmark các phép tính khác nghĩa |
| Thời gian | Thông lượng hoặc độ trễ mỗi thao tác | Xác định lợi ích tổng thể |
| Branch | Branch instructions và branch misses | Kiểm tra giả thuyết về predictor |
| Pipeline | CPU cycles, instructions và IPC | Nhìn lượng công việc CPU thực hiện |
| Bộ nhớ | Cache misses, bandwidth | Phân biệt giới hạn bộ nhớ với giới hạn nhánh |
| JVM | Compilation, deoptimization, GC | Hiểu thay đổi do runtime |
| Workload | Kích thước, seed, phân bố và thứ tự | Tái lập kết quả |

Một số hệ điều hành/cấu hình phần cứng cho phép đọc bộ đếm hiệu năng bằng những công cụ như `perf`. Khả năng hỗ trợ và quyền truy cập không giống nhau trên mọi máy, đặc biệt trong môi trường ảo hóa.

Số branch misses giảm đồng thời với thời gian giảm là bằng chứng hữu ích, nhưng để phân tích nguyên nhân kỹ hơn còn cần kiểm soát codegen, truy cập cache và công việc phụ.

### 15.4. Đo toàn pipeline, không chỉ hot loop

Nếu phương án B cần sort hoặc partition dữ liệu, thời gian thực tế là:

~~~text
Tổng B = thời gian chuẩn bị + thời gian xử lý
~~~

Nếu dữ liệu được tái sử dụng qua `k` lượt:

~~~text
A: k * thời gian xử lý dữ liệu gốc
B: thời gian chuẩn bị + k * thời gian xử lý dữ liệu đã nhóm
~~~

Cần đo cả hai thành phần. Tối ưu chỉ một vòng lặp có thể làm tổng pipeline chậm hơn nếu chuẩn bị dữ liệu đắt hoặc trạng thái thay đổi liên tục.

## 16. Sai lầm thường gặp

**1. Cho rằng số `if` trong mã nguồn bằng số branch của CPU.** JIT có thể tạo phép chọn không nhánh hoặc sinh mã khác.

**2. Đồng nhất tỷ lệ 50% true với không thể dự đoán.** Chuỗi lặp có quy luật có thể dễ học; thứ tự quan trọng.

**3. Dự đoán sai luôn tốn cùng số chu kỳ.** Phụ thuộc vi kiến trúc và tình huống thực thi.

**4. Branchless luôn nhanh hơn branchy.** Phép tính thay thế có thể nặng hơn một nhánh được dự đoán đúng.

**5. Toán tử `?:` bảo đảm không có branch.** Cách biên dịch do JVM quyết định.

**6. Sort để nhóm dữ liệu rồi bỏ qua chi phí sort.** Một lượt xử lý nhanh hơn không có nghĩa tổng chi phí tốt hơn.

**7. SoA tự động sửa vấn đề branch prediction.** SoA thay đổi layout, không tự thay đổi phân bố của điều kiện.

**8. Mảng primitive chắc chắn được SIMD.** Còn phụ thuộc runtime, CPU, phụ thuộc lệnh và điều kiện vector hóa.

**9. Chỉ đo thời gian một lần.** Warmup, GC và tối ưu JIT có thể làm kết quả không ổn định.

**10. Chỉ nhìn branch-miss rate.** Cần cả tổng số nhánh, cycles, instructions và cache.

**11. Dùng bit trick vượt phạm vi kiểu.** Tràn số hoặc quy tắc số thực có thể làm sai hợp đồng.

**12. Bỏ validation để tránh nhánh.** Tối ưu không được làm dữ liệu không đáng tin đi qua ranh giới an toàn.

**13. Đo hiệu năng trên dữ liệu lý tưởng duy nhất.** Cần thử tỷ lệ lỗi, độ chọn lọc và kích thước đại diện cho sản phẩm.

## 17. Bài tập thực hành

### 17.1. Dự đoán kết quả một cách có điều kiện

Cho ba chuỗi:

~~~text
A: T T T T T T T T T T T T
B: F F F F F F T T T T T T
C: T F T F T F T F T F T F
~~~

Hãy xác định:

1. Chuỗi nào có tỷ lệ true cao nhất?
2. Chuỗi nào có ít điểm chuyển hướng nhất?
3. Có thể khẳng định C khó dự đoán hơn B trên mọi CPU không?
4. Nếu predictor học được mẫu luân phiên, kỳ vọng của bạn thay đổi ra sao?

**Gợi ý:** A luôn true; B chỉ có một điểm chuyển; C thay đổi thường xuyên nhưng có chu kỳ rất rõ. Không có đủ thông tin để khẳng định thời gian chạy chắc chắn trên mọi vi kiến trúc.

### 17.2. Benchmark nhóm và xáo trộn

Dùng `BranchPredictionDemo`:

1. Chuẩn bị mảng 1.000.000 phần tử gồm một nửa `-1` và một nửa `+1`.
2. Giữ một bản đã nhóm và một bản shuffle từ cùng multiset.
3. Test `positiveSumBranch`, `positiveSumMax`, `positiveSumMask` trả kết quả bằng nhau.
4. Chạy JMH với cả hai thứ tự và ít nhất hai kích thước.
5. Nếu có, đọc bộ đếm branch-misses/cycles.
6. Nêu ba nguyên nhân có thể khiến thời gian hai thứ tự gần bằng nhau.

**Gợi ý:** JIT có thể loại nhánh, CPU có thể xử lý mẫu dự đoán tốt, hoặc bottleneck chủ yếu nằm ở việc đọc mảng trong bộ nhớ.

### 17.3. Duy trì active set

Một tập 1.000.000 entity có `10%` active. Ba system mỗi khung chỉ cần entity active.

So sánh:

- Mỗi system quét toàn bộ entity rồi kiểm tra `active`.
- Mỗi khung tạo `activeIndices` một lần rồi ba system sử dụng.
- Duy trì một dense active group và chuyển entity giữa nhóm khi trạng thái thay đổi.

Đánh giá số lần đọc điều kiện, chi phí xây index, thêm/xóa, RAM phụ và locality. Thử trường hợp active hiếm đổi và trường hợp active đổi liên tục.

**Gợi ý:** nhóm tái sử dụng thường có lợi hơn khi trạng thái ổn định và số lượt quét lớn; nếu trạng thái đổi liên tục, chi phí duy trì có thể cao.

### 17.4. ECS archetype

Hệ ECS có:

~~~text
A: 60.000 entity có Position + Velocity
B: 30.000 entity chỉ có Position
C: 10.000 entity có Position + Velocity + Health
~~~

System cập nhật các entity có Position và Velocity.

1. Nếu quét toàn bộ 100.000 entity, tối đa bao nhiêu lần cần kiểm tra sự hiện diện component?
2. Với archetype, system có thể xử lý trực tiếp nhóm nào?
3. Nếu chuyển 5.000 entity từ B sang A, những mapping nào có thể phải cập nhật?
4. Khi nào việc chuyển nhóm làm mất lợi ích của hot loop không cần kiểm tra?
5. Làm sao đo riêng chi phí quản lý nhóm và chi phí xử lý?

**Gợi ý:** system xử lý A và C, tổng 70.000 entity. Đối với mỗi entity thay đổi archetype, dữ liệu và chỉ mục có thể cần chuyển, nên phải tính chi phí theo tần suất thay đổi.

### 17.5. Giữ nguyên ngữ nghĩa khi “loại nhánh”

Cho:

~~~java
if (index >= 0 && index < values.length) {
    total += values[index];
}
~~~

Hãy giải thích vì sao đọc `values[index]` trước rồi dùng mask để bỏ qua kết quả có thể không tương đương. Đề xuất cách tạo danh sách index hợp lệ để thực hiện batch, đồng thời quy định rõ xử lý index không hợp lệ.

**Gợi ý:** truy cập mảng trước kiểm tra có thể ném ngoại lệ. Batch lọc phải bảo toàn hành vi lỗi và tốn chi phí chuẩn bị.

## 18. Câu hỏi tự kiểm tra

1. Dự đoán nhánh giúp CPU tránh điểm chờ nào trong pipeline?
2. CPU xử lý công việc suy đoán sai như thế nào?
3. Vì sao cùng tỷ lệ true/false vẫn có thể dẫn tới hành vi predictor khác nhau?
4. Một chuỗi `T F T F` có chắc chắn khó dự đoán không?
5. Từ khóa `if` trong Java có buộc CPU thực thi nhánh điều kiện không?
6. Khi nào phép chọn ít nhánh có thể chậm hơn một nhánh thông thường?
7. Vì sao dữ liệu sort có thể tốt khi tái sử dụng nhiều lượt nhưng không tốt cho một lượt?
8. SoA ảnh hưởng tới cache/locality và branch prediction khác nhau thế nào?
9. Archetype ECS đưa việc kiểm tra component sang ranh giới nào?
10. Predication/mask SIMD khác branch prediction ở điểm nào?
11. Vì sao benchmark cần warmup, fork và một kết quả được tiêu thụ?
12. Những chỉ số nào ngoài branch misses cần theo dõi?
13. Vì sao loại nhánh ở mã nguồn không đủ để bảo đảm an toàn thời gian cho dữ liệu bí mật?
14. Làm sao chứng minh một cách viết bitwise vẫn giữ kết quả đúng ở giá trị biên?

## 19. Tổng kết

**Dự đoán nhánh** giúp CPU tiếp tục xử lý khi chưa biết chắc đường thực thi kế tiếp. Thứ tự và phân bố dữ liệu có thể tạo ra các chuỗi điều kiện dễ hoặc khó dự đoán, từ đó ảnh hưởng chi phí suy đoán sai. Tuy nhiên, độ phức tạp của pipeline và tác động của bộ nhớ khiến không thể dự báo chắc chắn hiệu năng chỉ từ mã nguồn.

Trong **Data Oriented Programming**, hãy xem **dữ liệu quyết định luồng điều khiển như thế nào**: các bản ghi đã được nhóm chưa, có thể chỉ quét active set không, layout có thuận lợi cho locality không, system ECS có phải kiểm tra component trên từng entity không, và phần tính toán có thể tận dụng batch/SIMD không. Những lựa chọn này cũng thay đổi chi phí xây dựng và duy trì dữ liệu.

**Giữ tính đúng đắn của hợp đồng trước khi tối ưu, và đo tổng workload thay vì chỉ đếm từ khóa `if`.** Một phép tính branchless chưa chắc nhanh hơn, một lần sort chưa chắc đáng giá, và một bố trí SoA chưa chắc giải quyết được bottleneck chính. Hiệu năng đến từ **biểu diễn dữ liệu phù hợp với mẫu truy cập và phần cứng đang chạy**, không từ một mẹo áp dụng máy móc.
