# Xếp hạng và xử lý các giá trị bằng nhau

> **Chương:** Sắp xếp và lựa chọn  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **sắp xếp (sorting)**, **xếp hạng (ranking)**, **chọn Top-K (selection)** và **xử lý giá trị bằng nhau (ties)**.
2. Tính đúng `ROW_NUMBER`, `RANK` và `DENSE_RANK` khi nhiều bản ghi có cùng giá trị xếp hạng.
3. Thiết kế **khóa xếp hạng**, **khóa phá hòa**, chiều tăng/giảm, phạm vi nhóm và chính sách đồng hạng phù hợp hợp đồng nghiệp vụ.
4. Phân biệt Top-K **đúng K dòng**, Top-K **gồm người bằng điểm ranh giới** và Top-K **gồm K mức điểm phân biệt**.
5. Dùng Java 17, Collections/Stream API và SQL để tạo kết quả tái lập được, kiểm tra ID trùng, số không hợp lệ, giá trị null và dữ liệu cập nhật.
6. Lựa chọn thuật toán phù hợp với batch, micro-batch, streaming và hệ thống phân tán có giới hạn bộ nhớ, trạng thái, cửa sổ thời gian và checkpoint.

## 2. Bài toán: bảng xếp hạng có người đồng điểm

Một nền tảng học tập cần xếp hạng người học theo **số điểm đã được xác nhận** trong mỗi nhóm học. Giả sử nhóm `JAVA-A` có sáu người:

| Người học | Điểm | Thứ tự hiển thị sau khi sort |
| --- | ---: | ---: |
| A01 | 500 | 1 |
| A02 | 400 | 2 |
| A03 | 400 | 3 |
| A04 | 300 | 4 |
| A05 | 300 | 5 |
| A06 | 100 | 6 |

Điểm **400** có hai người, điểm **300** cũng có hai người. Khi hiển thị, ta chọn thứ tự `score DESC, learnerId ASC`: điểm cao trước; nếu bằng điểm thì mã người học tăng dần. Tuy nhiên, thứ tự hiển thị **không mặc nhiên là thứ hạng nghiệp vụ**.

Hợp đồng cần trả lời:

- Hai người cùng điểm có **đồng hạng** không?
- Nếu cùng điểm, mã ID chỉ dùng **hiển thị ổn định** hay được phép là **tiêu chí phá hòa có ảnh hưởng tới phần thưởng**?
- “Top 2” là chọn đúng **hai người**, hay chọn tất cả người **bằng điểm người ở vị trí thứ hai**?
- Thứ hạng tính trên **toàn bộ dữ liệu**, **từng lớp** hay **từng cửa sổ thời gian**?
- Điểm có phải số nguyên hợp lệ và **phiên bản hiện hành** sau khi loại các bản gửi lặp không?

Câu trả lời sẽ ảnh hưởng trực tiếp tới cách dùng comparator, SQL window function, Top-K và việc đối soát kết quả.

### 2.1. Sorting, ranking và selection khác nhau

| Phép xử lý | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Sort** | Các bản ghi xuất hiện theo thứ tự nào? | 500, 400, 400, 300, 300, 100 |
| **Rank** | Mỗi bản ghi có thứ hạng gì? | Hai người 400 điểm cùng hạng 2 |
| **Select / Top-K** | Giữ bản ghi nào từ tập đã đánh giá? | Top 2 dòng hoặc Top 2 gồm đồng hạng |
| **Group / partition** | Tập con nào được xếp hạng độc lập? | Mỗi lớp có bảng hạng riêng |
| **Tie-break** | Làm sao xử lý người có điểm bằng nhau? | Giữ đồng hạng hoặc dùng tiêu chí phụ được công bố |

Sắp xếp **không tự sinh ra thứ hạng**, và `limit(K)` **không tự quyết định** có giữ các người đồng điểm ở ranh giới K.

## 3. Ba kiểu đánh số thứ hạng

### 3.1. ROW_NUMBER: mỗi dòng một số thứ tự

`ROW_NUMBER` gán số `1, 2, 3, ...` cho từng dòng theo thứ tự đã chọn, bất kể có bằng điểm hay không:

| Người học | Điểm | ROW_NUMBER |
| --- | ---: | ---: |
| A01 | 500 | 1 |
| A02 | 400 | 2 |
| A03 | 400 | 3 |
| A04 | 300 | 4 |
| A05 | 300 | 5 |
| A06 | 100 | 6 |

Để dòng thứ hai luôn là A02, cần `ORDER BY score DESC, learnerId ASC`. Nếu chỉ dùng `score DESC`, hai người 400 điểm có thể đổi chỗ khi input order, index, partition hoặc kế hoạch truy vấn thay đổi.

**Thứ tự toàn phần (total order)** là thứ tự có đủ khóa để phân biệt các dòng khác nhau trong phạm vi cần sắp. Một ID ổn định, duy nhất có thể làm khóa cuối để bảo đảm khả năng tái lập. Nếu ID không duy nhất, cần thêm khóa bản ghi hoặc giải quyết trùng dữ liệu trước.

### 3.2. RANK: đồng hạng, có khoảng trống

