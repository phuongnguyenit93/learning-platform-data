# Ví dụ mạng xử lý tín hiệu nhiều tốc độ

## 1. Vì sao xử lý tín hiệu cần mạng nhiều tốc độ?

Trong **DATAFLOW_PROGRAMMING**, ta mô hình hóa phép tính thành các actor (nút xử lý) và các kênh FIFO truyền token giữa chúng. Với **Synchronous Dataflow (SDF)**, mỗi actor có số token tiêu thụ và sản xuất cố định trên từng cạnh trong một lần kích hoạt (*firing*). Nhờ biết trước các tốc độ này, ta có thể tính tỷ lệ số lần chạy của các actor, xây dựng lịch firing và ước lượng dung lượng buffer.

Một pipeline xử lý tín hiệu thường có các công đoạn chạy ở tốc độ khác nhau. Ví dụ, tín hiệu âm thanh đầu vào có tần số lấy mẫu 48 kHz. Một nhánh cần xử lý từng mẫu ở 48 kHz để lọc hoặc phát hiện đặc trưng nhanh; nhánh khác chỉ cần tín hiệu giảm mẫu còn 24 kHz. Cuối cùng, hai nhánh có thể được ghép để tạo một bản ghi đặc trưng cho mỗi cặp mẫu đầu vào.

Nếu xem mọi actor đều tiêu thụ và sản xuất một token mỗi firing, ta sẽ không mô tả được đúng quan hệ nhiều tốc độ. SDF giải quyết việc này bằng cách gắn **production rate** và **consumption rate** lên từng cạnh. Một firing có thể đọc nhiều token và phát ít token hơn, hoặc ngược lại.

```mermaid
flowchart LR
    S["Nguồn mẫu 48 kHz"] --> D["Splitter"]
    D --> F["Lọc từng mẫu\n48 kHz"]
    F --> H["Tổng hợp theo cặp\n24 kHz"]
    D --> L["Lọc thông thấp + giảm mẫu\n24 kHz"]
    H --> J["Ghép đặc trưng\n24 kHz"]
    L --> J
```

Bài học này thuộc chương **Luồng đồng bộ** của module **DATAFLOW_PROGRAMMING**. Ta sẽ xây dựng một mạng xử lý tín hiệu nhiều tốc độ, tính repetition vector, tìm lịch firing hợp lệ, theo dõi lượng token trên từng cạnh và xem cách hiện thực minh họa bằng Java.

Sau bài học, bạn có thể:

- Đọc production/consumption rate trên các cạnh của một mạng SDF nhiều tốc độ.
- Chuyển quan hệ tốc độ thành hệ phương trình cân bằng.
- Tính repetition vector và giải thích ý nghĩa của nó với tần số lấy mẫu.
- Lập lịch firing sao cho mọi actor luôn có đủ token.
- Ước lượng buffer cần thiết cho một lịch cụ thể và phân biệt nó với dung lượng của mọi lịch.
- Nhận biết giới hạn khi tín hiệu có nhánh điều kiện, số mẫu biến đổi hoặc yêu cầu xử lý thời gian thực.

## 2. Bài toán mẫu: hai nhánh từ tín hiệu 48 kHz

Giả sử nguồn phát một chuỗi mẫu tín hiệu số:

\[
x[0],x[1],x[2],x[3],\ldots
\]

Tần số lấy mẫu đầu vào là 48.000 mẫu/giây. Mỗi token trên cạnh từ nguồn chứa một mẫu `double` (hoặc một kiểu số phù hợp với độ chính xác yêu cầu).

Ta xây dựng hai nhánh:

1. **Nhánh nhanh:** lọc từng mẫu, một firing đọc 1 mẫu và phát 1 mẫu. Sau đó actor `PairFeature` gom 2 mẫu đã lọc để tạo một đặc trưng cho mỗi cặp.
2. **Nhánh giảm mẫu:** actor `Decimator` đọc 2 mẫu đầu vào, thực hiện lọc thông thấp đơn giản rồi phát 1 mẫu. Như vậy nhánh này tạo đầu ra với tốc độ bằng một nửa đầu vào.
3. **Nút ghép:** `Join` nhận một đặc trưng từ nhánh nhanh và một mẫu giảm từ nhánh chậm để tạo một kết quả tương ứng với cùng một cặp mẫu nguồn.

