# Lấy mẫu có thể lặp lại bằng hạt giống xác định

> **Chương:** Lọc và định tuyến  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Chọn một phần dữ liệu theo quy tắc có thể tái lập, biết rõ seed bảo đảm điều gì, và tránh để thứ tự nhận, số worker, bản ghi trùng hoặc thay đổi hợp đồng làm lệch mẫu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **lấy mẫu (sampling)**, **hạt giống (seed)**, **bộ sinh số giả ngẫu nhiên (PRNG)** và sự khác biệt giữa **lặp lại được** với **ngẫu nhiên thật**.
2. Phân biệt **lấy mẫu kích thước cố định**, **lấy mẫu Bernoulli theo xác suất**, **lấy mẫu dựa trên hàm băm ổn định** và **lấy mẫu theo tầng**.
3. Chỉ ra vì sao cùng seed vẫn có thể cho mẫu khác khi thay đổi thứ tự dữ liệu, điều kiện lọc, khóa, cách phân vùng, thuật toán hoặc số lần gọi bộ sinh.
4. Cài đặt ví dụ Java 17 bằng **Collections, Stream API, `Random`, `MessageDigest`**; kiểm tra bất biến loại trùng và tính lặp lại.
5. Thiết kế hợp đồng lấy mẫu có thể kiểm chứng cho batch, streaming và xử lý phân tán, bao gồm state, cửa sổ thời gian, lỗi, backpressure, tài nguyên và tính đúng đắn kết quả.

## 1. Vì sao pipeline cần lấy mẫu?

Một hệ thống có hàng triệu bản ghi bán hàng mỗi ngày có thể cần lấy một phần dữ liệu để:

- Kiểm thử logic lọc, chuẩn hóa, biến đổi hoặc join trên tập nhỏ có thể chạy lại.
- Kiểm tra chất lượng dữ liệu bằng một mẫu khảo sát có phương pháp.
- Phân tích xu hướng sơ bộ khi ngân sách xử lý có hạn.
- Chia đối tượng vào nhóm phân tích/thử nghiệm ổn định theo một khóa.
- Ghi trace, log hoặc dữ liệu gỡ lỗi theo tỷ lệ đã định để kiểm soát chi phí.

Nhưng **lấy mẫu không tự bảo đảm kết quả đại diện cho toàn bộ dữ liệu**. Một mẫu 10% chỉ cho phép thực hiện những suy luận thống kê phù hợp với cách chọn mẫu; không thể dùng tổng của 10% giao dịch rồi gọi đó là tổng doanh thu toàn hệ thống.

Đặc biệt, trong **DATA_PROCESSING**, việc lấy mẫu chỉ là **một quyết định định tuyến/lọc có chủ đích** giữa các công đoạn **chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp**. Nó không được âm thầm thay thế dữ liệu bắt buộc cho đối soát tài chính, cập nhật tồn kho hoặc các pipeline cần xử lý đủ sự kiện.

### 1.1. “Có thể lặp lại” có nghĩa gì?

Một kết quả lấy mẫu được gọi là **tái lập được (reproducible)** khi ta có thể khôi phục cùng tập phần tử, với cùng các điều kiện đầu vào đã công bố:

\[
\operatorname{Sample}(D, C, A, s)=S
\]

Trong đó:

- \(D\): tập dữ liệu cùng **phiên bản và nội dung**;
- \(C\): hợp đồng tiền xử lý, quy tắc lọc, khóa và phạm vi lấy mẫu;
- \(A\): thuật toán lấy mẫu, bao gồm cả thứ tự duyệt và cách kết hợp kết quả;
- \(s\): seed cố định;
- \(S\): mẫu kết quả.

Một cách nói chính xác là: **seed là một thành phần trong hợp đồng tái lập, không phải toàn bộ hợp đồng**.

## 2. Seed vận hành như thế nào?

Phần lớn thư viện xử lý dữ liệu dùng bộ sinh số **giả ngẫu nhiên**: từ một trạng thái ban đầu, nó tạo ra dãy số có vẻ ngẫu nhiên nhưng tuân theo thuật toán xác định.

~~~mermaid
flowchart LR
    A["Seed = 20261129"] --> B["PRNG xác định"]
    B --> C["Lần gọi 1: r1"]
    C --> D["Lần gọi 2: r2"]
    D --> E["Lần gọi 3: r3"]
    F["Dữ liệu theo thứ tự đã cố định"] --> G["Áp dụng dãy số vào bản ghi"]
    C --> G
    D --> G
    E --> G
    G --> H["Mẫu có thể tái lập"]
~~~

Ví dụ:

~~~java
long seed = 20261129L;
Random first = new Random(seed);
Random second = new Random(seed);

boolean sameFirstDraw =
    first.nextInt(1000) == second.nextInt(1000); // true
~~~

Hai đối tượng `Random` mới, cùng seed, cùng **trình tự gọi phương thức** tạo ra cùng chuỗi giá trị theo thuật toán của `java.util.Random`.

Nhưng nếu một chương trình gọi `nextInt()` thêm một lần cho bản ghi bị lỗi, mọi phép rút thăm sau đó có thể nhận **phần tử khác trong dãy**. Tương tự, cùng chuỗi số gắn vào các bản ghi theo **thứ tự khác nhau** có thể cho tập bản ghi được chọn khác.

**Không tạo `new Random()` không seed khi yêu cầu tái lập.** Và đừng tạo lại `new Random(seed)` bên trong predicate của từng bản ghi: việc đó có thể khiến mọi bản ghi nhận cùng lần rút thăm đầu tiên, tạo cách lấy mẫu sai mong muốn.

### 2.1. Seed không thay thế tiêu chí chọn mẫu

| Quyết định | Ví dụ | Seed có quyết định thay không? |
| --- | --- | --- |
| **Đơn vị chọn** | Một bản ghi, một sự kiện duy nhất, một khách hàng hay một đơn hàng | **Không** |
| **Tập đủ điều kiện** | Chỉ giao dịch hợp lệ và đã thanh toán | **Không** |
| **Số lượng/tỷ lệ** | Chính xác 100 bản ghi hoặc kỳ vọng 10% | **Không** |
| **Thuật toán** | Shuffle, Bernoulli, băm theo khóa, reservoir | **Không** |
| **Thứ tự dữ liệu** | Sắp theo `eventId` trước khi shuffle | **Không** |
| **Kết quả rút thăm** | Dãy số giả ngẫu nhiên dùng để chọn phần tử | **Có tác động trực tiếp** |

## 3. Ba cách lấy mẫu thường gặp

### 3.1. Lấy mẫu kích thước cố định không hoàn lại

Cho \(N\) phần tử đủ điều kiện, muốn chọn chính xác \(k\) phần tử khác nhau:

\[
0 \le k \le N,\qquad |S|=k
\]

Với một danh sách đã xác định thứ tự, có thể xáo trộn một **bản sao** bằng bộ sinh số có seed rồi lấy \(k\) phần tử đầu:

~~~java
static <T> List<T> sampleFixedSize(
        List<T> input, int k, long seed) {
    if (k < 0 || k > input.size()) {
        throw new IllegalArgumentException("INVALID_SAMPLE_SIZE");
    }
    List<T> copy = new ArrayList<>(input);
    Collections.shuffle(copy, new Random(seed));
    return List.copyOf(copy.subList(0, k));
}
~~~

Với **cùng thứ tự danh sách, seed, thuật toán và phiên bản thực thi tương thích**, chương trình trên cho cùng mẫu.

Tuy nhiên:

~~~text
Lần 1: dữ liệu [A, B, C, D, E] → gắn dãy vị trí sau shuffle
Lần 2: dữ liệu [E, D, C, B, A] → cùng seed, nhưng phần tử ở các vị trí khác
~~~

**Cùng seed không bảo đảm cùng ID được chọn** nếu thứ tự đầu vào khác. Một cách khắc phục cho batch là **loại trùng theo khóa, chuẩn hóa và sắp thứ tự ổn định theo khóa trước khi shuffle**.

Ví dụ:

~~~java
List<Sale> canonical = new ArrayList<>(eligible);
canonical.sort(Comparator.comparing(Sale::eventId));
Collections.shuffle(canonical, new Random(seed));
List<Sale> sample = canonical.subList(0, k);
~~~

Đây là đoạn mã minh họa; `Sale` phải có `eventId` được xác định duy nhất và chuẩn hóa theo hợp đồng. Thêm bản ghi mới hoặc thay đổi tập đủ điều kiện vẫn có thể làm **mẫu cố định \(k\)** thay đổi, kể cả khi seed không đổi.

### 3.2. Lấy mẫu Bernoulli: xác suất chọn độc lập

Với xác suất \(p\) trong khoảng \([0,1]\), từng phần tử được chọn khi một lần rút thăm nhỏ hơn \(p\):

~~~java
Random rng = new Random(seed);
List<Sale> sampled = eligible.stream()
    .filter(sale -> rng.nextDouble() < 0.25)
    .toList();
~~~

Đoạn mã trên là cách minh họa **tuần tự trên một danh sách có thứ tự ổn định**. Tránh dùng bộ sinh chung có trạng thái thay đổi như vậy trong **parallel stream**: thứ tự gọi và ánh xạ số ngẫu nhiên vào phần tử có thể khác theo lịch chạy.

Nếu có \(N\) phần tử đủ điều kiện và mỗi phần tử được lấy độc lập với xác suất \(p\):

\[
E[|S|]=Np
\]

Kích thước mẫu **không được bảo đảm bằng \(Np\)**. Chẳng hạn 5 giao dịch với \(p=0{,}25\) có **kỳ vọng 1,25 giao dịch**, không có nghĩa mỗi lần chạy phải chọn một hoặc hai giao dịch.

Với một phiên bản Bernoulli độc lập lý tưởng, xác suất không chọn phần tử nào là:

\[
P(|S|=0)=(1-p)^N
\]

Ở \(N=5,p=0{,}25\), giá trị là \(0{,}75^5 \approx 23{,}73\%\). Đây là lý do không nên dùng lấy mẫu theo tỷ lệ khi nghiệp vụ **bắt buộc có đúng \(k\) bản ghi**.

### 3.3. Lấy mẫu theo khóa băm ổn định

Một cách khác là biến **seed + khóa ổn định của bản ghi** thành một giá trị băm xác định:

\[
h(e)=H(\operatorname{encode}(s,e.key))
\]

Sau đó chọn nếu giá trị băm thuộc một miền có tỷ lệ \(p\) cố định. Nếu dùng 64 bit không dấu và \(p=25\%\):

\[
\text{chọn}(e) \iff
\operatorname{unsigned64}(h(e)) < 2^{62}
\]

Khi dùng thuật toán băm ổn định có phân bố tốt và mã hóa đầu vào cố định:

- Quyết định cho **một khóa** không phụ thuộc thứ tự nhận các khóa khác.
- Cùng khóa, cùng seed, cùng quy tắc mã hóa luôn nhận **cùng quyết định**.
- Chia lại các partition hoặc thêm worker không tự làm thay đổi quyết định chọn theo khóa.
- Với xác suất 25%, số lượng được chọn **không bắt buộc bằng 25%** ở một tập dữ liệu nhỏ.

**SHA-256 ở đây dùng để tạo điểm số ổn định**, không phải để bảo mật dữ liệu hay ẩn danh hóa người dùng. Nếu người tham gia có thể chủ động lựa chọn khóa để thao túng việc được chọn, nên cân nhắc hàm băm có khóa như HMAC và quản trị khóa thích hợp.

~~~mermaid
flowchart TD
    A["Sự kiện đã validate + dedup"] --> B["Khóa nghiệp vụ ổn định"]
    B --> C["Mã hóa (seed, chiều dài khóa, bytes khóa)"]
    C --> D["SHA-256"]
    D --> E["Lấy 64 bit đầu ở dạng unsigned"]
    E --> F{"Điểm nhỏ hơn ngưỡng?"}
    F -->|Có| G["SAMPLED"]
    F -->|Không| H["NOT_SAMPLED"]
~~~

### 3.4. Cần đúng \(k\) bản ghi nhưng vẫn độc lập thứ tự?

Có thể gán điểm băm ổn định cho mỗi khóa rồi chọn **\(k\) khóa có điểm nhỏ nhất**, dùng khóa làm tiêu chí phụ để phá hòa:

~~~text
score = hash64(seed, canonicalKey)
thứ tự = (unsignedScore tăng dần, canonicalKey tăng dần)
chọn k phần tử đầu trong thứ tự
~~~

Lúc này, cùng **tập dữ liệu đủ điều kiện**, cùng seed, thuật toán và khóa sẽ cho cùng **top-k** dù thứ tự đầu vào khác. Nhưng nếu **thêm bản ghi mới có điểm thấp hơn một phần tử đang được chọn**, thành viên mẫu có thể thay đổi.

Với dữ liệu lớn hoặc phân tán, có thể giữ một **heap top-k có giới hạn** thay vì sort toàn bộ tập. Việc hợp nhất top-k cục bộ chỉ đúng khi các partition áp dụng **cùng quy tắc điểm và phá hòa**, và các khóa trùng đã được xử lý theo hợp đồng.

## 4. Các quyết định nghiệp vụ phải chốt trước khi lấy mẫu

### 4.1. Mẫu của cái gì: dòng, sự kiện, đơn hay khách hàng?

Giả sử mỗi khách hàng có nhiều đơn, mỗi đơn lại có nhiều dòng sản phẩm:

| Đơn vị lấy mẫu | Khóa ví dụ | Hệ quả |
| --- | --- | --- |
| **Lần nhận (record/attempt)** | `sourcePosition` | Một sự kiện retry nhiều lần có thể tăng cơ hội xuất hiện |
| **Sự kiện duy nhất** | `eventId` hoặc `(source,eventId)` | Phù hợp nếu muốn mỗi sự kiện có cùng cơ hội |
| **Đơn hàng** | `orderId` | Tất cả dòng trong một đơn có cùng quyết định chọn |
| **Khách hàng** | `customerId` | Các sự kiện cùng khách hàng nằm cùng nhóm mẫu |
| **Cửa sổ/nhóm** | `(windowId, groupKey)` | Dùng khi chọn mẫu theo kỳ hoặc theo tầng |

**Không được lấy mẫu theo số lần nhận nếu mục tiêu là sự kiện duy nhất**, vì một sự kiện được retry 10 lần sẽ có trọng số khác một sự kiện chỉ nhận một lần. Với thử nghiệm trên khách hàng, chọn độc lập theo `eventId` có thể khiến một khách hàng ở nhiều nhóm thử nghiệm; cần chọn theo khóa khách hàng đã được xác nhận.

### 4.2. Sampling diễn ra trước hay sau validation/filter?

Với một pipeline doanh thu, một trình tự phù hợp có thể là:

~~~mermaid
flowchart LR
    A["Input"] --> B["Decode + normalize"]
    B --> C{"Validate?"}
    C -->|Sai| X["Quarantine + lý do"]
    C -->|Đúng| D["Dedup theo eventId"]
    D --> E["Business filter"]
    E -->|Ngoài phạm vi| F["OUT_OF_SCOPE"]
    E -->|Trong phạm vi| G["Sample theo khóa/seed"]
    G --> H["SAMPLED: phân tích phụ trợ"]
    G --> I["NOT_SAMPLED: đếm riêng"]
~~~

**Điều quan trọng:** Những công đoạn tính doanh thu bắt buộc có dữ liệu đầy đủ không được **tự động thay đầu vào bằng nhánh `SAMPLED`**. Có thể rẽ một nhánh phụ lấy mẫu để gỡ lỗi hoặc khảo sát, trong khi đường nghiệp vụ chính vẫn xử lý mọi sự kiện hợp lệ.

Nếu đổi thứ tự từ *business filter → sample* thành *sample → business filter*, mẫu cuối có thể nhỏ hơn và phân bố khác, nhất là khi tỷ lệ đạt điều kiện khác nhau giữa nhóm. Hợp đồng cần nêu rõ **tập đủ điều kiện** và vị trí đặt công đoạn.

### 4.3. Seed không sửa được sai lệch do chọn mẫu

Một mẫu nhất quán vẫn có thể thiên lệch nếu nguồn đã thiếu dữ liệu, chỉ nhận một số kênh hoặc khóa được phân bố không đồng đều. Cần làm rõ:

- Mục tiêu là **kiểm thử có thể tái lập**, **thống kê đại diện**, **quan sát vận hành** hay **chia nhóm ổn định**?
- Các nhóm quan trọng (kênh WEB/STORE, khu vực, loại giao dịch) có cần **mức lấy mẫu riêng**?
- Có yêu cầu bắt buộc về kích thước mẫu tối thiểu mỗi nhóm không?
- Sẽ ước lượng chỉ số tổng thể từ mẫu bằng phương pháp nào và với trọng số nào?

Khi dùng **lấy mẫu theo tầng (stratified sampling)**, có thể chia theo `channel`, sau đó lấy một số lượng hoặc tỷ lệ riêng cho mỗi tầng. Để tái lập, phải cố định **thứ tự tầng, seed hoặc seed dẫn xuất theo tầng, định nghĩa tầng và quy tắc hợp nhất**.

## 5. Java 17: ba chiến lược lấy mẫu tái lập

Chương trình minh họa một batch giao dịch bán hàng. Ta **chuẩn hóa, kiểm tra hợp đồng, loại trùng và lọc nghiệp vụ** trước, rồi chạy ba phép lấy mẫu:

1. **`seededFixedK`**: sắp theo `eventId`, xáo trộn bằng `Random(seed)`, chọn đúng 2.
2. **`hashQuarter`**: lấy mẫu mỗi khóa với ngưỡng băm tương ứng 25%.
3. **`hashTopK`**: chọn 2 khóa có điểm băm thấp nhất, không phụ thuộc thứ tự duyệt.

### 5.1. Bộ dữ liệu

| Bản ghi | Event ID | Channel | Amount (VND) | Kết quả tiền xử lý |
| ---: | --- | --- | ---: | --- |
| 1 | E-01 | WEB | 120.000 | Hợp lệ; đủ điều kiện |
| 2 | E-02 | STORE | 240.000 | Hợp lệ; đủ điều kiện |
| 3 | E-03 | WEB | 50.000 | Hợp lệ; ngoài phạm vi |
| 4 | E-04 | STORE | 65.000 | Hợp lệ; ngoài phạm vi |
| 5 | E-05 | WEB | 99.000 | Hợp lệ; ngoài phạm vi |
| 6 | E-06 | STORE | 150.000 | Hợp lệ; đủ điều kiện |
| 7 | E-07 | WEB | 130.000 | Hợp lệ; đủ điều kiện |
| 8 | E-08 | STORE | 200.000 | Hợp lệ; đủ điều kiện |
| 9 | E-02 | STORE | 240.000 | Duplicate của bản ghi 2 |
| 10 | E-09 | WEB | -1 | Invalid: tiền âm |
| 11 | E-06 | STORE | 175.000 | Invalid: xung đột ID |
| 12 | E-10 | STORE | 80.000 | Hợp lệ; ngoài phạm vi |

**Quy tắc của ví dụ:** `eventId` duy nhất trong phạm vi dữ liệu hai kênh; `amountVnd > 0`, `channel` thuộc `{WEB, STORE}`; chỉ lấy mẫu sự kiện hợp lệ, duy nhất, có `amountVnd >= 100_000`. Mẫu sử dụng **ID sự kiện** làm đơn vị. Không áp dụng cho doanh thu chính thức phải đầy đủ.

Đối soát:

\[
12 = 9_{\text{uniqueValid}} + 1_{\text{duplicate}} + 2_{\text{invalid}}
\]

Trong 9 sự kiện hợp lệ duy nhất:

\[
9 = 5_{\text{eligible}} + 4_{\text{outOfScope}}
\]

### 5.2. Mã Java 17 hoàn chỉnh

Lưu thành **DeterministicSamplingDemo.java**:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.*;
import java.util.stream.Collectors;

public class DeterministicSamplingDemo {
    record Sale(String eventId, String channel, long amountVnd) {}

    static Sale normalize(Sale raw) {
        if (raw == null) return null;
        return new Sale(
            raw.eventId() == null ? null : raw.eventId().trim(),
            raw.channel() == null ? null :
                raw.channel().trim().toUpperCase(Locale.ROOT),
            raw.amountVnd()
        );
    }