`RANK` gán cùng số hạng cho những người **đồng điểm**, nhưng hạng tiếp theo tính theo vị trí sau toàn bộ nhóm đồng hạng:

| Người học | Điểm | RANK |
| --- | ---: | ---: |
| A01 | 500 | 1 |
| A02 | 400 | 2 |
| A03 | 400 | 2 |
| A04 | 300 | 4 |
| A05 | 300 | 4 |
| A06 | 100 | 6 |

Công thức khi điểm càng cao càng tốt:

\[
\operatorname{RANK}(x) =
1 + \#\{y\mid score(y)>score(x)\}.
\]

A04 có ba người điểm cao hơn là A01, A02 và A03, nên nhận `RANK = 4`. Không có hạng 3 vì hai người chiếm đồng hạng 2.

### 3.3. DENSE_RANK: đồng hạng, không khoảng trống

`DENSE_RANK` cũng gán cùng hạng cho người đồng điểm nhưng không bỏ qua số hạng:

| Người học | Điểm | DENSE_RANK |
| --- | ---: | ---: |
| A01 | 500 | 1 |
| A02 | 400 | 2 |
| A03 | 400 | 2 |
| A04 | 300 | 3 |
| A05 | 300 | 3 |
| A06 | 100 | 4 |

Công thức:

\[
\operatorname{DENSE\_RANK}(x) =
1 + \#\{\text{mức điểm phân biệt lớn hơn }score(x)\}.
\]

A04 có hai **mức điểm phân biệt** cao hơn là 500 và 400 nên nhận `DENSE_RANK = 3`.

### 3.4. So sánh kết quả

| Người học | Điểm | ROW_NUMBER | RANK | DENSE_RANK |
| --- | ---: | ---: | ---: | ---: |
| A01 | 500 | 1 | 1 | 1 |
| A02 | 400 | 2 | 2 | 2 |
| A03 | 400 | 3 | 2 | 2 |
| A04 | 300 | 4 | 4 | 3 |
| A05 | 300 | 5 | 4 | 3 |
| A06 | 100 | 6 | 6 | 4 |

`ROW_NUMBER` hợp khi cần một vị trí riêng cho từng dòng; `RANK` hợp khi cần hạng thi đấu có bỏ khoảng trống; `DENSE_RANK` hợp khi cần hạng liên tiếp cho các mức điểm.

**Lưu ý quan trọng:** đây là đồng hạng dựa **chỉ trên score**. Nếu nghiệp vụ sử dụng thêm thời gian hoàn thành làm tiêu chí xếp hạng, hai người đồng điểm nhưng khác thời gian **có thể không còn đồng hạng**. Phải xác định điều đó trong hợp đồng trước khi viết truy vấn.

## 4. Khóa xếp hạng, khóa phá hòa và thứ tự ổn định

### 4.1. Tách tiêu chí nghiệp vụ khỏi tiêu chí hiển thị

Với ví dụ này, một thiết kế hợp lệ là:

~~~text
businessRankKey = (score DESC)
displaySortKey  = (score DESC, learnerId ASC)
scope           = groupId
~~~

A02 và A03 cùng `score=400` nên **đồng hạng 2**. Mã người học chỉ giúp giao diện hiển thị A02 trước A03; nó **không cho A02 thành tích tốt hơn**.

Một chính sách khác có thể là “cùng điểm thì người hoàn thành sớm hơn đứng trước”. Nếu `completedAt` là tiêu chí được công bố để **quyết định hạng**, businessRankKey trở thành `(score DESC, completedAt ASC)`. Hai người bằng điểm nhưng khác thời gian hoàn thành không còn peer group. Đây là **thay đổi ngữ nghĩa của bảng hạng**, không phải đơn thuần đổi comparator kỹ thuật.

### 4.2. Quy tắc phá hòa phổ biến

| Chính sách | Kết quả với giá trị bằng nhau | Khi phù hợp |
| --- | --- | --- |
| **Giữ đồng hạng** | Cùng rank; sắp hiển thị theo ID ổn định | Thành tích hoặc mức điểm như nhau |
| **Tiêu chí phụ chính thức** | Có thể phân được hạng khác nhau | Quy chế có tiêu chí phá hòa đã được phê duyệt |
| **Khóa hiển thị ổn định** | Đúng thứ tự hiển thị, không đổi rank | API phân trang, dashboard, xuất báo cáo |
| **Chấp nhận nhiều bản ghi ở Top-K** | Có thể >K dòng | Không loại người bằng điểm tại ngưỡng |
| **Đúng K bản ghi** | Chọn theo thứ tự toàn phần | Giới hạn số suất và có chính sách lựa chọn minh bạch |

Không dùng thứ tự đến broker, vị trí dòng trong file hay thứ tự hoàn thành thread làm **tiêu chí nghiệp vụ** nếu các yếu tố đó không thuộc hợp đồng. Chúng có thể đổi khi replay, chạy song song hay thay đổi hạ tầng.

### 4.3. Comparator Java: tránh tràn số

Nên dùng:

~~~java
Comparator<ScoreEntry> displayOrder =
    Comparator.comparingLong(ScoreEntry::score)
        .reversed()
        .thenComparing(ScoreEntry::learnerId);
~~~

