# Nguyên lý chuồng bồ câu nhìn từ quan hệ giữa hai lực lượng

Nguyên lý chuồng bồ câu phát biểu một sự thật đơn giản về số lượng: nếu phân `n+1` đối tượng vào `n` ngăn, ít nhất một ngăn phải chứa từ hai đối tượng trở lên. Ý nghĩa sâu hơn của nguyên lý nằm ở quan hệ giữa lực lượng của hai tập hợp. Khi một tập hữu hạn có nhiều phần tử hơn tập đích, không thể gán mỗi phần tử nguồn tới một phần tử đích khác nhau. Bất kỳ phép gán nào cũng phải có ít nhất hai đầu vào chung một đầu ra.

Cách nhìn bằng hàm số và lực lượng giúp ta nhận ra nguyên lý này trong nhiều bài toán khoa học máy tính: va chạm hàm băm, phân nhóm dữ liệu, giới hạn số mã định danh, phân phối tác vụ và chứng minh sự tồn tại của hai phần tử có cùng một thuộc tính. Đây là một công cụ chứng minh tồn tại: ta không nhất thiết phải chỉ ra chính xác hai đối tượng nào trùng nhau, nhưng có thể chứng minh chắc chắn rằng một cặp như vậy phải tồn tại.

## 1. Lực lượng của tập hữu hạn

Lực lượng của một tập hữu hạn `A`, ký hiệu `|A|`, là số phần tử phân biệt của tập đó. Ví dụ:

\[
A=\{a,b,c\}\quad\Rightarrow\quad |A|=3.
\]

Hai tập hữu hạn có cùng lực lượng nếu có thể ghép từng phần tử của tập này với đúng một phần tử của tập kia và không bỏ sót phần tử nào. Phép ghép đó là một song ánh.

Với các tập hữu hạn:

- Nếu `|A| = |B|`, tồn tại một song ánh giữa `A` và `B`.
- Nếu `|A| ≤ |B|`, tồn tại một đơn ánh từ `A` vào `B`.
- Nếu `|A| > |B|`, không tồn tại đơn ánh từ `A` vào `B`.

Điều cuối là nền tảng của nguyên lý chuồng bồ câu. Một tập nguồn có nhiều phần tử hơn tập đích không thể gán mỗi phần tử nguồn tới một đích riêng biệt.

## 2. Phát biểu cơ bản của nguyên lý chuồng bồ câu

Nếu đặt `n+1` đối tượng vào `n` ngăn, thì ít nhất một ngăn chứa ít nhất hai đối tượng.

Có thể viết bằng lực lượng:

\[
|A|=n+1,\quad |B|=n,
\]

và nếu mỗi đối tượng trong `A` được gán vào một ngăn trong `B` bởi hàm `f:A→B`, thì tồn tại hai phần tử phân biệt `a₁,a₂∈A` sao cho:

\[
a_1\ne a_2\quad\text{và}\quad f(a_1)=f(a_2).
\]

Nói cách khác, hàm `f` không thể đơn ánh.

**Ví dụ trực quan:** có 13 người và 12 tháng trong năm. Gán mỗi người vào tháng sinh của họ. Vì số người nhiều hơn số tháng, phải có ít nhất hai người sinh cùng tháng. Nguyên lý bảo đảm sự tồn tại của cặp người đó mà không cần biết ngày sinh cụ thể.

Nguyên lý không nói rằng tất cả đối tượng phải dồn vào một ngăn, cũng không cho biết ngăn nào chứa nhiều nhất. Nó chỉ bảo đảm có ít nhất một ngăn nhận từ hai đối tượng trở lên.

## 3. Chứng minh bằng quan hệ giữa hai lực lượng

Giả sử có `n+1` đối tượng và `n` ngăn. Mỗi đối tượng được đặt vào đúng một ngăn. Ta muốn chứng minh có ít nhất hai đối tượng nằm trong cùng một ngăn.

Giả sử ngược lại rằng mỗi ngăn chứa nhiều nhất một đối tượng. Khi đó tổng số đối tượng trong tất cả `n` ngăn không vượt quá:

\[
1+1+\cdots+1=n.
\]

Nhưng ban đầu có `n+1` đối tượng. Ta thu được mâu thuẫn. Vì vậy, phải có ít nhất một ngăn chứa ít nhất hai đối tượng.

Có thể diễn đạt bằng hàm. Gọi `A` là tập đối tượng, `B` là tập ngăn và `f:A→B` gán mỗi đối tượng tới ngăn chứa nó. Nếu không có hai đối tượng nào chung ngăn, `f` phải đơn ánh. Nhưng `|A|>|B|`, nên không thể tồn tại đơn ánh như vậy. Do đó `f` không đơn ánh, tức tồn tại `a₁≠a₂` mà `f(a₁)=f(a₂)`.

