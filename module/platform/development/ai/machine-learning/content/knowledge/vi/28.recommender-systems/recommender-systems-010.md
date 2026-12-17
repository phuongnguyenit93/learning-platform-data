# Chia dữ liệu theo thời gian và tránh đánh giá trên thông tin tương lai

Hệ gợi ý thường dự đoán người dùng sẽ tương tác với sản phẩm, nội dung hoặc dịch vụ nào tiếp theo. Dữ liệu tương tác có thứ tự thời gian: một lượt xem xảy ra trước một lượt mua, một bài học được hoàn thành trước khi hệ thống gợi ý bài tiếp theo, và mức độ phổ biến của sản phẩm thay đổi theo ngày. Vì vậy, cách chia train/test ngẫu nhiên theo từng dòng có thể tạo ra phép đánh giá không giống tình huống triển khai.

**Temporal split (chia dữ liệu theo thời gian)** giữ các tương tác cũ cho huấn luyện và dùng tương tác xảy ra sau đó để đánh giá. Cách chia này mô phỏng câu hỏi thực tế: nếu chỉ biết những gì đã xảy ra đến thời điểm T, hệ gợi ý có xếp hạng tốt những lựa chọn mà người dùng sẽ tương tác sau T hay không?

Trong module AI_MACHINE_LEARNING, chia dữ liệu theo thời gian là một phần của thiết kế đánh giá và kiểm soát leakage. Bài học trình bày cách chọn mốc thời gian, tạo train/validation/test, xây đặc trưng theo thông tin có sẵn tại thời điểm dự đoán, đánh giá top-K và kiểm tra các nguồn rò rỉ thường gặp trong hệ gợi ý.

Sau bài học, người học có thể:

1. Giải thích vì sao random split có thể làm sai lệch đánh giá hệ gợi ý.
2. Chọn global temporal split hoặc per-user temporal split theo mục tiêu triển khai.
3. Thiết kế train, validation và test theo mốc thời gian.
4. Xây đặc trưng người dùng, sản phẩm và ngữ cảnh chỉ từ dữ liệu đã có tại thời điểm dự đoán.
5. Phân biệt event time, ingestion time, label time và feature availability time.
6. Phát hiện leakage từ thống kê toàn tập, candidate generation, negative sampling và preprocessing.
7. Đánh giá ranking bằng Recall@K, Precision@K, NDCG@K, MAP@K và các metric phù hợp.
8. Mô phỏng rolling/expanding evaluation và quy trình cập nhật mô hình theo thời gian.
9. Phân tích cold-start, delayed feedback, drift và giới hạn của offline evaluation.

## 1. Vì sao hệ gợi ý cần chia dữ liệu theo thời gian?

Giả sử hệ thống ghi lại các sự kiện:

| Thời điểm | Người dùng | Sự kiện | Sản phẩm |
| --- | --- | --- | --- |
| 03/04 09:00 | U1 | xem | P1 |
| 03/04 09:10 | U1 | thêm giỏ | P1 |
| 04/04 12:00 | U1 | mua | P1 |
| 08/04 18:00 | U1 | xem | P2 |
| 09/04 08:00 | U1 | mua | P2 |

Nếu muốn dự đoán sản phẩm người dùng mua sau ngày 04/04, mô hình chỉ được sử dụng thông tin có thể biết đến thời điểm dự đoán. Sự kiện mua P2 ngày 09/04 là kết quả tương lai; không thể đưa nó vào lịch sử người dùng hoặc thống kê sản phẩm dùng để dự đoán tại ngày 04/04.

### 1.1. Random split có thể đảo lộn thời gian

Nếu chia từng dòng ngẫu nhiên, tương tác ngày 09/04 có thể nằm trong train còn tương tác ngày 08/04 nằm trong test. Mô hình khi đó được huấn luyện bằng thông tin xảy ra sau sự kiện cần dự đoán. Kết quả offline có thể tốt hơn khả năng thực tế khi triển khai.

Random split còn có thể đặt các tương tác của cùng người dùng hoặc cùng phiên vào cả train và test. Điều này không phải lúc nào cũng sai: nếu mục tiêu là dự đoán một tương tác ngẫu nhiên trong cùng phân phối và hệ thống có thể dùng toàn bộ các quan sát còn lại, cách chia có thể trả lời một câu hỏi khác. Nhưng nó không mô phỏng tốt việc dự đoán tương lai khi dữ liệu thay đổi theo thời gian.

### 1.2. Mục tiêu đánh giá phải khớp cách triển khai

Trước khi chia dữ liệu, hãy xác định:

- Hệ thống dự đoán tương tác tiếp theo của người dùng hiện tại hay của người dùng mới?
- Mô hình được cập nhật mỗi ngày, mỗi tuần hay giữ cố định trong một khoảng thời gian?
- Tại thời điểm gợi ý, lịch sử người dùng mới nhất có được cập nhật tức thời không?
- Sản phẩm nào đang được bán, còn hàng hoặc có thể hiển thị tại thời điểm đó?
- Mục tiêu là click, thêm giỏ, mua hàng, hoàn thành bài học hay một loại tương tác khác?

Không có một temporal split duy nhất phù hợp cho mọi hệ gợi ý. Thiết kế phải phản ánh đúng thời điểm và thông tin mà hệ thống thật sự có.

## 2. Xác định thời gian nào là thời gian đúng

Một bảng sự kiện có thể có nhiều cột thời gian. Không nên mặc định cột created_at là thời điểm thông tin đã sẵn sàng cho mô hình.

### 2.1. Event time

**Event time** là thời điểm hành động xảy ra trong thế giới nghiệp vụ, chẳng hạn lúc người dùng nhấn mua hoặc xem nội dung. Đây thường là trục thời gian chính để sắp xếp tương tác và tạo nhãn tương lai.