Tránh dùng `(a, b) -> (int)(b.score() - a.score())` vì phép trừ số nguyên có thể tràn, phép ép về `int` có thể mất thông tin và comparator có thể vi phạm tính bắc cầu. Đối với score dạng `long`, dùng `Long.compare` hoặc `comparingLong`.

Các bản ghi có cùng mọi tiêu chí comparator phải được **kiểm tra tính duy nhất** theo hợp đồng. Ở dữ liệu nguồn thực tế, hai dòng cùng người học có thể là bản gửi lặp, điểm mới có `revision` hoặc hai lần thi khác nhau; không tự chọn một dòng tùy tiện.

## 5. Top-K: có giữ mọi người bằng điểm ranh giới?

“Top 2” có ít nhất ba cách hiểu:

| Chính sách | Điều kiện tương đương | Kết quả với ví dụ | Số dòng |
| --- | --- | --- | ---: |
| **Đúng 2 dòng** | `ROW_NUMBER <= 2` | A01, A02 | 2 |
| **Hai vị trí đầu, gồm đồng điểm ranh giới** | `RANK <= 2` | A01, A02, A03 | 3 |
| **Hai mức điểm cao nhất** | `DENSE_RANK <= 2` | A01, A02, A03 | 3 |

Với “Top 3”, sự khác nhau rõ hơn:

- `ROW_NUMBER <= 3`: A01, A02, A03.
- `RANK <= 3`: A01, A02, A03 vì **không có hạng 3**.
- `DENSE_RANK <= 3`: A01, A02, A03, A04, A05 — gồm cả ba mức điểm 500, 400 và 300.

**Top K dòng kèm hòa ranh giới** có nghĩa: tìm điểm của bản ghi ở vị trí K, rồi lấy tất cả những người có điểm **bằng hoặc cao hơn ngưỡng đó**, với các điều kiện đầu vào đã chuẩn hóa. `RANK <= K` là cách diễn đạt thuận tiện khi ranking theo đúng cùng khóa điểm.

**Top K mức điểm** là chính sách khác: lấy K giá trị score phân biệt cao nhất. Dùng `DENSE_RANK <= K` cho chính sách đó. Không được coi `DENSE_RANK <= K` là công thức chung cho “Top K người”.

### 5.1. Điều kiện biên phải được định nghĩa

Hợp đồng phải quy định:

1. K là số **người**, **vị trí thi đấu** hay **mức điểm**?
2. K có thể bằng **0** hoặc lớn hơn số bản ghi không? Nếu có, kết quả là gì?
3. K áp dụng **toàn hệ thống** hay **mỗi nhóm/cửa sổ**?
4. Khi hòa ranh giới, output được phép có **nhiều hơn K** không?
5. Nếu đúng K suất nhưng có đồng điểm, tiêu chí chọn ai được duyệt ra sao?
6. Với dữ liệu đến muộn hoặc cập nhật điểm, đầu ra là bảng **tạm thời** hay **đã chốt**?

Một truy vấn dùng `LIMIT K` chỉ giải quyết số dòng, chưa trả lời được tính công bằng và ý nghĩa của đồng hạng.

### 5.2. Hòa điểm lớn có thể khiến đầu ra vượt K

Một **min-heap kích thước K** có thể tìm đúng K dòng tốt nhất theo thứ tự toàn phần và giữ khoảng \(O(K)\) bản ghi. Nhưng nếu có một triệu người cùng điểm ở ngưỡng K và yêu cầu trả **tất cả người đồng điểm**, output có thể chứa một triệu dòng.

Không thể vừa cam kết **chỉ lưu tối đa K người** vừa cam kết **trả chính xác mọi người đồng điểm** trong mọi trường hợp mà không có nguồn phát lại hay nơi lưu trạng thái bổ sung. Có thể cần bước xác định ngưỡng trước, sau đó đọc lại/ghi tuần tự những người đạt ngưỡng, hoặc dùng kho trạng thái trên đĩa.

## 6. Java 17: tính ROW_NUMBER, RANK và DENSE_RANK