Chứng minh này cho thấy nguyên lý chuồng bồ câu thực chất là hệ quả của định nghĩa đơn ánh và quan hệ lực lượng giữa hai tập hữu hạn.

## 4. Phiên bản tổng quát: phân phối nhiều đối tượng vào nhiều ngăn

Giả sử có `N` đối tượng được phân vào `k` ngăn, với `k>0`. Khi đó ít nhất một ngăn chứa không ít hơn:

\[
\boxed{\left\lceil\frac{N}{k}\right\rceil}
\]

đối tượng.

Đây là nguyên lý chuồng bồ câu tổng quát. Dấu trần xuất hiện vì số đối tượng trong mỗi ngăn là số nguyên; nếu trung bình không nguyên, một ngăn phải đạt ít nhất số nguyên kế tiếp.

**Chứng minh:** giả sử mọi ngăn đều chứa ít hơn `⌈N/k⌉` đối tượng. Vì số lượng là số nguyên, mỗi ngăn chứa nhiều nhất `⌈N/k⌉ - 1`. Tổng số đối tượng do đó không vượt quá:

\[
k\left(\left\lceil\frac Nk\right\rceil-1\right)<N,
\]

mâu thuẫn với việc đã phân đủ `N` đối tượng. Vì vậy có ít nhất một ngăn chứa ít nhất `⌈N/k⌉` đối tượng.

Ví dụ, phân 23 tác vụ vào 5 máy chủ. Ít nhất một máy chủ nhận:

\[
\left\lceil\frac{23}{5}\right\rceil=5
\]

tác vụ.

### Dạng giới hạn sức chứa

Một cách phát biểu tương đương rất hữu ích là: nếu mỗi ngăn chứa nhiều nhất `r` đối tượng, tổng số đối tượng không vượt quá `kr`. Do đó, nếu:

\[
N>kr,
\]

thì phải có ít nhất một ngăn chứa từ `r+1` đối tượng trở lên.

Ví dụ, nếu 8 phòng mỗi phòng được phép chứa tối đa 4 người, thì không thể xếp 33 người vào các phòng mà vẫn tuân thủ giới hạn. Vì `33 > 8×4`, ít nhất một phòng phải có hơn 4 người nếu tất cả 33 người đều được xếp vào 8 phòng.

## 5. Nhìn nguyên lý qua hàm từ tập nguồn đến tập đích

Trong nhiều bài toán, “ngăn” không phải một vật chứa vật lý mà là một giá trị phân loại. Ta có thể mô hình hóa quá trình bằng hàm:

\[
f:A\rightarrow B,
\]

trong đó:

- `A` là tập đối tượng cần phân loại.
- `B` là tập nhãn, nhóm hoặc giá trị có thể nhận.
- `f(a)` cho biết đối tượng `a` thuộc nhóm nào.

Nếu `A` và `B` hữu hạn, `|A|>|B|` thì `f` không thể đơn ánh. Vì vậy, có ít nhất hai đối tượng khác nhau có cùng giá trị hàm.

Các cách diễn đạt sau là tương đương trong bối cảnh tập hữu hạn:

- Có nhiều đầu vào hơn số giá trị đầu ra có thể có.
- Không thể gán mỗi đầu vào một giá trị khác nhau.
- Hàm không đơn ánh.
- Có ít nhất một va chạm: hai đầu vào phân biệt có cùng đầu ra.

Đây là lý do nguyên lý chuồng bồ câu xuất hiện tự nhiên trong bài toán về hàm số, mã hóa và phân loại dữ liệu.

### Phân biệt với tính toàn ánh

Đơn ánh nói rằng hai đầu vào khác nhau không được có cùng đầu ra. Toàn ánh nói rằng mọi phần tử của đối miền đều được ít nhất một đầu vào ánh xạ tới.

Với các tập hữu hạn:

- Nếu `|A|>|B|`, không có hàm đơn ánh từ `A` đến `B`.
- Nếu `|A|<|B|`, không có hàm toàn ánh từ `A` đến `B`.
- Nếu `|A|=|B|`, một hàm từ `A` đến `B` đơn ánh khi và chỉ khi nó toàn ánh.

Lưu ý: nguyên lý chuồng bồ câu bảo đảm một hàm cụ thể không đơn ánh khi miền có lực lượng lớn hơn đối miền. Nó không nói rằng mọi hàm từ một tập nhỏ hơn sang tập lớn hơn đều toàn ánh; điều đó là không thể với tập hữu hạn có lực lượng nhỏ hơn.