### 2.2. Ingestion/processing time

**Ingestion time** là thời điểm sự kiện được hệ thống nhận; **processing time** là lúc sự kiện được xử lý hoặc ghi vào kho dữ liệu. Hai thời điểm này có thể muộn hơn event time do mạng chậm, batch ingestion, retry hoặc xử lý bất đồng bộ.

Một sự kiện xảy ra lúc 10:00 nhưng chỉ được nạp vào kho lúc 10:20 không thể được dùng bởi một mô hình đã phục vụ yêu cầu lúc 10:05, dù event timestamp ghi là 10:00.

### 2.3. Feature availability time

**Feature availability time** là thời điểm một giá trị đặc trưng thực sự có thể được hệ thống biết và sử dụng. Ví dụ:

- Tổng số lượt mua của người dùng chỉ có thể tính từ các đơn đã được ghi nhận trước thời điểm dự đoán.
- Trạng thái tồn kho phải là snapshot tại thời điểm gợi ý.
- Số lượt đánh giá của sản phẩm chỉ được tính từ các đánh giá đã được gửi và xử lý.
- Nhãn đơn hàng hoàn tất có thể chỉ xuất hiện sau thời gian giao hàng.

Đặc trưng có event time cũ nhưng availability time muộn vẫn có thể gây leakage nếu đưa vào dự đoán trước khi nó được công bố.

### 2.4. Label time và delayed feedback

Nhãn mục tiêu cũng có thể đến trễ. Ví dụ, hệ thống dự đoán người dùng có mua sản phẩm trong 7 ngày sau khi được gợi ý hay không. Chỉ sau khi kết thúc cửa sổ 7 ngày và dữ liệu được xử lý, nhãn mới được xác định.

Khi mô phỏng huấn luyện tại thời điểm T, chỉ dùng các ví dụ mà nhãn đã có sẵn trước T. Một ví dụ có prediction time trước T nhưng label window kết thúc sau T chưa thể được dùng để huấn luyện mô hình tại T.

### 2.5. Quy tắc point-in-time

Với mỗi ví dụ dự đoán tại thời điểm t, mọi đặc trưng phải thỏa:

\[
feature\_available\_at\le t.
\]

Với nhãn tương lai được định nghĩa trên cửa sổ \((t,t+\Delta]\), dữ liệu tạo nhãn phải nằm sau t và nhãn chỉ được dùng khi cửa sổ đã kết thúc cùng với độ trễ xử lý cần thiết.

Quy tắc này được gọi là **point-in-time correctness**: tái tạo đúng trạng thái dữ liệu mà hệ thống có thể nhìn thấy tại thời điểm dự đoán.

## 3. Global temporal split

Global temporal split chọn mốc thời gian chung cho toàn bộ dữ liệu. Tất cả tương tác trước mốc dùng cho train; tương tác trong các khoảng tiếp theo dùng cho validation và test.

Ví dụ:

```text
TRAIN                 VALIDATION             TEST
|---------------------|----------------------|-------------------->
                      T1                     T2

Train:      event_time < T1
Validation: T1 <= event_time < T2
Test:       event_time >= T2 (within the chosen test window)
```

Mốc T1, T2 và T3 phải được chọn theo khoảng thời gian dữ liệu đủ lớn và lịch cập nhật thực tế. Sơ đồ chỉ minh họa thứ tự; test có thể kéo dài nhiều ngày hoặc nhiều tuần.

### 3.1. Khi nào dùng global split?

Global split phù hợp khi:

- Mô hình sẽ phục vụ tất cả người dùng trong một giai đoạn tương lai.
- Cần kiểm tra ảnh hưởng mùa vụ, xu hướng hoặc thay đổi catalog.
- Hệ thống cập nhật mô hình theo lịch chung.
- Cần mô phỏng việc fit mô hình ở một ngày rồi phục vụ các ngày tiếp theo.

### 3.2. Cẩn thận với tương tác trong validation/test

Nếu mô hình được fit một lần tại T1 và giữ nguyên đến T3, mọi tương tác trong validation/test đều là tương lai so với lần fit đó. Nếu hệ thống thật cập nhật lịch sử người dùng sau mỗi sự kiện, có thể cập nhật user state trong lúc đánh giá, nhưng phải mô phỏng tuần tự: tại thời điểm t chỉ dùng sự kiện đã xảy ra trước t.

Phân biệt hai chế độ:

- **Static model/static history:** mô hình và lịch sử đều đóng băng tại cutoff.
- **Static model/updated history:** tham số mô hình giữ nguyên, nhưng lịch sử người dùng được cập nhật theo các sự kiện đã quan sát trước từng request.

Hai chế độ trả lời hai câu hỏi triển khai khác nhau; không trộn chúng trong cùng một báo cáo.

## 4. Per-user temporal split và leave-last-k

Trong hệ gợi ý cá nhân hóa, đôi khi mục tiêu là dự đoán tương tác tiếp theo của từng người dùng. Một cách phổ biến là sắp xếp lịch sử của mỗi người dùng theo thời gian, giữ k tương tác cuối để đánh giá.

### 4.1. Leave-last-one-out

Với mỗi người dùng có đủ lịch sử:

- Train: các tương tác trước tương tác cuối.
- Test: tương tác cuối của người dùng.

Leave-last-k giữ k tương tác cuối thay vì một tương tác.

### 4.2. Ưu điểm

- Mỗi người dùng có thể đóng góp một hoặc vài mục tiêu đánh giá.
- Phù hợp khi cần đánh giá khả năng gợi ý mục tiếp theo cho người dùng đã có lịch sử.
- Dễ xây dựng trên dữ liệu implicit feedback.

### 4.3. Giới hạn quan trọng