    static boolean valid(Sale e) {
        return e != null
            && e.eventId() != null && !e.eventId().isBlank()
            && e.channel() != null
            && Set.of("WEB", "STORE").contains(e.channel())
            && e.amountVnd() > 0;
    }

    // Co dinh k phan tu, order-input-independent nho sort truoc.
    static List<Sale> seededFixedK(
            List<Sale> input, int k, long seed) {
        if (k < 0 || k > input.size()) {
            throw new IllegalArgumentException("INVALID_K");
        }
        List<Sale> copy = new ArrayList<>(input);
        copy.sort(Comparator.comparing(Sale::eventId));
        Collections.shuffle(copy, new Random(seed));
        return List.copyOf(copy.subList(0, k));
    }

    // Ma hoa seed + do dai key + bytes key theo big-endian va UTF-8.
    // SHA-256: lay 64 bit dau, so sanh duoi dang unsigned.
    static long stableScore(String key, long seed) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            digest.update(
                ByteBuffer.allocate(Long.BYTES).putLong(seed).array()
            );
            byte[] keyBytes = key.getBytes(StandardCharsets.UTF_8);
            digest.update(
                ByteBuffer.allocate(Integer.BYTES)
                    .putInt(keyBytes.length).array()
            );
            digest.update(keyBytes);
            return ByteBuffer.wrap(digest.digest()).getLong();
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    // 25% mien 64 bit unsigned: score < 2^62.
    static boolean hashQuarter(Sale e, long seed) {
        return Long.compareUnsigned(
            stableScore(e.eventId(), seed), 1L << 62) < 0;
    }

    // Chon dung k theo diem bam va tie-break eventId.
    static List<Sale> hashTopK(
            List<Sale> input, int k, long seed) {
        if (k < 0 || k > input.size()) {
            throw new IllegalArgumentException("INVALID_K");
        }
        Comparator<Sale> byScore = (a, b) -> {
            int cmp = Long.compareUnsigned(
                stableScore(a.eventId(), seed),
                stableScore(b.eventId(), seed)
            );
            return cmp != 0 ? cmp :
                a.eventId().compareTo(b.eventId());
        };
        return input.stream().sorted(byScore).limit(k).toList();
    }

    static Set<String> ids(Collection<Sale> sales) {
        return sales.stream()
            .map(Sale::eventId)
            .collect(Collectors.toCollection(TreeSet::new));
    }

    public static void main(String[] args) {
        long seed = 20261129L;
        List<Sale> input = List.of(
            new Sale("E-01", "WEB",   120_000),
            new Sale("E-02", "STORE", 240_000),
            new Sale("E-03", "WEB",    50_000),
            new Sale("E-04", "STORE",  65_000),
            new Sale("E-05", "WEB",    99_000),
            new Sale("E-06", "STORE", 150_000),
            new Sale("E-07", "WEB",   130_000),
            new Sale("E-08", "STORE", 200_000),
            new Sale("E-02", "STORE", 240_000), // replay
            new Sale("E-09", "WEB",        -1), // invalid
            new Sale("E-06", "STORE", 175_000), // conflict
            new Sale("E-10", "STORE",  80_000)
        );

        Map<String, Sale> uniqueById = new LinkedHashMap<>();
        int duplicate = 0;
        int invalid = 0;

        // Normalize -> validate -> dedup theo khoa co y nghia.
        for (Sale raw : input) {
            Sale event = normalize(raw);
            if (!valid(event)) {
                invalid++;
                continue; // Thuc te: quarantine voi reason.
            }
            Sale first = uniqueById.putIfAbsent(
                event.eventId(), event
            );
            if (first != null) {
                if (first.equals(event)) {
                    duplicate++;
                } else {
                    invalid++; // EVENT_ID_CONFLICT.
                }
            }
        }

        List<Sale> eligible = uniqueById.values().stream()
            .filter(e -> e.amountVnd() >= 100_000)
            .toList();
        int outOfScope = uniqueById.size() - eligible.size();

        if (input.size() != uniqueById.size() + duplicate + invalid
            || uniqueById.size() != eligible.size() + outOfScope
            || uniqueById.size() != 9 || duplicate != 1
            || invalid != 2 || eligible.size() != 5
            || outOfScope != 4) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        List<Sale> reversed = new ArrayList<>(eligible);
        Collections.reverse(reversed);

        List<Sale> fixed = seededFixedK(eligible, 2, seed);
        List<Sale> fixedAgain = seededFixedK(eligible, 2, seed);
        List<Sale> fixedReordered = seededFixedK(reversed, 2, seed);

        Set<String> quarterIds = ids(eligible.stream()
            .filter(e -> hashQuarter(e, seed)).toList());
        Set<String> quarterReordered = ids(reversed.stream()
            .filter(e -> hashQuarter(e, seed)).toList());

        List<Sale> top = hashTopK(eligible, 2, seed);
        List<Sale> topReordered = hashTopK(reversed, 2, seed);

        if (fixed.size() != 2
            || !fixed.equals(fixedAgain)
            || !fixed.equals(fixedReordered)
            || !quarterIds.equals(quarterReordered)
            || top.size() != 2
            || !top.equals(topReordered)) {
            throw new IllegalStateException("SAMPLING_NOT_REPRODUCIBLE");
        }

        System.out.printf(
            "input=%d unique=%d duplicate=%d invalid=%d%n",
            input.size(), uniqueById.size(), duplicate, invalid);
        System.out.printf(
            "eligible=%d outOfScope=%d%n",
            eligible.size(), outOfScope);
        System.out.println("seededFixedK=" + ids(fixed));
        System.out.println("hash25Ids=" + quarterIds);
        System.out.println("hashTopK=" + ids(top));
        System.out.println("repeatAndReorderChecks=PASS");
    }
}
~~~

Chạy trong môi trường Java 17 trở lên:

~~~bash
javac DeterministicSamplingDemo.java
java DeterministicSamplingDemo
~~~

Các dòng đối soát và kiểm chứng cố định theo dữ liệu:

~~~text
input=12 unique=9 duplicate=1 invalid=2
eligible=5 outOfScope=4
...
repeatAndReorderChecks=PASS
~~~

Ba dòng ở giữa in **ID thực sự được chọn**. Với cùng seed, bộ dữ liệu, mã Java, JDK/thuật toán tương thích và quy tắc đã mô tả, các danh sách đó tái lập. Chương trình **không khẳng định `hash25Ids` luôn có đúng 1 hoặc 2 bản ghi**; tỷ lệ 25% là ngưỡng chọn, không phải số lượng bắt buộc.

### 5.3. Những kiểm chứng quan trọng