## 6. Ví dụ: va chạm trong hàm băm

Giả sử bảng băm có 1.000 bucket, được đánh chỉ số từ 0 đến 999. Nếu ta đưa 1.001 khóa phân biệt vào hàm băm ánh xạ mỗi khóa tới một bucket, thì theo nguyên lý chuồng bồ câu, ít nhất hai khóa phải có cùng chỉ số bucket.

Mô hình:

\[
f:\text{Keys}\rightarrow\{0,1,\ldots,999\}.
\]

Nếu `|Keys|=1001`, còn tập bucket có 1.000 phần tử, thì tồn tại `k₁≠k₂` sao cho:

\[
f(k_1)=f(k_2).
\]

Đó là va chạm hàm băm (*hash collision*). Va chạm không nhất thiết có nghĩa hai khóa bằng nhau; nó chỉ có nghĩa hai khóa khác nhau được ánh xạ tới cùng bucket.

```java
import java.util.ArrayList;
import java.util.List;

public class HashBucketExample {
    public static void main(String[] args) {
        int bucketCount = 1_000;
        List<Integer>[] buckets = new List[bucketCount];

        for (int i = 0; i < bucketCount; i++) {
            buckets[i] = new ArrayList<>();
        }

        // 1,001 distinct keys are mapped into 1,000 buckets.
        for (int key = 0; key <= 1_000; key++) {
            int bucket = Math.floorMod(Integer.hashCode(key), bucketCount);
            buckets[bucket].add(key);
        }

        for (int i = 0; i < bucketCount; i++) {
            if (buckets[i].size() >= 2) {
                System.out.println("Collision in bucket " + i + ": " + buckets[i]);
            }
        }
    }
}
```

Ví dụ dùng `Integer.hashCode` và `floorMod` để minh họa việc ánh xạ khóa vào bucket. Kết luận có va chạm không phụ thuộc vào cách chọn hàm băm cụ thể: bất kỳ hàm nào ánh xạ 1.001 khóa phân biệt vào 1.000 bucket cũng phải có va chạm.

Trong triển khai thật, cấu trúc bảng băm phải xử lý va chạm, chẳng hạn bằng chaining (mỗi bucket chứa một danh sách) hoặc open addressing (tìm vị trí khác theo quy tắc dò). Nguyên lý chuồng bồ câu cho biết va chạm không thể tránh tuyệt đối khi số khóa lớn hơn số bucket; thiết kế tốt tập trung kiểm soát chi phí và phân bố va chạm.

## 7. Ví dụ: hai số có cùng phần dư

Cho `n+1` số nguyên bất kỳ. Xét phần dư của mỗi số khi chia cho `n`. Chỉ có `n` phần dư có thể có:

\[
0,1,2,\ldots,n-1.
\]

Xem mỗi phần dư là một ngăn và mỗi số nguyên là một đối tượng. Có `n+1` số nhưng chỉ `n` phần dư, nên tồn tại hai số phân biệt theo vị trí, gọi là `a` và `b`, có cùng phần dư khi chia cho `n`.

Do đó:

\[
a\equiv b\pmod n
\quad\Rightarrow\quad
n\mid(a-b).
\]

Vì vậy, trong `n+1` số nguyên bất kỳ, luôn có một cặp mà hiệu của chúng chia hết cho `n`. Nếu hai giá trị số cũng khác nhau, hiệu là một bội khác 0 của `n`.

Ví dụ, xét 6 số nguyên và lấy phần dư modulo 5. Vì chỉ có 5 phần dư nên ít nhất hai số có cùng phần dư. Nếu các số là `2, 7, 11, 18, 22, 27`, cặp `2` và `7` cùng dư 2 khi chia cho 5; hiệu `7-2=5` chia hết cho 5.

Đây là một cách chứng minh tồn tại thường dùng trong số học và toán rời rạc: phân loại các đối tượng theo phần dư, màu sắc hoặc một thuộc tính hữu hạn.

## 8. Ví dụ: số người và tháng sinh

Có 12 tháng trong năm. Nếu một nhóm có 13 người, gán mỗi người vào tháng sinh tương ứng. Vì 13 lớn hơn 12, ít nhất hai người sinh cùng tháng.

Nếu có 25 người và 12 tháng, phiên bản tổng quát cho biết ít nhất một tháng có:

\[
\left\lceil\frac{25}{12}\right\rceil=3
\]

người sinh trong tháng đó.