Per-user leave-last-one-out không tự bảo đảm thứ tự thời gian toàn cục. Nếu tương tác cuối của U1 xảy ra ngày 05/05 nhưng tương tác cuối của U2 xảy ra ngày 20/05, train của U1 có thể chứa dữ liệu muộn hơn test của U2. Điều này có thể không phù hợp nếu mục tiêu là mô phỏng một mô hình được fit tại cùng một ngày cho toàn hệ thống.

Ngoài ra, leave-last-one-out thường đánh giá người dùng đã có lịch sử, không đo cold-start user. Người dùng chỉ có một tương tác cũng không thể vừa có lịch sử train vừa có test theo cách đơn giản.

### 4.4. Khi nào chọn cách nào?

| Mục tiêu | Cách chia phù hợp |
| --- | --- |
| Mô hình fit ở cutoff rồi dự đoán giai đoạn tương lai | Global temporal split |
| Dự đoán mục tiếp theo cho người dùng hiện hữu, tập trung thứ tự từng user | Per-user leave-last-k |
| Đánh giá người dùng mới | User holdout/cold-start split theo thời điểm gia nhập |
| Đánh giá sản phẩm mới | Item cold-start split, chỉ dùng metadata có tại thời điểm ra mắt |
| Mô phỏng hệ thống cập nhật theo ngày | Rolling temporal evaluation |

Có thể báo cáo nhiều protocol nếu sản phẩm cần nhiều năng lực khác nhau, nhưng phải ghi rõ mỗi protocol đo điều gì.

## 5. Xây dựng train, validation và test

Một thiết kế cơ bản:

1. Chọn cutoff T1 để kết thúc train.
2. Chọn khoảng validation sau T1 để lựa chọn mô hình và siêu tham số.
3. Chọn cutoff T2 để bắt đầu test.
4. Fit preprocessing và mô hình trên train; dùng validation để chọn cấu hình.
5. Khóa quy trình; có thể refit trên train + validation nếu đó là quy trình triển khai đã định trước.
6. Đánh giá cuối trên test đúng một lần.

### 5.1. Ví dụ mốc thời gian

Giả sử dữ liệu có tương tác trong 12 tháng:

| Tập | Khoảng thời gian | Vai trò |
| --- | --- | --- |
| Train | Tháng 1–8 | Học tham số và thống kê lịch sử |
| Validation | Tháng 9–10 | Chọn mô hình, k, regularization và threshold |
| Test | Tháng 11–12 | Ước lượng hiệu quả trên tương lai |

Không nên chọn mốc chỉ để có tỷ lệ dòng 80/10/10. Nếu dữ liệu có mùa vụ, chiến dịch hoặc chu kỳ sản phẩm, hãy chọn giai đoạn đại diện cho điều kiện triển khai.

### 5.2. Code chia dữ liệu theo thời gian

Giả sử DataFrame events có các cột user_id, item_id, event_time và event_type:

```python
import pandas as pd

events = events.copy()
events["event_time"] = pd.to_datetime(
    events["event_time"],
    utc=True,
)
events = events.sort_values(
    ["event_time", "user_id", "item_id"]
).reset_index(drop=True)

valid_start = pd.Timestamp("2025-09-01", tz="UTC")
test_start = pd.Timestamp("2025-11-01", tz="UTC")
test_end = pd.Timestamp("2026-01-01", tz="UTC")

train_events = events[
    events["event_time"] < valid_start
].copy()

valid_events = events[
    (events["event_time"] >= valid_start)
    & (events["event_time"] < test_start)
].copy()

test_events = events[
    (events["event_time"] >= test_start)
    & (events["event_time"] < test_end)
].copy()

assert train_events.empty or train_events["event_time"].max() < valid_start
assert valid_events.empty or valid_events["event_time"].min() >= valid_start
assert valid_events.empty or valid_events["event_time"].max() < test_start
assert test_events.empty or test_events["event_time"].min() >= test_start

print(
    len(train_events),
    len(valid_events),
    len(test_events),
)
```

Các mốc thời gian trong ví dụ cần được thay bằng cutoff phù hợp với dữ liệu thật. Dùng UTC hoặc một múi giờ nghiệp vụ thống nhất; tránh so sánh timestamp có timezone với timestamp không timezone.

### 5.3. Xử lý nhiều sự kiện cùng timestamp

Nếu nhiều sự kiện có cùng event_time, không nên tùy tiện để một phần cùng thời điểm vào train và phần còn lại vào test. Có thể dùng cutoff theo timestamp và giữ toàn bộ sự kiện tại cùng mốc trong một partition. Nếu hệ thống có thứ tự sự kiện đáng tin cậy, dùng event sequence hoặc event_id để mô phỏng thứ tự, nhưng chỉ khi thứ tự đó có ý nghĩa và tồn tại lúc phục vụ.

## 6. Tạo đặc trưng point-in-time cho người dùng và sản phẩm

Một bảng tổng hợp toàn bộ lịch sử thường rất tiện để tạo đặc trưng, nhưng dễ dùng nhầm tương tác tương lai. Với mỗi request hoặc prediction row, cần dựng trạng thái theo đúng cutoff.

### 6.1. Đặc trưng người dùng

Ví dụ:

- Số lượt xem trước thời điểm dự đoán.
- Số sản phẩm đã mua trước thời điểm dự đoán.
- Số ngày kể từ tương tác gần nhất.
- Danh mục được quan tâm trong 30 ngày trước đó.
- Tần suất hoạt động theo tuần trước cutoff.

Không dùng tổng lượt mua tính trên toàn bộ lịch sử nếu tổng đó bao gồm sự kiện sau thời điểm dự đoán.

### 6.2. Đặc trưng sản phẩm

Ví dụ:

- Số lượt xem hoặc mua trước thời điểm dự đoán.
- Tỷ lệ chuyển đổi tính trên dữ liệu đã đủ thời gian quan sát.
- Giá và danh mục tại thời điểm đó.
- Thời gian kể từ khi sản phẩm được phát hành.
- Tồn kho hoặc trạng thái có thể gợi ý tại thời điểm đó.

Không dùng số lượt mua cuối tháng để dự đoán ở đầu tháng. Không dùng metadata hiện tại nếu thuộc tính đã thay đổi sau thời điểm lịch sử đang mô phỏng.

### 6.3. Đặc trưng ngữ cảnh

Giờ trong ngày, ngày trong tuần, chiến dịch, vị trí hiển thị hoặc thiết bị có thể hữu ích. Nhưng phải dùng giá trị đã biết tại thời điểm request. Một chiến dịch được tạo sau request hoặc kết quả hiển thị thực tế được ghi sau khi request kết thúc không thể dùng làm feature đầu vào.

### 6.4. Point-in-time join

Khi ghép bảng feature với bảng request, cần lấy phiên bản feature mới nhất có available_at nhỏ hơn hoặc bằng prediction_time, không phải phiên bản mới nhất hiện tại.

Ví dụ:

| user_id | available_at | purchases_30d |
| --- | --- | ---: |
| U1 | 01/06 00:00 | 2 |
| U1 | 05/06 00:00 | 4 |
| U1 | 10/06 00:00 | 5 |

Với request U1 lúc 07/06, feature hợp lệ là 4, không phải 5 vì giá trị 5 chỉ có từ 10/06.

### 6.5. Ví dụ ghép feature theo thời điểm

Với dữ liệu đã sắp xếp theo thời gian, merge_asof có thể lấy snapshot gần nhất trong quá khứ:

```python
requests = requests.copy()
user_snapshots = user_snapshots.copy()

requests["prediction_time"] = pd.to_datetime(
    requests["prediction_time"],
    utc=True,
)
user_snapshots["available_at"] = pd.to_datetime(
    user_snapshots["available_at"],
    utc=True,
)

requests = requests.sort_values("prediction_time")
user_snapshots = user_snapshots.sort_values("available_at")

request_features = pd.merge_asof(
    requests,
    user_snapshots,
    left_on="prediction_time",
    right_on="available_at",
    by="user_id",
    direction="backward",
    allow_exact_matches=True,
)
```

allow_exact_matches=True chỉ phù hợp khi snapshot tại đúng prediction_time đã thực sự được tạo và phục vụ trước hoặc đồng thời với request theo thứ tự hệ thống. Nếu không xác định được thứ tự, dùng False hoặc quy ước cutoff nghiêm ngặt nhỏ hơn prediction_time. Cần kiểm tra các dòng không có snapshot trước đó và tránh forward-fill từ tương lai.

## 7. Các nguồn leakage thường gặp trong hệ gợi ý

Leakage xuất hiện khi mô hình hoặc quy trình đánh giá được tiếp cận thông tin không thể có tại thời điểm dự đoán.

### 7.1. Thống kê tính trên toàn bộ dữ liệu

Ví dụ leakage:

- Popularity count tính từ mọi lượt mua, bao gồm cả test.
- Item-item co-occurrence matrix được tạo từ toàn bộ lịch sử.
- User profile dùng cả những item người dùng tương tác sau cutoff.
- Mean rating hoặc conversion rate tính trên toàn thời gian.

Cách khắc phục: tính các thống kê từ train hoặc từ snapshot point-in-time. Trong rolling evaluation, tính lại theo cutoff của từng fold.

### 7.2. Preprocessing trước khi chia

Các bước sau cũng có thể rò rỉ thông tin:

- Imputation dùng mean/median của toàn bộ dữ liệu.
- Scaling fit trên toàn bộ user-item features.
- Feature selection xem cả validation/test.
- Dimensionality reduction hoặc embedding fit trên toàn bộ dữ liệu khi protocol yêu cầu chỉ học từ quá khứ.
- Target encoding dùng nhãn tương lai.

Fit các bước học tham số trên train của từng fold. Với mô hình collaborative filtering, ma trận tương tác và latent factors cũng chỉ được học từ tương tác train.

### 7.3. Candidate generation dùng catalog tương lai

Một item chưa phát hành ở thời điểm request không thể nằm trong candidate set. Nếu đánh giá cho một request tháng 5 nhưng candidate generator chứa sản phẩm chỉ ra mắt tháng 7, phép đánh giá không phản ánh khả năng phục vụ thật.

Ngược lại, item đã ngừng bán hoặc không thể truy cập tại thời điểm đó cũng nên được loại khỏi candidate set nếu hệ thống thật không thể gợi ý.

### 7.4. Nhãn và sự kiện sau tương tác

Nếu mục tiêu là dự đoán click, không dùng thời gian xem sau click hoặc trạng thái đơn hàng sau mua làm feature. Nếu mục tiêu là dự đoán mua trong 7 ngày, không dùng trạng thái giao hàng cuối cùng vốn chỉ biết sau đó.

### 7.5. Negative sampling

Trong implicit feedback, không tương tác không đồng nghĩa với không thích. Khi lấy negative samples, cần định nghĩa tập item có thể được người dùng nhìn thấy hoặc lựa chọn tại thời điểm đó. Không dùng danh sách item xuất hiện trong tương lai để xây candidate set của quá khứ.

Một item không được tương tác có thể đơn giản là chưa được hiển thị. Nếu lấy mọi item chưa mua làm negative, có thể tạo false negatives. Cần phân biệt không quan sát thấy tương tác với đã hiển thị nhưng người dùng không chọn.

### 7.6. Leakage qua user/item identity