Trong ví dụ, actor `Splitter` sao chép mỗi token đầu vào sang cả hai nhánh. Điều này không có nghĩa hai nhánh dùng chung một queue; mỗi cạnh là một kênh FIFO riêng.

### 2.1. Sơ đồ mạng và các cạnh

```mermaid
flowchart LR
    S["Source"] -->|"e0"| D["Splitter"]
    D -->|"e1"| F["Filter 1:1"]
    F -->|"e3"| H["PairFeature 2:1"]
    D -->|"e2"| L["Decimator 2:1"]
    H -->|"e4"| J["Join 1 + 1"]
    L -->|"e5"| J
    J --> O["Output"]
```

Các cạnh có ý nghĩa:

| Cạnh | Từ → đến | Token mang gì? |
|---|---|---|
| `e0` | `Source → Splitter` | Mẫu nguồn `x[n]` |
| `e1` | `Splitter → Filter` | Bản sao mẫu ở nhánh nhanh |
| `e2` | `Splitter → Decimator` | Bản sao mẫu ở nhánh giảm mẫu |
| `e3` | `Filter → PairFeature` | Mẫu sau lọc ở tốc độ đầu vào |
| `e4` | `PairFeature → Join` | Đặc trưng của một cặp mẫu |
| `e5` | `Decimator → Join` | Mẫu đại diện sau giảm mẫu cho cùng cặp |

Để dễ theo dõi, giả sử mọi cạnh ban đầu đều rỗng. Trong mạng thực tế, token khởi tạo có thể xuất hiện ở cạnh phản hồi hoặc actor có trạng thái, nhưng không cần trong ví dụ tuyến tính này.

## 3. Khai báo tốc độ của từng actor

Mỗi firing có tốc độ token cố định như sau:

| Actor | Consumption rate | Production rate | Ý nghĩa một firing |
|---|---|---|---|
| `Source` | Không có | `e0: 1` | Phát một mẫu nguồn |
| `Splitter` | `e0: 1` | `e1: 1`, `e2: 1` | Đọc một mẫu, sao chép sang hai nhánh |
| `Filter` | `e1: 1` | `e3: 1` | Lọc một mẫu, phát một mẫu |
| `PairFeature` | `e3: 2` | `e4: 1` | Đọc hai mẫu đã lọc, tạo một đặc trưng |
| `Decimator` | `e2: 2` | `e5: 1` | Đọc hai mẫu, lọc thông thấp và phát một mẫu |
| `Join` | `e4: 1`, `e5: 1` | `output: 1` | Ghép một đặc trưng với một mẫu giảm |

Tỷ lệ `2:1` của `PairFeature` và `Decimator` là nguyên nhân hai nhánh giảm tốc độ từ 48 kHz xuống 24 kHz. `Filter` vẫn chạy một lần cho mỗi mẫu đầu vào ở tốc độ 48 kHz.

**Lưu ý về decimation:** giảm mẫu theo hệ số 2 thường cần lọc thông thấp chống aliasing trước khi bỏ bớt mẫu. Trong ví dụ minh họa, có thể dùng bộ lọc trung bình hai mẫu như một bộ lọc thông thấp rất đơn giản; nó không đủ cho mọi ứng dụng âm thanh chất lượng cao. Hệ thống thực tế cần thiết kế FIR/IIR theo dải thông, dải chắn, độ suy hao và yêu cầu pha.

## 4. Tính repetition vector bằng phương trình cân bằng

Repetition vector cho biết số firing của từng actor trong một chu kỳ mà lượng token trên mọi cạnh trở về mức ban đầu. Với cạnh \(e:u\rightarrow v\):

\[
q_u p_e=q_v c_e,
\]

trong đó \(p_e\) là số token producer tạo ra mỗi firing, \(c_e\) là số token consumer lấy đi mỗi firing, còn \(q_u,q_v\) là số firing của hai actor trong chu kỳ.

Đặt các biến:

\[
q_S,q_D,q_F,q_H,q_L,q_J
\]

tương ứng với `Source`, `Splitter`, `Filter`, `PairFeature`, `Decimator` và `Join`.

Từ từng cạnh:

| Cạnh | Phương trình cân bằng | Suy ra |
|---|---|---|
| `e0: Source → Splitter` | \(q_S\cdot1=q_D\cdot1\) | \(q_S=q_D\) |
| `e1: Splitter → Filter` | \(q_D\cdot1=q_F\cdot1\) | \(q_D=q_F\) |
| `e2: Splitter → Decimator` | \(q_D\cdot1=q_L\cdot2\) | \(q_D=2q_L\) |
| `e3: Filter → PairFeature` | \(q_F\cdot1=q_H\cdot2\) | \(q_F=2q_H\) |
| `e4: PairFeature → Join` | \(q_H\cdot1=q_J\cdot1\) | \(q_H=q_J\) |
| `e5: Decimator → Join` | \(q_L\cdot1=q_J\cdot1\) | \(q_L=q_J\) |

Chọn nghiệm nguyên dương nhỏ nhất bằng cách đặt \(q_J=1\). Khi đó:

\[
q_H=1,\qquad q_L=1,
\]

\[
q_F=2,\qquad q_D=2,\qquad q_S=2.
\]

Vì vậy repetition vector theo thứ tự `(Source, Splitter, Filter, PairFeature, Decimator, Join)` là:

\[
\boxed{q=(2,2,2,1,1,1)}.
\]

Diễn giải: để tạo một token đầu ra ở `Join`, mạng cần hai mẫu nguồn; `Source`, `Splitter` và `Filter` mỗi actor chạy hai lần, còn `PairFeature`, `Decimator` và `Join` mỗi actor chạy một lần.

### 4.1. Kiểm tra tốc độ ở đơn vị mẫu/giây

Nếu `Source` phát 48.000 token/giây và mỗi firing của nó phát một token, thì `Source` chạy 48.000 firing/giây. Theo repetition vector, cứ hai firing của `Source` thì `Join` tạo một token. Tốc độ đầu ra là:

\[
f_{out}=\frac{48.000}{2}=24.000\text{ token/giây}.
\]

Nhánh `Filter` xử lý 48.000 mẫu/giây, trong khi `PairFeature`, `Decimator` và `Join` chạy 24.000 firing/giây. Đây là **tỷ lệ tốc độ dữ liệu**, không phải thời gian thực thi của từng actor. Để đáp ứng deadline âm thanh, còn phải đo thời gian xử lý, độ trễ, scheduling overhead và khả năng chạy song song.

## 5. Lập lịch firing cho một chu kỳ

Có repetition vector chưa có nghĩa là mọi thứ tự firing đều hợp lệ. Mỗi actor chỉ được chạy khi các cạnh đầu vào có đủ token theo consumption rate.

Một lịch hợp lệ cho mạng trên là:

```text
Source,
Splitter,
Filter,
Source,
Splitter,
Filter,
PairFeature,
Decimator,
Join
```

Kiểm tra lần lượt:

1. `Source` phát mẫu thứ nhất lên `e0`.
2. `Splitter` lấy mẫu đó và phát một token lên `e1`, một token lên `e2`.
3. `Filter` lấy token từ `e1` và phát token đã lọc lên `e3`.
4. `Source` phát mẫu thứ hai; `Splitter` phân phối mẫu đó sang hai nhánh.
5. `Filter` xử lý mẫu thứ hai.
6. `PairFeature` đã có hai token trên `e3`, nên được phép chạy và phát một đặc trưng lên `e4`.
7. `Decimator` đã có hai token trên `e2`, nên được phép chạy và phát một mẫu lên `e5`.
8. `Join` đã có một token trên mỗi cạnh `e4` và `e5`, nên phát một token đầu ra.

Sau chu kỳ, tất cả các cạnh trung gian trở về 0 token. Số lần chạy của từng actor đúng với repetition vector `(2,2,2,1,1,1)`.

### 5.1. Theo dõi occupancy của từng cạnh