Điều này là bảo đảm chắc chắn, không phải kết luận xác suất. Với 12 người, ta không thể kết luận chắc chắn có hai người cùng tháng; tất cả 12 người vẫn có thể sinh ở 12 tháng khác nhau. Xác suất trùng tháng là một câu hỏi khác, cần mô hình xác suất.

## 9. Ví dụ trên đồ thị: hai đỉnh có cùng bậc

Trong một đồ thị vô hướng đơn có `n ≥ 2` đỉnh, bậc của mỗi đỉnh là một số nguyên từ 0 đến `n-1`. Tuy nhiên, một đồ thị không thể đồng thời có một đỉnh bậc 0 và một đỉnh bậc `n-1`: đỉnh bậc `n-1` nối với tất cả đỉnh khác, nên đỉnh bậc 0 không thể tồn tại.

Vì vậy, các giá trị bậc có thể xuất hiện nằm trong một trong hai tập:

\[
\{0,1,\ldots,n-2\}
\quad\text{hoặc}\quad
\{1,2,\ldots,n-1\}.
\]

Mỗi tập có `n-1` giá trị có thể, nhưng đồ thị có `n` đỉnh. Theo nguyên lý chuồng bồ câu, ít nhất hai đỉnh có cùng bậc.

Ví dụ này cho thấy đôi khi cần chứng minh số ngăn thực sự ít hơn miền giá trị bề ngoài. Nếu chỉ đếm `n` giá trị từ 0 đến `n-1`, ta chưa đủ cơ sở để kết luận có hai đỉnh cùng bậc. Việc loại trừ khả năng hai giá trị cực biên cùng xuất hiện mới tạo ra `n-1` ngăn.

## 10. Cách xây dựng chứng minh bằng nguyên lý chuồng bồ câu

Khi muốn chứng minh hai đối tượng phải có cùng một thuộc tính, hãy thực hiện:

1. **Xác định tập đối tượng:** những phần tử nào đang được phân loại?
2. **Chọn thuộc tính phân loại:** mỗi đối tượng được gán vào nhóm nào, ví dụ tháng sinh, phần dư, bucket, màu hoặc bậc.
3. **Xác định tập nhóm:** liệt kê mọi giá trị có thể của thuộc tính.
4. **Đếm hai lực lượng:** tính số đối tượng và số nhóm; nếu cần, chứng minh một số giá trị không thể xuất hiện để giảm số nhóm.
5. **So sánh:** nếu số đối tượng lớn hơn số nhóm, áp dụng nguyên lý chuồng bồ câu.
6. **Diễn giải kết luận:** chuyển việc có hai đối tượng cùng nhóm thành kết luận của bài toán.

Chọn cách phân nhóm là bước quan trọng nhất. Một phân nhóm quá rộng có thể không cho đủ chênh lệch lực lượng; một phân nhóm phù hợp sẽ làm lộ ra va chạm cần chứng minh.

## 11. Những giới hạn và trường hợp cần cẩn thận

### Phải có phép gán xác định

Để áp dụng nguyên lý, mỗi đối tượng phải được gán vào một ngăn. Nếu một đối tượng có thể thuộc nhiều nhóm, cần chọn một quy tắc gán cụ thể hoặc mô hình hóa bằng quan hệ phù hợp. Không thể chỉ nói “có nhiều đối tượng và ít nhóm” nếu chưa xác định đối tượng được phân loại như thế nào.

### Phải đếm đúng các giá trị có thể có

Nếu có 100 đối tượng nhưng thuộc 100 nhóm có thể có, nguyên lý cơ bản chưa bảo đảm va chạm. Nếu có 101 đối tượng và 100 nhóm thì va chạm được bảo đảm. Đôi khi cần chứng minh một số nhóm không thể xuất hiện để giảm số ngăn.

### Không suy ra hai đối tượng bằng nhau

Kết luận là hai đối tượng khác nhau có cùng nhãn hoặc thuộc cùng nhóm. Trong bài toán hàm băm, hai khóa có thể khác nhau nhưng cùng bucket. Trong ví dụ tháng sinh, hai người khác nhau có cùng tháng sinh. Đừng nhầm “cùng giá trị phân loại” với “cùng đối tượng”.

### Phân biệt bảo đảm tồn tại và xác suất

Nguyên lý chuồng bồ câu là kết luận tất định dựa trên số lượng. Nó không cần giả định các đối tượng được phân bố ngẫu nhiên. Bài toán xác suất hỏi khả năng xảy ra một cấu hình; nguyên lý chuồng bồ câu chứng minh cấu hình trùng lặp bắt buộc phải xảy ra khi số lượng vượt giới hạn.