Việc một user hoặc item xuất hiện ở cả train và test không tự động là leakage nếu mục tiêu là dự đoán tương lai cho user/item đã biết. Nhưng nó làm kết quả không đo cold-start. Nếu triển khai cần người dùng hoặc sản phẩm mới, phải thiết kế protocol riêng và chỉ dùng metadata có sẵn tại thời điểm họ xuất hiện.

## 8. Thiết kế nhãn tương lai và cửa sổ quan sát

Hệ gợi ý có thể dự đoán nhiều loại mục tiêu:

- Có click item trong phiên tiếp theo không?
- Có mua item trong 7 ngày sau khi gợi ý không?
- Có hoàn thành bài học trong 30 ngày không?
- Item nào là tương tác tiếp theo?

### 8.1. Prediction time và label window

Mỗi training example cần có prediction_time t. Nhãn được tạo từ sự kiện trong cửa sổ tương lai:

\[
label(t)=
\mathbb{1}\{\text{target interaction in }(t,t+\Delta]\}.
\]

Ví dụ, \(\Delta=7\) ngày thì nhãn mua hàng được xác định từ tương tác mua trong 7 ngày sau request.

### 8.2. Cửa sổ phải kết thúc trước khi nhãn được dùng

Nếu training cutoff là ngày 01/08, ví dụ tạo ngày 30/07 với label window 7 ngày chưa có nhãn đầy đủ. Không được dùng ví dụ đó trong train tại cutoff 01/08 nếu kết quả của cửa sổ vẫn chưa được quan sát.

Có thể đặt một khoảng purge/embargo bằng độ dài label window cộng độ trễ ingestion để bảo đảm mọi nhãn train đã hoàn tất trước cutoff.

### 8.3. Censoring và dữ liệu chưa đủ theo dõi

Một người dùng mới chỉ được quan sát 2 ngày chưa thể được xem là không mua trong 7 ngày. Nhãn của họ chưa hoàn tất, không phải negative. Loại các ví dụ chưa đủ thời gian follow-up hoặc dùng phương pháp xử lý censoring phù hợp.

### 8.4. Một request, nhiều candidate

Trong ranking, mỗi request có thể ghép với nhiều candidate item. Cần bảo đảm:

- Candidate tồn tại và có thể được hiển thị tại prediction_time.
- Feature của user/item đều được chụp tại prediction_time.
- Nhãn được tính trên cùng một cửa sổ tương lai.
- Candidate sampling được thực hiện theo quy tắc đã định trước và giống nhau giữa các mô hình.

## 9. Đánh giá hệ gợi ý bằng ranking metrics

Hệ gợi ý thường trả về danh sách top-K thay vì một nhãn đơn. Do đó, metric cần phản ánh chất lượng thứ hạng.

### 9.1. Precision@K

Với tập K item được gợi ý và tập item liên quan R:

\[
Precision@K=\frac{|TopK\cap R|}{K}.
\]

Precision@K trả lời: trong K gợi ý, tỷ lệ bao nhiêu là item liên quan? Nếu người dùng có ít hơn K item liên quan, mẫu số vẫn thường là K theo định nghĩa chuẩn; một số hệ thống dùng biến thể có điều chỉnh, cần ghi rõ.

### 9.2. Recall@K

\[
Recall@K=\frac{|TopK\cap R|}{|R|}.
\]

Recall@K đo tỷ lệ item liên quan được tìm thấy trong top-K. Nếu người dùng không có item liên quan trong cửa sổ test, cần quy định bỏ qua hay xử lý riêng, không chia cho 0.

### 9.3. Discounted Cumulative Gain và NDCG@K

DCG xem xét vị trí của item liên quan:

\[
DCG@K=\sum_{i=1}^{K}
\frac{rel_i}{\log_2(i+1)}.
\]

NDCG chuẩn hóa DCG theo thứ hạng lý tưởng:

\[
NDCG@K=\frac{DCG@K}{IDCG@K}.
\]

Item liên quan ở vị trí đầu được thưởng nhiều hơn item ở vị trí thấp. Với relevance nhị phân, rel_i là 0 hoặc 1; với relevance nhiều mức, có thể dùng gain như \(2^{rel_i}-1\).

### 9.4. MAP@K và MRR

Mean Average Precision tổng hợp precision tại các vị trí có item liên quan. Mean Reciprocal Rank tập trung vào vị trí của item liên quan đầu tiên:

\[
RR=\frac{1}{rank_{\mathrm{first\ relevant}}}.
\]

MRR là trung bình RR trên các request. Chọn metric theo trải nghiệm mong muốn: tìm được nhiều item, đặt item tốt lên đầu hay chỉ cần kết quả đúng đầu tiên.

### 9.5. Không dùng accuracy làm metric duy nhất

Không gian user-item thường rất thưa; đa số cặp user-item không có tương tác. Một mô hình dự đoán mọi cặp là không tương tác có thể đạt accuracy cao nhưng không tạo được danh sách gợi ý hữu ích. Nên dùng ranking metrics và đánh giá ở candidate set phù hợp.

## 10. Candidate set và negative sampling trong offline evaluation

Kết quả Recall@K hoặc NDCG@K phụ thuộc candidate set. Một mô hình xếp hạng một tập 100 item có thể trông tốt hơn nhiều so với xếp hạng toàn bộ catalog.

### 10.1. Full-catalog evaluation

Xếp hạng tất cả item có thể phục vụ tại thời điểm request. Đây là cách đánh giá gần với trải nghiệm nếu hệ thống thực sự tìm top-K trên toàn catalog. Nhưng chi phí tính toán cao.

### 10.2. Sampled candidates