Ví dụ sau chạy trong một JVM với Java 17. Đầu vào là một nhóm đã được xác nhận, mỗi `learnerId` có đúng một score. Thứ tự hiển thị theo score giảm và ID tăng; **nhóm đồng hạng chỉ dựa trên score**.

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class RankingWithTiesExample {

    record ScoreEntry(String learnerId, String groupId, long score) {
        ScoreEntry {
            if (learnerId == null || learnerId.isBlank()
                    || groupId == null || groupId.isBlank()
                    || score < 0) {
                throw new IllegalArgumentException("Invalid entry");
            }
        }
    }

    record Ranked(
        String learnerId, long score,
        int rowNumber, int rank, int denseRank
    ) {}

    private static final Comparator<ScoreEntry> ORDER =
        Comparator.comparingLong(ScoreEntry::score)
            .reversed()
            .thenComparing(ScoreEntry::learnerId);

    static List<Ranked> rankOneGroup(List<ScoreEntry> input) {
        if (input == null) {
            throw new IllegalArgumentException("Missing group");
        }
        Set<String> uniqueIds = new HashSet<>();
        String group = null;
        for (ScoreEntry entry : input) {
            if (entry == null || !uniqueIds.add(entry.learnerId())) {
                throw new IllegalArgumentException(
                    "Duplicate or null learner"
                );
            }
            if (group == null) {
                group = entry.groupId();
            } else if (!group.equals(entry.groupId())) {
                throw new IllegalArgumentException("Mixed groups");
            }
        }

        List<ScoreEntry> sorted = input.stream()
            .sorted(ORDER)
            .toList();

        List<Ranked> result = new ArrayList<>(sorted.size());
        Long previousScore = null;
        int currentRank = 0;
        int currentDenseRank = 0;

        for (int i = 0; i < sorted.size(); i++) {
            ScoreEntry entry = sorted.get(i);
            int rowNumber = i + 1;

            if (previousScore == null
                    || entry.score() != previousScore.longValue()) {
                currentRank = rowNumber;  // Bỏ qua vị trí đã chiếm
                currentDenseRank++;      // Tăng một khi gặp score mới
                previousScore = entry.score();
            }

            result.add(new Ranked(
                entry.learnerId(), entry.score(), rowNumber,
                currentRank, currentDenseRank
            ));
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        List<ScoreEntry> input = List.of(
            new ScoreEntry("A05", "JAVA-A", 300),
            new ScoreEntry("A03", "JAVA-A", 400),
            new ScoreEntry("A01", "JAVA-A", 500),
            new ScoreEntry("A06", "JAVA-A", 100),
            new ScoreEntry("A04", "JAVA-A", 300),
            new ScoreEntry("A02", "JAVA-A", 400)
        );

        List<Ranked> ranked = rankOneGroup(input);

        System.out.println("id score row rank dense");
        ranked.forEach(r -> System.out.printf(
            "%s %d %d %d %d%n",
            r.learnerId(), r.score(), r.rowNumber(),
            r.rank(), r.denseRank()
        ));

        int k = 2;
        List<String> topKRows = ranked.stream()
            .filter(r -> r.rowNumber() <= k)
            .map(Ranked::learnerId)
            .toList();

        List<String> topKWithTies = ranked.stream()
            .filter(r -> r.rank() <= k)
            .map(Ranked::learnerId)
            .toList();

        List<String> topKDistinctScores = ranked.stream()
            .filter(r -> r.denseRank() <= k)
            .map(Ranked::learnerId)
            .toList();

        System.out.println("Top 2 rows: " + topKRows);
        System.out.println("Top 2 with ties: " + topKWithTies);
        System.out.println(
            "Top 2 distinct scores: " + topKDistinctScores
        );
    }
}
~~~

Kết quả minh họa:

~~~text
id score row rank dense
A01 500 1 1 1
A02 400 2 2 2
A03 400 3 2 2
A04 300 4 4 3
A05 300 5 4 3
A06 100 6 6 4
Top 2 rows: [A01, A02]
Top 2 with ties: [A01, A02, A03]
Top 2 distinct scores: [A01, A02, A03]
~~~

### 6.1. Giải thích thuật toán

- `ORDER` giúp hiển thị tái lập được, nhưng phép **so đồng hạng** chỉ kiểm tra `score`.
- `rowNumber` tăng sau mỗi dòng; A02 và A03 có row number khác nhau.
- Khi score mới xuất hiện, `currentRank = rowNumber`. Vì score 400 chiếm vị trí 2 và 3, score 300 bắt đầu ở **rank 4**.
- `currentDenseRank++` chỉ tăng mỗi lần gặp **mức score mới**, nên score 300 nhận dense rank 3.
- `HashSet` kiểm tra ID trùng trong **một nhóm đã xác định**. Với dữ liệu thực tế có nhiều phiên bản, bước chọn bản ghi hợp lệ cuối cùng theo business key/revision cần được thực hiện **trước** ranking.
- `List.copyOf` trả danh sách không thể sửa từ ngoài; kết quả đã tính không bị đổi tình cờ do cập nhật list.

Hàm `rankOneGroup` được thiết kế cho **một nhóm duy nhất**; nó từ chối dữ liệu trộn nhiều `groupId`. Khi cần “Top-K mỗi nhóm”, phải nhóm/partition trước rồi áp dụng logic riêng trong từng nhóm.

### 6.2. Độ phức tạp và phạm vi

Phần sort trên `N` bản ghi cần khoảng \(O(N\log N)\) thời gian. Ví dụ giữ danh sách input, danh sách đã sort, tập ID và output nên bộ nhớ tăng \(O(N)\). Nó thích hợp học thuật và batch nhỏ/vừa, **không tự đáp ứng đầu vào lớn hơn RAM**.

Nếu input đã được **sắp theo khóa xếp hạng và khóa hiển thị**, có thể duyệt tuần tự, giữ score trước đó, rank hiện tại và dense rank hiện tại, rồi ghi kết quả tăng dần. Trạng thái đánh số có thể gần \(O(1)\) theo số dòng (ngoài buffer và record hiện tại), với điều kiện **thứ tự đầu vào được bảo đảm và kiểm chứng**.

## 7. SQL: ba window function và cách chọn Top-K

### 7.1. Ranking theo từng nhóm

Giả sử bảng `learner_scores` đã có **một bản ghi hiện hành hợp lệ** cho mỗi `(group_id, learner_id)`:

~~~sql
SELECT
    group_id,
    learner_id,
    score,
    ROW_NUMBER() OVER (
        PARTITION BY group_id
        ORDER BY score DESC, learner_id ASC
    ) AS row_number,
    RANK() OVER (
        PARTITION BY group_id
        ORDER BY score DESC
    ) AS rank_value,
    DENSE_RANK() OVER (
        PARTITION BY group_id
        ORDER BY score DESC
    ) AS dense_rank_value
FROM learner_scores
WHERE score IS NOT NULL;
~~~

**Vì sao ba window không dùng cùng ORDER BY?**

Trong SQL, các bản ghi là **peer** nếu tất cả biểu thức trong `ORDER BY` của **window function đó** bằng nhau.

- `ROW_NUMBER` dùng thêm `learner_id` để tạo thứ tự dòng có thể tái lập.
- `RANK` và `DENSE_RANK` chỉ dùng `score` vì **đồng hạng được xác định theo điểm**.

Nếu viết `RANK() OVER (ORDER BY score DESC, learner_id ASC)`, A02 và A03 **không còn đồng hạng**, vì tuple `(400, A02)` khác `(400, A03)`. Đó là lỗi thường gặp khi cố dùng một bộ tiêu chí ORDER BY cho mọi kiểu ranking.

`PARTITION BY group_id` đặt lại hạng từ 1 cho từng nhóm. Nếu bỏ nó, ranking có thể được tính **trên toàn bộ các lớp**.

### 7.2. Top 2 gồm người đồng điểm

~~~sql
WITH ranked AS (
    SELECT
        group_id,
        learner_id,
        score,
        RANK() OVER (
            PARTITION BY group_id
            ORDER BY score DESC
        ) AS rank_value
    FROM learner_scores
    WHERE score IS NOT NULL
)
SELECT group_id, learner_id, score, rank_value
FROM ranked
WHERE rank_value <= 2
ORDER BY group_id, score DESC, learner_id ASC;
~~~

Kết quả của nhóm JAVA-A là A01, A02, A03. Muốn **đúng hai dòng**, lọc `ROW_NUMBER <= 2` theo thứ tự toàn phần; muốn **hai mức điểm**, lọc `DENSE_RANK <= 2`.

Các hệ SQL có thể có cú pháp Top-K with ties riêng, nhưng phải kiểm tra **ý nghĩa hòa theo ORDER BY** của cơ sở dữ liệu. Nếu thêm ID vào danh sách sort của mệnh đề xử lý ties, các bản ghi có thể không còn được coi là đồng hạng theo score.

### 7.3. Null, dữ liệu thập phân và phân trang

Thứ tự `NULL` mặc định có thể khác giữa các hệ quản trị. Ví dụ lọc `score IS NOT NULL` vì bảng xếp hạng chỉ dành cho người có điểm hợp lệ. Nếu nghiệp vụ cần xếp người chưa có điểm, phải mô tả rõ null có đứng cuối, được giữ ở danh sách riêng hay bị loại.

Với `double` hoặc `float`, việc so điểm có thể bị ảnh hưởng bởi sai số dấu phẩy động, `NaN` hoặc vô cực. Nếu bài toán yêu cầu chính xác theo hai chữ số thập phân, cân nhắc **điểm nguyên theo đơn vị nhỏ** hoặc `BigDecimal` với quy tắc làm tròn và so sánh thống nhất. Không dùng một `epsilon` tùy tiện trong comparator nếu nó gây vi phạm tính bắc cầu của thứ tự.

Để phân trang, cần thứ tự toàn phần ở bước xuất dữ liệu. `LIMIT/OFFSET` trên dữ liệu thay đổi có thể làm dòng dịch giữa các trang; với yêu cầu nhất quán, dùng **snapshot/version** hoặc cursor/keyset theo khóa sort ổn định.

## 8. Bản gửi lại, bản cập nhật và xếp hạng trong streaming

### 8.1. Loại trùng đúng loại khóa trước ranking

Nếu một sự kiện “A02 đạt 400 điểm” được gửi lại sau lỗi mạng, đó không phải một người học thứ bảy. Cần tách:

- **`eventId`:** định danh một lần phát sinh sự kiện, hỗ trợ xử lý delivery lặp.
- **`(groupId, learnerId, assessmentId)`:** khóa nghiệp vụ cho điểm của người học trong một bài đánh giá.
- **`revision`:** phiên bản cập nhật cùng một thực thể/điểm theo chính sách nguồn.

Nếu hai bản ghi cùng business key nhưng khác revision, có thể là **cập nhật hợp lệ**. Không loại revision mới chỉ vì learner ID đã xuất hiện. Nếu cùng key/revision nhưng điểm khác nhau, cần báo xung đột hoặc đối soát nguồn, không chọn ngẫu nhiên.

Đối với bảng hạng hiện hành, nên xếp trên **snapshot trạng thái cuối hợp lệ** của từng người, thay vì xếp trực tiếp mọi event trong log.

### 8.2. Một điểm cập nhật có thể làm nhiều người đổi hạng

Giả sử A04 tăng từ 300 lên 450:

| Người học | Điểm sau cập nhật | RANK mới |
| --- | ---: | ---: |
| A01 | 500 | 1 |
| A04 | 450 | 2 |
| A02 | 400 | 3 |
| A03 | 400 | 3 |
| A05 | 300 | 5 |
| A06 | 100 | 6 |

A04 đổi hạng, nhưng A02, A03 và A05 cũng đổi số hạng dù score không thay đổi. Nếu streaming chỉ phát update của A04 rồi giữ nguyên hạng các bản ghi khác, bảng sẽ **không nhất quán**.

Có thể dùng cấu trúc duy trì thứ tự theo trạng thái, tính lại nhóm bị ảnh hưởng hoặc phát **snapshot ranking có phiên bản**. Phải mô tả consumer sẽ nhận **upsert, delete/retraction, snapshot replacement** hay thông báo hiệu chỉnh như thế nào.

### 8.3. Event time, watermark và cửa sổ

Một yêu cầu khác: “Top 10 giao dịch theo số tiền trong **mỗi giờ phát sinh**”. Khóa nhóm và thứ tự lúc này là:

~~~text
windowKey = (accountId, eventTimeWindow)
rankKey   = (amountVnd DESC)
display   = (amountVnd DESC, transactionId ASC)
~~~

Giao dịch phát sinh lúc 10:59 nhưng đến lúc 11:03 vẫn thuộc cửa sổ **[10:00, 11:00)** theo **event time**, nếu chính sách dữ liệu muộn cho phép tiếp nhận. Xử lý theo **processing time** có thể gắn nhầm sang giờ 11:00.

Trong streaming:

1. **Window definition:** tumbling/sliding/session, thời lượng và timezone.
2. **Watermark:** ước lượng tiến triển event time để phát hoặc đóng cửa sổ theo quy tắc; không chứng minh chắc chắn mọi sự kiện cũ đã tới.
3. **Allowed lateness:** khoảng chấp nhận/cập nhật dữ liệu muộn theo hợp đồng.
4. **State retention:** thời điểm có thể loại khóa, kết quả tạm hoặc bản đã chốt.
5. **Correction:** khi sự kiện muộn thay đổi Top-K, ghi bản hiệu chỉnh với version và xử lý các hạng cũ.
6. **Replay:** cùng input snapshot, rule version và trạng thái phải tái lập kết quả.

Nếu bảng xếp hạng được dùng để trao giải, việc công bố “tạm thời” hay “đã chốt” là một quyết định **nghiệp vụ**, không chỉ là cấu hình watermark.

### 8.4. Top-K với update/delete khó hơn append-only

Heap kích thước K phù hợp với **Top-K append-only** khi mỗi bản ghi chỉ xuất hiện một lần và không thay đổi. Nếu người trong Top-K bị giảm điểm/xóa, người ngoài Top-K có thể cần được đưa vào. Nếu bộ xử lý chỉ giữ K người hiện tại và không có cách tra cứu các người ngoài K, nó không biết ai sẽ thay thế.

Vì vậy cần biết đầu vào là **append-only**, **upsert theo revision**, **delete/retraction** hay **cửa sổ trượt**. Các trường hợp cập nhật cần trạng thái bổ sung, index thứ tự, khả năng đọc lại nguồn hoặc tính lại nhóm/cửa sổ.

## 9. Chi phí bộ nhớ, xử lý phân tán và checkpoint

### 9.1. So sánh thuật toán

| Bài toán | Cách tiếp cận | Bộ nhớ đặc trưng | Giới hạn |
| --- | --- | --- | --- |
| Sort toàn bộ N bản ghi | Sort trong bộ nhớ | \(O(N)\) | Dữ liệu vượt heap cần external sort |
| Đúng Top-K append-only | Min-heap kích thước K | \(O(K)\) | Chỉ giữ đúng K theo comparator |
| Rank dữ liệu đã được sort | Quét tuần tự và ghi ra sink | Gần \(O(1)\) trạng thái đánh số | Phải có thứ tự nguồn đã xác nhận |
| Top-K bao gồm toàn bộ người hòa | Xác định ngưỡng, ghi mọi người đạt ngưỡng | Có thể cần nguồn phát lại hoặc spill | Output có thể vượt K rất nhiều |
| Ranking nhiều nhóm | Partition theo groupId rồi rank | Theo nhóm/trạng thái đang giữ | Nhóm nóng gây lệch tải |
| Ranking có update, delete, late event | State/index theo khóa và phiên bản | Theo cardinality và retention | Phải cập nhật những hạng bị ảnh hưởng |

Một min-heap kích thước K cho Top-K đúng K thường có thời gian \(O(N\log K)\) khi dữ liệu append-only và K nhỏ hơn N. Sort toàn tập có thời gian \(O(N\log N)\), còn rank trên tập đã sort có thể xử lý \(O(N)\) lượt quét.

Khi đầu vào lớn hơn RAM, dùng **external merge sort**: đọc chunk vừa bộ nhớ, sort từng chunk, ghi các run xuống đĩa, sau đó merge có giới hạn buffer/file descriptor và gán rank khi duyệt kết quả đã sắp. Không chuyển tất cả dữ liệu vào `List` rồi gọi `sorted` nếu bộ nhớ không đủ.

### 9.2. Rank phân tán và kết quả toàn cục

Nếu mỗi worker giữ một partition đầu vào, có thể chọn ứng viên **Top-K cục bộ** rồi hợp nhất thành Top-K toàn cục cho trường hợp **đúng K dòng theo comparator toàn phần**. Nhưng với **hòa ranh giới**, chỉ gửi đúng K bản ghi cục bộ có thể làm mất các ứng viên bằng điểm ngưỡng cần được đưa vào kết quả. Khi đó phải có cơ chế **truyền ngưỡng, đọc lại dữ liệu hoặc giữ thêm các tie candidates**.

Với “Top-K mỗi lớp”, phân vùng theo `groupId` giúp nhóm các bản ghi liên quan trước khi xếp. Dẫu vậy, một lớp có hàng triệu người vẫn có thể quá tải một worker; cần xử lý theo nhiều bước, sort ngoài bộ nhớ hoặc chuyển một phần tính toán.

Tất cả worker cần thống nhất **schema/contract version, quy tắc làm tròn, comparator, khóa định danh và thời gian hiệu lực**, nếu không kết quả hợp nhất có thể khác kết quả khi chạy một máy.

### 9.3. Backpressure, checkpoint và ghi đích

Nếu nguồn cập nhật điểm với 20.000 sự kiện/giây nhưng pipeline chỉ xử lý 12.000 sự kiện/giây, backlog tăng **8.000 sự kiện/giây** nếu tốc độ duy trì. Hàng đợi không giới hạn RAM sẽ làm tăng áp lực bộ nhớ. Giải pháp có thể gồm **bounded queues, rate control, state backend/spill, partition lại và xử lý nhóm nóng**.

Để đầu ra không bị nhân bản khi restart:

- Ghi theo **khóa ổn định**, ví dụ `(groupId, windowStart, learnerId)` và `rankingVersion` tương ứng với snapshot.
- Dùng **upsert hoặc snapshot replacement** thay cho append vô điều kiện mỗi lần replay.
- Bảo đảm **checkpoint/state và sink** nhất quán theo khả năng hệ thống; một engine báo exactly-once ở state nội bộ không tự bảo đảm API ngoài cũng đúng một lần.
- Theo dõi **input/processing rate, lag, state size, số correction, checkpoint duration, số khóa/tie lớn, spill và lỗi sink**.

Đối với ranking động, có thể cần phát **retraction** cho hạng cũ hoặc đánh dấu snapshot trước là đã hết hiệu lực. Đây là hợp đồng mà consumer phải biết để không trưng bày kết quả cũ lẫn kết quả mới.

## 10. Kiểm thử và đối soát

### 10.1. Ma trận tình huống

| Tình huống | Kỳ vọng | Lỗi điển hình |
| --- | --- | --- |
| Score [500,400,400,300,300,100] | RANK [1,2,2,4,4,6], DENSE [1,2,2,3,3,4] | Đánh số tiếp tục không đúng |
| A02 và A03 cùng 400 | Đồng rank 2, khác row number | Đưa learnerId vào ORDER BY của RANK |
| Top 2 đúng 2 người | A01, A02 theo display order | Kết quả đổi khi input đảo |
| Top 2 gồm hòa ranh giới | A01, A02, A03 | `limit(2)` bỏ A03 |
| Top 3 mức điểm | A01, A02, A03, A04, A05 | Nhầm DENSE_RANK với RANK |
| Hai lớp có cùng điểm | Xếp hạng độc lập trong từng lớp | Quên `PARTITION BY groupId` |
| Event bị gửi lặp | Không tạo người học mới | Xếp trực tiếp event log chưa dedup |
| Một learner có revision mới | Chọn phiên bản hợp lệ, tính lại hạng | Giữ bản cũ hoặc cộng điểm đôi |
| Revision trùng nhưng score xung đột | Báo lỗi và đối soát nguồn | Giữ bản đầu/đến sau tùy tiện |
| Null, NaN hoặc điểm sai kiểu | Reject/loại theo hợp đồng | Thứ tự hoặc hạng không xác định |
| A04 tăng 300 lên 450 | Cập nhật hạng của những người bị ảnh hưởng | Chỉ sửa hạng A04 |
| Dữ liệu đến muộn sau khi công bố | Correction theo event-time policy | Xếp lại theo processing time |
| Nhiều người hòa tại ngưỡng K | Output có thể >K | Heap K làm rơi người đồng hạng |
| Crash sau khi ghi output | Replay không phát nhiều snapshot sai | Append lại không idempotent |

### 10.2. Những bất biến nên kiểm tra

**Bất biến 1 — Bảo toàn số dòng.** Bước sort/rank thuần túy không tự tạo hay xóa bản ghi. Với N đầu vào hợp lệ và không có lọc/dedup/explode, có N dòng đầu ra.

**Bất biến 2 — Không tăng điểm theo thứ tự giảm.** Nếu đã sort giảm theo điểm, `score[i] >= score[i+1]` cho mọi cặp kề nhau.

**Bất biến 3 — ROW_NUMBER duy nhất.** Trong mỗi nhóm có N dòng thì row number là 1 đến N, mỗi số xuất hiện đúng một lần.

**Bất biến 4 — Đồng điểm đồng rank.** Hai bản ghi có cùng score trong cùng nhóm phải có `RANK` và `DENSE_RANK` bằng nhau nếu businessRankKey chỉ chứa score.

**Bất biến 5 — Rank bỏ khoảng trống.** Nếu một nhóm score ở hạng r có m người, nhóm score thấp hơn tiếp theo bắt đầu với `RANK = r+m`; `DENSE_RANK` chỉ tăng thêm 1.

**Bất biến 6 — Tái lập được.** Cùng snapshot, contract version và tie policy phải tạo cùng thứ hạng, bất kể thứ tự đọc, partition hay số worker.

**Bất biến 7 — Kết quả Top-K theo hợp đồng.** Đúng K dòng có không quá K dòng; Top-K with ties có thể vượt K; Top-K distinct levels không được bỏ một mức điểm cao hơn để lấy mức thấp hơn.

### 10.3. Đối soát tập ví dụ

~~~text
Số người:                   6
Tổng điểm:                  2000
Các mức điểm phân biệt:     500, 400, 300, 100

ROW_NUMBER:                1, 2, 3, 4, 5, 6
RANK:                      1, 2, 2, 4, 4, 6
DENSE_RANK:                1, 2, 2, 3, 3, 4

Top 2 dòng:                A01, A02
Top 2 gồm đồng điểm:       A01, A02, A03
Top 3 mức điểm:            A01, A02, A03, A04, A05
~~~

Khi nghiệm thu, so sánh **ID + score + rank + version**, không chỉ so mảng rank. Nếu hai người bị tráo ID mà số điểm giống nhau, chỉ kiểm tra mảng rank sẽ không phát hiện lỗi hiển thị hoặc gắn nhầm kết quả.

## 11. Bài tập vận dụng

**Bài 1 — Tính ba kiểu rank.** Cho điểm `[100,90,90,80,70,70]` đã sắp giảm. Tính ba dãy thứ hạng.

**Đáp án:** `ROW_NUMBER = [1,2,3,4,5,6]`; `RANK = [1,2,2,4,5,5]`; `DENSE_RANK = [1,2,2,3,4,4]`.

**Bài 2 — Top-K.** Có A=100, B=95, C=95, D=90. Top 2 **đúng hai người** và Top 2 **bao gồm hòa ranh giới** khác nhau thế nào?

**Đáp án:** Đúng hai người: A và B theo tie-break ID; gồm hòa ranh giới: A, B và C.

**Bài 3 — SQL.** Vì sao `RANK() OVER (ORDER BY score DESC, learner_id ASC)` có thể làm B và C khác hạng khi cùng 95 điểm?

**Đáp án:** Vì `ORDER BY` của window so cả tuple `(score, learner_id)`; B và C khác ID nên không thuộc cùng peer group. Dùng `ORDER BY score DESC` cho phép tính rank theo điểm; dùng ID để sắp hiển thị hoặc để tính row number riêng.

**Bài 4 — Cập nhật trạng thái.** Một người tăng từ 70 lên 110 điểm. Có đủ để chỉ cập nhật hạng của họ không?

**Đáp án:** Không nhất thiết. Người khác có thể đổi hạng dù không đổi điểm. Cần tính lại các hạng bị ảnh hưởng hoặc phát snapshot có version mới.

**Bài 5 — Phân nhóm.** Muốn Top 5 từng lớp nhưng dữ liệu nằm trên nhiều worker, có thể lấy Top 5 toàn hệ thống rồi chia lớp không?

**Đáp án:** Không. Việc rút gọn toàn cục có thể loại hết ứng viên hợp lệ của một lớp. Phải tổ chức phép rank theo `groupId` hoặc tổng hợp ứng viên theo từng lớp.

**Bài 6 — Bộ nhớ.** Dùng min-heap K=10 nhưng cam kết trả mọi người cùng điểm với người thứ 10. Có thể chỉ giữ tối đa 10 phần tử mà vẫn luôn đầy đủ không?

**Đáp án:** Không trong mọi trường hợp. Số người hòa ngưỡng có thể lớn; cần đọc lại nguồn, spill, lưu thêm trạng thái hoặc cơ chế xuất tuần tự theo ngưỡng.

**Bài 7 — Streaming.** Bảng Top 10 theo event time đã phát, sau đó đến một sự kiện giá trị cao thuộc cửa sổ cũ. Cần thiết kế gì?

**Gợi ý:** Watermark/allowed lateness, trạng thái để tính lại ranking, output version hoặc retraction/upsert, tính idempotent khi replay và cơ chế consumer cập nhật bản đã công bố.

---

**Ghi nhớ:** Muốn xếp hạng đúng phải chốt **đơn vị điểm, phạm vi nhóm, ngữ nghĩa bằng nhau và chính sách phá hòa**. `ROW_NUMBER` đánh số từng dòng, `RANK` đồng hạng có khoảng trống, `DENSE_RANK` đồng hạng không khoảng trống. Top-K phải nói rõ có lấy mọi bản ghi bằng điểm ranh giới hay không. Trong DATA_PROCESSING, kết quả đáng tin còn phụ thuộc **dedup/revision, event time, tính xác định, quản lý trạng thái, bộ nhớ, checkpoint và khả năng đối soát**.