## 12. Khi số lượng là vô hạn

Nguyên lý cơ bản thường được phát biểu cho số đối tượng và số ngăn hữu hạn. Có thể mở rộng một phần khi số đối tượng vô hạn nhưng số ngăn hữu hạn: nếu chia một tập vô hạn vào hữu hạn ngăn, ít nhất một ngăn phải chứa vô hạn đối tượng. Nếu mọi ngăn đều hữu hạn, hợp của hữu hạn tập hữu hạn sẽ hữu hạn, mâu thuẫn với việc tập đối tượng là vô hạn.

Tình huống có vô hạn ngăn cần cẩn thận hơn. Có thể ghép mỗi số tự nhiên vào một ngăn riêng có đánh số bằng chính số đó:

\[
f:\mathbb{N}\rightarrow\mathbb{N},\qquad f(n)=n.
\]

Khi đó có vô hạn đối tượng và vô hạn ngăn nhưng không có ngăn nào chứa hai đối tượng. Hai tập đều có lực lượng đếm được và hàm trên là song ánh.

Vì vậy, với tập vô hạn, câu hỏi cốt lõi vẫn là quan hệ lực lượng. Nếu `|A|>|B|` theo nghĩa lực lượng và có một ánh xạ `f:A→B`, ánh xạ đó không thể đơn ánh. Nhưng không thể chỉ dựa vào câu “cả hai đều vô hạn” để kết luận có va chạm; cần so sánh lực lượng của chúng.

## 13. Tự kiểm tra

1. Có 31 đối tượng được phân vào 30 nhóm. Kết luận tối thiểu nào được bảo đảm?
2. Có 100 tác vụ được phân vào 9 máy chủ. Ít nhất một máy chủ nhận bao nhiêu tác vụ?
3. Một hàm ánh xạ 51 khóa phân biệt vào 50 bucket có thể đơn ánh không? Vì sao?
4. Nếu `|A|<|B|` và `f:A→B`, điều gì không thể xảy ra với `f` nếu các tập hữu hạn?
5. Trong 11 số nguyên bất kỳ, hãy chứng minh tồn tại hai số có cùng phần dư khi chia cho 10.
6. Vì sao trong một đồ thị vô hướng đơn có `n` đỉnh, hai đỉnh phải có cùng bậc?
7. Nếu có vô hạn đối tượng và hữu hạn ngăn, có thể kết luận điều gì? Vì sao lập luận đó không áp dụng trực tiếp khi có vô hạn ngăn?
8. Va chạm hàm băm có nghĩa là hai khóa bằng nhau không? Giải thích.

**Gợi ý trả lời:**

1. Ít nhất một nhóm chứa từ 2 đối tượng trở lên.
2. Ít nhất `⌈100/9⌉ = 12` tác vụ.
3. Không. Vì số khóa lớn hơn số bucket, mọi ánh xạ đều có ít nhất hai khóa khác nhau chung bucket.
4. `f` không thể toàn ánh, vì đối miền có nhiều phần tử hơn miền xác định.
5. Chỉ có 10 phần dư từ 0 đến 9 nhưng có 11 số; hai số phải cùng phần dư.
6. Bậc có thể từ 0 đến `n-1`, nhưng không thể đồng thời xuất hiện bậc 0 và bậc `n-1`; do đó có nhiều nhất `n-1` giá trị bậc cho `n` đỉnh.
7. Ít nhất một ngăn chứa vô hạn đối tượng. Nếu số ngăn vô hạn, có thể ghép mỗi đối tượng với một ngăn riêng như ánh xạ đồng nhất trên `ℕ`.
8. Không. Hai khóa phân biệt có thể được ánh xạ tới cùng bucket; đó chính là va chạm.

## Kết luận

Nguyên lý chuồng bồ câu là hệ quả trực tiếp của quan hệ lực lượng: với hai tập hữu hạn `A` và `B`, nếu `|A|>|B|` thì mọi hàm `f:A→B` đều không đơn ánh, nên tồn tại hai đầu vào phân biệt có cùng đầu ra. Phiên bản tổng quát cho biết khi phân `N` đối tượng vào `k` ngăn, có ngăn chứa ít nhất `⌈N/k⌉` đối tượng. Bằng cách chọn thuộc tính phân loại phù hợp, ta có thể chứng minh va chạm trong hàm băm, hai số cùng phần dư, hai đỉnh cùng bậc hoặc một giới hạn tải trong hệ thống. Với tập vô hạn, cần so sánh lực lượng thay vì chỉ dựa vào việc cả hai phía đều vô hạn.