Lấy một số negative candidates cùng với item positive để giảm chi phí. Cần cố định quy tắc lấy mẫu và cùng candidate set cho các mô hình so sánh. Kết quả phụ thuộc số lượng và cách chọn negative; không nên so sánh trực tiếp với full-catalog metrics.

### 10.3. Candidate availability

Candidate phải được tạo từ catalog snapshot tại prediction_time. Không lấy sản phẩm tương lai, sản phẩm chưa mở bán hoặc item không đủ điều kiện phục vụ ở thời điểm đó.

### 10.4. Seen items

Trong bài toán gợi ý item mới cho người dùng, thường loại các item người dùng đã tương tác trước request. Nhưng nếu sản phẩm là nội dung tiêu thụ lặp lại, chẳng hạn bài học ôn tập hoặc nhạc nghe lại, việc loại seen items có thể không phù hợp. Quy tắc phải khớp sản phẩm.

## 11. Thực hành Python: temporal split và đánh giá

Ví dụ dưới minh họa cách chia tương tác theo cutoff và xây lịch sử train. Dữ liệu events cần có các cột user_id, item_id, event_time; mỗi dòng là một tương tác đã được ghi nhận.

### 11.1. Chia dữ liệu và kiểm tra cutoff

```python
import pandas as pd

events = events.copy()
events["event_time"] = pd.to_datetime(
    events["event_time"],
    utc=True,
)
events = events.sort_values("event_time")

train_end = pd.Timestamp("2025-09-01", tz="UTC")
valid_end = pd.Timestamp("2025-11-01", tz="UTC")
test_end = pd.Timestamp("2026-01-01", tz="UTC")

train = events[events.event_time < train_end].copy()
valid = events[
    (events.event_time >= train_end)
    & (events.event_time < valid_end)
].copy()
test = events[
    (events.event_time >= valid_end)
    & (events.event_time < test_end)
].copy()

assert train.empty or train.event_time.max() < train_end
assert valid.empty or (
    valid.event_time.min() >= train_end
    and valid.event_time.max() < valid_end
)
assert test.empty or (
    test.event_time.min() >= valid_end
    and test.event_time.max() < test_end
)
```

Trong dữ liệu nhỏ hoặc khi một partition rỗng, các assertion về min/max cần được thay bằng kiểm tra có điều kiện. Mục đích là xác nhận mốc thời gian không giao nhau và mọi train event xảy ra trước validation/test.

### 11.2. Tạo lịch sử user từ train

```python
user_history = (
    train.groupby("user_id")["item_id"]
    .apply(list)
    .to_dict()
)

user_item_train = (
    train.groupby(["user_id", "item_id"])
    .size()
    .rename("interaction_count")
    .reset_index()
)

item_popularity_train = (
    train.groupby("item_id")
    .size()
    .rename("popularity")
    .sort_values(ascending=False)
)

print("Users with history:", len(user_history))
print(item_popularity_train.head(10))
```

Các bảng này chỉ dùng tương tác train. Nếu validation/test cần popularity hoặc user history tại thời điểm giữa kỳ, cần cập nhật tuần tự bằng các sự kiện đã xảy ra trước từng request thay vì dùng toàn bộ validation/test tương lai.

### 11.3. Ví dụ tính Recall@K

Giả sử recommendations là dictionary ánh xạ user_id tới danh sách item được xếp hạng; relevant_items là dictionary chứa item tương tác trong cửa sổ đánh giá. Hai cấu trúc này phải được tạo theo cùng cutoff và candidate protocol:

```python
def recall_at_k(recommendations, relevant_items, k=10):
    recalls = []

    for user_id, relevant in relevant_items.items():
        if not relevant:
            continue

        top_k = recommendations.get(user_id, [])[:k]
        hits = len(set(top_k) & set(relevant))
        recalls.append(hits / len(set(relevant)))

    return sum(recalls) / len(recalls) if recalls else 0.0


recall_10 = recall_at_k(
    recommendations,
    relevant_items,
    k=10,
)
print("Recall@10:", recall_10)
```

Hàm minh họa macro-average Recall@K trên các user có ít nhất một relevant item. Trong hệ thống thật cần quyết định cách xử lý user không có positive trong test, user không có lịch sử và candidate set rỗng; đồng thời báo cáo số user được tính.

## 12. Rolling và expanding temporal evaluation

Một lần holdout có thể phụ thuộc vào giai đoạn được chọn. Nếu dữ liệu thay đổi theo mùa hoặc chiến dịch, nên đánh giá qua nhiều cutoff.

### 12.1. Expanding window

Mỗi lần đánh giá, cửa sổ train mở rộng thêm dữ liệu lịch sử:

```text
Fold 1: [--------- train ---------][valid]
Fold 2: [------------- train -------------][valid]
Fold 3: [------------------- train -------------------][valid]
        thời gian tăng dần ------------------------------------------------>
```

Ví dụ:

- Fit đến tháng 4, validation tháng 5.
- Fit đến tháng 5, validation tháng 6.
- Fit đến tháng 6, validation tháng 7.

Expanding window phù hợp khi dữ liệu cũ vẫn có ích và hệ thống tích lũy lịch sử theo thời gian.

### 12.2. Sliding window

Sliding window giữ độ dài train cố định:

- Fit trên tháng 1–4, validation tháng 5.
- Fit trên tháng 2–5, validation tháng 6.
- Fit trên tháng 3–6, validation tháng 7.

Cách này phù hợp khi hành vi cũ mất giá trị nhanh hoặc hệ thống chỉ muốn học từ một khoảng lịch sử gần đây.

### 12.3. Code tạo các cutoff thủ công