| Kiểm chứng | Vì sao cần |
| --- | --- |
| Cùng seed, dữ liệu và thứ tự chuẩn hóa | `seededFixedK` phải cho cùng danh sách |
| Đảo thứ tự dữ liệu nhưng vẫn sort theo ID trước shuffle | Tập mẫu cố định \(k\) phải giữ nguyên |
| Đảo thứ tự trước khi chạy `hashQuarter` | Cùng **tập ID**, dù thứ tự duyệt khác |
| Đảo thứ tự trước `hashTopK` | Cùng danh sách kết quả vì comparator quyết định toàn bộ thứ tự |
| Gửi lại E-02 nguyên vẹn | Số sự kiện duy nhất không đổi |
| Cùng E-06 nhưng số tiền khác | Đánh dấu conflict, không coi là lần rút thăm mới |
| Tiền âm E-09 | Bản ghi ngoài hợp đồng, không nằm trong tập đủ điều kiện |
| Thay đổi seed | Mẫu **có thể** thay đổi, không bảo đảm mọi phần tử sẽ khác |

Trong ví dụ `stableScore`, seed được ghi thành 8 byte big-endian, theo sau bởi 4 byte biểu diễn độ dài khóa và bytes UTF-8 của `eventId`. Việc mã hóa rõ ràng quan trọng: nếu một ngôn ngữ khác ghép chuỗi bằng cách khác, dù cùng seed và SHA-256 cũng có thể nhận điểm khác.

**Giới hạn của ví dụ:** mã chỉ ghi nhận số lỗi, không triển khai vùng quarantine thực tế. `eventId` được giả định là khóa duy nhất trên toàn bộ hai nguồn, không null sau validation; `hashTopK()` sort tất cả phần tử trong bộ nhớ và **không tối ưu cho dữ liệu rất lớn**. Các kết quả minh họa chưa phải bằng chứng benchmark hiệu năng.

## 6. Các nguyên nhân khiến cùng seed vẫn cho kết quả khác

| Yếu tố thay đổi | Ảnh hưởng | Cách khắc phục |
| --- | --- | --- |
| **Thứ tự input** | Cùng chuỗi PRNG gắn vào bản ghi khác | Sort theo khóa ổn định hoặc dùng hash-by-key |
| **Số lượng bản ghi đầu vào** | Shuffle và top-k có tập ứng viên khác | Cố định dataset snapshot/version |
| **Bộ lọc nghiệp vụ** | Tập đủ điều kiện và thứ tự gọi RNG thay đổi | Version rule, chọn vị trí sampling rõ ràng |
| **Quy tắc normalize** | Một ID có thể đổi hoặc gộp với ID khác | Version canonicalization |
| **Khóa sampling** | Theo `eventId` khác theo `orderId` | Công bố đơn vị chọn và namespace |
| **Thuật toán PRNG/hash** | Dãy rút thăm hoặc điểm băm đổi | Ghi tên thuật toán, encoding, cách so sánh |
| **Parallel stream/thread scheduling** | Thứ tự gọi RNG chia sẻ có thể không xác định | Không chia sẻ RNG có trạng thái giữa worker |
| **Số partition/worker** | Thứ tự đến và RNG cục bộ khác | Hash per-key, hoặc phân vùng ổn định + seed dẫn xuất |
| **Trùng và replay** | Một sự kiện có nhiều lần được xét | Dedup trước sampling theo hợp đồng |
| **Sửa dữ liệu sau khi đã lấy mẫu** | Cohort và mẫu top-k có thể thay đổi | Snapshot/version hoặc quy tắc re-evaluation |
| **Timestamp và window** | Một bản ghi chuyển sang kỳ khác | Event-time/window/watermark cố định |
| **Cách phá hòa điểm số** | Hai phần tử có cùng hash không có thứ tự rõ | Tie-break bằng khóa ổn định |

### 6.1. Vì sao không nên đặt `Random` dùng chung trong `parallelStream()`?

Một bộ sinh có trạng thái được gọi đồng thời sẽ khiến **thứ tự bản ghi nhận từng giá trị ngẫu nhiên** phụ thuộc lịch chạy. Dù bộ sinh thread-safe, điều đó **không đồng nghĩa có ánh xạ ổn định từ từng ID tới kết quả**.

Một cách xử lý tốt hơn khi cần quyết định độc lập từng bản ghi là:

~~~java
List<Sale> sample = eligible.parallelStream()
    .filter(sale -> hashQuarter(sale, seed))
    .toList();
~~~

Ở đây quyết định cho một phần tử chỉ dựa vào **seed và `eventId`**, không dựa vào việc worker nào xử lý nó trước. Khi dùng source có thứ tự như `List`, `toList()` giữ encounter order theo quy tắc của Stream; nếu nguồn không có thứ tự, hãy so sánh **tập ID** hoặc sort khi cần đầu ra theo thứ tự xác định.

### 6.2. Tại sao seed cố định không làm mẫu bất biến khi dữ liệu tăng?

- **Fixed-k bằng shuffle:** thêm bản ghi vào danh sách có thể thay đổi thứ tự shuffle và thành viên được chọn.
- **Fixed-k bằng hash top-k:** bản ghi mới có điểm băm thấp hơn một bản ghi trong mẫu hiện tại có thể đẩy bản ghi đó ra.
- **Hash-threshold:** quyết định chọn của **các khóa cũ không đổi**, miễn seed/khóa/thuật toán không đổi; bản ghi mới có thể được chọn và làm số lượng mẫu tăng.

Vì vậy, khi cần **nhóm kiểm thử ổn định lâu dài**, hash-threshold theo một khóa ổn định thường có lợi hơn việc mỗi lần có dữ liệu lại lấy đúng \(k\) bản ghi.

## 7. Lấy mẫu theo tầng, trọng số và ý nghĩa thống kê

### 7.1. Một mẫu tái lập vẫn có thể không đại diện

Giả sử dữ liệu gồm 99% giao dịch WEB và 1% giao dịch STORE. Nếu lấy **đúng 100 giao dịch** ngẫu nhiên từ toàn bộ tập, số STORE trong mẫu có thể rất ít hoặc bằng 0. Seed cố định chỉ khiến hiện tượng đó **lặp lại được**, không tự khắc phục sai lệch.

Nếu muốn bảo đảm quan sát hai kênh, hãy định nghĩa **tầng (stratum)**:

| Tầng | Số phần tử nguồn | Số cần lấy (ví dụ) | Xác suất chọn trong tầng |
| --- | ---: | ---: | ---: |
| WEB | 9.900 | 90 | 90/9.900 |
| STORE | 100 | 10 | 10/100 |

Lúc này STORE được chọn với xác suất cao hơn WEB. Nếu muốn ước lượng trung bình/tổng của toàn bộ dữ liệu, **không thể coi mỗi phần tử mẫu có cùng trọng số**. Cần dùng trọng số thiết kế hoặc phương pháp ước lượng phù hợp, được người phụ trách phân tích xác nhận.

### 7.2. Lấy mẫu 10% không có nghĩa được chia doanh thu cho 10 rồi luôn đúng