Gọi `B(e)` là số token tồn trong cạnh sau mỗi firing. Bảng sau cho biết các cạnh chính trong lịch đã chọn:

| Bước | Actor vừa fire | `e0` | `e1` | `e2` | `e3` | `e4` | `e5` |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | Ban đầu | 0 | 0 | 0 | 0 | 0 | 0 |
| 1 | Source | 1 | 0 | 0 | 0 | 0 | 0 |
| 2 | Splitter | 0 | 1 | 1 | 0 | 0 | 0 |
| 3 | Filter | 0 | 0 | 1 | 1 | 0 | 0 |
| 4 | Source | 1 | 0 | 1 | 1 | 0 | 0 |
| 5 | Splitter | 0 | 1 | 2 | 1 | 0 | 0 |
| 6 | Filter | 0 | 0 | 2 | 2 | 0 | 0 |
| 7 | PairFeature | 0 | 0 | 2 | 0 | 1 | 0 |
| 8 | Decimator | 0 | 0 | 0 | 0 | 1 | 1 |
| 9 | Join | 0 | 0 | 0 | 0 | 0 | 0 |

Mức token cực đại của lịch này:

| Cạnh | Occupancy tối đa | Dung lượng tối thiểu cho lịch này |
|---|---:|---:|
| `e0` | 1 | 1 |
| `e1` | 1 | 1 |
| `e2` | 2 | 2 |
| `e3` | 2 | 2 |
| `e4` | 1 | 1 |
| `e5` | 1 | 1 |

Các con số là số token, chưa tính dung lượng byte, metadata, object overhead hoặc token đang nằm trong worker. Đây là dung lượng cần cho **lịch tuần hoàn cụ thể**; lịch khác hoặc thực thi song song có thể cần buffer lớn hơn.

## 6. Vì sao hai nhánh ghép đúng cùng một cặp mẫu?

`Splitter` phát từng mẫu theo cùng thứ tự lên `e1` và `e2`. `Filter` giữ quan hệ một-một: mẫu thứ `n` ở nhánh nhanh vẫn tương ứng với mẫu thứ `n` của nguồn. `PairFeature` lấy hai mẫu liên tiếp đã lọc, còn `Decimator` lấy hai mẫu liên tiếp ở nhánh chậm. Vì cả hai nhánh đều bắt đầu từ cùng một token đầu tiên và tiêu thụ đúng hai token mỗi firing, firing thứ nhất của chúng cùng đại diện cho cặp `(x[0], x[1])`, firing thứ hai cùng đại diện cho `(x[2], x[3])`, v.v.

Điều này phụ thuộc vào **cùng điểm bắt đầu và cùng ranh giới khối**. Nếu một nhánh bỏ token, khởi động muộn với offset khác hoặc xử lý song song rồi phát kết quả sai thứ tự, việc ghép theo vị trí có thể sai dù phương trình rate vẫn cân bằng. Trong hệ thống thực tế, có thể gắn `blockId` hoặc sequence number vào token:

```text
FastFeature(blockId=0, value=...)
DecimatedSample(blockId=0, value=...)
```

`Join` xác nhận hai token có cùng `blockId` trước khi kết hợp. SDF quy định số lượng token mỗi firing; định danh khối giúp bảo toàn **ngữ nghĩa tương quan** khi có nhiều worker hoặc đường truyền có độ trễ khác nhau.

### 6.1. Ví dụ giá trị của một chu kỳ

Giả sử hai mẫu nguồn đầu tiên là:

\[
x[0]=0.2,\qquad x[1]=0.6.
\]

Để minh họa, actor `Filter` nhân mỗi mẫu với hệ số `0.8`:

\[
y[0]=0.16,\qquad y[1]=0.48.
\]

`PairFeature` tính trung bình hai mẫu đã lọc:

\[
feature_0=\frac{0.16+0.48}{2}=0.32.
\]

`Decimator` dùng bộ lọc trung bình hai mẫu đơn giản:

\[
z[0]=\frac{0.2+0.6}{2}=0.4.
\]

`Join` phát bản ghi:

```text
JoinedBlock(blockId=0, feature=0.32, decimatedSample=0.40)
```