```python
cutoffs = [
    (
        pd.Timestamp("2025-05-01", tz="UTC"),
        pd.Timestamp("2025-06-01", tz="UTC"),
    ),
    (
        pd.Timestamp("2025-06-01", tz="UTC"),
        pd.Timestamp("2025-07-01", tz="UTC"),
    ),
    (
        pd.Timestamp("2025-07-01", tz="UTC"),
        pd.Timestamp("2025-08-01", tz="UTC"),
    ),
]

fold_results = []

for train_cutoff, valid_cutoff in cutoffs:
    fold_train = events[
        events.event_time < train_cutoff
    ].copy()
    fold_valid = events[
        (events.event_time >= train_cutoff)
        & (events.event_time < valid_cutoff)
    ].copy()

    # Fit model/features using fold_train only.
    # Build candidates and labels for fold_valid as-of each request.
    # Evaluate ranking metrics and append the result.
    fold_results.append({
        "train_cutoff": train_cutoff,
        "valid_cutoff": valid_cutoff,
        "n_train": len(fold_train),
        "n_valid": len(fold_valid),
    })

print(pd.DataFrame(fold_results))
```

Đây là khung tạo fold; phần fit và candidate evaluation phải được nối với mô hình cụ thể. Không được dùng fold_valid để tính feature thống kê cho chính các request đầu kỳ nếu hệ thống không cập nhật theo kiểu online replay.

### 12.4. Purge và embargo

Khi nhãn dùng cửa sổ tương lai dài \(\Delta\), các ví dụ prediction time gần cutoff có thể có label window chồng sang validation/test. Có thể:

- Loại các training examples chưa hoàn tất label window trước cutoff.
- Thêm embargo bằng thời lượng cửa sổ nhãn và độ trễ dữ liệu.
- Bảo đảm cùng một phiên hoặc cùng một chuỗi mục tiêu không bị tách qua các partition theo cách làm rò rỉ.

Không phải bài toán nào cũng cần embargo cố định; độ dài phải dựa trên cách tạo nhãn và độ trễ thực tế.

## 13. Chọn mô hình và siêu tham số không nhìn test

Các quyết định như số latent factors, regularization, embedding dimension, learning rate, popularity smoothing, candidate strategy và threshold đều là lựa chọn mô hình. Nếu điều chỉnh dựa trên test, test đã trở thành validation.

Quy trình khuyến nghị:

1. Dùng các temporal validation folds để so sánh mô hình và siêu tham số.
2. Chọn metric chính và metric bảo vệ trước khi xem test.
3. Khóa feature definitions, candidate generation, negative sampling và ranking protocol.
4. Refit theo quy trình đã chọn trên dữ liệu có nhãn sẵn đến cutoff cuối cùng trước test.
5. Đánh giá test một lần và báo cáo theo thời gian, user segment và item segment.

Nếu cần ước lượng ít thiên lệch hơn cho toàn bộ quy trình chọn mô hình, dùng nested temporal validation: vòng trong chọn cấu hình, vòng ngoài đánh giá cấu hình được chọn trên giai đoạn tương lai tiếp theo.

## 14. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Random split từng interaction | Tương tác tương lai có thể vào train | Dùng global hoặc per-user temporal split theo mục tiêu |
| Tính popularity trên toàn bộ corpus | Tương lai làm thay đổi thứ hạng item | Tính popularity từ lịch sử trước cutoff |
| Tạo user profile từ toàn bộ lịch sử | Dùng tương tác sau prediction time | Point-in-time feature aggregation |
| Dùng catalog hiện tại cho request lịch sử | Candidate chứa item chưa phát hành hoặc đã ngừng bán | Dùng catalog snapshot tại prediction time |
| Dùng trạng thái sau click/mua làm feature | Target leakage trực tiếp | Chỉ dùng feature có sẵn trước request |
| Fit scaler/encoder/SVD trước khi chia | Validation/test ảnh hưởng preprocessing | Fit preprocessing trên train từng fold |
| Dùng label chưa hoàn tất | Nhãn train chứa kết quả tương lai chưa quan sát | Purge theo label window và ingestion delay |
| Lấy mọi item chưa mua làm negative | Tạo false negative và sai candidate protocol | Phân biệt unseen với exposed-but-not-clicked |
| Per-user split nhưng mục tiêu là toàn hệ thống trong tương lai | Có thể train bằng sự kiện toàn cục xảy ra sau test | Dùng global cutoff hoặc rolling replay |
| Chỉ đánh giá user/item đã biết rồi tuyên bố cold-start tốt | Không đo trường hợp mới | Thiết kế cold-start split riêng |
| Dùng accuracy cho ma trận tương tác thưa | Kết quả cao nhưng ranking kém | Dùng Recall@K, NDCG@K, MAP@K và coverage |
| Chọn threshold hoặc k theo test | Test mất vai trò độc lập | Chọn trên validation |
| Không mô phỏng cập nhật lịch sử trong test | Đánh giá không khớp serving | Chọn static hoặc sequential replay và ghi rõ |
| Bỏ qua mùa vụ và drift | Kết quả một giai đoạn không đại diện tương lai | Rolling evaluation và theo dõi theo thời gian |

## 15. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Phát hiện random-split leakage

Một người dùng xem item A ngày 02/03 và mua item B ngày 10/03. Random split đưa sự kiện mua B vào train, còn sự kiện xem A vào test.

1. Vì sao cách chia này không mô phỏng dự đoán tương lai?
2. Mốc temporal split nào có thể dùng nếu muốn dự đoán từ ngày 05/03?
3. Thông tin nào được phép dùng để xây user profile ở ngày 05/03?

### Bài tập 2 — Label window chưa hoàn tất

Một ví dụ có prediction_time ngày 28/06, nhãn là mua trong 7 ngày tiếp theo. Mô hình được fit vào ngày 01/07.

1. Nhãn của ví dụ đã hoàn tất chưa?
2. Có nên dùng ví dụ này để fit tại ngày 01/07 không?
3. Cần purge đến ngày nào nếu ingestion trễ thêm một ngày?