Trong lấy mẫu Bernoulli đều với xác suất \(p\) trên các sự kiện độc lập theo đơn vị chọn, một ước lượng tổng có thể dựa trên trọng số \(1/p\) dưới những giả định thống kê phù hợp. Nhưng một **ước lượng** không phải **tổng doanh thu chính xác** và có sai số lấy mẫu. Nếu các nhóm có xác suất chọn khác nhau, phải dùng xác suất chọn của **từng nhóm/bản ghi**.

Với mục tiêu báo cáo tài chính hoặc kiểm toán cần đối soát đủ, pipeline chính phải giữ dữ liệu đầy đủ; nhánh sampling chỉ nên phục vụ mục tiêu mà nghiệp vụ cho phép.

### 7.3. Chọn mẫu cho thử nghiệm sản phẩm

Nếu thử nghiệm tác động đến **khách hàng**, nên chọn cohort theo khóa khách hàng có định danh ổn định, không phải ngẫu nhiên lại theo từng giao dịch. Tuy nhiên cần kiểm tra:

- Mã khách hàng có thể thay đổi/ghép tài khoản không?
- Một người có thể có nhiều ID không?
- Có quan hệ phụ thuộc giữa các nhóm khiến giả định độc lập bị vi phạm không?
- Có cần bảo vệ seed hoặc dùng HMAC để tránh người tham gia đoán/điều khiển cohort không?

Đây là những câu hỏi thiết kế thử nghiệm và quyền riêng tư; **không thể chỉ dựa vào `Random(seed)` để giải quyết**.

## 8. Batch, streaming và xử lý phân tán

### 8.1. Batch hữu hạn

Với batch có phạm vi cố định:

1. Xác nhận schema, canonicalization và điều kiện dữ liệu hợp lệ.
2. Dedup theo đơn vị chọn (có thể cần đối soát qua nhiều batch).
3. Cố định `datasetVersion`, phạm vi thời gian và `ruleVersion`.
4. Chọn chiến lược fixed-k, Bernoulli hay hash-top-k.
5. Lưu sample manifest và danh sách khóa được chọn nếu yêu cầu kiểm chứng mạnh.
6. Đối soát nguồn, hợp lệ, ngoài phạm vi, trùng, cách ly và mẫu.

Nếu chỉ cần vài nghìn bản ghi trong hàng tỷ sự kiện, **sort toàn bộ dữ liệu trong RAM** không phù hợp. Có thể dùng reservoir sampling (kích thước bộ nhớ xấp xỉ \(O(k)\)) với một luồng có thứ tự xác định, hoặc dùng heap giữ \(k\) điểm hash thấp nhất (xấp xỉ \(O(k)\) bộ nhớ, \(O(N\log k)\) thời gian).

**Reservoir sampling có seed** cũng không tự độc lập thứ tự: chuỗi quyết định tương ứng với vị trí đọc. Muốn tái lập chính xác cần cố định cả thứ tự luồng và các lần rút thăm.

### 8.2. Streaming liên tục

Với streaming:

- **Hash-threshold theo khóa** có thể quyết định ngay mỗi sự kiện, không cần đợi kết thúc toàn bộ nguồn.
- **Top-k của tất cả sự kiện từ trước tới nay** cần giữ state và có thể liên tục thay đổi thành viên; cần quy tắc phiên bản kết quả.
- **Top-k trong cửa sổ thời gian** cần xác định `eventTime`, cửa sổ, watermark, allowed lateness và cách sửa kết quả đã công bố.
- **Dedup xuyên thời gian** phải có state/TTL phù hợp: retry sau thời hạn lưu có thể xuất hiện như sự kiện mới nếu không có idempotency khác.
- **Backpressure** vẫn cần khi nhánh phân tích mẫu, quarantine hoặc sink chậm; việc chỉ lấy 25% không bảo đảm mọi nút thắt biến mất.
- Độ mới dữ liệu mẫu cần có chính sách đo và báo khi nguồn không gửi sự kiện, không được hiểu “không có mẫu mới” là toàn bộ hệ thống đã ngừng hoạt động.

Một bộ lọc hash-threshold có thể cho quyết định **bất biến theo khóa**, nhưng kết quả tổng hợp cửa sổ vẫn có thể đổi vì sự kiện đến muộn hoặc dữ liệu được sửa. Hãy phân biệt **quyết định chọn mẫu** với **kết quả tính toán trên mẫu**.

### 8.3. Xử lý phân tán

Khi nhiều worker cùng lấy mẫu:

| Vấn đề | Quy tắc cần giữ |
| --- | --- |
| **Khóa** | Cùng bản ghi phải được canonicalize như nhau ở mọi worker |
| **Seed** | Phải dùng seed/namespace nhất quán hoặc seed dẫn xuất được định nghĩa |
| **Thuật toán** | Mọi worker dùng cùng cách băm, byte order và so sánh unsigned |
| **Phân vùng** | Không được lấy mỗi partition đúng 10 bản ghi rồi khẳng định đó là mẫu ngẫu nhiên 10 bản ghi toàn hệ thống |
| **Top-k** | Hợp nhất điểm hash bằng comparator thống nhất; xử lý khóa trùng |
| **Dedup** | Cùng sự kiện xuất hiện ở hai partition vẫn chỉ là một đơn vị chọn |
| **Watermark** | Kết quả theo window phải có quy tắc khi partition chậm hoặc dữ liệu muộn |
| **Khôi phục** | Retry/checkpoint/sink idempotent để không nhân đôi kết quả hay metric |
| **Quan sát** | Đếm `eligible`, `sampled`, `invalid` theo cùng phạm vi và thời điểm |

Nếu mỗi worker dùng **cùng PRNG seed** và đều bắt đầu từ lần rút thăm thứ nhất, các worker có thể tạo những chuỗi quyết định **tương quan nhau**. Cách đó không phải “tăng tính lặp lại” mà có thể gây sai lệch. Ưu tiên quyết định theo **khóa băm ổn định**, hoặc quy định rõ cách chia luồng PRNG độc lập theo partition khi đó thực sự là yêu cầu.

## 9. Hợp đồng tái lập mẫu cần ghi những gì?

Một mẫu đáng tin cậy cần có **manifest** để tái tạo và đối soát, thay vì chỉ ghi một con số seed:

| Trường hợp đồng | Ví dụ giá trị | Vì sao cần |
| --- | --- | --- |
| `sampleId` | `audit-sample-2026-11-01` | Phân biệt các lần lấy mẫu |
| `datasetVersion` | `sales-snapshot-v3` | Bảo đảm cùng dữ liệu nguồn |
| `contractVersion` | `SALE_V1` | Biết ý nghĩa trường, đơn vị và khóa |
| `ruleVersion` | `paid-sales-100k-v2` | Biết phạm vi đủ điều kiện |
| `sampleUnit` | `eventId` | Xác định một phần tử là gì |
| `keyNamespace` | `global-sale-event` | Tránh trùng khóa giữa hệ nguồn |
| `canonicalization` | `trim eventId, case-sensitive` | Giữ cách tạo khóa ổn định |
| `algorithm` | `SHA-256 first64 unsigned threshold` | Tái lập điểm chọn |
| `seed` | `20261129` | Tham số xác định |
| `threshold` hoặc `k` | `2^62` hoặc `k=2` | Định nghĩa quy mô mẫu |
| `orderRule` | `sort eventId before shuffle` | Cần cho thuật toán dùng PRNG theo thứ tự |
| `timeScope` | `[2026-11-01,2026-11-02) UTC` | Không gộp nhầm kỳ dữ liệu |
| `dedupPolicy` | `same eventId+payload => one event` | Tránh replay làm đổi mẫu |
| `qualityPolicy` | `invalid/quarantine excluded, separately counted` | Mẫu chỉ phản ánh tập hợp lệ |
| `runVersion` | Java/JDK, phiên bản mã triển khai | Hỗ trợ kiểm chứng khác môi trường |
| `resultChecksum` | Hash của danh sách khóa mẫu đã sort | Phát hiện kết quả khác dự kiến |

Ví dụ tài liệu manifest ở dạng YAML (mang tính minh họa, không phải tệp cần sinh cho bài):

~~~yaml
sampleId: example-paid-sales-v1
datasetVersion: sales-2026-11-01-snapshot-v3
unit: eventId
seed: 20261129
selection:
  stage: after-validation-dedup-and-business-filter
  algorithm: sha256-first64-unsigned
  byteEncoding: utf8
  seedEncoding: signed-int64-big-endian
  keyEncoding: uint32-length-big-endian-then-utf8
  inclusion: "score < 2^62"
  expectedRate: 0.25
dataContract: SALE_V1
dedup: eventId-and-normalized-payload
invalidHandling: quarantine-and-count
status: proposed-example
~~~

Manifest nên được **xác nhận và lưu cùng kết quả**, không thay đổi âm thầm khi chạy lại hoặc backfill. Khi phiên bản dataset hoặc rule thay đổi, một mẫu mới có thể đúng theo hợp đồng mới dù khác mẫu cũ; đây không nhất thiết là lỗi tái lập.

## 10. Kiểm thử và giám sát khả năng tái lập

### 10.1. Bộ kiểm thử nên có

| Tình huống | Bất biến / kết quả mong đợi |
| --- | --- |
| Chạy hai lần với cùng seed và snapshot | Mẫu và checksum giống nhau |
| Đảo thứ tự source rồi sort theo khóa trước shuffle | Fixed-k sample giống nhau |
| Đảo thứ tự source với hash-by-key | Quyết định mỗi ID giống nhau |
| Gửi lại một sự kiện nhiều lần | Không làm đổi tập sự kiện duy nhất hoặc quyết định chọn |
| Cùng ID nhưng payload xung đột | Cách ly, không chọn tùy ý bản ghi đến sau |
| Bản ghi không hợp lệ | Không vào tập đủ điều kiện, nhưng có reason và số đếm |
| Thay seed có chủ đích | Có sampleId/manifest mới, mẫu có thể khác |
| Thay k hoặc threshold | Tập mẫu thay đổi theo quy tắc và được ghi nhận |
| Thêm bản ghi mới | Hash-threshold không đổi quyết định của ID cũ |
| Thay partition count | Hash-by-key không đổi quyết định theo khóa |
| Hash có cùng điểm số | Dùng khóa làm tie-breaker cho top-k |
| Dữ liệu đến muộn vào window đã công bố | Tuân thủ policy upsert/final/late |
| Sink lỗi sau khi có thể đã ghi | Retry idempotent, không nhân đôi mẫu hay số liệu |
| Tập đủ điều kiện rỗng | Kết quả rỗng hợp lệ; fixed-k chỉ cho k=0 |

### 10.2. Đối soát đúng ngữ nghĩa lấy mẫu

Ví dụ dữ liệu ở phần 5 có:

\[
12 = 9_{\mathrm{uniqueValid}} + 1_{\mathrm{duplicate}} + 2_{\mathrm{invalid}}
\]

Với 9 bản ghi hợp lệ duy nhất:

\[
9 = 5_{\mathrm{eligible}} + 4_{\mathrm{outOfScope}}
\]

Với mẫu kích thước cố định \(k=2\) trên 5 bản ghi đủ điều kiện:

\[
5 = 2_{\mathrm{sampled}} + 3_{\mathrm{notSampled}}
\]

Với hash-threshold 25%, phải **đếm số được chọn thực tế**, không tự gán `sampled=1,25` hay làm tròn rồi coi đó là sự thật.

### 10.3. Những chỉ số hữu ích

| Chỉ số | Ý nghĩa |
| --- | --- |
| `input_count`, `unique_valid_count` | Tập nguồn và số sự kiện hợp lệ duy nhất |
| `duplicate_count`, `invalid_count` | Replay và chất lượng dữ liệu |
| `eligible_count`, `out_of_scope_count` | Mẫu đang đại diện cho phạm vi nào |
| `sampled_count`, `not_sampled_count` | Số liệu thực tế của nhánh sampling |
| `sample_rate_observed` | Tỷ lệ thực trên tập đủ điều kiện, có dao động |
| `sample_count_by_channel` | Phát hiện nhóm quá ít mẫu |
| `sample_checksum`, `sample_manifest_version` | Đối chiếu khả năng lặp lại |
| `sampling_latency_p95`, `consumer_lag` | Tác động lên độ mới dữ liệu |
| `cpu`, `heap`, `state_size`, `backpressure_events` | Chi phí vận hành của sampling |

**Không cần xem tỷ lệ thực tế 23% thay vì 25% là lỗi trong mọi batch**. Với hash-threshold hoặc Bernoulli, tỷ lệ thực có thể dao động; đánh giá sai lệch cần xét kích thước tập, giả định thống kê và giới hạn chấp nhận.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Cùng seed thì luôn có cùng mẫu.” | Còn phải giữ dataset, thuật toán, thứ tự, khóa và số lần gọi RNG. |
| “`new Random(seed)` cho mỗi bản ghi giúp độc lập.” | Có thể lặp cùng giá trị đầu; hãy gắn quyết định với khóa hoặc quản lý luồng RNG đúng. |
| “`parallelStream()` + một Random chung sẽ tái lập theo ID.” | Lịch thực thi có thể đổi cách gắn số rút thăm với ID. |
| “25% nghĩa là 25 bản ghi trong mọi 100 bản ghi.” | Bernoulli/hash-threshold cho kích thước mẫu biến động. |
| “Lấy đúng k bằng shuffle không phụ thuộc thứ tự.” | Phải cố định encounter order hoặc dùng hash top-k. |
| “Đổi số worker không ảnh hưởng các mẫu dùng PRNG theo thứ tự.” | Partition và scheduling có thể làm thay đổi quyết định. |
| “Sự kiện retry là một đơn vị chọn mới.” | Phải xác định chọn theo attempt hay event, thường cần dedup theo event. |
| “Một mẫu tái lập chắc chắn đại diện toàn bộ dữ liệu.” | Cần đánh giá khung mẫu, phân bố, trọng số và sai số. |
| “Đã lấy mẫu thì có thể bỏ 75% giao dịch khỏi pipeline kế toán.” | Chỉ được bỏ nếu nghiệp vụ cho phép; báo cáo chính xác cần dữ liệu đầy đủ. |
| “SHA-256 với seed là cơ chế bảo mật/ẩn danh.” | Là hàm băm xác định; không tự bảo vệ dữ liệu hoặc ngăn thao túng nếu seed công khai. |
| “Hash top-k giữ nguyên thành viên khi có sự kiện mới.” | Điểm thấp hơn có thể đẩy phần tử cũ khỏi top-k. |
| “Java Stream API là engine streaming phân tán.” | Không tự có watermark, checkpoint, state hay backpressure. |