Ví dụ số này chỉ minh họa việc hai nhánh xử lý cùng khối. Hệ số lọc và phép tính đặc trưng trong ứng dụng thực tế phải xuất phát từ yêu cầu tín hiệu, không chọn tùy ý như ví dụ.

## 7. Hiện thực lịch bằng Java 17

Đoạn mã sau mô phỏng một chu kỳ firing theo đúng lịch ở trên. Mỗi `Deque` là một cạnh FIFO. Các hàm actor kiểm tra đủ token trước khi đọc; chương trình chạy tuần tự để minh họa ngữ nghĩa, chưa phải một runtime song song hoàn chỉnh.

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class MultiRateSdfDemo {
    record JoinedBlock(int blockId, double feature, double decimatedSample) {}

    static void split(Deque<Double> input,
                      Deque<Double> fast,
                      Deque<Double> slow) {
        require(input, 1, "Splitter");
        double sample = input.removeFirst();
        fast.addLast(sample);
        slow.addLast(sample);
    }

    static void filterOne(Deque<Double> input, Deque<Double> output) {
        require(input, 1, "Filter");
        output.addLast(input.removeFirst() * 0.8);
    }

    static void pairFeature(Deque<Double> input, Deque<Double> output) {
        require(input, 2, "PairFeature");
        double first = input.removeFirst();
        double second = input.removeFirst();
        output.addLast((first + second) / 2.0);
    }

    static void decimatePair(Deque<Double> input, Deque<Double> output) {
        require(input, 2, "Decimator");
        double first = input.removeFirst();
        double second = input.removeFirst();
        // Bộ lọc trung bình 2 mẫu đơn giản, sau đó giảm hệ số 2.
        output.addLast((first + second) / 2.0);
    }

    static void join(Deque<Double> featureInput,
                     Deque<Double> decimatedInput,
                     Deque<JoinedBlock> output,
                     int blockId) {
        require(featureInput, 1, "Join feature input");
        require(decimatedInput, 1, "Join decimator input");
        output.addLast(new JoinedBlock(
                blockId, featureInput.removeFirst(), decimatedInput.removeFirst()));
    }

    static void require(Deque<?> queue, int count, String actor) {
        if (queue.size() < count) {
            throw new IllegalStateException(actor + " is not enabled");
        }
    }

    public static void main(String[] args) {
        Deque<Double> e0 = new ArrayDeque<>();
        Deque<Double> e1 = new ArrayDeque<>();
        Deque<Double> e2 = new ArrayDeque<>();
        Deque<Double> e3 = new ArrayDeque<>();
        Deque<Double> e4 = new ArrayDeque<>();
        Deque<Double> e5 = new ArrayDeque<>();
        Deque<JoinedBlock> output = new ArrayDeque<>();

        // Firing 1-3: Source, Splitter, Filter.
        e0.addLast(0.2);                  // Source produces one token.
        split(e0, e1, e2);               // Splitter consumes 1, produces 1 + 1.
        filterOne(e1, e3);               // Filter consumes 1, produces 1.

        // Firing 4-6: Source, Splitter, Filter for the second sample.
        e0.addLast(0.6);
        split(e0, e1, e2);
        filterOne(e1, e3);

        // Firing 7-9: PairFeature, Decimator, Join.
        pairFeature(e3, e4);             // 2 input tokens -> 1 feature.
        decimatePair(e2, e5);            // 2 input tokens -> 1 low-rate sample.
        join(e4, e5, output, 0);         // 1 + 1 -> 1 joined block.

        System.out.println(output.removeFirst());
        // JoinedBlock[blockId=0, feature=0.32, decimatedSample=0.4]

        if (!e0.isEmpty() || !e1.isEmpty() || !e2.isEmpty()
                || !e3.isEmpty() || !e4.isEmpty() || !e5.isEmpty()) {
            throw new IllegalStateException("Cycle did not restore empty channels");
        }
    }
}
```

Lưu thành `MultiRateSdfDemo.java`, sau đó biên dịch và chạy bằng JDK 17 trở lên:

```bash
javac MultiRateSdfDemo.java
java MultiRateSdfDemo
```

Trong ví dụ:

- `e0` đến `e5` tương ứng với sáu cạnh trong đồ thị.
- `require(queue, n, actor)` kiểm tra điều kiện firing trước khi actor lấy token.
- `split` thực hiện broadcast một mẫu sang hai kênh riêng.
- `pairFeature` và `decimatePair` đều tiêu thụ hai token rồi tạo một token.
- Cuối chu kỳ, mọi kênh trung gian rỗng; output có đúng một `JoinedBlock`.

`ArrayDeque` là hàng đợi động theo cách cấp phát của Java, không phải kênh vô hạn về mặt toán học và cũng không an toàn cho nhiều thread dùng chung. Đoạn mã chạy tuần tự để kiểm tra lịch. Một runtime đa luồng cần cơ chế đồng bộ hoặc queue phù hợp, đồng thời phải giữ thứ tự FIFO và bảo vệ thao tác kiểm tra–lấy token khỏi race condition.

## 8. Buffer và chọn lịch trong mạng nhiều tốc độ

Repetition vector chỉ xác định số firing trong một chu kỳ. Nhiều lịch có thể cùng thỏa vector nhưng cần dung lượng buffer khác nhau. Trong ví dụ, lịch `Source, Splitter, Filter` được lặp hai lần trước khi chạy các actor giảm tốc. Vì vậy:

- `e2` tích lũy 2 mẫu trước khi `Decimator` chạy.
- `e3` tích lũy 2 mẫu đã lọc trước khi `PairFeature` chạy.
- `e4` và `e5` mỗi cạnh chỉ cần giữ 1 token chờ `Join`.

Nếu chạy `Source` và `Splitter` hai lần liên tiếp trước khi chạy `Filter`, cạnh `e1` có thể chứa 2 token. Nếu chạy `Filter` ngay sau mỗi `Splitter`, mức tồn tối đa trên `e1` chỉ là 1. Lịch do đó ảnh hưởng dung lượng buffer, dù repetition vector không đổi.

### 8.1. Dung lượng theo tiền tố lịch

Với cạnh `e` ban đầu có \(d_e\) token, sau một tiền tố lịch:

\[
B_e=d_e+N_u p_e-N_v c_e,
\]

trong đó \(N_u,N_v\) là số firing đã thực hiện của producer và consumer. Lịch hợp lệ phải đảm bảo trước mỗi firing, mọi cạnh đầu vào của actor đều có đủ token; số token không bao giờ âm. Dung lượng buffer cho lịch là giá trị lớn nhất của \(B_e\) trên mọi tiền tố.

Khi nhiều actor chạy song song, việc một actor đã lấy token khỏi queue nhưng còn đang xử lý có thể tạo ra **token đang in-flight**. Một hệ thống đo buffer chỉ theo queue depth có thể bỏ sót phần dữ liệu này; khi tính bộ nhớ thực, cần cộng thêm dữ liệu trong worker, network buffer và bản sao tạm.

## 9. Ý nghĩa với thông lượng và thời gian thực

Với đầu vào 48 kHz và repetition vector `(2,2,2,1,1,1)`, mỗi chu kỳ xử lý hai mẫu nguồn và tạo một kết quả ghép. Nếu chu kỳ đầu vào diễn ra đều đặn, tốc độ kết quả là 24 kHz. Tuy nhiên, SDF không tự đảm bảo hệ thống đạt được tốc độ đó trên CPU/GPU.

Để đáp ứng yêu cầu thời gian thực, cần xem:

- **Throughput:** số chu kỳ mạng hoàn tất mỗi giây.
- **Latency:** thời gian từ lúc mẫu đầu tiên của một khối đến lúc kết quả ghép được phát.
- **Execution time:** thời gian mỗi actor cần cho một firing.
- **Scheduling overhead:** chi phí điều phối, đồng bộ và chuyển dữ liệu.
- **Buffering:** dung lượng cần thiết để hấp thụ chênh lệch thời gian giữa nhánh nhanh và nhánh chậm.
- **Deadline:** thời hạn tối đa để xử lý xong một khối tín hiệu.

Ví dụ, 48 kHz nghĩa là một mẫu mới trung bình mỗi khoảng 20,83 microsecond; một kết quả 24 kHz tương ứng một khối hai mẫu mỗi khoảng 41,67 microsecond. Đây là chu kỳ đến của dữ liệu, không phải latency cho phép của từng actor. Pipeline có thể có latency nhiều chu kỳ nhưng vẫn duy trì throughput 24 kHz nếu được pipeline hóa; ngược lại, latency thấp không đảm bảo throughput đủ cao.

## 10. Khi nào mạng không còn là SDF thuần?

SDF yêu cầu số token tiêu thụ và sản xuất mỗi firing cố định, không phụ thuộc giá trị token. Một số tình huống làm giả thiết này không còn đúng:

| Tình huống | Vì sao vi phạm SDF thuần? | Hướng xử lý |
|---|---|---|
| Bộ lọc loại bỏ mẫu theo ngưỡng | Có thể phát 0 hoặc 1 token tùy mẫu | Phát token điều khiển `Keep/Drop` cố định hoặc dùng dataflow động |
| Codec tạo số byte biến đổi | Số token đầu ra phụ thuộc nội dung | Dùng actor đóng khung có output rate phù hợp hoặc mô hình động |
| Nhánh chỉ chạy khi phát hiện sự kiện | Số firing ở nhánh phụ thuộc dữ liệu | Mô hình điều khiển/token đánh dấu hoặc dynamic dataflow |
| Tốc độ thay đổi theo pha đã biết | Mỗi firing không có cùng rate nhưng mẫu rate lặp cố định | Cân nhắc Cyclo-Static Dataflow (CSDF) |
| Nguồn có thể ngừng hoặc phát burst không giới hạn | Lượng token theo thời gian không được bảo đảm bởi một chu kỳ cố định | Định nghĩa source contract, buffer và điều tiết tốc độ |

Một actor `Decimator` vẫn có thể là SDF nếu luôn đọc 2 token và phát 1 token, ngay cả khi giá trị đầu ra thay đổi theo mẫu. Nếu actor chỉ phát khi biên độ vượt ngưỡng, output rate trở thành phụ thuộc dữ liệu; cần biểu diễn kết quả `Detected/NotDetected` thành một token cố định hoặc chuyển sang mô hình động.

## 11. Kiểm thử mạng xử lý tín hiệu nhiều tốc độ

Khi kiểm thử, cần xác nhận cả **cân bằng token** và **ý nghĩa tín hiệu**:

1. Kiểm tra production/consumption rate trên mọi cạnh đúng như hợp đồng.
2. Tính repetition vector và xác nhận lịch chạy đúng số lần firing.
3. Theo dõi token occupancy sau từng firing; không actor nào chạy khi thiếu token.
4. Xác nhận cuối chu kỳ lượng token trên cạnh trở về marking ban đầu.
5. Kiểm tra hai nhánh giữ cùng `blockId` hoặc cùng ranh giới mẫu.
6. Dùng tín hiệu kiểm thử như hằng số, xung đơn, sóng sin và nhiễu để kiểm tra phép lọc/giảm mẫu.
7. Kiểm tra aliasing, đáp tuyến tần số và độ méo của bộ lọc giảm mẫu theo yêu cầu thực tế.
8. Đo throughput, latency, buffer peak và hành vi khi một actor chạy chậm.

Với bộ giảm mẫu, một tín hiệu sin có tần số cao hơn giới hạn Nyquist của tần số đầu ra có thể bị alias nếu bộ lọc chống alias không đủ tốt. Với đầu vào 48 kHz và giảm mẫu 2:1, tần số lấy mẫu mới là 24 kHz, nên dải tần có thể biểu diễn tối đa theo Nyquist là dưới 12 kHz. Bộ lọc chống alias phải suy giảm các thành phần không mong muốn trước khi giảm mẫu.

## 12. Bài tập tự thực hành

**Bài 1 — Tính repetition vector.** Một nguồn tạo 1 token mỗi firing. Splitter đọc 1 và phát 1 token sang nhánh A, 1 token sang nhánh B. Actor A đọc 1, phát 1; actor A2 đọc 3 token từ A và phát 1. Actor B đọc 3 token từ B và phát 1. Join đọc 1 token từ A2 và 1 token từ B, phát 1. Hãy tìm repetition vector tối thiểu cho `(Source, Splitter, A, A2, B, Join)`.

**Bài 2 — Tìm lịch hợp lệ.** Với mạng chính trong bài, giải thích vì sao `PairFeature` chưa thể fire sau khi chỉ có một mẫu đã lọc. Hãy đưa ra một lịch firing khác vẫn hợp lệ và xác định buffer tối đa trên `e1` và `e3`.

**Bài 3 — Tính tốc độ đầu ra.** Nguồn phát 96 kHz, nhánh giảm mẫu có rate 2:1, sau đó join một token từ nhánh giảm mẫu với một token đặc trưng cho mỗi hai mẫu đầu vào. Tốc độ output của join là bao nhiêu? `Filter` 1:1 chạy ở tốc độ nào?

**Bài 4 — Kiểm tra giả thiết.** Một actor nhận một mẫu và chỉ phát token nếu biên độ lớn hơn 0,5. Actor này có phải SDF thuần không? Nêu một cách biểu diễn để giữ số token đầu ra cố định.

**Bài 5 — Buffer và thời gian thực.** Trong mạng chính, `e2` cần tối thiểu bao nhiêu slot theo lịch đã trình bày? Nếu consumer `Decimator` bị chậm thêm 10 ms trong khi producer vẫn phát 48 kHz, backlog có thể tăng bao nhiêu token trong khoảng đó (bỏ qua việc các actor khác bị chặn)?

### Gợi ý đáp án

- **Bài 1:** Các phương trình: `qSource=qSplitter`, `qSplitter=qA`, `qA=3qA2`, `qSplitter=3qB`, `qA2=qJoin`, `qB=qJoin`. Chọn `qJoin=1` cho nghiệm `(3,3,3,1,1,1)`.
- **Bài 2:** `PairFeature` tiêu thụ 2 token mỗi firing nên cần đủ hai mẫu. Một lịch khác là `Source, Source, Splitter, Splitter, Filter, Filter, PairFeature, Decimator, Join`; lịch này hợp lệ nhưng `e0` cần 2 slot, `e1` cần 2 slot và `e3` cần 2 slot.
- **Bài 3:** Output join là 48 kHz vì 96 kHz chia 2; `Filter` 1:1 vẫn chạy 96 kHz.
- **Bài 4:** Không phải SDF thuần vì output rate phụ thuộc giá trị. Có thể luôn phát token `DetectionResult` chứa `detected=true/false`, giữ production rate bằng 1.
- **Bài 5:** Theo lịch đã nêu, `e2` cần 2 slot. Trong 10 ms, nguồn 48 kHz phát 480 mẫu; nếu decimator không tiêu thụ và các mẫu đều đến được cạnh `e2`, backlog tăng tối đa 480 token trên nhánh này. Trong mạng thực, splitter/nguồn có thể bị chặn hoặc các buffer khác đầy trước đó, nên cần xem toàn bộ topology.

## 13. Tổng kết

Ví dụ mạng xử lý tín hiệu nhiều tốc độ cho thấy SDF có thể mô tả một nhánh xử lý từng mẫu ở 48 kHz và hai nhánh gom/giảm mẫu theo tỷ lệ 2:1 để tạo kết quả ở 24 kHz. Từ production/consumption rate trên từng cạnh, ta lập phương trình cân bằng, tìm repetition vector `(2,2,2,1,1,1)` và xây dựng lịch firing không vi phạm điều kiện token.

Khi thiết kế mạng SDF trong **DATAFLOW_PROGRAMMING**, hãy xác định rõ một firing đọc và ghi bao nhiêu token, giữ ranh giới khối giữa các nhánh, tính buffer theo lịch cụ thể và kiểm tra thời gian thực bằng cả throughput lẫn latency. Nếu số token thay đổi theo nội dung tín hiệu hoặc nhánh chạy phụ thuộc dữ liệu, cần dùng cách biểu diễn phù hợp như token điều khiển, CSDF hoặc dataflow động.
