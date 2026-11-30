# Tái hiện tranh chấp dữ liệu và đánh giá một cách đồng bộ

Một cửa hàng trực tuyến còn **một** sản phẩm. Hai khách hàng cùng nhấn nút đặt hàng. Nếu cả hai yêu cầu đều đọc được “còn 1”, rồi cùng xác nhận đặt hàng, hệ thống có thể ghi nhận hai đơn cho cùng một sản phẩm. Từng yêu cầu có vẻ chạy đúng, nhưng **kết quả chung vi phạm quy tắc nghiệp vụ**.

Vấn đề tương tự xuất hiện khi hai luồng tăng một bộ đếm, hai nhân viên cập nhật một hồ sơ, nhiều tiến trình sử dụng chung tệp, hoặc các dịch vụ cùng ghi vào cơ sở dữ liệu. Đây là bài thực hành nền tảng để kết nối tư duy tính toán, trạng thái dữ liệu, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp với cách chương trình vận hành trên **hệ điều hành, mạng và cơ sở dữ liệu**.

Trong bài này, bạn sẽ chủ động tạo ra một lịch xen kẽ gây lỗi, sửa bằng cơ chế đồng bộ phù hợp và **đánh giá dựa trên điều kiện đúng đắn**. Toàn bộ thí nghiệm sử dụng Python chuẩn và dữ liệu trong bộ nhớ trên máy của chính bạn; không cần truy cập dịch vụ bên ngoài.

## 1. Mục tiêu và kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

1. Giải thích thực thi đồng thời (concurrency), vùng tới hạn (critical section), điều kiện tranh chấp (race condition), cập nhật bị mất (lost update), loại trừ tương hỗ (mutual exclusion) và tính nguyên tử (atomicity).
2. Vẽ được lịch xen kẽ thao tác đọc–tính–ghi dẫn đến kết quả sai dù từng luồng đều thực hiện những câu lệnh hợp lệ.
3. Viết một thí nghiệm nhỏ tái hiện lỗi **có chủ đích và lặp lại được** bằng hai luồng Python và một điểm đồng bộ.
4. Sửa thí nghiệm bằng khóa dùng chung, xác định chính xác phạm vi vùng tới hạn và giải thích vì sao vị trí đặt khóa quan trọng.
5. Thiết kế phép kiểm tra tính đúng dựa trên bất biến (invariant), so sánh với phép đo thời gian và chỉ ra giới hạn của kết quả.
6. Liên hệ việc đồng bộ trong một tiến trình với giao dịch cơ sở dữ liệu, yêu cầu đến từ mạng và các tình huống nhiều tiến trình hoặc nhiều máy chủ.

**Sản phẩm của bài thực hành:** Một đoạn mã có hai phiên bản “chưa bảo vệ” và “có khóa”, một bảng dự đoán–kết quả, một sơ đồ xen kẽ, cùng phần giải thích vì sao biến thể có khóa giữ được bất biến.

## 2. Chuẩn bị môi trường và quy tắc thí nghiệm

Cần có:

- Python 3 và khả năng chạy một tệp chương trình Python trên máy cá nhân.
- Trình soạn thảo văn bản và cửa sổ dòng lệnh.
- Hiểu biến, hàm, điều kiện, phép cộng, từ điển và cách đọc kết quả của câu lệnh assert.

Thư viện **threading** là thành phần chuẩn của Python, không yêu cầu cài thêm thư viện. Bài thực hành không thực hiện kiểm thử tải, không kết nối cơ sở dữ liệu sản xuất, không thay đổi tài khoản hay dữ liệu của người khác.

Tạo một tệp Python mới trong khu vực thực hành của bạn hoặc dùng môi trường chạy Python cá nhân. Đoạn mã đầy đủ ở mục 5 có thể chạy độc lập. Không cần chạy song song các đoạn riêng lẻ để thấy kết quả cốt lõi.

Lưu ý rằng **“đồng thời” không đồng nghĩa “song song”**. Hai tác vụ có thể xen kẽ theo thời gian trên cùng một lõi CPU; chúng cũng có thể chạy thực sự song song trên nhiều lõi. Điều kiện tranh chấp liên quan đến **thứ tự quan sát và cập nhật trạng thái**, không đòi hỏi hai lệnh phải chạy đúng cùng một thời điểm vật lý.

## 3. Xây dựng mô hình: trạng thái, thao tác và bất biến

### 3.1. Phép tăng trông đơn giản

Giả sử có một bộ đếm chung ban đầu bằng 0. Hai luồng A và B, mỗi luồng cần tăng bộ đếm đúng một lần.

Mỗi phép tăng có thể được mô hình hóa bằng ba bước logic:

1. **Đọc:** lấy giá trị hiện tại của bộ đếm.
2. **Tính:** cộng thêm 1 vào giá trị vừa đọc.
3. **Ghi:** lưu kết quả mới trở lại bộ đếm.

Ta biểu diễn:

~~~text
Giá trị ban đầu: count = 0
Luồng A: read(count) → local_A → local_A + 1 → write(count)
Luồng B: read(count) → local_B → local_B + 1 → write(count)
~~~

Nếu hai phép tăng đều hoàn tất đúng, **bất biến sau thí nghiệm** là:

~~~text
count_cuoi = count_dau + so_lan_tang_duoc_yeu_cau
           = 0 + 2
           = 2
~~~

Ta có thể viết tổng quát:

\[
 C_{\text{cuối}} = C_{\text{đầu}} + N
\]

với \(N\) là số thao tác tăng hợp lệ đã hoàn tất. Đây là **điều kiện đúng đắn** cần kiểm tra, độc lập với việc chương trình chạy nhanh hay chậm.

Trong bài này, biến chia sẻ là một từ điển Python chứa trường **count**. Mục tiêu dùng từ điển là làm rõ việc các luồng cùng tham chiếu một trạng thái; cách chọn cấu trúc dữ liệu không tự tạo ra phép tăng nguyên tử.

### 3.2. Lịch xen kẽ làm mất một lần cập nhật

Một lịch thực thi có thể xảy ra như sau:

| Thứ tự | Luồng A | Luồng B | Bộ đếm chung |
|---:|---|---|---:|
| 0 | Chưa chạy | Chưa chạy | 0 |
| 1 | Đọc 0 vào biến riêng của A | Chờ | 0 |
| 2 | Chờ | Đọc 0 vào biến riêng của B | 0 |
| 3 | Tính 0 + 1 = 1 | Chờ | 0 |
| 4 | Chờ | Tính 0 + 1 = 1 | 0 |
| 5 | Ghi 1 | Chờ | 1 |
| 6 | Xong | Ghi 1 | **1** |

Hai luồng đều đã “tăng”, nhưng kết quả cuối chỉ là **1 thay vì 2**: lần ghi sau đã ghi đè ảnh hưởng của lần ghi trước. Đây là ví dụ về **lost update**.

~~~mermaid
sequenceDiagram
    participant A as Luồng A
    participant C as Count chung
    participant B as Luồng B
    A->>C: Đọc count = 0
    C-->>A: 0
    B->>C: Đọc count = 0
    C-->>B: 0
    A->>C: Ghi count = 1
    B->>C: Ghi count = 1
    Note over A,B: Hai lần tăng hoàn tất, count chỉ bằng 1
~~~

Nếu A thực hiện trọn vẹn đọc–tính–ghi trước khi B bắt đầu đọc, kết quả sẽ bằng 2. Như vậy, đầu vào và số lần yêu cầu giống nhau nhưng **kết quả phụ thuộc lịch xen kẽ** của các tác vụ.

### 3.3. Tranh chấp dữ liệu khác gì sai số tính toán?

Ở ví dụ trên, phép tính **0 + 1** của mỗi luồng hoàn toàn đúng. Sai lầm là đọc và ghi dựa trên một trạng thái đã bị luồng khác thay đổi trước khi thao tác của mình kết thúc.

- **Race condition (điều kiện tranh chấp):** Kết quả hoặc hành vi phụ thuộc vào thứ tự/timing tương đối của các hoạt động đồng thời, theo cách có thể gây sai.
- **Data race (tranh chấp truy cập dữ liệu):** Trong cách dùng phổ biến của lập trình song song, nhiều luồng truy cập cùng vùng nhớ mà thiếu quan hệ đồng bộ cần thiết và có ít nhất một truy cập ghi. Chi tiết định nghĩa và hậu quả phụ thuộc mô hình bộ nhớ của ngôn ngữ.
- **Lost update (cập nhật bị mất):** Một thay đổi mới ghi đè thay đổi khác vì cùng dựa trên giá trị trước đó; đây là một hậu quả có thể quan sát.

Không phải mọi race condition đều là data race trên cùng vùng nhớ; trong cơ sở dữ liệu hoặc hệ thống phân tán có thể xuất hiện tranh chấp ở mức giao dịch và thông điệp. Bài thực hành gọi chung là **tranh chấp dữ liệu** để tập trung vào hiện tượng cập nhật sai do các hoạt động đồng thời.

## 4. Vì sao chạy thử một lần thường không đủ?

Nếu chỉ tạo hai luồng rồi cho cả hai chạy đoạn:

~~~python
old = state["count"]
state["count"] = old + 1
~~~

bạn **có thể** thấy kết quả 2 vì hệ điều hành lập lịch sao cho các thao tác không xen kẽ theo cách gây lỗi. Việc chạy đúng 10 lần liên tiếp vẫn chưa chứng minh đoạn mã an toàn khi có nhiều luồng.

Một phép thử tốt cần điều khiển được **điểm xen kẽ** để tái hiện trường hợp quan trọng, thay vì hy vọng bộ lập lịch tình cờ tạo ra lỗi. Python cung cấp **threading.Barrier** để buộc cả hai luồng hoàn thành bước đọc trước khi bất kỳ luồng nào tiếp tục ghi.

Barrier là một cơ chế đồng bộ tại điểm hẹn, nhưng **đồng bộ để tạo lịch lỗi** không đồng nghĩa bảo vệ trạng thái chung. Trong phép thử đầu tiên, Barrier sẽ được đặt **giữa bước đọc và bước ghi**, khiến hai luồng cùng dùng giá trị cũ.

## 5. Thực hành A — Tái hiện lỗi có thể dự đoán

Đây là chương trình đầy đủ, sử dụng hai luồng và một bộ đếm trong bộ nhớ. Chạy chương trình bằng Python 3; không cần truy cập mạng hoặc dịch vụ khác.

~~~python
from threading import Barrier, Lock, Thread