## 12. Tự kiểm tra

### Câu hỏi

1. Vì sao hai lần dùng `new Random(42)` vẫn có thể chọn **hai tập ID khác nhau** nếu thứ tự danh sách khác nhau?
2. Một batch có 5 sự kiện đủ điều kiện, yêu cầu **chính xác 2** bản ghi. Nên chọn fixed-k, Bernoulli 40% hay hash-threshold 40%? Vì sao?
3. Nếu dùng hash-threshold 25% cho 20 sự kiện, có được khẳng định chắc chắn chọn đúng 5 không?
4. Cùng một sự kiện được gửi lại 10 lần. Nếu lấy mẫu theo lần nhận, kết quả có thể lệch thế nào so với mẫu theo sự kiện duy nhất?
5. Khi số worker tăng từ 2 lên 8 và thứ tự message thay đổi, phương pháp nào giữ quyết định chọn ổn định cho một `eventId`?
6. Phân biệt **hash-threshold** và **hash top-k** khi thêm một sự kiện mới vào tập nguồn.
7. Vì sao một mẫu 10% giao dịch có thể không chứa đủ các giao dịch thuộc kênh hiếm?
8. Nếu mỗi kênh được lấy với tỷ lệ khác nhau, có thể tính trung bình toàn hệ thống bằng cách lấy trung bình đơn giản trên toàn bộ bản ghi mẫu không?
9. Pipeline lấy mẫu trước validation, sau đó báo “0% dữ liệu lỗi”. Kết luận ấy có đáng tin cho **toàn nguồn** không?
10. Những thông tin tối thiểu nào phải được lưu để tái lập mẫu ngoài con số seed?
11. Với 12 bản ghi nguồn gồm 9 unique valid, 1 duplicate, 2 invalid; trong 9 valid có 5 eligible. Nếu fixed-k chọn 2, hai phép đối soát tương ứng là gì?
12. Tại sao không thể gọi SHA-256 của `seed + eventId` là “mã hóa an toàn” để công bố ID khách hàng?

### Đáp án gợi ý

1. Cùng dãy số được dùng cho **những vị trí** khác nhau; vị trí ứng với ID khác khi danh sách đảo thứ tự.
2. **Fixed-k** hoặc hash top-k vì chỉ hai cách đó bảo đảm đúng 2 phần tử; Bernoulli/hash-threshold chỉ bảo đảm tỷ lệ theo xác suất.
3. **Không.** Kích thước mẫu ngẫu nhiên theo phân bố, 5 chỉ là kỳ vọng khi xác suất chọn 25%.
4. Sự kiện retry nhiều lần có nhiều cơ hội được chọn và có thể được đếm như nhiều đơn vị; cần xác định khóa sự kiện và dedup.
5. **Hash-by-key** với seed, thuật toán, encoding và canonical ID nhất quán; không dùng trạng thái RNG theo thứ tự message.
6. Hash-threshold giữ quyết định của ID cũ, chỉ thêm quyết định cho ID mới; hash top-k có thể **thay thành viên mẫu** khi điểm ID mới đủ thấp.
7. Nhóm hiếm có rất ít phần tử nguồn, nên một mẫu nhỏ có thể không chọn trúng; cần stratification nếu phải quan sát nhóm đó.
8. **Không mặc nhiên.** Phải tính theo xác suất chọn/trọng số từng tầng và mục tiêu ước lượng.
9. **Không.** Dữ liệu đã bị rút mẫu trước kiểm tra nên không thể kết luận chất lượng toàn nguồn từ việc không thấy lỗi trong mẫu.
10. Cần **dataset snapshot/version, rule và contract version, đơn vị/khóa mẫu, normalize, thuật toán, thứ tự hoặc encoding, ngưỡng/k, phạm vi thời gian** và thông tin chạy nếu phụ thuộc phiên bản thực thi.
11. `12 = 9 + 1 + 2`; `9 = 5 + 4`; riêng tập đủ điều kiện `5 = 2 sampled + 3 notSampled`.
12. Hàm băm xác định không tự ẩn danh hóa một ID có thể đoán được, không phải mã hóa có khóa và có thể bị dò thử; cần đánh giá quyền riêng tư và cơ chế bảo mật riêng.

## Ghi nhớ

- **Seed giúp bộ sinh giả ngẫu nhiên lặp lại chuỗi rút thăm**, nhưng chưa bảo đảm mẫu giống nhau nếu dữ liệu, thứ tự hay cách gọi RNG thay đổi.
- **Fixed-k** chọn đúng số lượng mong muốn; **Bernoulli/hash-threshold** chọn theo xác suất với kích thước mẫu biến động.
- **Hash theo khóa ổn định** giúp quyết định chọn từng đối tượng không phụ thuộc thứ tự xử lý và số worker, khi tất cả điều kiện đầu vào/thuật toán đồng nhất.
- **Hash top-k** giữ đúng \(k\) phần tử và độc lập thứ tự duyệt trên cùng tập nguồn, nhưng thành viên có thể đổi khi tập nguồn đổi.
- **Validate, dedup và business filter trước khi sampling** khi đơn vị cần lấy là sự kiện hợp lệ, duy nhất, thuộc phạm vi; mọi nhánh còn lại phải được đối soát theo hợp đồng.
- **Tái lập được không đồng nghĩa đại diện thống kê hay an toàn bảo mật**; phải xem mục tiêu, xác suất chọn, nhóm hiếm, trọng số và dữ liệu nhạy cảm.
- Khi chuyển sang **batch, streaming và xử lý phân tán**, phải ghi rõ state, time/window, phân vùng, backpressure, retry, checkpoint, manifest và cách kiểm chứng mẫu đầu cuối.

Đối với **DATA_PROCESSING**, lấy mẫu có thể lặp lại là một kỹ thuật **lọc và định tuyến có kiểm soát**. Hãy cố định **đơn vị chọn, tập đủ điều kiện, seed, thuật toán, khóa, phiên bản dữ liệu và cách xử lý trùng/lỗi** trước khi tối ưu bằng **Java Collections và Stream API** hoặc mở rộng sang xử lý streaming và phân tán.