### Bài tập 3 — Global hay per-user split

Người dùng U1 có tương tác cuối ngày 05/05; U2 có tương tác cuối ngày 20/05. Per-user leave-last-one-out giữ hai tương tác này làm test.

1. Vì sao train của U1 có thể chứa sự kiện muộn hơn test của U2?
2. Khi nào điều đó làm sai mô phỏng triển khai?
3. Protocol nào phù hợp nếu mô hình được fit một lần vào ngày 01/05?

### Bài tập 4 — Candidate availability

Một hệ thống đánh giá request ngày 15/04 nhưng candidate set chứa sản phẩm ra mắt ngày 01/05.

1. Đây là loại lỗi gì?
2. Candidate set nên được tạo theo snapshot nào?
3. Nếu sản phẩm đã ngừng bán ngày 10/04 thì xử lý ra sao?

### Bài tập 5 — Chọn metric

Một request có 4 item liên quan. Mô hình A xếp được 3 item trong top 10; mô hình B xếp được 2 item trong top 10 nhưng đặt một item liên quan ở vị trí đầu.

1. Mô hình nào có Recall@10 cao hơn?
2. Vì sao NDCG@10 có thể ưu tiên mô hình B trong một số trường hợp?
3. Metric nào phù hợp nếu người dùng thường chỉ nhìn 3 kết quả đầu?

### Bài tập 6 — Thiết kế đánh giá tương lai

Một hệ gợi ý được retrain vào đầu mỗi tháng và cập nhật lịch sử user sau từng sự kiện trong tháng.

1. Nên dùng static history hay sequential replay để mô phỏng?
2. Tham số mô hình được fit ở thời điểm nào?
3. Những sự kiện nào trong tháng test được phép cập nhật user state cho request sau?

### Gợi ý tự đối chiếu

**Bài 1:** Train chứa sự kiện ngày 10/03 trong khi test là sự kiện ngày 02/03, nên mô hình học từ tương lai. Có thể chọn cutoff ngày 05/03: train chỉ chứa event trước cutoff, test chứa event sau cutoff. User profile chỉ dùng sự kiện đã xảy ra và sẵn sàng trước ngày 05/03.

**Bài 2:** Cửa sổ 7 ngày từ 28/06 chỉ kết thúc ngày 05/07; đến 01/07 nhãn chưa hoàn tất. Không dùng ví dụ này để fit tại 01/07. Nếu ingestion trễ thêm một ngày, cần đợi đến sau ngày 06/07 theo quy ước timestamp và cutoff đã chọn.

**Bài 3:** Train của U1 có thể chứa event đến ngày 05/05 trong khi test U2 là ngày 20/05; nếu train được dùng để giả lập model ở một cutoff chung trước 20/05, điều đó có thể tạo thứ tự không đúng theo mục tiêu. Nếu mô hình fit ngày 01/05, dùng global temporal split từ ngày đó và đánh giá các event sau cutoff.

**Bài 4:** Đây là candidate leakage vì sản phẩm chưa tồn tại ở thời điểm request. Candidate phải lấy từ catalog snapshot ngày 15/04. Sản phẩm đã ngừng bán trước request phải bị loại nếu hệ thống không thể gợi ý.

**Bài 5:** A có Recall@10 bằng 3/4=0,75; B bằng 2/4=0,50. NDCG xét vị trí, nên B có thể tốt hơn nếu item liên quan ở vị trí đầu còn các item của A nằm thấp. Nếu người dùng chỉ nhìn ba kết quả đầu, đánh giá NDCG@3 hoặc Recall@3 cùng metric phù hợp.

**Bài 6:** Dùng sequential replay nếu hệ thống cập nhật user state trong tháng. Tham số mô hình được fit ở đầu tháng và giữ cố định đến lần retrain tiếp theo. Chỉ sự kiện đã xảy ra và được hệ thống nhận trước request mới được cập nhật state cho request sau; không dùng sự kiện tương lai hoặc nhãn chưa hoàn tất.

## 16. Ghi nhớ

Đánh giá hệ gợi ý theo thời gian cần tái tạo đúng những gì hệ thống biết tại lúc đưa ra gợi ý:

1. **Chọn protocol theo mục tiêu:** global split cho tương lai toàn hệ thống; per-user leave-last-k cho mục tiêu tương tác tiếp theo của user hiện hữu.
2. **Dùng đúng thời gian:** event time, ingestion time, feature availability time và label availability time có thể khác nhau.
3. **Chia train/validation/test theo thứ tự:** dữ liệu train phải có trước validation và test.
4. **Point-in-time features:** user history, item popularity, catalog, inventory và context chỉ dùng thông tin đã có trước request.
5. **Label window:** nhãn tương lai phải hoàn tất trước khi được dùng để huấn luyện.
6. **Candidate set hợp lệ:** item phải có thể được hiển thị tại prediction time; negative sampling phải phản ánh đúng cơ hội quan sát.
7. **Ranking metrics:** dùng Recall@K, Precision@K, NDCG@K, MAP@K và metric vận hành phù hợp.
8. **Rolling evaluation:** kiểm tra nhiều giai đoạn để thấy drift và biến động mùa vụ.
9. **Test độc lập:** chọn feature, mô hình, threshold và siêu tham số bằng validation, không nhìn test.

Một phép đánh giá tốt không chỉ chia đúng timestamp. Nó phải bảo đảm mọi đặc trưng, nhãn, candidate và bước preprocessing đều phản ánh trạng thái có thể biết tại thời điểm dự đoán. Khi mô phỏng được quy trình đó, kết quả offline mới có ý nghĩa để ước lượng chất lượng hệ gợi ý trong vận hành.