def run_two_threads(job):
    threads = [Thread(target=job) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


def reproduce_lost_update():
    state = {"count": 0}
    after_read = Barrier(2)

    def increment():
        # Mỗi luồng đều đọc giá trị cũ trước điểm hẹn.
        old = state["count"]
        after_read.wait()
        # Sau điểm hẹn, cả hai cùng ghi old + 1.
        state["count"] = old + 1

    run_two_threads(increment)
    return state["count"]


def increment_with_lock():
    state = {"count": 0}
    start_together = Barrier(2)
    mutex = Lock()

    def increment():
        # Điểm hẹn ở NGOÀI vùng giữ khóa.
        start_together.wait()
        with mutex:
            old = state["count"]
            state["count"] = old + 1

    run_two_threads(increment)
    return state["count"]


unsafe_result = reproduce_lost_update()
safe_result = increment_with_lock()

print("Không bảo vệ:", unsafe_result)
print("Có khóa:", safe_result)

assert unsafe_result == 1
assert safe_result == 2
print("Các kiểm tra theo bất biến đã hoàn tất.")
~~~

Với cách đặt Barrier và giả định các luồng chạy bình thường đến cuối hàm, kết quả dự kiến là:

~~~text
Không bảo vệ: 1
Có khóa: 2
Các kiểm tra theo bất biến đã hoàn tất.
~~~

**Tại sao kết quả đầu tiên được tái hiện có chủ đích?** Cả A và B đều đọc trạng thái có giá trị 0, sau đó phải chờ nhau tại Barrier. Khi cả hai đi qua điểm hẹn, mỗi luồng đều giữ biến riêng **old = 0**; thứ tự ghi nào cũng dẫn đến giá trị cuối bằng 1. Đó là lịch xen kẽ được dựng có kiểm soát, không cần gọi sleep để “canh” bộ lập lịch.

**Tại sao kết quả thứ hai bằng 2?** Hai luồng cùng đến điểm hẹn, nhưng mỗi lần chỉ một luồng được vào vùng có khóa. Luồng vào trước đọc 0 và ghi 1 trước khi thả khóa; luồng vào sau chỉ có thể đọc **sau đó**, nên đọc 1 và ghi 2.

**Phân biệt hai vai trò:** Barrier phối hợp thời điểm giữa các luồng để phục vụ thí nghiệm; Lock loại trừ các luồng cùng thực hiện thao tác đọc–tính–ghi trên trạng thái chung.

### 5.1. Phân tích chương trình theo từng lệnh

| Thành phần | Tác dụng | Điều cần ghi nhớ |
|---|---|---|
| state = {"count": 0} | Tạo trạng thái dùng chung | Các luồng giữ tham chiếu đến cùng từ điển |
| Thread(target=job) | Tạo một luồng thực hiện hàm job | Lịch chạy thực tế do hệ điều hành và runtime quyết định |
| start() | Khởi động luồng | Không đồng nghĩa luồng chạy xong ngay |
| join() | Đợi luồng kết thúc | Chỉ chờ hoàn tất; **không tự bảo vệ** thao tác cập nhật |
| Barrier(2) | Đợi đủ hai luồng trước khi đi tiếp | Dùng để tạo mốc thời gian chung trong thí nghiệm |
| Lock() | Tạo khóa loại trừ tương hỗ | Cần cho tất cả thao tác cùng bảo vệ một trạng thái |
| with mutex | Giữ khóa khi vào và thả khi rời khối | Đặt đủ chuỗi đọc–tính–ghi bên trong |
| assert | Kiểm tra điều kiện mong đợi | Một lần chạy đạt không chứng minh toàn hệ thống an toàn |

### 5.2. Một lỗi đặt khóa thường gặp

Đoạn mã sau có khóa, nhưng **vẫn không bảo đảm** phép tăng là nguyên tử:

~~~python
# Ví dụ sai về phạm vi khóa: chỉ để minh họa.
with mutex:
    old = state["count"]

# Luồng khác có thể sửa state trong khoảng trống này.
with mutex:
    state["count"] = old + 1
~~~

Hai đoạn **with mutex** riêng lẻ không bảo vệ được thao tác tổng hợp. Giữa hai đoạn, luồng khác vẫn có thể đọc và cập nhật bộ đếm. Vì vậy, vùng tới hạn phải chứa **đầy đủ các bước phụ thuộc vào cùng trạng thái**:

~~~python
with mutex:
    old = state["count"]
    state["count"] = old + 1
~~~

Ngoài ra, dùng một đối tượng khóa riêng cho mỗi luồng cũng không đủ: các luồng phải dùng **cùng cơ chế phối hợp** để bảo vệ tài nguyên chung.

### 5.3. Vì sao Barrier phải ở ngoài Lock?

Nếu luồng A giữ mutex rồi chờ tại Barrier(2), luồng B có thể không bao giờ tới được Barrier vì nó đang chờ chính mutex đó. A chờ B, B chờ A: chương trình bị kẹt.

~~~text
Không nên:
  lấy Lock → vào Barrier(2) → chờ luồng còn lại

Trong thí nghiệm này:
  vào Barrier(2) → lấy Lock → đọc–tính–ghi → thả Lock
~~~

Đây là minh họa của **deadlock** (bế tắc). Khi thiết kế đồng bộ, ngoài điều kiện đúng đắn còn phải quan tâm liệu các tác vụ có khả năng tiến triển và kết thúc hay không.

## 6. Thực hành B — Đánh giá trước và sau khi đồng bộ

### 6.1. Dự đoán rồi mới chạy

Trước khi thực thi đoạn mã, hãy điền cột dự đoán bằng cách suy luận từ lịch xen kẽ và phạm vi khóa.

| Phương án | Giá trị ban đầu | Số yêu cầu tăng | Giá trị đúng cần có | Kết quả dự đoán |
|---|---:|---:|---:|---:|
| A. Đọc rồi hẹn tại Barrier, không có khóa | 0 | 2 | 2 | 1 |
| B. Hẹn trước, khóa toàn bộ đọc–ghi | 0 | 2 | 2 | 2 |

Sau khi chạy, ghi kết quả thực vào bảng riêng. Với phương án A, mục tiêu của thực hành là **chứng minh tình huống gây sai có thể xảy ra**, không phải khẳng định mọi lần tăng không có khóa đều cho kết quả sai. Với phương án B, kết quả đúng trong thí nghiệm chứng minh cơ chế bảo vệ hoạt động đối với **lịch thực thi được thử**.

### 6.2. Tiêu chí đánh giá phải có thứ tự

Đánh giá một cơ chế đồng bộ cần ít nhất bốn khía cạnh:

| Khía cạnh | Câu hỏi | Phương pháp quan sát |
|---|---|---|
| **Đúng đắn (correctness)** | Bất biến count = 2 có được giữ sau hai thao tác? | assert kết quả sau khi join hai luồng |
| **Khả năng tiến triển (liveness)** | Các luồng có kết thúc hay mắc kẹt? | Quan sát chương trình hoàn tất; khi kiểm thử nâng cao có timeout |
| **Hiệu năng (performance)** | Khóa tạo thêm thời gian chờ bao nhiêu? | Đo tổng thời gian ở cùng tải, nhiều lần, sau khi kết quả đúng |
| **Khả năng mở rộng (scalability)** | Khi số luồng và mức tranh chấp tăng, kết quả thay đổi ra sao? | Thử các mức tải trong môi trường được phép và báo phân phối số liệu |

Độ đúng phải được kiểm tra **trước** tốc độ: một chương trình cho kết quả sai nhanh hơn không phải là một phương án thay thế tương đương.

### 6.3. Thí nghiệm nhỏ chưa phải phép đo hiệu năng

Ở chương trình trên, tổng thời gian khởi tạo luồng và đợi Barrier có thể lớn hơn nhiều thời gian thực hiện một phép cộng. Vì vậy không thể dùng hai lần chạy để kết luận “Lock làm chậm chương trình x%”.

Khi đánh giá hiệu năng thực sự, nên:

1. Dùng **cùng loại công việc, cùng số thao tác và cùng điều kiện phần cứng** giữa các phương án.
2. Chỉ so sánh các phương án cùng đáp ứng tiêu chí đúng đắn; trường hợp cho kết quả sai phải được ghi rõ.
3. Khởi động môi trường phù hợp, đo nhiều lần, báo trung vị và độ phân tán thay vì chọn một lần chạy thuận lợi.
4. Tách thời gian chuẩn bị (tạo luồng, tạo dữ liệu) khỏi phần công việc cần đo khi mục tiêu yêu cầu.
5. Thử ở mức tranh chấp thấp và cao; đo thời gian hoàn thành, thông lượng, thời gian chờ và mức dùng tài nguyên khi có thể.
6. Ghi phiên bản runtime, số luồng, kích thước dữ liệu và giới hạn của phép đo.

**Không có kết quả đo thời gian nào được suy ra từ bài này.** Ví dụ đầu chỉ kiểm chứng được một lịch xen kẽ và nguyên tắc loại trừ tương hỗ.

## 7. Đồng bộ hóa bảo vệ điều gì?

### 7.1. Vùng tới hạn và tính nguyên tử

**Vùng tới hạn** là đoạn mã truy cập hoặc cập nhật trạng thái chung cần được điều phối để không xảy ra xen kẽ gây hỏng bất biến. Một chuỗi thao tác được xem như **nguyên tử** đối với các luồng khác khi chúng không thể quan sát trạng thái trung gian không được phép theo mô hình đồng bộ đã chọn.

Trong ví dụ:

~~~text
READ count
COMPUTE count + 1
WRITE count
~~~

Nếu đặt ba bước trong cùng một mutex được mọi luồng tuân thủ, các lần cập nhật sẽ diễn ra theo một thứ tự nhất quán. Thứ tự A trước B hay B trước A đều chấp nhận được vì cùng dẫn đến count = 2.

Nếu một luồng cập nhật bộ đếm mà **không dùng mutex chung**, việc các luồng còn lại sử dụng mutex không đủ bảo đảm kết quả. Đồng bộ phải là quy tắc chung áp dụng cho mọi đường đọc/ghi có thể tạo ra tranh chấp.

### 7.2. Không phải mọi thao tác đọc đều cần cùng loại khóa

Nếu dữ liệu đã được khởi tạo và các luồng chỉ đọc nó, không có truy cập ghi đồng thời, nhu cầu đồng bộ có thể khác. Tuy nhiên, khi dữ liệu có thể thay đổi, cần xét người đọc có được phép thấy trạng thái tạm thời hay không.

Ví dụ, một hồ sơ có hai trường **so_du** và **tong_da_chi** phải thỏa bất biến:

\[
 \text{số dư} + \text{tổng đã chi} = \text{ngân sách ban đầu}.
\]

Nếu một luồng đọc sau khi trường số dư đã giảm nhưng trước khi tổng đã chi tăng, nó có thể thấy một trạng thái vi phạm bất biến. Khi đó, chỉ khóa thao tác ghi từng trường riêng lẻ là chưa đủ; hoạt động đọc cần có cơ chế quan sát ảnh chụp nhất quán hoặc cùng tham gia quy tắc đồng bộ.

### 7.3. Mutual exclusion không giải quyết mọi vấn đề

| Hiện tượng | Mô tả | Câu hỏi phòng tránh |
|---|---|---|
| Lost update | Hai cập nhật cùng dựa vào giá trị cũ; một cập nhật bị mất | Toàn bộ đọc–tính–ghi có nguyên tử không? |
| Deadlock | Các tác vụ chờ tài nguyên do nhau giữ nên không tiến triển | Thứ tự lấy khóa có nhất quán không? Có chờ trong vùng giữ khóa không? |
| Starvation | Một tác vụ liên tục không có cơ hội chạy hoặc lấy tài nguyên | Chính sách lập lịch và mức tranh chấp có gây đói tài nguyên? |
| Contention | Nhiều tác vụ phải chờ cùng tài nguyên | Có thể giảm thời gian giữ khóa hoặc tách tài nguyên không? |
| Race ở kiểm tra–hành động | Điều kiện thay đổi giữa lúc kiểm tra và lúc hành động | Kiểm tra và cập nhật có nằm trong cùng giao dịch/vùng nguyên tử? |
| Trạng thái quan sát không nhất quán | Người đọc thấy một phần của thay đổi nhiều bước | Đã đồng bộ cả hoạt động đọc và ghi hay có snapshot nhất quán? |

**Mục tiêu không phải khóa càng nhiều càng tốt.** Khóa thiếu phạm vi gây sai; khóa quá rộng làm tăng chờ đợi, cản trở song song và có thể tạo bế tắc. Cần xác định **bất biến**, rồi chọn mức bảo vệ vừa đủ.

## 8. Ví dụ thực tế: giữ chỗ cho lớp học

Một lớp học còn một chỗ trống. Hai yêu cầu đăng ký đến qua mạng gần như cùng lúc. Hệ thống cần giữ bất biến:

\[
 0 \leq \text{chỗ còn lại} \leq \text{tổng số chỗ},
\]

và không thể chấp nhận nhiều đăng ký hơn số chỗ được cấp.

### 8.1. Cách kiểm tra rồi cập nhật thiếu đồng bộ

~~~text
Yêu cầu A: đọc remaining = 1
Yêu cầu B: đọc remaining = 1
Yêu cầu A: nếu remaining > 0 thì chấp nhận
Yêu cầu B: nếu remaining > 0 thì chấp nhận
Yêu cầu A: ghi remaining = 0
Yêu cầu B: ghi remaining = 0
~~~

Bảng **remaining** cuối cùng bằng 0 trông có vẻ hợp lệ, nhưng hệ thống đã trả kết quả “đăng ký thành công” cho **cả hai người**. Chỉ kiểm tra giá trị remaining cuối cùng là chưa đủ; cần đối chiếu cả **số đăng ký được chấp nhận**.

Bất biến cần bao gồm nhiều biến có liên quan:

~~~text
so_dang_ky_duoc_chap_nhan + so_cho_con_lai = tong_so_cho
~~~

Nếu cả hai đăng ký thành công trong khi tổng số chỗ chỉ là 1, bất biến này bị phá vỡ, ngay cả khi số chỗ còn lại không âm.

### 8.2. Giao dịch cơ sở dữ liệu giúp xử lý khác với Lock trong bộ nhớ

Khi nhiều tiến trình hoặc nhiều máy chủ cùng nhận đăng ký, một đối tượng **threading.Lock** bên trong một tiến trình Python không điều phối được tất cả các tiến trình khác. Nơi cần bảo vệ là trạng thái được chia sẻ thực tế, thường nằm trong **cơ sở dữ liệu**.

Một hướng xử lý là cập nhật có điều kiện trong một câu lệnh SQL:

~~~sql
UPDATE classes
SET remaining = remaining - 1
WHERE class_id = :class_id
  AND remaining > 0;
~~~

Ứng dụng kiểm tra số dòng được cập nhật:

- Nếu đúng **1 dòng** được cập nhật, việc giảm số chỗ thành công.
- Nếu **0 dòng** được cập nhật, lớp không tồn tại hoặc không còn chỗ theo điều kiện; cần xử lý thành một kết quả nghiệp vụ phù hợp.

Nếu còn phải tạo bản ghi đăng ký, cả thao tác giảm số chỗ và thao tác ghi đăng ký phải thuộc **cùng giao dịch**, với ràng buộc và mức cô lập phù hợp cho hệ quản trị cơ sở dữ liệu đang dùng. Khi có lỗi, giao dịch cần được hoàn tác để tránh trường hợp đã trừ chỗ nhưng không tạo được đăng ký.

Việc một câu lệnh UPDATE được thực thi theo cơ chế giao dịch của cơ sở dữ liệu không tự bảo đảm **toàn bộ quy trình nhiều bước** nguyên tử. Cần thiết kế ràng buộc duy nhất, xử lý gửi lặp và xác định rõ điểm giao dịch được xem là hoàn tất.

### 8.3. Vì sao mạng làm bài toán phức tạp hơn?

Giả sử người dùng nhấn “đăng ký”, máy chủ đã ghi thành công nhưng phản hồi bị mất trên đường truyền. Trình duyệt gửi yêu cầu lại. Nếu hệ thống coi yêu cầu thứ hai là một đăng ký mới, nó có thể tạo bản ghi trùng hoặc trừ số chỗ lần nữa.

Đây là bài toán **gửi lại yêu cầu và tính lặp an toàn (idempotency)**. Một giải pháp thường dùng là cấp mã định danh duy nhất cho hành động đăng ký và lưu kết quả gắn với mã đó. Khi nhận lại cùng một hành động, máy chủ trả kết quả đã ghi thay vì thực hiện thêm một giao dịch mới. Việc xử lý cần được thiết kế nguyên tử cùng với bản ghi đăng ký để tránh hai yêu cầu cùng vượt qua kiểm tra trùng.

~~~mermaid
flowchart TD
    A["Nhận yêu cầu có mã hành động"] --> B{"Mã đã xử lý?"}
    B -- "Có" --> C["Trả kết quả đã lưu"]
    B -- "Chưa" --> D["Giao dịch: kiểm tra điều kiện và ghi thay đổi"]
    D --> E{"Giao dịch thành công?"}
    E -- "Không" --> F["Hoàn tác và trả trạng thái phù hợp"]
    E -- "Có" --> G["Ghi kết quả gắn với mã hành động"]
    G --> H["Trả kết quả"]
~~~

Sơ đồ biểu diễn logic nghiệp vụ; trong triển khai thật, bước kiểm tra và lưu mã hành động **phải được ràng buộc nguyên tử** với thao tác nghiệp vụ bằng cơ chế phù hợp (ví dụ ràng buộc duy nhất và giao dịch), tránh hai yêu cầu đồng thời đều thấy “chưa xử lý”.

## 9. Các cách đồng bộ thường gặp và khi nào phù hợp

| Cơ chế | Phạm vi điển hình | Điểm mạnh | Rủi ro hoặc giới hạn |
|---|---|---|---|
| **Mutex/Lock** | Các luồng dùng chung bộ nhớ trong một tiến trình | Dễ hiểu, bảo vệ vùng tới hạn rõ ràng | Tranh chấp, bế tắc nếu dùng sai; không tự dùng chung qua nhiều tiến trình |
| **Semaphore** | Giới hạn số tác vụ cùng vào một vùng hoặc dùng một tài nguyên | Hữu ích với số kết nối, số tác vụ đồng thời | Không thay thế quy tắc nguyên tử cho một cập nhật dữ liệu cụ thể |
| **Queue và một tác vụ xử lý** | Nhiều bên gửi công việc đến một nơi xử lý trạng thái | Có thể tuần tự hóa cập nhật và tách nhiệm vụ | Cần xử lý lỗi, hàng đợi tồn đọng, gửi trùng và tính bền vững |
| **Atomic operation** | Phép toán nguyên tử được runtime/phần cứng hỗ trợ | Giảm nhu cầu mutex cho một số thao tác đơn | Không giải quyết quy tắc cần cập nhật nhiều biến nếu không có cơ chế bổ sung |
| **Transaction cơ sở dữ liệu** | Nhiều kết nối cùng cập nhật dữ liệu bền vững | Có atomicity và cơ chế cô lập theo hệ quản trị | Phải chọn ràng buộc, mức cô lập, xử lý deadlock và retry đúng |
| **Optimistic concurrency control** | Đọc phiên bản, chỉ ghi nếu phiên bản chưa đổi | Ít giữ khóa lâu khi tranh chấp hiếm | Khi xung đột phải thử lại hoặc báo người dùng; có nguy cơ lặp nhiều |
| **Khóa phân tán/điều phối** | Nhiều tiến trình hoặc máy chủ | Có thể quản lý độc quyền ở quy mô phân tán | Timeout, mất kết nối, hiệu lực lease và lỗi phân chia mạng; không nên xem là thay thế giao dịch dữ liệu |

**Chọn cơ chế theo tài nguyên chia sẻ thực tế.** Nếu bộ đếm chỉ ở trong một tiến trình, mutex dùng chung có thể đủ. Nếu dữ liệu nằm trong cơ sở dữ liệu nhiều máy chủ truy cập, cần nguyên tử và tính nhất quán tại cơ sở dữ liệu. Nếu hệ thống phân tán qua nhiều nơi lưu trạng thái, phải xác định yêu cầu nhất quán, khả năng chịu lỗi và quy trình phục hồi riêng.

## 10. Đồng bộ hóa có liên hệ gì với các khái niệm nền tảng?

| Mảng kiến thức | Liên hệ với bài thực hành |
|---|---|
| **Tư duy tính toán** | Phân rã cập nhật thành đọc, tính và ghi; xác định điều kiện phải đúng |
| **Biểu diễn thông tin** | Giá trị trong biến chung và bản sao cục bộ có thể khác nhau tại cùng thời điểm |
| **Logic** | Dùng tiền điều kiện, hậu điều kiện, bất biến và khẳng định để kiểm tra tính đúng |
| **Thuật toán** | Hai lịch xen kẽ có thể có cùng các bước nhưng kết quả khác nhau |
| **Cấu trúc dữ liệu** | Từ điển hoặc mảng dùng chung không tự bảo đảm thao tác ghép nhiều bước là nguyên tử |
| **Độ phức tạp** | Chi phí mỗi phép tăng nhỏ, nhưng tranh chấp có thể tuần tự hóa công việc khi tăng số luồng |
| **Hệ điều hành** | Bộ lập lịch chuyển CPU giữa các luồng; mutex và semaphore hỗ trợ điều phối |
| **Mạng máy tính** | Độ trễ, mất phản hồi và gửi lại yêu cầu tạo thêm tình huống đồng thời |
| **Cơ sở dữ liệu** | Giao dịch, khóa bản ghi, kiểm soát phiên bản và ràng buộc bảo vệ trạng thái bền vững |
| **Bài toán thực tế** | Đặt hàng, giữ chỗ, tính số dư, cập nhật hồ sơ và quản lý tồn kho |

### 10.1. GIL trong CPython không làm ví dụ trở nên vô nghĩa

Một số bản triển khai Python phổ biến có **Global Interpreter Lock (GIL)** với cơ chế thực thi riêng, nhưng điều đó **không bảo đảm chuỗi đọc–tính–ghi là nguyên tử ở cấp ứng dụng**. Ngay cả khi một số thao tác đơn lẻ được thực hiện dưới một khóa nội bộ, việc tách thao tác thành nhiều bước vẫn cho phép lịch xen kẽ không mong muốn.

Bài thực hành chủ động đặt **Barrier** sau khi đọc để chỉ ra lỗi logic một cách rõ ràng, không phụ thuộc giả định rằng việc tăng một biến bằng cú pháp cụ thể luôn bị ngắt ở một điểm nhất định. Cơ chế runtime có thể khác nhau theo phiên bản Python và cách triển khai; nguyên tắc bảo vệ bất biến vẫn cần được phân tích ở cấp thuật toán.

### 10.2. Độ phức tạp và thời gian chờ

Một phép đọc–cộng–ghi đơn giản có số bước tính toán giới hạn và thường được mô tả là **O(1)** theo kích thước bộ đếm. Nhưng nếu có \(N\) tác vụ cùng cập nhật **một mutex**, các vùng tới hạn phải lần lượt thực hiện, nên tổng thời gian không nhất thiết giảm khi thêm luồng. Tổng thời gian còn phụ thuộc thời gian chờ khóa, chi phí đổi ngữ cảnh, lịch chạy và công việc ngoài vùng tới hạn.

Giảm tranh chấp có thể cần rút ngắn vùng tới hạn, phân chia trạng thái độc lập, tổng hợp kết quả cục bộ rồi gộp theo quy tắc đúng hoặc sử dụng cấu trúc dữ liệu/cơ chế nguyên tử thích hợp. Các tối ưu này phải được kiểm chứng bằng cùng **bất biến nghiệp vụ**, tránh đánh đổi tính đúng để lấy số liệu tốc độ đẹp.

## 11. Quy trình chẩn đoán khi nghi ngờ tranh chấp

Khi một hệ thống đôi lúc sai nhưng không tái hiện được ngay, có thể đi theo trình tự:

**Bước 1 — Viết bất biến.** Điều gì phải luôn đúng? Ví dụ: “tổng số chỗ đã cấp + số chỗ còn lại = sức chứa” hoặc “mỗi mã hành động chỉ có một hiệu quả nghiệp vụ”.

**Bước 2 — Chỉ ra trạng thái chia sẻ.** Biến, bản ghi, tệp, cache, hàng đợi hay một dịch vụ nào được nhiều tác vụ đọc hoặc ghi?

**Bước 3 — Tách hoạt động thành các bước logic.** Phân tích thao tác kiểm tra–hành động, đọc–sửa–ghi và những bước liên quan nhiều bảng.

**Bước 4 — Liệt kê lịch xen kẽ có thể xảy ra.** Hai thao tác có thể cùng đọc trước khi một thao tác ghi? Có thể nhận thông điệp hai lần? Có thể thấy trạng thái cập nhật dở dang?

**Bước 5 — Tái hiện có kiểm soát.** Dùng dữ liệu giả lập, Barrier, các điểm hẹn hoặc công cụ kiểm thử phù hợp để dựng trường hợp. Tránh coi sleep là bằng chứng chắc chắn.

**Bước 6 — Chọn ranh giới đồng bộ.** Trong một tiến trình có thể dùng mutex; trong cơ sở dữ liệu nhiều kết nối cần giao dịch/ràng buộc; trong hệ thống phân tán phải xử lý gửi lại, mất kết nối và nhiều bản sao trạng thái.

**Bước 7 — Đánh giá lại.** Kiểm tra bất biến, khả năng kết thúc, lỗi gửi lặp và mức chờ. Chỉ sau đó mới đo hiệu năng ở tải phù hợp.

## 12. Một số ngộ nhận phổ biến

### “Chạy đúng 1.000 lần, vậy không có race condition”

Các lần chạy có thể trùng lịch xen kẽ thuận lợi. Kiểm tra ngẫu nhiên giúp tìm lỗi nhưng không thể thay thế lập luận về trạng thái và vùng tới hạn.

### “Đã dùng join() thì không còn tranh chấp”

join() giúp luồng chính đợi các luồng con hoàn tất. Nó không ngăn các luồng con cùng đọc và ghi biến trong lúc chúng đang chạy.

### “Có Lock ở đâu đó là đủ”

Khóa chỉ có tác dụng đối với các đoạn mã cùng tuân thủ **chính khóa đó**. Khóa bao riêng phần đọc hoặc dùng khóa khác nhau cho từng luồng không bảo vệ một thao tác tổng hợp.

### “Thêm sleep sẽ làm thí nghiệm tái hiện chính xác”

sleep có thể thay đổi xác suất một lịch thực thi nhưng không bảo đảm thứ tự tuyệt đối giữa các luồng ở mọi môi trường. Barrier phù hợp hơn để dựng một điểm hẹn xác định trong ví dụ.

### “Dùng Lock trong ứng dụng là đủ bảo vệ cơ sở dữ liệu”

Khi có nhiều tiến trình, máy chủ hoặc kết nối độc lập, khóa trong bộ nhớ của một tiến trình không điều phối được các bên khác. Cần cơ chế ở nơi trạng thái chung thực sự được quản lý.

### “Giảm remaining bằng một câu SQL là đủ cho toàn bộ đăng ký”

Nếu quy trình còn tạo đơn, ghi thanh toán hoặc lưu mã gửi lại, các hành động liên quan phải có cơ chế nhất quán và xử lý lỗi phù hợp. Một phép UPDATE đơn lẻ không giải quyết mọi bất biến xuyên nhiều bước.

### “Đồng bộ là phải bắt mọi tác vụ chạy tuần tự”

Chỉ vùng có thể gây vi phạm bất biến mới cần điều phối thích hợp. Những việc độc lập vẫn có thể thực hiện đồng thời; mục tiêu là tăng tính đúng đắn và giữ hiệu năng hợp lý.

## 13. Bài tập tự luyện

### Bài 1 — Vẽ lịch xen kẽ

Hai luồng cùng tăng count ban đầu bằng 5. Hãy lập một lịch gồm các bước đọc–tính–ghi làm kết quả cuối cùng bằng 6, rồi một lịch khác làm kết quả bằng 7.

*Gợi ý:* Lịch mất cập nhật: A đọc 5, B đọc 5, A ghi 6, B ghi 6. Lịch đúng: A đọc 5, A ghi 6, B đọc 6, B ghi 7. Phần tính toán +1 nằm giữa các bước đọc và ghi tương ứng.

### Bài 2 — Tìm lỗi trong cách đặt khóa

~~~python
def add_one(state, lock):
    with lock:
        old = state["count"]
    state["count"] = old + 1
~~~

**Câu hỏi:** Vì sao hàm vẫn có thể bị mất cập nhật? Hãy viết lại để bảo vệ toàn bộ thao tác.

*Gợi ý:* Đưa cả phép đọc, tính và ghi vào cùng một khối with lock dùng chung.

### Bài 3 — Phân biệt điểm hẹn và loại trừ tương hỗ

Hãy giải thích vì sao chương trình ở mục 5 sử dụng **Barrier** cho cả bản không bảo vệ và có khóa, nhưng chỉ bản có khóa giữ được bất biến. Nếu đặt Barrier(2) bên trong khối with mutex ở cả hai luồng thì có thể xảy ra điều gì?

*Gợi ý:* Barrier chỉ buộc hai luồng đến cùng một mốc; Lock mới ngăn cùng vào vùng tới hạn. Đặt điểm hẹn bên trong khóa có thể gây deadlock vì luồng còn lại không tới được điểm hẹn.

### Bài 4 — Tình huống giữ chỗ

Một phòng có 30 chỗ, đã bán 29 chỗ. Hai yêu cầu đặt chỗ cùng thành công dù cơ sở dữ liệu cho thấy remaining = 0. Hãy nêu một bất biến bị vi phạm, nguyên nhân có thể có và biện pháp sửa ở tầng dữ liệu.

*Gợi ý:* Số đơn được chấp nhận cộng số chỗ còn lại phải bằng 30. Hai yêu cầu có thể cùng đọc remaining = 1 rồi cùng xác nhận. Cân nhắc thao tác giảm có điều kiện trong giao dịch và ràng buộc phù hợp.

### Bài 5 — Trùng yêu cầu vì mất mạng

Máy chủ đã xử lý đăng ký nhưng trình duyệt không nhận được phản hồi, nên gửi lại cùng thao tác. Vì sao chỉ dùng mutex trong một máy chủ vẫn chưa đủ nếu dịch vụ chạy trên nhiều máy chủ? Hãy nêu một thiết kế giảm tác động của yêu cầu lặp.

*Gợi ý:* Dùng mã hành động duy nhất và ràng buộc kiểm tra–ghi kết quả nguyên tử tại tầng dữ liệu chung; khi nhận lại cùng mã, trả kết quả đã xử lý.

### Bài 6 — Phân tích hiệu năng có trách nhiệm

Một nhóm báo rằng bản không dùng khóa chạy nhanh hơn 40% trong bài kiểm thử bộ đếm, nhưng sau cùng giá trị thấp hơn số lần tăng yêu cầu. Có nên coi đó là bằng chứng để bỏ khóa?

*Gợi ý:* Không. Hai phiên bản không cùng đáp ứng điều kiện đúng. Hãy đo lại các phương án bảo đảm bất biến, cùng tải và môi trường, sau đó cân nhắc cách giảm mức tranh chấp.

### Bài 7 — Bảo vệ nhiều trường dữ liệu

Một ví có so_du = 100 và tong_da_chi = 0, tổng luôn phải bằng 100. Một thao tác chi 20 cập nhật lần lượt so_du và tong_da_chi. Hãy mô tả trường hợp người đọc thấy tổng bằng 80 và đề xuất một cách kiểm soát.

*Gợi ý:* Người đọc xen vào sau khi so_du giảm còn 80 nhưng trước khi tong_da_chi tăng thành 20. Dùng cơ chế bảo vệ cả cặp thay đổi và bảo đảm người đọc quan sát trạng thái nhất quán.

### Bài 8 — Mở rộng thí nghiệm

Hãy thiết kế ý tưởng thử với 4 luồng, mỗi luồng tăng một bộ đếm chung đúng 10 lần. Chỉ rõ:

1. Giá trị mong đợi nếu mọi thao tác thành công.
2. Bất biến cần kiểm tra.
3. Cách đặt khóa để bao trọn phép đọc–tính–ghi.
4. Vì sao không thể kết luận chương trình đúng chỉ từ một lần chạy.

*Đáp án định hướng:* Giá trị cuối mong đợi là **40** nếu bắt đầu từ 0. Mọi lần tăng phải sử dụng cùng cơ chế đồng bộ. Cần kiểm tra nhiều lịch xen kẽ, điều kiện lỗi và thuộc tính tiến triển; một lần thử thành công chỉ cho thấy đúng ở lịch đã gặp.

## 14. Checklist hoàn thành thực hành

| Mục | Kiểm tra |
|---|---|
| Mô hình bài toán | Đã mô tả count ban đầu, hai phép tăng và bất biến count cuối = 2 |
| Lịch tranh chấp | Đã vẽ được cách cả hai luồng đọc 0 trước khi ghi |
| Bản lỗi | Đã dùng Barrier sau bước đọc để cho kết quả 1 có chủ đích |
| Bản đồng bộ | Đã dùng cùng một Lock bảo vệ toàn bộ đọc–tính–ghi |
| Vị trí đồng bộ | Đã giải thích Barrier phải đặt ngoài vùng giữ Lock ở thí nghiệm này |
| Kiểm chứng | Đã dùng assert đối chiếu cả kết quả lỗi và kết quả đúng |
| Giới hạn kết luận | Đã phân biệt tái hiện lỗi với chứng minh an toàn toàn diện và đo hiệu năng |
| Liên hệ thực tế | Đã giải thích vì sao cần giao dịch dữ liệu khi có nhiều tiến trình hoặc máy chủ |

## 15. Thuật ngữ cốt lõi

| Thuật ngữ | Diễn giải |
|---|---|
| Concurrency — đồng thời | Nhiều tác vụ cùng tiến triển, có thể xen kẽ theo lịch thực thi |
| Parallelism — song song | Nhiều tác vụ thực thi cùng lúc trên tài nguyên xử lý khác nhau |
| Shared state — trạng thái chung | Dữ liệu nhiều tác vụ có thể cùng quan sát hoặc thay đổi |
| Interleaving — xen kẽ | Thứ tự các bước từ những tác vụ khác nhau được trộn trong lịch chạy |
| Race condition — điều kiện tranh chấp | Hành vi hoặc kết quả có thể sai do phụ thuộc thứ tự/timing giữa các hoạt động |
| Lost update — cập nhật bị mất | Một thao tác ghi đè tác động của thao tác khác đã dùng giá trị cũ |
| Invariant — bất biến | Điều kiện phải được giữ đúng tại những thời điểm đã xác định |
| Critical section — vùng tới hạn | Phần xử lý trạng thái cần được điều phối khi có truy cập đồng thời |
| Atomicity — tính nguyên tử | Thao tác gồm nhiều bước được quan sát như một đơn vị không bị chia cắt theo mô hình áp dụng |
| Mutex/Lock — khóa loại trừ tương hỗ | Cơ chế cho phép tối đa một luồng giữ khóa tại một thời điểm |
| Barrier — điểm hẹn đồng bộ | Cơ chế đợi đủ số tác vụ quy định trước khi cùng đi tiếp |
| Deadlock — bế tắc | Các tác vụ chờ lẫn nhau nên không thể tiếp tục |
| Transaction — giao dịch | Đơn vị thao tác dữ liệu có cam kết/hoàn tác và cơ chế nhất quán theo hệ quản trị |
| Idempotency — tính lặp an toàn | Cùng một yêu cầu lặp lại không gây thêm tác động nghiệp vụ ngoài ý định đã xác định |

## Kết luận

Tranh chấp dữ liệu không bắt đầu từ một phép tính sai, mà từ **nhiều phép tính đúng riêng lẻ nhưng thiếu quy tắc điều phối khi dùng chung trạng thái**. Bằng cách tách phép tăng thành đọc–tính–ghi, dựng lịch xen kẽ bằng Barrier và bảo vệ vùng tới hạn bằng Lock, ta thấy rõ cách lost update hình thành và được ngăn chặn trong một tiến trình. Bước đánh giá quan trọng nhất là viết **bất biến**, kiểm chứng kết quả và khả năng tiến triển trước khi tối ưu tốc độ. Khi chuyển từ bộ đếm trong bộ nhớ sang đặt chỗ, đơn hàng hoặc dịch vụ qua mạng, nguyên lý vẫn giữ nguyên nhưng cơ chế phải chuyển sang đúng nơi quản lý trạng thái chung: giao dịch cơ sở dữ liệu, ràng buộc nhất quán và xử lý yêu cầu lặp. Đây là ứng dụng thiết thực của tư duy thuật toán, cấu trúc dữ liệu, hệ điều hành và mạng trong phát triển hệ thống đáng tin cậy.
