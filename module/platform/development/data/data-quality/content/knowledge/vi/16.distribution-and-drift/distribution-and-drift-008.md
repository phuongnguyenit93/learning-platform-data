# Đánh giá ảnh hưởng của cỡ mẫu và cách lấy mẫu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tổng thể (population)**, **khung lấy mẫu (sampling frame)**, **đơn vị lấy mẫu**, **đơn vị phân tích**, **mẫu**, **khoảng thời gian quan sát** và **mức độ bao phủ** trong đánh giá chất lượng dữ liệu.
2. Giải thích hai loại rủi ro khác nhau: **độ bất định ngẫu nhiên do mẫu hữu hạn** và **sai lệch có hệ thống do chọn mẫu không đại diện**; hiểu vì sao chỉ tăng cỡ mẫu không chữa được selection bias.
3. Tính và diễn giải tỷ lệ lỗi, **khoảng tin cậy**, **sai số ước lượng**, xác suất bỏ sót lỗi hiếm, cỡ mẫu tham khảo, **finite population correction** và **effective sample size** dưới những giả định phù hợp.
4. So sánh **lấy mẫu ngẫu nhiên đơn, phân tầng, theo cụm, hệ thống, theo thời gian và lấy mẫu có chủ đích**; biết khi nào phải sử dụng trọng số và khi nào không được suy kết quả sang toàn tổng thể.
5. Xây dựng data profiling và so sánh **phân bố/drift** theo cohort, snapshot và cutoff; phân biệt **mức độ thay đổi thực tế**, **độ bất định do lấy mẫu** và **nguyên nhân vận hành**.
6. Dùng **PostgreSQL** để lựa chọn mẫu có thể tái hiện, phân tầng, đo tỷ lệ lỗi có trọng số, đối soát mẫu với tổng thể và tạo kết quả drift theo cửa sổ.
7. Dùng **Java 17+** để tính tỷ lệ, Wilson interval, xác suất bắt gặp lỗi hiếm và trọng số phân tầng một cách rõ ràng, có kiểm tra đầu vào.
8. Thiết kế **bằng chứng, chỉ số giám sát, cảnh báo, xác minh sai số, sampling version và rollback** để kiểm soát chất lượng dữ liệu bằng SQL/Java.

**Bối cảnh:** Bài thuộc chương **Phân bố và biến động** trong module **DATA_QUALITY**. Module đánh giá chất lượng theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, không chỉ định dạng. Người học thực hành data profiling, lập quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát chất lượng. Chủ đề của bài là **mức độ đáng tin của các kết luận rút ra từ một tập dữ liệu được chọn để kiểm tra**, không phải hướng dẫn chọn những con số làm báo cáo trông đẹp hơn.

**Thông điệp chính:** Nếu một mẫu không có dòng lỗi, ta **chưa chứng minh** toàn bộ dữ liệu hoàn toàn sạch. Nếu một mẫu có nhiều lỗi, ta cũng phải xem nó có được lấy từ đúng tổng thể, có thiên về nguồn lỗi hoặc bị đếm lặp không. Muốn kết luận dữ liệu có drift, phải xem **cỡ mẫu, cách lấy mẫu, mức độ thay đổi, độ bao phủ và bối cảnh nghiệp vụ** cùng nhau.

## 1. Ví dụ mở đầu: cùng dữ liệu nhưng hai cách lấy mẫu cho hai câu chuyện

Một hệ thống xử lý đơn hàng nhận hai nguồn thuộc cùng ngày kinh doanh:

| Nguồn | Số bản ghi hợp lệ về grain | Số bản ghi vi phạm quy tắc | Tỷ lệ lỗi thực trong nguồn |
| --- | ---: | ---: | ---: |
| A — ứng dụng web | 8.000 | 80 | 1,0% |
| B — đối tác import | 2.000 | 240 | 12,0% |
| **Toàn tập** | **10.000** | **320** | **3,2%** |

Trong ví dụ này, **tổng thể hữu hạn** là 10.000 record versions đủ điều kiện của một snapshot; giả định 320 lỗi đã được xác minh khi kiểm tra đầy đủ. Người học đang xây dựng một **kiểm tra lấy mẫu**, chưa biết kết quả đầy đủ đó.

### 1.1. Mẫu 200 dòng, chia đều 100 dòng mỗi nguồn

Một mẫu phân tầng lấy 100 bản ghi từ A và 100 từ B. Giả sử quan sát:

```text
Mẫu A: n_A = 100, lỗi k_A = 1    => 1,0%
Mẫu B: n_B = 100, lỗi k_B = 12   => 12,0%
```

Nếu lấy trung bình trực tiếp tất cả 200 mẫu:

\[
\hat p_{\mathrm{unweighted}}
=\frac{1+12}{100+100}=6,5\%.
\]

Con số **6,5%** là tỷ lệ lỗi **trong mẫu cân bằng**, nhưng **không** là ước lượng đại diện đúng cho tổng thể gồm 80% A và 20% B. Ước lượng tỷ lệ toàn tập phải **trả trọng số về cơ cấu tổng thể**:

\[
\hat p_{\mathrm{stratified}}
=\frac{8000}{10000}\cdot\frac1{100}
 +\frac{2000}{10000}\cdot\frac{12}{100}
=3,2\%.
\]

**Hai tỷ lệ cùng xuất phát từ đúng 200 dòng**, nhưng trả lời hai câu hỏi khác nhau:

- **6,5%:** trong *mẫu* đã chủ động lấy bằng số lượng từ mỗi nguồn, bao nhiêu dòng lỗi?
- **3,2%:** nếu mẫu được lấy ngẫu nhiên hợp lệ *trong từng nguồn*, ước lượng tỷ lệ lỗi cho tổng thể có cơ cấu 8.000/2.000 là bao nhiêu?

**Cảnh báo:** Số quan sát `1` và `12` được cố định cho tình huống minh họa. Chúng không phải kết quả tất yếu của một lần rút ngẫu nhiên; các lần chọn mẫu khác sẽ cho tỷ lệ khác nhau. **Trọng số sửa cơ cấu mẫu**, không bảo đảm con số sẽ trùng tỷ lệ thật trong mọi lần rút.

### 1.2. Nếu chỉ chọn 200 dòng từ nguồn A

Mẫu có thể báo tỷ lệ lỗi gần **1%**, nhưng không cho biết tỷ lệ lỗi của nguồn B. Một mẫu rất lớn, ví dụ 5.000 dòng chỉ từ A, vẫn **không tự đại diện** cho 2.000 dòng B không nằm trong khung lấy mẫu.

Đó là **coverage bias/selection bias**, không phải sai số ngẫu nhiên có thể chữa bằng cách kiểm thêm nhiều dòng A.

### 1.3. Nếu chọn 10 dòng và không thấy lỗi?

Xác suất một mẫu nhỏ không bắt được lỗi có thể vẫn cao ngay khi tổng thể có lỗi thật. Kết luận đúng là **“chưa phát hiện lỗi trong mẫu với thiết kế đã nêu”**, không phải “dữ liệu sạch 100%”.

## 2. Xác định tổng thể, grain và khung lấy mẫu trước khi tính

| Khái niệm | Ý nghĩa trong DATA_QUALITY | Ví dụ |
| --- | --- | --- |
| **Target population** | Tập thực sự muốn kết luận | Tất cả đơn thanh toán có hiệu lực trong ngày |
| **Sampling frame** | Danh sách/nguồn các phần tử có cơ hội được chọn | Bảng snapshot/manifest chứa các payment versions đã nhận |
| **Sampling unit** | Đơn vị được rút chọn | Payment, merchant, file, partition hoặc ngày |
| **Analysis unit** | Đơn vị tính lỗi/tỷ lệ | Payment logic, không phải mỗi lần retry |
| **Sample** | Các đơn vị đã được chọn theo thiết kế | 200 payment versions với sampling version |
| **Stratum** | Phân nhóm được kiểm soát khi chọn mẫu | Source A/B, tenant, quốc gia |
| **Cluster** | Nhóm chọn cùng nhau | Một file import, một merchant hoặc một ngày |
| **Eligibility** | Điều kiện tham gia rule | Giao dịch đã hoàn tất, đúng schema và scope |
| **Nonresponse/unassessable** | Được chọn nhưng không lấy/không đánh giá được | File hỏng, raw chưa được giải mã |
| **Inclusion probability** | Xác suất một đơn vị được chọn | `\pi_i=n_h/N_h` trong SRS không hoàn lại theo tầng |
| **Design weight** | Trọng số điều chỉnh xác suất chọn | `w_i=1/\pi_i=N_h/n_h` |

**Phải thống nhất grain.** Một payment có 5 retry không nhất thiết là 5 bản ghi độc lập cho phép đo tỷ lệ lỗi thanh toán. Ngược lại, nếu mục tiêu là đánh giá **độ tin cậy của lần xử lý API**, mỗi attempt có thể là một đơn vị phân tích hợp lệ. Không có “một cỡ mẫu đúng” khi chưa xác định đơn vị.

### 2.1. Hai mẫu số khác nhau dễ gây nhầm

Giả sử snapshot có:

```text
raw rows received                 = 10.500
distinct eligible logical records = 10.000
records selected for check        = 200
records evaluated successfully    = 190
records with confirmed rule error = 9
records pending/failed evaluation = 10
```

Ta có thể nói **9/190** là tỷ lệ lỗi *trên các bản ghi đã đánh giá*, nhưng không thể gọi **9/200** là tỷ lệ lỗi toàn mẫu khi 10 dòng chưa biết kết quả. Và **9/10.000** không phải tỷ lệ lỗi của tổng thể nếu 9 chỉ đến từ mẫu. Cần đo riêng **sample evaluation coverage = 190/200**, đồng thời làm rõ 500 raw rows bổ sung là retry, out of scope hay dữ liệu lỗi.

### 2.2. Khung lấy mẫu không bao gồm mọi phần tử mục tiêu

Nếu ingestion làm mất những file khó parse **trước khi** tạo sampling frame, một mẫu hoàn hảo từ bảng đã nạp vẫn không thấy lỗi ở file bị mất. Để đánh giá chất lượng của **đầu vào end-to-end**, cần:

1. Manifest nguồn/expected files, source offsets, các bản nhận chưa parse.
2. Chỉ số **coverage của frame** so với số phần tử kỳ vọng theo nguồn.
3. Lấy mẫu hoặc kiểm tra riêng ở **tầng raw** trước khi lọc record thành công.
4. Phân biệt `NOT_APPLICABLE` với `INGESTION_FAILURE` và `MISSING_SOURCE`.

Một cách lấy mẫu có thể ít sai số ngẫu nhiên nhưng vẫn **sai nặng do khung không đầy đủ**.

## 3. Sai số do mẫu hữu hạn và thiên lệch chọn mẫu

### 3.1. Sampling variability — biến động ngẫu nhiên

Khi lấy mẫu ngẫu nhiên đúng thiết kế, hai mẫu cùng `n` thường cho hai tỷ lệ hơi khác nhau. Ví dụ tổng thể tỷ lệ lỗi thực là 3%; mẫu 200 dòng có thể thấy 3, 6 hoặc 9 lỗi. Khác biệt là điều có thể xảy ra do **ngẫu nhiên chọn phần tử**.

Tăng `n` thường làm giảm độ bất định, nhưng lợi ích **giảm theo căn bậc hai** trong các mô hình đơn giản. Để giảm sai số chuẩn xấp xỉ một nửa, thường cần khoảng **4 lần cỡ mẫu**, không chỉ gấp đôi.

### 3.2. Selection bias — sai lệch do cơ chế được chọn

Ví dụ:

- Chỉ rút dòng có `status='SUCCESS'`, rồi kết luận toàn bộ pipeline ít lỗi.
- Chỉ chọn bản ghi vào ban ngày, bỏ mọi batch đêm.
- Chỉ chọn một tenant nhiều doanh thu, nhưng kết luận cho mọi tenant.
- Chỉ chọn từ bảng đã loại `NULL`, làm lỗi completeness biến mất.
- Chọn từ cuối file sắp xếp theo thời gian; mẫu nghiêng về data mới.
- Chỉ chọn những giao dịch đã được hệ thống đối soát thành công.

Những vấn đề này **không biến mất chỉ vì n rất lớn**. Trọng số cũng không sửa được hoàn toàn những nhóm **không có cơ hội được chọn** (`\pi_i=0`) hoặc cơ chế missingness không biết.

### 3.3. Measurement bias và nhãn sai

Một mẫu có thể đại diện nhưng rule đánh giá sai, ví dụ:

- Parser biến giá trị `"00123"` thành `123` rồi gọi hai ID giống nhau.
- Dùng policy hiện hành để gắn lỗi cho bản ghi lịch sử trước ngày policy có hiệu lực.
- SQL và Java định nghĩa `NULL`/Unicode khác nhau.
- Reviewer chỉ xem một trường mà không thấy bằng chứng ngoài hệ thống.

**Cỡ mẫu không chữa được sai định nghĩa phép đo.** Nên kiểm tra rule version, ground-truth/nguồn tham chiếu, đồng thuận nhãn và tính tái hiện trước khi tối ưu số mẫu.

## 4. Các phương án lấy mẫu và tác động

| Thiết kế | Cách làm | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- | --- |
| **Simple random sampling (SRS)** không hoàn lại | Mỗi tập `n` phần tử từ frame có cơ hội như nhau | Phân tích cơ bản, trọng số đều | Bỏ sót phân khúc nhỏ; chi phí quét frame |
| **Systematic** | Sau random start, lấy mỗi phần tử thứ `k` | Rẻ khi frame có thứ tự ổn định | **Chu kỳ/ordering** cùng tần số lấy mẫu có thể tạo sai lệch lớn |
| **Stratified** | Chia frame thành các tầng không chồng, rút ngẫu nhiên từng tầng | Bảo đảm có mẫu ở phân khúc quan trọng | Cần biết `N_h` và trọng số khi phân bổ khác tỷ lệ |
| **Cluster sampling** | Rút vài nhóm rồi lấy mọi/phần record trong nhóm | Tiết kiệm I/O, kiểm theo file/merchant | Record cùng nhóm tương quan; `n` hiệu quả thấp hơn |
| **Multi-stage** | Chọn merchant, rồi chọn giao dịch | Thực tế ở kho phân tán | Phải tính xác suất qua nhiều cấp |
| **Time-window** | Chọn giờ/ngày/partition | Bắt sự cố theo thời gian, hữu ích điều tra | Nếu chỉ một giờ thì không đại diện cả ngày/tuần |
| **Reservoir** | Rút ngẫu nhiên khi số dòng chưa biết trong một luồng | Một lần đọc streaming | Cần xử lý retry, stream order, snapshot/cutoff |
| **Convenience/purposive** | Chọn lỗi nghiêm trọng hoặc nguồn đáng ngờ | Tốt cho **điều tra** | Không được suy tỷ lệ toàn tổng thể nếu không có xác suất chọn |
| **Adaptive/oversampling** | Lấy nhiều từ nhóm tỷ lệ lỗi cao/hiếm | Nâng khả năng thấy lỗi hiếm | Thiếu trọng số/thiết kế rõ sẽ phóng đại tỷ lệ tổng thể |

### 4.1. Lấy mẫu phân tầng khác lấy mẫu theo cụm

**Phân tầng:** Chọn một ít **trong mọi nhóm A, B, C**, nhằm bảo đảm đại diện từng nhóm. **Theo cụm:** Chọn vài **nguyên nhóm file/merchant/ngày**, rồi quan sát phần tử bên trong; các dòng cùng file có thể cùng chịu lỗi producer nên **tương quan mạnh**.

Ví dụ có 100 file, mỗi file 1.000 dòng. Chọn ngẫu nhiên 10 file và kiểm 10.000 dòng **không tương đương** chọn ngẫu nhiên 10.000 dòng từ 100.000 dòng nếu lỗi phụ thuộc file. Đối với lỗi exporter bị sai ở cấp file, 10 file chỉ cung cấp **10 đơn vị nguồn độc lập** cho phần biến thiên giữa file.

### 4.2. Mẫu theo thời gian cần calendar và cutoff

Một pipeline hoạt động 24 giờ nhưng chỉ lấy mẫu lúc 09:00–17:00 có thể bỏ lỡ lỗi batch vào 02:00. Nếu thứ Hai xử lý khác thứ Bảy, một mẫu một ngày không đại diện cả tuần. Hãy cân nhắc tầng `(weekday,hour,source_system)` hoặc lấy ngẫu nhiên các cửa sổ đã được phân bổ rõ, tránh số tầng quá lớn không đủ mẫu.

Phân biệt `event_at` (thời điểm nghiệp vụ), `ingested_at` (lúc hệ thống nhận) và `as_of` (cutoff đã biết). Để đo timeliness, cần quan sát cả những bản ghi **đến muộn** hoặc **chưa đến** dựa trên expected manifest, không chỉ những gì đã có trong kho tại cutoff.

### 4.3. Khi nào mẫu được dùng để tìm lỗi, khi nào dùng để ước lượng tỷ lệ?

- **Mẫu săn lỗi (diagnostic/enriched sample):** cố ý chọn các record có dấu hiệu bất thường. Dùng để tìm nguyên nhân và viết rule; **không** suy tỷ lệ tổng thể trực tiếp.
- **Mẫu xác suất (probability sample):** mọi đơn vị trong frame biết xác suất được chọn khác 0, có thể ước lượng tỷ lệ và độ bất định theo thiết kế.
- **Mẫu xác minh (review/ground truth sample):** có thể kết hợp hai phần: một phần ngẫu nhiên đại diện và một phần chọn theo rủi ro; phải giữ nhãn loại mẫu để không trộn trong KPI.

## 5. Tỷ lệ lỗi và khoảng tin cậy cho mẫu ngẫu nhiên đơn

Giả sử lấy mẫu SRS gần độc lập từ tổng thể đủ lớn, mỗi record có nhãn lỗi nhị phân theo **cùng một rule xác định**:

\[
\hat p=\frac{k}{n},
\]

trong đó `k` là số lỗi xác minh và `n` là số record **đã đánh giá được** trong mẫu hợp lệ.

Với mô hình Bernoulli độc lập và `n` đủ lớn, sai số chuẩn xấp xỉ:

\[
\operatorname{SE}(\hat p)
\approx\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Khoảng Wald thông dụng `\hat p\pm1,96\,\operatorname{SE}` đôi khi được dạy đầu tiên, nhưng **không nên dùng mặc định** khi `k` gần 0 hoặc `n` nhỏ: nó có thể cho giới hạn âm, hoặc độ bao phủ thực không tốt.

### 5.1. Khoảng Wilson 95% cho tỷ lệ nhị phân

Một phương án có tính chất thường tốt hơn Wald trong nhiều tình huống là **Wilson score interval**. Với `z=1,96` và `\hat p=k/n`:

\[
\mathrm{center}
=\frac{\hat p+\frac{z^2}{2n}}{1+\frac{z^2}{n}},
\]

\[
\mathrm{halfwidth}
=\frac{z}{1+\frac{z^2}{n}}
\sqrt{\frac{\hat p(1-\hat p)}{n}
+\frac{z^2}{4n^2}}.
\]

Khoảng là `[center-halfwidth, center+halfwidth]`. Dùng giới hạn trong `[0,1]` và làm tròn ở bước hiển thị, không làm tròn sớm.

**Ví dụ:** Kiểm tra `n=100` dòng, thấy `k=3` lỗi:

- Ước lượng điểm `\hat p=3\%`.
- Khoảng Wilson 95% xấp xỉ **1,0%–8,5%** (kết quả tùy làm tròn).
- Không được công bố “tỷ lệ lỗi toàn bộ chính xác 3%”; khoảng bất định còn lớn.

**Cách hiểu 95%:** Nếu thiết kế lấy mẫu và mô hình đúng, quy trình tạo khoảng sẽ chứa tham số thật trong khoảng **khoảng 95% các lần lấy mẫu lặp lại**. Nó **không có nghĩa** đã biết xác suất 95% rằng tham số thật nằm trong một khoảng cố định theo diễn giải tần suất.

**Giới hạn Wilson:** Công thức trên là cho **nhãn nhị phân và mẫu gần iid/nhị thức**. Nó **không tự đúng** cho mẫu có trọng số mạnh, cluster sampling, dữ liệu theo chuỗi thời gian tương quan hoặc dữ liệu được chọn dựa trên việc có lỗi. Khi đó cần phương sai/interval theo thiết kế thực tế, ví dụ stratified variance, replicate weights hoặc bootstrap theo cụm.

### 5.2. Không phát hiện lỗi không có nghĩa tỷ lệ bằng 0

Nếu `k=0`, `n=100` thì điểm ước lượng là 0%, nhưng upper bound Wilson hai phía 95% vẫn khoảng **3,7%**. Một mẹo gần đúng thường được gọi **“rule of three”** cho 0 lỗi là giới hạn trên xấp xỉ `3/n` của khoảng **một phía 95%** trong mô hình iid/nhị thức. Với `n=100`, con số xấp xỉ **3%**.

Hai con số **không mâu thuẫn** vì dùng **loại khoảng khác nhau** (hai phía và một phía). Không trộn một upper bound một phía với khoảng hai phía mà không nói rõ.

### 5.3. Cỡ mẫu tham khảo cho sai số mong muốn

Trong mô hình SRS gần iid, nếu muốn biên sai số xấp xỉ `e` cho tỷ lệ `p` ở mức tin cậy có z:

\[
n_0\approx \frac{z^2\,p(1-p)}{e^2}.
\]

Nếu chưa biết `p`, chọn `p=0,5` là trường hợp **phương sai lớn nhất** của biến nhị phân:

| Mục tiêu xấp xỉ 95% | `p` dùng khi tính | `n_0` cần làm tròn lên |
| --- | --- | ---: |
| ±5 điểm phần trăm | 0,5 | 385 |
| ±3 điểm phần trăm | 0,5 | 1.068 |
| ±2 điểm phần trăm | 0,5 | 2.401 |
| ±1 điểm phần trăm | 0,5 | 9.604 |

Các giá trị này là **thiết kế gần đúng cho tỷ lệ tổng thể theo SRS**, không phải số mẫu bắt buộc cho mọi phép đo drift. Nếu cần kiểm tra **từng nguồn, từng tenant hoặc một lỗi rất hiếm**, cần thiết kế riêng; 385 dòng toàn công ty có thể không có dòng nào thuộc phân khúc quan trọng.

### 5.4. Tổng thể hữu hạn và lấy mẫu không hoàn lại

Nếu tổng thể hữu hạn có `N` phần tử, lấy mẫu ngẫu nhiên **không hoàn lại**, phương sai có thể được giảm bởi **finite population correction**:

\[
\operatorname{Var}(\hat p)
\approx
\frac{\hat p(1-\hat p)}{n}
\frac{N-n}{N-1}
\quad\text{(cách viết xấp xỉ)}.
\]

Biểu thức trên cần đọc là **tích** của hai thừa số, tức:

\[
\operatorname{Var}(\hat p)
\approx
\frac{\hat p(1-\hat p)}{n}
\times\frac{N-n}{N-1}.
\]

Với thiết kế tham khảo `n_0` ở tổng thể lớn, cỡ mẫu điều chỉnh gần đúng:

\[
n_{\mathrm{FPC}}
\approx\frac{n_0}{1+(n_0-1)/N}.
\]

Ví dụ `N=1.000` và `n_0=385` thì `n_{\mathrm{FPC}}\approx278,2`, nên làm tròn lên **279** theo công thức gần đúng. **Không** áp FPC nếu đang lấy từ luồng biến động vô hạn, lấy có hoàn lại hoặc không biết frame hữu hạn.

## 6. Lỗi hiếm: xác suất mẫu không thấy dấu hiệu

Giả sử một loại lỗi xảy ra độc lập với xác suất `p` trong tổng thể rất lớn. Khi rút `n` dòng ngẫu nhiên độc lập:

\[
P(\text{không thấy lỗi})=(1-p)^n,
\]

\[
P(\text{phát hiện ít nhất một lỗi})
=1-(1-p)^n.
\]

**Ví dụ lỗi hiếm `p=0,1\%=0,001`:**

| Cỡ mẫu `n` | Xác suất phát hiện ít nhất một lỗi (xấp xỉ) |
| ---: | ---: |
| 100 | 9,52% |
| 500 | 39,36% |
| 1.000 | 63,23% |
| 3.000 | 95,03% |

Muốn có xác suất phát hiện ≥95% khi `p=0,001` theo mô hình trên, giải:

\[
n\ge
\frac{\ln(1-0,95)}{\ln(1-0,001)}
\approx2994,2.
\]

Vì `n` phải là số nguyên, chọn tối thiểu **2.995** lần rút độc lập theo phép tính gần đúng đó.

**Không đánh đồng “phát hiện ít nhất một lỗi” với “ước lượng tỷ lệ lỗi thật chính xác”.** Chọn mẫu có chủ đích từ nguồn rủi ro cao có thể tăng cơ hội tìm lỗi, nhưng nếu không có xác suất chọn thì không dùng tỷ lệ lỗi trong mẫu đó làm ước lượng đại diện cho toàn tập.

### 6.1. Khi lấy không hoàn lại từ tổng thể hữu hạn

Nếu một tổng thể có `N` dòng, biết chính xác `K` dòng lỗi và lấy ngẫu nhiên `n` dòng **không hoàn lại**, xác suất không thấy lỗi là:

\[
P(0\text{ lỗi})
=\frac{\binom{N-K}{n}}{\binom Nn}
\quad\text{nếu }n\le N-K,
\]

và bằng 0 khi `n>N-K`. Đây là mô hình **siêu bội (hypergeometric)**, không phải nhị thức độc lập. Trong vận hành, `K` thường **chưa biết** — các công thức này giúp **thiết kế/diễn giải** dưới giả định `K` hoặc `p`, không chứng minh số lỗi còn lại.

### 6.2. Lỗi tập trung theo nguồn

Nếu mọi lỗi xuất hiện trong **5 file trên 10.000 file**, rút 10.000 dòng từ ngẫu nhiên một vài file có thể hoàn toàn bỏ lỡ nguồn lỗi. Xác suất bắt gặp lỗi phụ thuộc **đơn vị chọn file, số file chọn, kích thước file và tương quan lỗi trong file**. Không lấy công thức nhị thức ở cấp dòng rồi giả định 10.000 dòng từ 10 file là 10.000 phép thử độc lập.

## 7. Phân tầng: lấy mẫu khác tỷ lệ và trả trọng số

Cho `H` tầng không chồng nhau, mỗi tầng có `N_h` bản ghi và lấy `n_h` bản ghi ngẫu nhiên không hoàn lại. Gọi `\hat p_h=k_h/n_h` là tỷ lệ lỗi trong mẫu tầng `h`, `W_h=N_h/N`.

Ước lượng tỷ lệ tổng thể:

\[
\hat p_{\mathrm{st}}
=\sum_{h=1}^{H}W_h\hat p_h,
\qquad
\sum_hW_h=1.
\]

Nếu thiết kế là SRS trong từng tầng, xác suất chọn một đơn vị tầng `h` là `\pi_i=n_h/N_h`. Trọng số thiết kế `w_i=N_h/n_h`. Viết tương đương:

\[
\hat p_{\mathrm{st}}
=\frac{\sum_{i\in sample}w_i y_i}{\sum_{i\in sample}w_i},
\]

**với điều kiện** sample bao gồm các tầng đúng theo frame và dùng trọng số `N_h/n_h`; trong trường hợp này `\sum_iw_i=\sum_h N_h=N`. Nếu có nonresponse, calibration weight hay nhiều tầng rút, cần điều chỉnh theo thiết kế, không mặc định công thức đơn giản đủ.

### 7.1. Phương sai thiết kế theo tầng

Khi các tầng được lấy SRS không hoàn lại, độc lập giữa tầng, có thể ước lượng:

\[
\widehat{\mathrm{Var}}(\hat p_{\mathrm{st}})
=\sum_{h=1}^H W_h^2
\left(1-\frac{n_h}{N_h}\right)
\frac{s_h^2}{n_h},
\]

trong đó `s_h^2` là phương sai mẫu trong tầng:

\[
s_h^2=\frac{1}{n_h-1}
\sum_{i\in s_h}(y_i-\hat p_h)^2
=\frac{n_h}{n_h-1}\hat p_h(1-\hat p_h),
\quad n_h>1.
\]

**Không tính được phương sai tầng từ `n_h=1`** theo biểu thức này. Phải đặt min sample cho tầng quan trọng hoặc dùng thiết kế/ước lượng khác có giả định và báo giới hạn. Nếu người dùng muốn khoảng tin cậy, lấy `\hat p_{\mathrm{st}}\pm z\sqrt{\widehat{\mathrm{Var}}}` chỉ là **xấp xỉ chuẩn** có thể kém khi lỗi hiếm, tầng nhỏ; không gọi đó là Wilson interval cho toàn bộ mẫu.

### 7.2. Tại sao oversampling nhóm nhỏ là hợp lý?

Nguồn B chỉ chiếm 20% tổng thể nhưng tỷ lệ lỗi cao. Nếu rút `n=200` theo tỷ lệ, `n_B≈40` và `n_A≈160`. Nếu cần **chẩn đoán cụ thể nguồn B**, có thể cố ý lấy 100 từ B và 100 từ A để có nhiều minh chứng B hơn. Sau đó:

- **Báo tỷ lệ lỗi từng nguồn** bằng `k_h/n_h` cùng khoảng bất định.
- **Báo tỷ lệ lỗi toàn tập** bằng `W_A\hat p_A+W_B\hat p_B`.
- **Không** dùng `(k_A+k_B)/(n_A+n_B)` cho tổng thể khi phân bổ mẫu không theo cơ cấu và hai tỷ lệ khác nhau.

Chọn phân bổ tối ưu kiểu **Neyman allocation** có dạng gần đúng `n_h\propto N_h\sigma_h` khi chi phí mỗi đơn vị tương đương và mục tiêu giảm phương sai một đại lượng. Nhưng `\sigma_h` thường cần pilot data/ước tính; mục tiêu bảo đảm phát hiện lỗi hiếm trong nhóm nhỏ có thể dẫn tới phân bổ khác.

### 7.3. Nếu một tầng không có bản ghi được rút?

Khi `N_h>0` nhưng `n_h=0`, ước lượng tỷ lệ lỗi tầng này **không tồn tại từ mẫu**. Không đặt `\hat p_h=0` rồi gọi đó là sạch. Khi các tầng quan trọng đều cần báo cáo, phải **bảo đảm ít nhất một số quan sát tối thiểu** trên từng tầng, hoặc tách tier không có dữ liệu thành `NOT_ESTIMABLE` và không công bố tổng thể như đã đủ bao phủ.

## 8. Theo cụm, trọng số và cỡ mẫu hiệu quả

Các dòng cùng merchant, file, thiết bị hoặc batch có thể tương quan. Nếu một producer version lỗi, nhiều bản ghi cùng file sẽ cùng chứa lỗi. Dù `n` lớn, **số thông tin độc lập ít hơn**.

### 8.1. Design effect do tương quan nội cụm

Với mẫu cluster có kích thước cụm gần bằng `m` và tương quan nội cụm `\rho`, một công thức gần đúng hay dùng:

\[
\mathrm{DEFF}
\approx1+(m-1)\rho.
\]

Ví dụ `m=20` và `\rho=0,10`:

\[
\mathrm{DEFF}\approx1+19(0,10)=2,9.
\]

Mẫu 1.000 dòng có độ chính xác tương đương khoảng `1.000/2,9≈345` quan sát độc lập dưới giả định thiết kế đơn giản. **Đây là ví dụ minh họa**, không phải số `n_\mathrm{eff}` chính xác cho mọi cụm. Nếu kích thước cụm khác nhau, phân tầng, nhiều giai đoạn hoặc xác suất chọn khác nhau, cần phương sai theo **thiết kế thực**.

### 8.2. Effective sample size do trọng số không đều

Một chỉ số thường dùng để mô tả mức tập trung trọng số là:

\[
n_{\mathrm{eff,weights}}
=\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

Nó bằng `n` nếu các trọng số bằng nhau, và giảm khi vài bản ghi mang trọng số rất lớn. Đây là một **chỉ báo Kish hiệu quả do trọng số** trong điều kiện xấp xỉ, **không tự bao gồm** tương quan cụm, sai lệch khung, nonresponse hoặc phương sai thực tế của đại lượng cần đo. Không coi đây là phương pháp chung để tạo CI phức tạp bằng cách thay `n` trong công thức Wilson.

### 8.3. Cluster bootstrap và suy luận theo thiết kế

Nếu lấy mẫu theo merchant:

- Resample **merchant**, không resample từng giao dịch như thể độc lập.
- Giữ kết cấu phân tầng khi sampling design có strata.
- Nếu phân tích theo ngày/tuần có autocorrelation, cân nhắc **block bootstrap** hoặc quy trình variance theo time-series thay vì bootstrap từng dòng độc lập.
- Với số cụm rất ít, bootstrap cũng có thể không ổn định; phải báo giới hạn và kết hợp xem xét toàn bộ cụm hoặc tăng số cụm chọn.

**Không thể có “khoảng tin cậy thần kỳ” sửa mọi selection bias.** Một CI hẹp trên một frame lệch vẫn có thể bỏ xa tỷ lệ đúng của target population.

## 9. Cỡ mẫu thay đổi cách ta đọc tín hiệu drift

**Data drift** là sự thay đổi phân bố của một hoặc nhiều trường/feature giữa hai tập được xác định rõ, ví dụ **baseline** và **current**. Muốn quy biến động này cho hệ thống nguồn hay nghiệp vụ, trước tiên phải loại trừ thay đổi **grain, composition, cách chọn mẫu, độ đầy đủ và cách chuẩn hóa**.

### 9.1. Phân biệt thay đổi quan sát và bằng chứng thống kê

Giả sử tỷ lệ bản ghi có `status='UNKNOWN'` trong hai khoảng:

| Kịch bản | Baseline | Current | Chênh lệch |
| --- | --- | --- | --- |
| Mỗi kỳ 1.000 mẫu ngẫu nhiên độc lập | 50/1.000 = 5% | 70/1.000 = 7% | +2 điểm % |
| Mỗi kỳ 100.000 mẫu ngẫu nhiên độc lập | 5.000/100.000 = 5% | 7.000/100.000 = 7% | +2 điểm % |

**Mức thay đổi quan sát đều là +2 điểm phần trăm**, nhưng mức bất định rất khác. Với hai tỷ lệ độc lập theo mô hình nhị thức/SRS gần iid:

\[
\widehat{\mathrm{SE}}(\hat p_2-\hat p_1)
\approx
\sqrt{\frac{\hat p_1(1-\hat p_1)}{n_1}
+\frac{\hat p_2(1-\hat p_2)}{n_2}}.
\]

- Nếu `n_1=n_2=1.000`, sai số chuẩn chênh lệch ≈ **1,06 điểm %**; khoảng xấp xỉ 95% cho **+2 điểm %** có halfwidth ≈ **2,08 điểm %**. Chênh lệch này **chưa tách rõ khỏi 0** theo phép xấp xỉ đó.
- Nếu `n_1=n_2=100.000`, sai số chuẩn ≈ **0,106 điểm %**; halfwidth ≈ **0,208 điểm %**. Cùng mức chênh lệch có bằng chứng thống kê mạnh hơn.

**Điều kiện:** Hai mẫu thật sự là các đơn vị gần độc lập, nhãn lỗi nhất quán, cohort/đơn vị giống nhau, không có trọng số/cụm/phụ thuộc thời gian bị bỏ qua. Nếu lấy cùng record versions qua hai kỳ (**paired sample**), phải dùng phương pháp tính covariance thích hợp; không cộng phương sai như thể hai mẫu độc lập.

**Phân biệt statistical và practical significance:** Với `n` khổng lồ, chênh lệch 0,01 điểm % cũng có thể có ý nghĩa thống kê nhưng không đủ quan trọng để mở incident. Ngược lại, một nguồn nhỏ có lỗi nghiêm trọng 20% nhưng `n` ít có thể cần ưu tiên điều tra mặc dù khoảng bất định rộng. Chọn threshold theo **rủi ro, severity và chi phí sai số**, không chỉ p-value.

### 9.2. Thay đổi thành phần mẫu (composition drift)

Quay lại ví dụ nguồn A và B với tỷ lệ lỗi từng nguồn giữ nguyên `p_A=1%`, `p_B=12%`:

```text
Baseline:
  A chiếm 80%, B chiếm 20%
  p_overall = 0,8*1% + 0,2*12% = 3,2%

Current:
  A chiếm 50%, B chiếm 50%
  p_overall = 0,5*1% + 0,5*12% = 6,5%
```

Tỷ lệ lỗi **toàn hệ thống tăng từ 3,2% lên 6,5%**, mặc dù **bên trong từng nguồn** chưa có bằng chứng tỷ lệ lỗi thay đổi. Đây là sự thay đổi **cơ cấu nguồn**, có thể là vấn đề vận hành quan trọng, nhưng **không thể tự kết luận rule của nguồn A/B bị suy giảm**.

Để giải thích drift, cần báo **cả ba**:

1. **Overall observed distribution:** tỷ lệ thực trên cơ cấu nguồn của mỗi kỳ.
2. **Within-stratum distributions:** so từng nguồn/segment cùng định nghĩa.
3. **Standardized distribution:** điều chỉnh hai kỳ về **cùng bộ trọng số tham chiếu** đã công bố nếu mục tiêu là so chất lượng nội tại sau khi loại hiệu ứng cơ cấu.

**Không làm mất tín hiệu thật:** Khi cơ cấu nguồn B rủi ro cao tăng lên, tỷ lệ lỗi thực overall vẫn tăng. Việc chuẩn hóa về trọng số cũ là phép phân tích **giải thích nguyên nhân**, không được thay thế hoàn toàn KPI vận hành overall.

### 9.3. Phát hiện drift không nhất thiết cần lấy mẫu

Nếu dữ liệu phân bố nhỏ, đã có full snapshot đầy đủ và có thể tính trực tiếp an toàn, **tính full population** sẽ tránh sai số do chọn mẫu. Tuy nhiên:

- Có thể vẫn có **coverage bias** (nguồn chưa đến, decoder lỗi).
- Có thể cần so với một baseline lịch sử hoặc kỳ vọng từ quá trình ngẫu nhiên; thống kê qua thời gian vẫn có dao động dù các kỳ là “full”.
- Có thể có **khác biệt cơ cấu, seasonality, policy/schema change**, không phải lỗi.

Đừng lấy mẫu chỉ vì “phải có sampling”; dùng sampling khi chi phí, quyền riêng tư hoặc phương thức kiểm định khiến nó phù hợp, và nói rõ giới hạn.

## 10. Đo thay đổi phân bố: KS, PSI, JSD và kích thước mẫu

Các phép đo này giúp mô tả **khác biệt phân bố quan sát**, không tự giải thích nguyên nhân.

### 10.1. Kolmogorov–Smirnov (KS) cho biến số

Với hai phân phối thực nghiệm `\hat F_1(x)` và `\hat F_2(x)`:

\[
D_{KS}=\sup_x |\hat F_1(x)-\hat F_2(x)|.
\]

`D_{KS}` là **độ lệch CDF lớn nhất** trên toàn miền giá trị. Với hai mẫu độc lập, giả định phân phối liên tục và cách lấy mẫu thích hợp, có thể sử dụng kiểm định KS hai mẫu. Tuy nhiên:

- Với **biến rời rạc/nhiều ties**, p-value KS liên tục tiêu chuẩn không còn đúng chính xác như giả định.
- Với **mẫu có trọng số**, cluster sampling hoặc phụ thuộc thời gian, p-value KS thông thường không áp dụng trực tiếp.
- `D_{KS}` không có đơn vị; sample size ảnh hưởng **độ bất định và p-value**, không thay đổi định nghĩa thống kê.
- Một phép so trên currency hoặc amount chưa chuẩn hóa cùng đơn vị là **vô nghĩa**, dù p-value nhỏ.

### 10.2. DKW bound: độ bất định của một empirical CDF

Trong trường hợp một mẫu iid `n` quan sát từ cùng phân phối `F`, bất đẳng thức Dvoretzky–Kiefer–Wolfowitz cho:

\[
P\big(\sup_x|\hat F_n(x)-F(x)|>\epsilon\big)
\le2e^{-2n\epsilon^2}.
\]

Với độ tin cậy ít nhất `1-\alpha`, một upper bound:

\[
\epsilon=\sqrt{\frac{\ln(2/\alpha)}{2n}}.
\]

Ví dụ `n=1.000`, `\alpha=0,05` cho `\epsilon\approx0,0429`, tức khoảng **4,29 điểm phần trăm** ở thang CDF trong bất đẳng thức bảo thủ đó. Đây là **giới hạn đồng thời của CDF theo mô hình iid**, không phải ngưỡng cảnh báo drift chung, không phải CI cho một tỷ lệ lỗi cụ thể.

Với hai mẫu, phải xét **độ bất định của cả hai phân phối thực nghiệm**; đừng dùng DKW cho một kỳ rồi xem kỳ kia là không có sai số nếu nó cũng được lấy mẫu.

### 10.3. Population Stability Index (PSI)

Với một biến đã chia thành `B` bins nhất quán, `q_b` là tỷ trọng bin ở baseline, `p_b` ở current:

\[
\mathrm{PSI}=
\sum_{b=1}^{B}(p_b-q_b)\ln\frac{p_b}{q_b}.
\]

Ví dụ baseline có `70%/30%` cho hai nhóm và current có `60%/40%`:

\[
\mathrm{PSI}
=(0,6-0,7)\ln(0,6/0,7)
+(0,4-0,3)\ln(0,4/0,3)
\approx0,0442.
\]

**Cảnh báo khi dùng PSI:**

- Phải dùng **cùng định nghĩa bin và cohort** ở hai kỳ. Nếu dùng quantile bin mỗi kỳ riêng rồi so, các tỷ trọng có thể giống nhau dù miền giá trị đã dịch.
- Với `p_b=0` hoặc `q_b=0`, công thức log không trực tiếp xác định; cần smoothing có version, gộp bin có lý do hoặc chính sách khác, không tự thay 0 bằng một epsilon tùy tiện không ghi nhận.
- Với mẫu nhỏ, các bin thưa làm PSI biến động do lấy mẫu.
- Những mức ngưỡng PSI “thường được truyền miệng” **không phải tiêu chuẩn phổ quát** và có thể gây sai khi phân khúc, số bin, n và mức rủi ro thay đổi.
- PSI đo khác biệt phân bố, **không cung cấp sẵn một p-value hợp lệ**; dùng bootstrap/permutation có tính đến thiết kế nếu cần đánh giá độ bất định.

### 10.4. Jensen–Shannon divergence (JSD)

Với hai phân phối rời rạc `P,Q` trên cùng domain, `M=(P+Q)/2`:

\[
\mathrm{JSD}(P,Q)
=\tfrac12\mathrm{KL}(P\Vert M)
+\tfrac12\mathrm{KL}(Q\Vert M).
\]

JSD đối xứng; với log tự nhiên, `0\le\mathrm{JSD}\le\ln2`. Nó có thể mô tả phân bố category thay đổi và xử lý vài tình huống zero-probability tốt hơn PSI khi dùng đúng quy ước `0\ln0=0`. Tuy nhiên, **JSD ước lượng từ hai mẫu nhỏ vẫn có độ bất định**, nhất là nhiều category hiếm. Không diễn giải JSD là xác suất dữ liệu bị lỗi.

### 10.5. Mẫu nhỏ và kiểm định quá nhiều chỉ số

Giả sử dashboard xét **100 trường/cohort** bằng 100 kiểm định ở `\alpha=0,05`. Ngay khi mọi giả thuyết không có drift đều đúng và điều kiện kiểm định hợp lệ, **số false positives kỳ vọng khoảng 5**, vì `100×0,05=5`. Các kiểm định có thể tương quan; công thức kỳ vọng không yêu cầu hoàn toàn độc lập, nhưng phân phối của số lần báo động phụ thuộc quan hệ giữa chúng.

Các lựa chọn:

- Giảm số so sánh tùy tiện, chọn metric trọng yếu theo hợp đồng.
- Kiểm soát **family-wise error** (ví dụ Bonferroni `\alpha/m`) hoặc **false discovery rate** với phương pháp và giả định thích hợp.
- Dùng **effect size, độ tin cậy, minimum sample size, severity**, cooldown và yêu cầu xác nhận từ nhiều cửa sổ để chống alert storm.
- Nếu giám sát **liên tục** và kiểm thử sau mỗi batch, việc nhìn p-value lặp lại/optional stopping làm tăng false alarms; dùng sequential/change detection có thiết kế và threshold riêng.

Một tín hiệu “p-value nhỏ” **không đủ chứng minh lỗi dữ liệu**, nhất là khi các cohort hoặc định nghĩa field đã thay đổi.

## 11. Thiết kế lấy mẫu có thể tái hiện trong pipeline

Một bản `sampling_contract` nên ghi:

| Trường | Ý nghĩa |
| --- | --- |
| `sampling_design_id` / `version` | Phương pháp, đơn vị, tầng và thuật toán chọn |
| `target_population_definition` | Grain, trạng thái đủ điều kiện, tenant/source, kỳ |
| `source_snapshot_id` / `manifest_id` | Tập nguồn được đóng băng |
| `frame_snapshot_id` / `as_of` | Tập có cơ hội được chọn tại cutoff |
| `stratum_definition` | Những nhóm không chồng và bao phủ frame |
| `N_h` / `n_h` | Cỡ tổng thể/mẫu thực tế của mỗi tầng |
| `seed_or_salt` | Quy tắc chọn mẫu có thể tái hiện, bảo vệ nếu chứa bí mật |
| `selection_probability` / `design_weight` | Xác suất chọn và trọng số |
| `record_version_id` | Đơn vị duy nhất được rút; không dùng row ordinal không bền |
| `evaluated_status` / `evidence_ref` | Đánh giá được, lỗi, review, lỗi kỹ thuật |
| `rule_id` / `rule_version` | Một lỗi được định nghĩa chính xác như thế nào |
| `publication_status` | DRAFT/FINALIZED/REVOKED; không đưa mẫu dở vào KPI |

**Thiết kế mẫu là một phần của lineage.** Nếu chỉ lưu “đã lấy 200 dòng” mà không lưu **các record IDs thực sự được chọn, snapshot và version**, không thể kiểm tra vì sao tỷ lệ báo cáo hôm nay khác hôm qua.

### 11.1. Những bẫy khi rút mẫu bằng SQL

- `ORDER BY random() LIMIT 200` cho một mẫu thuận tiện nhưng **không tái hiện** nếu không lưu ID đã chọn; sắp xếp toàn frame cũng có thể tốn tài nguyên.
- `TABLESAMPLE SYSTEM` trong PostgreSQL rút theo **block/trang dữ liệu**, không phải SRS từng dòng. Dữ liệu sắp theo nguồn/thời gian có thể khiến các dòng lấy được cùng tính chất; cần xem thiết kế và phương sai.
- `TABLESAMPLE BERNOULLI(p)` cho xác suất chọn từng dòng gần ngẫu nhiên theo thuật toán, nhưng **số dòng mẫu không cố định**, và phương án này không tự bảo đảm có mẫu của nguồn nhỏ.
- `LIMIT 200` không có thứ tự ngẫu nhiên **không** phải chọn SRS.
- Một hash ổn định trên **qualified record-version ID** dùng để tạo thứ tự giả ngẫu nhiên có thể làm sample **tái hiện được**; nhưng cần giả định hash phân tán phù hợp, input IDs không bị thao túng, và **không dùng MD5 cho an ninh/chữ ký**.
- Với dữ liệu nhạy cảm, không phát tán hash thuần của email/phone rồi coi là ẩn danh: cần ID nội bộ, phân quyền và chính sách bảo mật.
- Khi frame thay đổi (backfill, xóa record, đổi grain), **cùng salt có thể chọn thành viên khác** vì thứ hạng thay; để replay, phải giữ **frame snapshot và membership đã chọn**.

### 11.2. Cửa sổ thời gian và số mẫu

Nếu một ngày có ít giao dịch, `n=200` có thể gần bằng full population; một ngày peak có 5 triệu giao dịch thì 200 là một phần cực nhỏ. **Không so tỷ lệ lấy mẫu `n/N` mà không xem mức bất định và phân đoạn**, nhưng cũng không che tỷ lệ coverage rất nhỏ.

Với drift giữa hai ngày có `N_1\neq N_2` và `n_1\neq n_2`:

- Cần công bố **cả bốn số**, thiết kế chọn mẫu và tỷ lệ quan sát.
- Đặt mục tiêu precision/coverage cho **mỗi kỳ**, không chỉ tổng hai kỳ.
- Nếu cohort nhỏ trong current, không bỏ nhóm rồi kết luận overall từ các nhóm còn lại mà không báo `NOT_ESTIMABLE`.
- Tránh dùng baseline hiện tại để lựa chọn mẫu current rồi đánh giá lại với cùng baseline mà không tính selection effect.

## 12. PostgreSQL: schema mẫu cho frame, rút chọn và đánh giá

Các bảng dưới đây chỉ là **mô hình tham khảo trong môi trường thực hành**. Khi dùng production, cần bổ sung quyền, index, partition, transaction, retention, event history và kiểm soát rằng một logical result không bị ghi đè mâu thuẫn.

```sql
CREATE TABLE dq_sampling_frame (
    snapshot_id          TEXT NOT NULL,
    record_version_id    TEXT NOT NULL,
    source_system        TEXT NOT NULL,
    tenant_id            TEXT NOT NULL,
    event_at             TIMESTAMPTZ,
    available_at         TIMESTAMPTZ,
    raw_evidence_ref     TEXT,
    PRIMARY KEY (snapshot_id, record_version_id)
);

CREATE TABLE dq_frame_manifest (
    snapshot_id          TEXT NOT NULL,
    source_system        TEXT NOT NULL,
    expected_record_n    BIGINT NOT NULL CHECK (expected_record_n >= 0),
    snapshot_status      TEXT NOT NULL,
    manifest_version     TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, source_system)
);

CREATE TABLE dq_sampling_membership (
    sampling_design_id   TEXT NOT NULL,
    frame_snapshot_id   TEXT NOT NULL,
    record_version_id    TEXT NOT NULL,
    source_system        TEXT NOT NULL,
    population_n_h      BIGINT NOT NULL CHECK (population_n_h > 0),
    realized_sample_n_h BIGINT NOT NULL CHECK (realized_sample_n_h > 0),
    design_weight       NUMERIC(24,8) NOT NULL
        CHECK (design_weight > 0),
    selection_rank      BIGINT NOT NULL CHECK (selection_rank > 0),
    PRIMARY KEY (
        sampling_design_id, frame_snapshot_id, record_version_id
    ),
    FOREIGN KEY (frame_snapshot_id, record_version_id)
        REFERENCES dq_sampling_frame(snapshot_id, record_version_id)
);

CREATE TABLE dq_sample_rule_outcomes (
    evaluation_run_id    TEXT NOT NULL,
    frame_snapshot_id   TEXT NOT NULL,
    record_version_id   TEXT NOT NULL,
    rule_id             TEXT NOT NULL,
    rule_version        TEXT NOT NULL,
    outcome             TEXT NOT NULL,
    evidence_ref        TEXT,
    evaluated_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        evaluation_run_id, frame_snapshot_id,
        record_version_id, rule_id, rule_version
    )
);
```

**Quy ước:** `dq_sampling_frame` là **frame đã chốt** ở grain một record version phù hợp mục tiêu, không phải toàn bộ raw đã nhận. `dq_frame_manifest` giúp đối soát nguồn mong đợi. `dq_sampling_membership` là chứng cứ thành viên và trọng số. `dq_sample_rule_outcomes` giữ một kết luận hiệu lực cho từng record và rule trong run; nếu có retries/attempts, phải tách lịch sử thực thi và conflict thay vì `UPDATE` outcome lặng lẽ.

Lưu `design_weight` với precision hữu hạn chỉ để phục vụ bảng; khi ước lượng có thể tính lại bằng `population_n_h::numeric/realized_sample_n_h` cho đúng thiết kế. **Không** dùng giá trị trọng số đã làm tròn sớm để kết luận số đếm tổng thể chính xác tới từng bản ghi.

## 13. PostgreSQL: kiểm tra coverage trước khi chọn mẫu

Ví dụ mục tiêu là một snapshot `orders-20261209-final-v1` với nguồn A và B. Manifest phải có `expected_record_n` theo **cùng grain**, và các record versions đã nạp phải có `available_at` phù hợp cutoff. Nếu thiếu toàn bộ nguồn B, không lấy mẫu A rồi báo đủ 100% frame.

```sql
WITH params AS (
    SELECT
        'orders-20261209-final-v1'::text AS snapshot_id,
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
),
frame_counts AS (
    SELECT
        f.snapshot_id,
        f.source_system,
        COUNT(*) AS actual_frame_n
    FROM dq_sampling_frame AS f
    CROSS JOIN params AS p
    WHERE f.snapshot_id = p.snapshot_id
      AND f.available_at <= p.as_of
    GROUP BY f.snapshot_id, f.source_system
)
SELECT
    m.snapshot_id,
    m.source_system,
    m.manifest_version,
    m.snapshot_status,
    m.expected_record_n,
    COALESCE(f.actual_frame_n, 0) AS actual_frame_n,
    CASE
        WHEN m.snapshot_status <> 'FINALIZED'
            THEN 'MANIFEST_NOT_FINALIZED'
        WHEN COALESCE(f.actual_frame_n, 0) <> m.expected_record_n
            THEN 'FRAME_COUNT_MISMATCH'
        ELSE 'FRAME_COUNT_MATCH'
    END AS frame_check_outcome
FROM dq_frame_manifest AS m
CROSS JOIN params AS p
LEFT JOIN frame_counts AS f
  ON f.snapshot_id = m.snapshot_id
 AND f.source_system = m.source_system
WHERE m.snapshot_id = p.snapshot_id
ORDER BY m.source_system;
```

**Diễn giải:**

- Đếm dựa trên **record versions đã nạp và có thời điểm khả dụng trước cutoff**. Nếu `available_at=NULL`, dòng không được đếm; cần kiểm soát riêng các dòng chưa có metadata.
- Nếu manifest kỳ vọng nguồn B nhưng frame chưa có, `FRAME_COUNT_MISMATCH` sẽ hiển thị. Không thay 0 dòng B bằng 0% lỗi B.
- Nếu frame có **nguồn khác không liệt kê trong manifest**, truy vấn từ phía manifest sẽ không hiện nguồn đó. Phải bổ sung kiểm tra **frame records without manifest** hoặc rule danh mục nguồn dự kiến trước khi kết luận coverage hoàn chỉnh.
- Count bằng nhau **không chứng minh danh tính các record đúng**. Một missing record và một duplicate logic có thể bù nhau về số lượng; cần kiểm tra source locator/record IDs, uniqueness và danh sách nguồn.
- Khi manifest được tạo **sau cutoff** hoặc chưa được duyệt, không dùng nó làm “sự thật lúc trước”. Cần `manifest_version` có effective/recorded/as-of semantics như phần thiết kế.

## 14. PostgreSQL: lấy mẫu phân tầng có thể tái hiện

Mục tiêu chọn tối đa `100` bản ghi từ mỗi nguồn A và B trong cùng snapshot. Kết quả có thứ hạng ổn định từ hash của **qualified record-version ID**, không dùng `random()` để có thể đối chiếu bản ghi được chọn.

```sql
WITH params AS (
    SELECT
        'orders-20261209-final-v1'::text AS snapshot_id,
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of,
        'SOURCE_BALANCED_V1'::text AS sampling_design_id,
        'sampling-salt-v1'::text AS sampling_salt
),
frame AS (
    SELECT
        f.snapshot_id,
        f.record_version_id,
        f.source_system
    FROM dq_sampling_frame AS f
    CROSS JOIN params AS p
    JOIN dq_frame_manifest AS m
      ON m.snapshot_id = f.snapshot_id
     AND m.source_system = f.source_system
    WHERE f.snapshot_id = p.snapshot_id
      AND f.available_at <= p.as_of
      AND m.snapshot_status = 'FINALIZED'
      AND f.source_system IN ('A', 'B')
),
stratum_sizes AS (
    SELECT source_system, COUNT(*) AS population_n_h
    FROM frame
    GROUP BY source_system
),
stratum_targets AS (
    SELECT
        source_system, population_n_h,
        LEAST(
            population_n_h,
            CASE source_system
                WHEN 'A' THEN 100::bigint
                WHEN 'B' THEN 100::bigint
            END
        ) AS intended_sample_n_h
    FROM stratum_sizes
),
ranked AS (
    SELECT
        f.*,
        t.population_n_h,
        t.intended_sample_n_h,
        ROW_NUMBER() OVER (
            PARTITION BY f.source_system
            ORDER BY md5(
                p.sampling_salt || '|'
                || f.snapshot_id || '|'
                || f.source_system || '|'
                || f.record_version_id
            ), f.record_version_id
        ) AS selection_rank
    FROM frame AS f
    JOIN stratum_targets AS t
      ON t.source_system = f.source_system
    CROSS JOIN params AS p
),
chosen AS (
    SELECT
        *,
        COUNT(*) OVER (
            PARTITION BY source_system
        ) AS realized_sample_n_h
    FROM ranked
    WHERE selection_rank <= intended_sample_n_h
)
SELECT
    p.sampling_design_id,
    c.snapshot_id AS frame_snapshot_id,
    c.record_version_id,
    c.source_system,
    c.population_n_h,
    c.realized_sample_n_h,
    c.selection_rank,
    c.population_n_h::numeric
        / NULLIF(c.realized_sample_n_h, 0)
        AS design_weight
FROM chosen AS c
CROSS JOIN params AS p
ORDER BY c.source_system, c.selection_rank;
```

**Cách hoạt động:**

1. `frame` đã giới hạn snapshot, cutoff và nguồn A/B. Trước khi gọi đây là mẫu đại diện, yêu cầu **coverage check ở mục 13 đạt**, có đủ các nguồn/tầng kỳ vọng.
2. `population_n_h` được đếm từ **frame được chốt**, không tự lấy tổng dòng hiện tại bất kể cutoff.
3. `intended_sample_n_h` cho phép lấy ít hơn 100 nếu nguồn có ít hơn 100 phần tử; khi chọn toàn bộ một tầng, trọng số tầng bằng 1.
4. `ROW_NUMBER` sắp xếp bằng `md5(salt|snapshot|source|record)`, tie-break theo `record_version_id`. Với ID duy nhất và frame cố định, kết quả **tái hiện được**. MD5 ở đây chỉ dùng làm **thứ tự phân tán giả ngẫu nhiên**, không dùng để xác thực/chống giả mạo.
5. `realized_sample_n_h` đếm số dòng **đã chọn trong tầng**, rồi `design_weight=N_h/n_h`.
6. Trong tình huống `N_A=8.000, N_B=2.000` và chọn `n_A=n_B=100`, trọng số một dòng A là `80` và một dòng B là `20`.

**Ranh giới tính ngẫu nhiên:** Thứ tự băm cho phép lấy mẫu **giả ngẫu nhiên có thể tái hiện**, không bảo đảm SRS theo nghĩa phân phối xác suất toán học nếu salt cố định và IDs có cấu trúc/được can thiệp. Để biện minh suy luận xác suất, cần cơ chế sinh salt/seed theo thiết kế, kiểm soát thao túng record IDs, xác nhận hash phân bố phù hợp và giữ bằng chứng chọn. Nếu mục tiêu là **đối kháng/gian lận**, không dùng MD5 công khai để bên gửi dữ liệu dự đoán cách tránh mẫu.

**Không chạy lại rồi ghi đè thành viên mẫu đã phát hành** khi frame được cập nhật. Một kết quả sampling cần lưu **danh sách record IDs, frame version, code/design version, salt/seed theo chính sách**, và trạng thái `FINALIZED`. Nếu cần đánh giá sau backfill, tạo snapshot/design run mới.

### 14.1. Đối soát phân bố mẫu với khung

Giả sử output mục 14 đã được ghi an toàn vào `dq_sampling_membership` với `sampling_design_id='SOURCE_BALANCED_V1'`. So mẫu với frame và trọng số:

```sql
WITH population AS (
    SELECT source_system, COUNT(*) AS population_n
    FROM dq_sampling_frame
    WHERE snapshot_id = 'orders-20261209-final-v1'
      AND available_at
          <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
    GROUP BY source_system
),
sample AS (
    SELECT source_system,
           COUNT(*) AS sample_n,
           MIN(population_n_h) AS saved_population_n_h,
           MAX(population_n_h) AS max_saved_population_n_h,
           MIN(realized_sample_n_h) AS saved_sample_n_h,
           MAX(realized_sample_n_h) AS max_saved_sample_n_h
    FROM dq_sampling_membership
    WHERE sampling_design_id = 'SOURCE_BALANCED_V1'
      AND frame_snapshot_id = 'orders-20261209-final-v1'
    GROUP BY source_system
)
SELECT
    COALESCE(p.source_system, s.source_system) AS source_system,
    p.population_n,
    s.sample_n,
    s.saved_population_n_h,
    s.max_saved_population_n_h,
    s.saved_sample_n_h,
    s.max_saved_sample_n_h,
    ROUND(
        100.0 * s.sample_n / NULLIF(p.population_n, 0),
        3
    ) AS sampled_pct
FROM population AS p
FULL OUTER JOIN sample AS s
  ON s.source_system = p.source_system
ORDER BY source_system;
```

Nếu `MIN(population_n_h)≠MAX(population_n_h)` trong cùng tầng, evidence membership có metadata không nhất quán. Nếu `sample_n≠saved_sample_n_h`, đã ghi thiếu/trùng hoặc sampling contract thay đổi. Nếu population snapshot khác với saved `N_h`, cần xác nhận **frame đã sửa** hay cách lọc bị khác, không tự thay trọng số để che sự lệch.

### 14.2. Mẫu cố định và nguồn cập nhật trễ

Một record có `event_at` ngày 09/12 nhưng `available_at` ngày 11/12 **không tồn tại trong frame tại cutoff 10/12**. Để đo chất lượng **tại cutoff 10/12**, không lén thêm bản ghi vào mẫu ngày 10/12. Để đánh giá **completeness/timeliness sau khi nguồn về đủ**, tạo run/snapshot mới và giữ `supersedes` nếu báo cáo trước cần điều chỉnh.

## 15. PostgreSQL: ước lượng lỗi có trọng số, không che dòng chưa đánh giá

Sau khi lưu membership cố định, chạy rule trên **mọi thành viên đã chọn**. Bảng `dq_sample_rule_outcomes` trong mục 12 chứa một outcome hiệu lực trên mỗi record và rule.

Giả định:

- `PASS`: đã đánh giá và rule đạt.
- `FAIL`: đã đánh giá và rule vi phạm theo chính sách được duyệt.
- `REVIEW`, `EVALUATION_ERROR`, `MISSING_EVIDENCE` hoặc **không có dòng outcome**: chưa biết nhãn chính thức, **không** đưa vào mẫu số lỗi như PASS.
- Mỗi tầng được lấy SRS hợp lệ hoặc có thiết kế giả ngẫu nhiên được chấp nhận cho mục tiêu ước lượng.

```sql
WITH assessed AS (
    SELECT
        m.source_system,
        m.record_version_id,
        m.population_n_h,
        m.realized_sample_n_h,
        o.outcome
    FROM dq_sampling_membership AS m
    LEFT JOIN dq_sample_rule_outcomes AS o
      ON o.frame_snapshot_id = m.frame_snapshot_id
     AND o.record_version_id = m.record_version_id
     AND o.evaluation_run_id = 'dq-orders-check-20261210-v1'
     AND o.rule_id = 'DQ.ORDER.REQUIRED_FIELDS'
     AND o.rule_version = '1.0.0'
    WHERE m.sampling_design_id = 'SOURCE_BALANCED_V1'
      AND m.frame_snapshot_id = 'orders-20261209-final-v1'
),
per_stratum AS (
    SELECT
        source_system,
        MAX(population_n_h) AS n_population,
        COUNT(*) AS n_selected,
        COUNT(*) FILTER (
            WHERE outcome = 'PASS'
        ) AS n_pass,
        COUNT(*) FILTER (
            WHERE outcome = 'FAIL'
        ) AS n_fail,
        COUNT(*) FILTER (
            WHERE outcome NOT IN ('PASS', 'FAIL')
               OR outcome IS NULL
        ) AS n_unknown
    FROM assessed
    GROUP BY source_system
),
overall AS (
    SELECT
        SUM(n_population) AS population_n,
        SUM(n_selected) AS sample_n,
        SUM(n_pass) AS pass_n,
        SUM(n_fail) AS fail_n,
        SUM(n_unknown) AS unknown_n,
        SUM(
            n_population::numeric * n_fail
            / NULLIF(n_selected, 0)
        ) AS estimated_fail_total,
        SUM(n_population::numeric) AS total_weighted_population
    FROM per_stratum
)
SELECT
    population_n, sample_n, pass_n, fail_n, unknown_n,
    CASE
        WHEN unknown_n = 0 AND sample_n > 0
        THEN ROUND(
            100 * estimated_fail_total
            / NULLIF(total_weighted_population, 0),
            3
        )
        ELSE NULL
    END AS weighted_fail_pct_only_if_complete,
    CASE
        WHEN sample_n = 0 THEN 'NO_SAMPLE'
        WHEN unknown_n > 0 THEN 'NOT_FULLY_EVALUATED'
        ELSE 'READY_FOR_DESIGN_BASED_ESTIMATION'
    END AS estimate_status
FROM overall;
```

**Ví dụ:** Nếu mẫu mỗi nguồn 100 dòng và A có 1 FAIL, B có 12 FAIL, `estimated_fail_total=8.000×1/100+2.000×12/100=320`; tỷ lệ có trọng số là `320/10.000=3,2%`. Cột `estimated_fail_total` là **ước lượng số lỗi**, không phải 320 lỗi đã quan sát trực tiếp.

**Những điều cần tránh:**

1. Nếu còn một dòng `REVIEW`, output đánh giá tổng thể phải thể hiện **`NOT_FULLY_EVALUATED`**, không báo tỷ lệ có trọng số như đã biết chắc mọi outcome. Có thể tính khoảng dưới/trên hay phân tích sensitivity với nonresponse theo chính sách khác, nhưng phải ghi giả định.
2. `per_stratum` dùng `MAX(population_n_h)` và `COUNT(*)` theo membership. Phải có kiểm tra metadata `N_h/n_h` nhất quán ở mục 14.1; nếu membership bị nhân đôi/thiếu, không sử dụng ước lượng.
3. **Không coi một tập có lỗi được phát hiện bằng rule sai là ground truth đúng**. Chỉ số `FAIL` phản ánh rule/version và bằng chứng áp dụng.
4. **Khoảng tin cậy phải dùng phương sai theo tầng** như mục 7.1; query trả **point estimate**, không tự sinh CI chuẩn từ `sample_n` hay Wilson trên `13/200`.
5. Nếu outcome có nhiều revision/attempts, cần chọn một revision đã finalize; nếu hai outcome mâu thuẫn có cùng logical key, phải báo conflict thay vì join tạo thêm dòng.
6. Một source bị thiếu hẳn trong membership không xuất hiện trong `per_stratum`; phải đối chiếu **manifest nguồn bắt buộc** trước khi công bố `READY_FOR_DESIGN_BASED_ESTIMATION`.

### 15.1. Báo lỗi theo tầng, không chỉ một tỷ lệ tổng

```sql
SELECT
    m.source_system,
    COUNT(*) AS sampled_n,
    COUNT(*) FILTER (WHERE o.outcome = 'FAIL') AS fail_n,
    COUNT(*) FILTER (WHERE o.outcome = 'PASS') AS pass_n,
    COUNT(*) FILTER (
        WHERE o.outcome IS NULL
           OR o.outcome NOT IN ('PASS', 'FAIL')
    ) AS not_evaluable_n,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE o.outcome = 'FAIL'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE o.outcome IN ('PASS', 'FAIL')
            ), 0
        ), 2
    ) AS fail_pct_among_evaluable
FROM dq_sampling_membership AS m
LEFT JOIN dq_sample_rule_outcomes AS o
  ON o.frame_snapshot_id = m.frame_snapshot_id
 AND o.record_version_id = m.record_version_id
 AND o.evaluation_run_id = 'dq-orders-check-20261210-v1'
 AND o.rule_id = 'DQ.ORDER.REQUIRED_FIELDS'
 AND o.rule_version = '1.0.0'
WHERE m.sampling_design_id = 'SOURCE_BALANCED_V1'
  AND m.frame_snapshot_id = 'orders-20261209-final-v1'
GROUP BY m.source_system
ORDER BY m.source_system;
```

**Cột `fail_pct_among_evaluable` mô tả phần đánh giá được của từng tầng**, không phải ước lượng không thiên lệch cho toàn tầng khi nonresponse có cơ chế liên quan lỗi. Chẳng hạn các record bị lỗi parse khó nhất lại chính là những dòng `EVALUATION_ERROR`; lấy mẫu số chỉ các dòng dễ parse sẽ đánh giá quá thấp tỷ lệ lỗi.

### 15.2. Tính khoảng ước lượng theo thiết kế

Nếu các tầng có ít nhất 2 kết quả nhị phân PASS/FAIL đã biết, có thể tính phương sai theo `W_h^2(1-n_h/N_h)s_h^2/n_h`. Nhưng với tỷ lệ lỗi rất thấp, không nên trình bày khoảng chuẩn nếu giới hạn âm hoặc ít thông tin; cân nhắc phương pháp phù hợp survey design, Bayesian có prior công bố, replicate weights, hoặc báo **độ bất định giới hạn** thay vì một số có vẻ chính xác.

Nếu kết quả dùng để so **kỳ baseline/current** với hai thiết kế khác nhau, phải tính phương sai mỗi kỳ, covariance nếu có paired/overlapping units, và chú thích việc thay đổi trọng số.

## 16. PostgreSQL: theo dõi drift có giữ mẫu số và cơ cấu

Giả sử có các **bảng kết quả đã tổng hợp, có version** ở từng thời kỳ:

```text
dq_stratum_period_metrics(
    period_id TEXT,       -- BASELINE / CURRENT
    source_system TEXT,
    population_n BIGINT,
    sampled_n BIGINT,
    evaluated_n BIGINT,
    failed_n BIGINT,
    rule_id TEXT,
    rule_version TEXT,
    sampling_design_id TEXT,
    snapshot_id TEXT
)
```

Query sau phân biệt:

- Tỷ lệ overall theo **cơ cấu thực ở mỗi kỳ** (đánh giá hệ thống thực tại kỳ đó).
- Tỷ lệ đã **chuẩn hóa về cơ cấu baseline** (đánh giá thay đổi tỷ lệ lỗi bên trong nguồn sau khi loại hiệu ứng cơ cấu).

```sql
WITH params AS (
    SELECT
        'DQ.ORDER.REQUIRED_FIELDS'::text AS rule_id,
        '1.0.0'::text AS rule_version
),
scope AS (
    SELECT m.*
    FROM dq_stratum_period_metrics AS m
    CROSS JOIN params AS p
    WHERE m.rule_id = p.rule_id
      AND m.rule_version = p.rule_version
      AND m.period_id IN ('BASELINE', 'CURRENT')
      AND m.sampled_n > 0
      AND m.sampled_n = m.evaluated_n
),
population_totals AS (
    SELECT period_id,
           SUM(population_n) AS total_population_n
    FROM scope
    GROUP BY period_id
),
rates AS (
    SELECT
        s.period_id, s.source_system,
        s.population_n, s.sampled_n, s.failed_n,
        t.total_population_n,
        s.failed_n::numeric / NULLIF(s.sampled_n, 0)
            AS estimated_stratum_rate,
        s.population_n::numeric
            / NULLIF(t.total_population_n, 0)
            AS observed_population_weight
    FROM scope AS s
    JOIN population_totals AS t
      ON t.period_id = s.period_id
),
baseline_weights AS (
    SELECT source_system,
           observed_population_weight AS reference_weight
    FROM rates
    WHERE period_id = 'BASELINE'
)
SELECT
    r.period_id,
    ROUND(
        100 * SUM(
            r.observed_population_weight * r.estimated_stratum_rate
        ), 3
    ) AS overall_fail_pct_by_period_composition,
    ROUND(
        100 * SUM(
            b.reference_weight * r.estimated_stratum_rate
        ), 3
    ) AS standardized_pct_at_baseline_composition
FROM rates AS r
JOIN baseline_weights AS b USING (source_system)
GROUP BY r.period_id
ORDER BY r.period_id;
```

**Không dùng nguyên xi query khi nguồn xuất hiện/biến mất:** `JOIN baseline_weights` sẽ loại bỏ source không thuộc baseline. Trước khi chạy, cần kiểm tra **tập tầng của hai kỳ trùng nhau**, mọi tầng có sample/evaluation đầy đủ, `population_n` từ full manifest và không nhân đôi dòng theo period/source. Nếu một tầng mới xuất hiện, báo **NEW_STRATUM_NOT_COMPARABLE** hoặc áp chính sách chuẩn hóa tham chiếu khác có phê duyệt, không âm thầm loại khỏi báo cáo.

Ngoài ra:

- Query giả định tỷ lệ theo tầng là `failed_n/sampled_n` trong SRS tầng không hoàn lại, và tất cả mẫu đã đánh giá. Với chọn theo cụm, trọng số đa giai đoạn hoặc nonresponse, cần thay ước lượng/phương sai cho đúng thiết kế.
- Cột `overall_fail_pct` có thể thay khi cơ cấu nguồn đổi, **ngay cả khi tỷ lệ lỗi từng nguồn không đổi**.
- Cột `standardized_pct` mô tả tình huống giả định **cơ cấu baseline**, không phải tỷ lệ lỗi thật kỳ current; báo cả hai để tránh che ảnh hưởng kinh doanh của composition drift.
- Query không tính CI; cần kết quả variance theo từng kỳ và treatment của covariance trước khi kết luận có ý nghĩa thống kê.

## 17. Java 17+: tỷ lệ, Wilson, xác suất phát hiện và phương sai phân tầng

Mã dưới đây là ví dụ **độc lập có thể biên dịch bằng Java 17+**. Nó:

- Dùng `Stratum(populationN, sampleN, failedN)` và **chỉ tính khi đã xác minh mẫu có outcome nhị phân đầy đủ**.
- Tính tỷ lệ lỗi **có trọng số tổng thể** và sai số chuẩn **theo thiết kế SRS không hoàn lại trong từng tầng**.
- Tính Wilson interval cho **một mẫu nhị phân iid/gần nhị thức**, không áp Wilson một cách máy móc cho 200 mẫu phân tầng không cân xứng.
- Tính xác suất phát hiện ≥1 lỗi dưới giả định các lần quan sát độc lập có xác suất lỗi `p`; tính cỡ mẫu yêu cầu cho mục tiêu detection.
- Tính chỉ báo `n_eff` do trọng số không đều và sai số chuẩn chênh lệch hai tỷ lệ **khi hai mẫu độc lập**.

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class SamplingUncertaintyExample {
    private static final double Z_95 = 1.96;

    record Interval(double lower, double upper) {}

    record Stratum(
        String name,
        long populationN,
        long sampleN,
        long failedN
    ) {
        Stratum {
            Objects.requireNonNull(name);
            if (populationN <= 0
                    || sampleN <= 0
                    || sampleN > populationN
                    || failedN < 0
                    || failedN > sampleN) {
                throw new IllegalArgumentException(
                    "Invalid population/sample/failure counts"
                );
            }
        }

        double errorRate() {
            return (double) failedN / sampleN;
        }

        double designWeight() {
            return (double) populationN / sampleN;
        }
    }

    static Interval wilson(long failed, long sampled, double z) {
        if (sampled <= 0 || failed < 0 || failed > sampled
                || !Double.isFinite(z) || z <= 0) {
            throw new IllegalArgumentException(
                "Invalid Wilson inputs"
            );
        }
        double n = sampled;
        double p = (double) failed / n;
        double z2 = z * z;
        double denominator = 1.0 + z2 / n;
        double center = (p + z2 / (2.0 * n))
            / denominator;
        double half = z / denominator
            * Math.sqrt(
                p * (1.0 - p) / n
                + z2 / (4.0 * n * n)
            );
        return new Interval(
            Math.max(0.0, center - half),
            Math.min(1.0, center + half)
        );
    }

    static double stratifiedEstimate(List<Stratum> strata) {
        if (strata == null || strata.isEmpty()) {
            throw new IllegalArgumentException("No strata");
        }
        double totalN = 0.0;
        double estimatedFailedN = 0.0;
        for (Stratum h : strata) {
            totalN += h.populationN();
            estimatedFailedN +=
                h.populationN() * h.errorRate();
        }
        return estimatedFailedN / totalN;
    }

    static double stratifiedStandardError(
        List<Stratum> strata
    ) {
        if (strata == null || strata.isEmpty()) {
            throw new IllegalArgumentException("No strata");
        }
        double populationN = strata.stream()
            .mapToDouble(Stratum::populationN).sum();
        double variance = 0.0;

        for (Stratum h : strata) {
            double N = h.populationN();
            double n = h.sampleN();
            double W = N / populationN;
            double samplingFraction = n / N;

            if (h.sampleN() == h.populationN()) {
                // Đã kiểm toàn tầng => không còn sai số chọn mẫu.
                continue;
            }
            if (h.sampleN() < 2) {
                // Không ước lượng variance riêng của tầng bằng n=1.
                throw new IllegalArgumentException(
                    "Need >=2 draws per non-census stratum: "
                    + h.name()
                );
            }
            double p = h.errorRate();
            double sampleVariance =
                (n / (n - 1.0)) * p * (1.0 - p);
            variance += W * W
                * (1.0 - samplingFraction)
                * sampleVariance / n;
        }
        return Math.sqrt(variance);
    }

    static double kishWeightEffectiveN(
        List<Stratum> strata
    ) {
        if (strata == null || strata.isEmpty()) {
            throw new IllegalArgumentException("No strata");
        }
        double sumW = 0.0;
        double sumSquaredW = 0.0;
        for (Stratum h : strata) {
            double w = h.designWeight();
            sumW += h.sampleN() * w;
            sumSquaredW += h.sampleN() * w * w;
        }
        return sumW * sumW / sumSquaredW;
    }

    static double detectionProbability(
        double prevalence, long independentDraws
    ) {
        if (!Double.isFinite(prevalence)
                || prevalence < 0.0
                || prevalence > 1.0
                || independentDraws < 0) {
            throw new IllegalArgumentException(
                "Invalid prevalence/draw count"
            );
        }
        if (prevalence == 1.0) {
            return independentDraws == 0 ? 0.0 : 1.0;
        }
        // Stable khi prevalence rất nhỏ:
        // 1 - (1-p)^n = -expm1(n*log1p(-p)).
        return -Math.expm1(
            independentDraws * Math.log1p(-prevalence)
        );
    }

    static long requiredDrawsToDetect(
        double prevalence, double targetProbability
    ) {
        if (!Double.isFinite(prevalence)
                || prevalence <= 0.0
                || prevalence > 1.0
                || !Double.isFinite(targetProbability)
                || targetProbability <= 0.0
                || targetProbability >= 1.0) {
            throw new IllegalArgumentException(
                "Invalid detection design parameters"
            );
        }
        if (prevalence == 1.0) return 1L;
        double required = Math.log1p(-targetProbability)
            / Math.log1p(-prevalence);
        if (!Double.isFinite(required)
                || required > Long.MAX_VALUE) {
            throw new IllegalArgumentException(
                "Required sample too large"
            );
        }
        return (long) Math.ceil(required);
    }

    static long worstCaseSampleSize(
        double margin, double z
    ) {
        if (!Double.isFinite(margin)
                || margin <= 0.0
                || margin >= 1.0
                || !Double.isFinite(z) || z <= 0.0) {
            throw new IllegalArgumentException("Invalid margin/z");
        }
        double required = z * z * 0.25
            / (margin * margin);
        if (required > Long.MAX_VALUE) {
            throw new IllegalArgumentException("Too many draws");
        }
        return (long) Math.ceil(required);
    }

    static double independentDifferenceSe(
        long failed1, long n1, long failed2, long n2
    ) {
        if (n1 <= 0 || n2 <= 0 || failed1 < 0
                || failed2 < 0
                || failed1 > n1 || failed2 > n2) {
            throw new IllegalArgumentException(
                "Invalid independent proportion counts"
            );
        }
        double p1 = (double) failed1 / n1;
        double p2 = (double) failed2 / n2;
        return Math.sqrt(
            p1 * (1.0 - p1) / n1
            + p2 * (1.0 - p2) / n2
        );
    }

    public static void main(String[] args) {
        List<Stratum> strata = List.of(
            new Stratum("A", 8000, 100, 1),
            new Stratum("B", 2000, 100, 12)
        );

        double sampleRate = 13.0 / 200.0;
        double weightedRate = stratifiedEstimate(strata);
        double designSe = stratifiedStandardError(strata);
        double kishN = kishWeightEffectiveN(strata);

        System.out.printf(
            Locale.ROOT,
            "Unweighted sample error rate: %.2f%%%n",
            100.0 * sampleRate
        ); // 6.50%
        System.out.printf(
            Locale.ROOT,
            "Population-weighted estimate: %.2f%%%n",
            100.0 * weightedRate
        ); // 3.20%
        System.out.printf(
            Locale.ROOT,
            "Stratified approximate SE: %.3f pp%n",
            100.0 * designSe
        );
        System.out.printf(
            Locale.ROOT,
            "Weight-only effective n: %.1f%n",
            kishN
        ); // ~147.1, không bao gồm cluster correlation

        Interval ci = wilson(3, 100, Z_95);
        System.out.printf(
            Locale.ROOT,
            "Wilson 3/100: [%.2f%%, %.2f%%]%n",
            100.0 * ci.lower(),
            100.0 * ci.upper()
        );

        double detect = detectionProbability(0.001, 100);
        long needed = requiredDrawsToDetect(0.001, 0.95);
        System.out.printf(
            Locale.ROOT,
            "Detect >=1 rare defect, n=100: %.2f%%%n",
            100.0 * detect
        ); // ~9.52%
        System.out.println("Draws for 95% detect: " + needed);
        // 2995 under the independent-draw model

        System.out.println(
            "Worst-case n for +/-5pp: "
            + worstCaseSampleSize(0.05, Z_95)
        ); // 385

        double seDiff = independentDifferenceSe(
            50, 1000, 70, 1000
        );
        System.out.printf(
            Locale.ROOT,
            "SE of 7%% - 5%%: %.3f pp%n",
            100.0 * seDiff
        ); // ~1.061 pp
    }
}
```

### 17.1. Trường hợp không được tái sử dụng công thức

| Công thức Java | Trường hợp phù hợp | Không áp dụng trực tiếp khi |
| --- | --- | --- |
| `wilson(k,n,z)` | Mẫu nhị phân gần iid/nhị thức, tỷ lệ không trọng số | Phân tầng oversampled, clustered, correlated stream |
| `stratifiedEstimate` | Đã biết `N_h`, ngẫu nhiên hợp lệ trong mỗi tầng, đủ outcomes | Tầng không có cơ hội chọn, nonresponse có bias |
| `stratifiedStandardError` | SRS không hoàn lại từng tầng, ít nhất 2 mẫu ở tầng chưa census | Rút nhiều giai đoạn, theo cụm, adaptive selection |
| `kishWeightEffectiveN` | Mô tả hiệu ứng bất đồng đều trọng số | Dùng như CI hay tự suy sửa selection bias |
| `detectionProbability` | Lấy độc lập, xác suất lỗi giả định `p` ổn định | Lỗi tập trung theo file, finite frame không hoàn lại |
| `independentDifferenceSe` | Hai nhóm gần độc lập, không trọng số | Paired records, shared frame, tuần tự/time correlated |

**Kiểm tra môi trường thực:** Nếu cùng một payment xuất hiện nhiều lần do retry, các quan sát không độc lập và `n` có thể bị phóng đại. Nếu source A/B có phiên bản policy khác nhau, tỷ lệ lỗi không được kết hợp như một rule duy nhất mà không đối chiếu định nghĩa.

### 17.2. Vì sao Java không tự “sửa” các record lỗi?

Đây là **lớp đo chất lượng**, không phải lớp remediation. Nếu một record thất bại kiểm tra, chỉ số cần giữ:

```text
sample_record_version_id
evaluation_rule_id/version
outcome = FAIL/REVIEW/EVALUATION_ERROR/PASS
evidence_ref
source_snapshot_id
sampling_design_id
review_status
```

Không chuyển `FAIL` thành `PASS` chỉ vì khoảng tin cậy quá rộng hoặc mẫu nhỏ. Mức độ **chắc chắn về tỷ lệ toàn tập** khác với **bằng chứng về một record cụ thể**. Nếu rule có thẩm quyền xác nhận 1 dòng sai, dòng đó vẫn sai dù CI cho tỷ lệ toàn hệ thống chưa hẹp.

## 18. Xây dựng giám sát drift có xét sai số lấy mẫu

Một pipeline cần theo dõi không chỉ `drift_score` mà cả **độ tin cậy của đầu vào và thiết kế chọn mẫu**:

```mermaid
flowchart TD
    A["Expected manifest + raw snapshot"] --> B["Eligibility/grain/coverage"]
    B --> C{"Frame complete?"}
    C -->|"Không"| D["FRAME_INCOMPLETE / investigate"]
    C -->|"Có"| E["Sampling design + stratification"]
    E --> F["Persist sample IDs + weights + versions"]
    F --> G["Apply versioned DQ rules"]
    G --> H{"Evaluation coverage complete?"}
    H -->|"Không"| I["REVIEW/ERROR/INCOMPLETE_ESTIMATE"]
    H -->|"Có"| J["Weighted metrics + design variance"]
    J --> K["Compare comparable baseline/current cohorts"]
    K --> L["Effect size + uncertainty + drift metric"]
    L --> M{"Impact threshold reached?"}
    M -->|"Có"| N["Alert with evidence and owner"]
    M -->|"Không"| O["Monitor, do not claim perfect quality"]
    N --> P["Validate upstream, release, seasonality"]
    P --> Q["Remediation/re-evaluate under new run"]
```

### 18.1. Phân loại sự cố đúng nguyên nhân

| Quan sát | Điều cần kiểm trước khi kết luận |
| --- | --- |
| Tỷ lệ lỗi overall tăng nhưng từng nguồn ổn định | Cơ cấu nguồn/merchant/tenant thay đổi |
| Một source nhỏ có 2/5 lỗi | Khoảng bất định lớn, thêm mẫu/kiểm toàn source |
| Có 0 lỗi trong 100 mẫu | Upper confidence bound không bằng 0 |
| Drift score tăng cùng lúc mẫu co lại | Sample noise, bin rỗng, sai khung |
| Một batch đêm bị mất | Manifest, timeliness, sampling frame không bao phủ |
| `COUNT(DISTINCT)` khác giữa kỳ | Grain, normalization, NULL/duplicate, source mix |
| File import 1 lỗi làm nhiều dòng cùng sai | Cluster correlation, batch-level incident |
| Tăng đột biến tần suất giá trị lạ sau release | Schema/mapping change và producer version |
| SQL và Java tính tỷ lệ khác nhau | Rule, null policy, join multiplicity, weights, rounding |

### 18.2. Cách ghi alert có thể hành động

Ví dụ một kết quả giám sát **minh họa**:

```json
{
  "run_id": "dq-drift-20261210-1200",
  "rule_id": "DQ.ORDER.REQUIRED_FIELDS",
  "rule_version": "1.0.0",
  "snapshot_id": "orders-20261209-final-v1",
  "frame_manifest_version": "manifest-v3",
  "sampling_design_id": "SOURCE_BALANCED_V1",
  "sampling_scope": {
    "entity_grain": "one_eligible_order_version",
    "source_systems": ["A", "B"]
  },
  "population_n": 10000,
  "sample_n": 200,
  "sample_by_source": {
    "A": {"population_n": 8000, "sample_n": 100, "fail_n": 1},
    "B": {"population_n": 2000, "sample_n": 100, "fail_n": 12}
  },
  "estimated_fail_pct_weighted": "3.2",
  "unweighted_sample_fail_pct": "6.5",
  "evaluation_unknown_n": 0,
  "estimate_status": "READY_FOR_DESIGN_BASED_ESTIMATION",
  "as_of": "2026-12-10T05:00:00Z",
  "evidence_refs": [
    "restricted:sample-membership-20261210",
    "restricted:sample-rule-outcomes-20261210"
  ],
  "owner": "order-data-quality-steward",
  "publication_status": "FINALIZED"
}
```

**Đọc đúng ý nghĩa:** `estimated_fail_pct_weighted=3.2` là một **ước lượng** trong ví dụ, không phải giá trị chắc chắn và không phải số dùng để khẳng định 320 lỗi đã được tìm thấy. Nếu cần đưa CI vào JSON, phải có **interval_type, assumptions, variance_method, confidence_level** và giá trị từ phép tính phù hợp thiết kế; không ghi thêm một khoảng Wilson trên `13/200` rồi giả vờ đã tính variance của phân tầng.

### 18.3. Điều kiện trước khi phát alert drift

Một trigger nên xét nhiều mặt:

1. **Frame completeness:** có đủ nguồn/snapshot theo manifest chưa?
2. **Evaluation completeness:** có missing/ERROR/REVIEW chưa được kết luận không?
3. **Sampling quality:** đúng thiết kế, `N_h/n_h` có hợp lệ, nguồn nhỏ có được bao phủ?
4. **Comparability:** grain, rule, schema, normalization, timezone, cohort và policy có thay không?
5. **Effect:** thay đổi lớn bao nhiêu theo đơn vị nghiệp vụ (điểm phần trăm, số tiền, số lỗi ước lượng)?
6. **Uncertainty:** khoảng bất định có phù hợp với cơ chế chọn mẫu không?
7. **Severity:** ảnh hưởng downstream hay quy định nào nếu đây là lỗi thật?
8. **Context:** campaign, source release, calendar, backfill, concept drift có giải thích một phần không?

Nếu một điều kiện không đạt, có thể tạo alert loại **INSUFFICIENT_EVIDENCE** hoặc **DATA_PIPELINE_ISSUE** thay vì chẩn đoán chắc chắn “DISTRIBUTION_DRIFT_CONFIRMED”.

## 19. Quản trị nguồn, bảo mật và khả năng tái hiện

### 19.1. Quy trình giữ bằng chứng

Mỗi run nên lưu **ít nhất**:

```text
source_snapshot_id
expected_manifest_id + as_of
sampling_design_id/version
sampling_frame_version
sampled_record_version_ids (restricted)
stratum_population_counts N_h
stratum_selected_counts n_h
selection_algorithm + seed/salt reference
inclusion_probability/design_weight
evaluation_rule_id/version
outcome, reason_code, evaluation_status
reference_data_snapshot_id
baseline_version and baseline window
metric_definition and denominator
uncertainty_method + assumptions
run_id / attempt_id / publication_status
evidence_ref and owner
```

**Giữ raw đúng quyền:** Một sample record ID có thể liên kết tới PII; sample membership và evidence cũng cần kiểm soát quyền/retention. Không xuất toàn bộ danh sách khách hàng, tài khoản hay số điện thoại vào alert công khai. Hash không tự biến PII thành vô danh.

### 19.2. Rerun, retry và policy thay đổi

Nếu job chạy lại cùng snapshot/design/rule:

- **Đọc lại membership đã chốt**, không tự bốc mẫu mới rồi gọi cùng run.
- Tách **logical run ID** khỏi **execution attempt ID**; một retry không được nhân đôi kết quả.
- Nếu một sample record bị xóa/correction sau cutoff, giữ bằng chứng **version tại thời điểm đó** trong giới hạn retention; nếu không còn, báo replay capability bị giới hạn.
- Nếu đổi frame/policy/salt, tạo **design version mới** và ghi lý do; so sánh song song nếu cần.
- Không tự chuyển kết quả `REVIEW`/`EVALUATION_ERROR` thành `PASS` chỉ để chốt KPI.

Một audit event hữu ích nên nêu **đã chọn những record nào, theo quy tắc nào, ở cutoff nào**, chứ không chỉ “chạy kiểm tra dữ liệu lúc 12:00”.

### 19.3. Khi data product có mức nguy cơ khác nhau

- **Giám sát khám phá:** Mẫu rủi ro cao giúp tìm lỗi nhanh, nhưng dashboard phải ghi **DIAGNOSTIC_ONLY** nếu không đại diện.
- **KPI hợp đồng/SLA:** Cần định nghĩa sampling frame, design, confidence/margin, rule version, chính sách missing/evaluation error, và thời hạn chốt.
- **Đối soát tài chính/y tế/quyền truy cập:** Có thể cần **kiểm toàn bộ các bản ghi trọng yếu**, sampling chỉ hỗ trợ cảnh báo; không dùng “mẫu sạch” để bỏ qua lỗi nghiêm trọng.
- **Drift model monitoring:** Cần quy định cách phát hiện drift qua các cửa sổ, sai số, phân khúc, tính độc lập và nguy cơ multiple testing.

Không có một con số **“n=385”** tự động đáp ứng mọi mục tiêu trên.

## 20. Những sai lầm thường gặp khi đánh giá phân bố và drift

| Sai lầm | Điều gì xảy ra? | Cách phòng tránh |
| --- | --- | --- |
| Dùng 10 dòng không lỗi rồi tuyên bố toàn bộ sạch | Bỏ qua khả năng lỗi hiếm chưa bị bắt | Báo `k/n`, loại khoảng, điều kiện lấy mẫu và giới hạn |
| Tăng n chỉ trong nguồn ít lỗi | Precision của nguồn đó tăng, **coverage bias** tổng thể vẫn còn | Xác định target/frame và bảo đảm mọi nguồn được đại diện |
| Lấy 100 mỗi nguồn rồi tính `13/200` cho toàn hệ thống | Oversampling nguồn nhỏ làm tỷ lệ overall sai | Dùng `N_h/n_h` và thiết kế theo tầng |
| Dùng Wilson trên tổng mọi mẫu có trọng số | Giả định nhị thức không phù hợp | Phương sai/CI theo sampling design |
| Dùng `COUNT(*)` trên retry attempts thay cho payment | Phóng đại `N` và `n` | Khóa/grain và idempotency trước sampling |
| Chỉ lấy record đã parse thành công | Che lỗi ingestion và completeness | Manifest/raw frame, báo coverage |
| Mẫu `ORDER BY created_at LIMIT 200` | Dính thời gian/ordering, không phải SRS | Chọn theo cơ chế ngẫu nhiên được định nghĩa |
| Chỉ lấy một partition đêm rồi suy cả tháng | Seasonality/time selection bias | Kỳ/weekday/hour strata hoặc sampling windows |
| `TABLESAMPLE SYSTEM` rồi dùng CI iid | Tương quan do page/block | Chọn thiết kế phù hợp hoặc variance theo cụm |
| Chọn 10 file, lấy 100.000 dòng và coi n=100.000 độc lập | Underestimate SE do correlation trong file | Cluster/multistage variance, chọn thêm file |
| Một tầng `N_h>0, n_h=0` nhưng đặt rate=0 | Giấu phân khúc chưa đánh giá | `NOT_ESTIMABLE`/tăng quota |
| Xóa các dòng `REVIEW` khỏi mẫu số và báo PASS | Nonresponse bias có thể nghiêm trọng | Báo evaluation coverage, xử lý pending |
| Xem `0/100` đồng nghĩa upper bound 0 | Hiểu sai ước lượng lỗi hiếm | CI và detection probability |
| So tiền VND/EUR trong cùng phân phối số thô | Đổi cơ cấu tiền tệ thành drift giả | Cùng đơn vị, conversion snapshot có thẩm quyền |
| So baseline/current có schema khác mà không mapping | Concept/schema change bị coi là lỗi | Versioned schema/normalization + parity |
| Khung current dùng dữ liệu sau cutoff | Temporal leakage | `as_of`, nguồn/manifest history |
| Nhìn overall tăng nhưng không phân tích source mix | Bỏ hiệu ứng cơ cấu | Overall + within-source + standardized |
| PSI biến động ở bin có 1–2 mẫu | False alert do sparse bins | Kiểm bin, n tối thiểu, smoothing có version |
| Dùng ngưỡng PSI/KS không phụ thuộc n | Cảnh báo sai ở mẫu nhỏ/lớn | Đánh giá effect, CI, n và chi phí sai số |
| Thử hàng trăm metric mỗi giờ ở `p<0,05` | False alarms do multiple testing/optional stopping | Multiple-testing/sequential policy |
| Dùng seed giống nhau nhưng frame đã đổi | Thành viên mẫu có thể đổi | Cố định snapshot và lưu danh sách thành viên |
| Dùng MD5 sample hash như chứng cứ an ninh | Hash dự đoán được, không chống thao túng | Cơ chế chọn bảo mật khi có đối kháng |
| Ghi sample ID/PII vào log mọi người đọc được | Tăng bề mặt lộ dữ liệu | Evidence refs, phân quyền và retention |
| Sửa raw để tỷ lệ lỗi giảm | Mất bằng chứng, sai dữ liệu gốc | Remediation có version, audit và replay |

## 21. Bài tập thực hành

### 21.1. Bài toán A — tỷ lệ lỗi khi oversample nguồn rủi ro

Một kho có ba nguồn ở cùng snapshot, mỗi nguồn đã chốt danh sách record logic. Mẫu lấy SRS không hoàn lại **trong từng nguồn**, đủ outcome PASS/FAIL:

| Nguồn | `N_h` tổng thể | `n_h` mẫu | `k_h` lỗi được phát hiện |
| --- | ---: | ---: | ---: |
| A | 6.000 | 150 | 3 |
| B | 3.000 | 75 | 9 |
| C | 1.000 | 100 | 20 |
| **Tổng** | **10.000** | **325** | **32** |

**Câu hỏi:**

1. Tính tỷ lệ lỗi trong mẫu **không trọng số**.
2. Tính `W_A,W_B,W_C` và tỷ lệ lỗi từng nguồn.
3. Tính ước lượng **tỷ lệ lỗi tổng thể có trọng số**.
4. Cột `estimated_fail_total` bằng bao nhiêu? Có được gọi đó là số lỗi đã kiểm chứng?
5. Nếu tầng C chỉ chọn 1 record trong `N_C=1000`, bạn có đủ dữ kiện để ước lượng phương sai SRS của riêng tầng C không?
6. Nếu 5/100 mẫu C bị `EVALUATION_ERROR` do file hỏng, có thể bỏ 5 dòng khỏi mẫu và vẫn dùng `N_C/n_C` cũ để tuyên bố tỷ lệ C không thiên lệch không?

### 21.2. Bài toán B — lỗi hiếm và khoảng tin cậy

Một quy tắc kiểm tra lỗi định danh chỉ thấy **0 lỗi** trong một mẫu ngẫu nhiên gần iid `n=100`.

7. Tỷ lệ lỗi quan sát là bao nhiêu? Kết luận “không có lỗi trong tổng thể” có hợp lệ không?
8. Khoảng Wilson **hai phía 95%** có upper bound khoảng bao nhiêu? So với rule of three **một phía**.
9. Nếu lỗi hiếm xuất hiện với xác suất `p=0,001` độc lập, lấy 100 dòng có xác suất bắt được ≥1 lỗi là bao nhiêu?
10. Với cùng `p=0,001` và mục tiêu 95% phát hiện ít nhất một lỗi, cần bao nhiêu lần rút độc lập?
11. Nếu 10.000 dòng đều lấy từ **một file** nhưng lỗi chỉ có ở vài file khác, tại sao công thức nhị thức ở cấp dòng gây hiểu lầm?

### 21.3. Bài toán C — sample size và tổng thể hữu hạn

Một KPI quan tâm tỷ lệ lỗi trong tổng thể `N=1.000` record versions hữu hạn, dự kiến SRS không hoàn lại.

12. Nếu chưa biết `p`, muốn biên sai số khoảng ±5 điểm phần trăm với 95% confidence theo công thức gần đúng, `n_0` của tổng thể lớn là bao nhiêu?
13. Sau hiệu chỉnh tổng thể hữu hạn, số mẫu tham khảo khoảng bao nhiêu?
14. Khi nào không nên áp finite population correction?
15. Nếu chọn mẫu theo merchant và các dòng cùng merchant tương quan `\rho=0,1`, kích thước cụm `m=20`, design effect gần đúng bao nhiêu?
16. Với `n=1000` sampled rows và `DEFF≈2,9`, số dòng iid tương đương theo heuristic là bao nhiêu? Có thể coi đây là đáp án chính xác cho mọi thống kê không?

### 21.4. Bài toán D — so hai kỳ và composition drift

Hai kỳ có cùng rule và grain, nhưng cơ cấu nguồn thay đổi:

```text
Baseline:
  Source A: 80% volume, error rate 1%
  Source B: 20% volume, error rate 12%

Current:
  Source A: 50% volume, error rate 1%
  Source B: 50% volume, error rate 12%
```

17. Tính tỷ lệ lỗi overall ở hai kỳ. Vì sao overall tăng dù tỷ lệ lỗi của từng nguồn không đổi?
18. Nếu standardized về **cơ cấu 80% A/20% B** cho cả hai kỳ, tỷ lệ mỗi kỳ là bao nhiêu?
19. Có nên chỉ công bố standardized rate để che tỷ lệ overall mới cao hơn không?
20. Nếu baseline 50/1000 lỗi và current 70/1000 lỗi trong hai mẫu gần độc lập, tính chênh lệch và SE gần đúng. Có đủ bằng chứng khẳng định suy giảm theo khoảng xấp xỉ 95% không?
21. Nếu tăng mỗi kỳ từ 1.000 lên 100.000 mẫu và tỷ lệ vẫn 5% vs 7%, điều gì thay đổi về độ bất định? Điều gì **không tự thay đổi** về ý nghĩa kinh doanh?

### 21.5. Bài toán E — chọn mẫu và giám sát

22. Viết SQL PostgreSQL chọn 100 record versions mỗi nguồn với thứ tự ổn định từ `md5(salt|snapshot|source|record_id)` và tính `N_h/n_h`.
23. Thiết kế kiểm tra phát hiện **nguồn B kỳ vọng 2.000 dòng nhưng frame chứa 0 dòng B**.
24. Nếu `dq_sampling_membership` đã lưu 200 record IDs, sau backfill thêm 50 record vào frame, có nên chọn lại mẫu và ghi cùng `sampling_design_id` không?
25. Một baseline có 1.000 dòng và current chỉ 20 dòng. PSI cao có đủ để khẳng định drift có ý nghĩa không? Cần thêm gì?
26. Một dashboard giám sát 100 trường mỗi giờ ở ngưỡng p-value 0,05. Trong điều kiện các null hypotheses đúng và các kiểm định hợp lệ, số false alarms kỳ vọng trong một lượt kiểm thử là bao nhiêu?
27. Một mẫu có 200 dòng, 9 FAIL và 10 `REVIEW/EVALUATION_ERROR`, 181 PASS. Có thể báo ngay tỷ lệ lỗi toàn mẫu bằng `9/200` như một kết quả hoàn chỉnh không? Điều gì chưa biết?
28. Thiết kế evidence JSON cho một chỉ số drift có `frame_snapshot_id`, `sampling_design_id`, `rule_version`, `n_h/N_h`, phương pháp uncertainty, cutoff, sample IDs/evidence refs và publication state.
29. Nêu hai trường hợp **không nên lấy mẫu thay cho kiểm toàn bộ**, và vì sao.
30. Tạo bộ kiểm thử đối chiếu SQL–Java cho mẫu phân tầng có tầng rỗng, tầng toàn kiểm, missing outcomes, out-of-order retries, sample salt khác và rule phiên bản mới.

### 21.6. Đáp án định hướng

**Bài toán A (câu 1–6):**

- `\hat p_{\mathrm{sample}}=32/325≈9,85%`.
- Trọng số dân số `W_A=0,6`, `W_B=0,3`, `W_C=0,1`.
- Tỷ lệ lỗi từng nguồn: A `3/150=2%`; B `9/75=12%`; C `20/100=20%`.
- Ước lượng theo tầng:

\[
\hat p_{\mathrm{st}}
=0,6\times0,02+0,3\times0,12+0,1\times0,20
=0,068=6,8\%.
\]

- Số lỗi ước lượng `10.000×0,068=680`. **Chỉ 32 lỗi trong mẫu được quan sát trực tiếp**; 680 là phép suy từ mẫu với giả định thiết kế, không phải 680 bằng chứng lỗi riêng.
- Một tầng không full census mà `n_h=1` không đủ để ước lượng phương sai mẫu tầng bằng công thức `s_h^2/(n_h)` đã học. Cần thêm mẫu hoặc phương pháp giả định riêng.
- Nếu 5 mẫu C chưa đánh giá, cần xử lý nonresponse/độ bao phủ, không đổi `n_h` hoặc loại 5 dòng rồi tuyên bố ước lượng vẫn không thiên lệch. Trọng số `N_C/100` không giải quyết **thiên lệch nếu file lỗi gắn với xác suất FAIL**.

**Bài toán B (câu 7–11):**

- `0/100=0%` là tỷ lệ quan sát, **không** chứng minh tổng thể không có lỗi.
- Upper Wilson **hai phía 95%** xấp xỉ `3,7%`, trong khi giới hạn trên một phía theo rule of three xấp xỉ `3%`. Phải ghi loại interval.
- Xác suất phát hiện ít nhất một lỗi:

\[
1-(1-0,001)^{100}\approx9,52\%.
\]

- Cỡ mẫu tối thiểu cho detection ≥95% dưới mô hình iid là khoảng **2.995**.
- Khi lỗi tập trung ở vài file, các mẫu trong cùng file **có tương quan** và cơ hội chọn file bị lỗi quan trọng hơn số dòng; phải chọn nhiều file/ước lượng theo thiết kế cụm.

**Bài toán C (câu 12–16):**

- `n_0≈385` với `p=0,5`, `z=1,96` và `e=0,05`.
- Với `N=1.000`, finite correction cho `n≈279` khi làm tròn lên.
- Không áp FPC cho dữ liệu streaming không có frame hữu hạn, lấy có hoàn lại, hoặc không đủ thông tin về `N`.
- `DEFF≈1+(20-1)×0,1=2,9`. `n_\mathrm{eff}≈1000/2,9≈345` theo heuristic; không phải kết quả chính xác cho thiết kế nhiều giai đoạn/cluster size không đều.

**Bài toán D (câu 17–21):**

- Overall baseline `0,8×1%+0,2×12%=3,2%`.
- Overall current `0,5×1%+0,5×12%=6,5%`.
- Standardized theo baseline mix giữ nguyên `3,2%` cho cả hai kỳ vì tỷ lệ từng nguồn không đổi. Điều này giúp **giải thích composition drift**, không loại bỏ việc tỷ lệ lỗi mà người dùng thực sự gặp trong kỳ current đã tăng.
- Chênh lệch `7%-5%=+2` điểm %. Với hai mẫu gần độc lập `n=1000`, `SE≈1,06` điểm %, halfwidth 95% ≈`2,08` điểm %, nên khoảng xấp xỉ có thể chứa 0.
- Với `n=100.000` mỗi kỳ, `SE≈0,106` điểm % và halfwidth ≈`0,208` điểm %, kết luận thống kê rõ hơn **nếu** các giả định sampling còn đúng. Mức thay đổi thực tế vẫn là **+2 điểm %**.

**Bài toán E (câu 22–30):**

- Mục 14 cung cấp truy vấn mẫu có thứ hạng hash cố định và trọng số `N_h/n_h`. Cần **lưu membership**, không chỉ lưu seed.
- Khi thiếu nguồn B trong frame, đối soát `dq_frame_manifest` phải trả `FRAME_COUNT_MISMATCH` và **chặn kết luận overall đủ coverage**.
- Backfill thay đổi frame; giữ mẫu và snapshot cũ cho audit, nếu cần thiết kế run mới thì tạo `frame_snapshot_id/sampling_design_version` mới, không ghi đè.
- PSI cao trên current `n=20` có thể do bin thưa/sample noise; cần xem cohort, uncertainty, lịch sử, phương pháp variance, ngưỡng tác động.
- Với 100 kiểm định ở `\alpha=0,05`, số false positives kỳ vọng khoảng **5 trong mỗi lượt** nếu điều kiện các kiểm định hợp lệ và nulls đều đúng; xử lý multiple testing/continuous monitoring.
- Với mẫu 200 có 9 FAIL, 181 PASS và 10 chưa xác minh, `9/200` chỉ là tỷ lệ FAIL **đã xác minh trên mọi dòng được chọn**, **chưa phải tỷ lệ lỗi đầy đủ của mẫu**. Trong trường hợp đơn giản không trọng số, tỷ lệ lỗi toàn mẫu có thể ở khoảng **9/200=4,5% tới 19/200=9,5%** tùy 10 dòng chưa biết; đây chỉ là **bound logic trên mẫu đã chọn**, không phải confidence interval cho tổng thể.
- Evidence cần ghi đủ `snapshot/manifest/sampling frame/rule/baseline/as-of`, `N_h/n_h` và member refs, outcome coverage, interval method, version và owner. Với dữ liệu nhạy cảm, lưu member refs ở vùng hạn chế quyền.
- Không dùng sampling như một cách thay thế kiểm toàn bộ khi một loại lỗi nghiêm trọng có hậu quả không chấp nhận được hoặc khi yêu cầu đối soát/tuân thủ bắt buộc kiểm đủ tất cả các giao dịch.
- Test SQL–Java phải so membership và các thành phần `N_h,n_h,k_h,w_h`, point estimate, variance, NULL/REVIEW và cơ chế retry/version; khi có frame hoặc policy mới thì test history/replay thay vì so dữ liệu “hiện tại” với kết quả cũ.

## 22. Checklist trước khi công bố chỉ số phân bố và drift dựa trên mẫu

- [ ] Định nghĩa **target population, frame, grain, thời kỳ, tenant/source, eligibility và as-of**.
- [ ] Kiểm tra khung mẫu với expected manifest, kể cả dữ liệu chưa parse, đến muộn hoặc thiếu nguồn.
- [ ] Xác định **sampling unit** có đúng **analysis unit** không; tránh đếm retry/duplicate thành quan sát độc lập.
- [ ] Chọn **SRS, stratified, cluster, time-window** hay mẫu chẩn đoán theo mục tiêu; không dùng mẫu chủ đích để suy tỷ lệ tổng thể trực tiếp.
- [ ] Công bố **`N, n, N_h, n_h`** và xác suất chọn/trọng số cho mỗi tầng.
- [ ] Giữ sample membership, seed/salt reference, frame snapshot và algorithm version để replay.
- [ ] Đặt quota tối thiểu cho cohort nhỏ trọng yếu; nếu `n_h=0`, báo `NOT_ESTIMABLE`.
- [ ] Tách PASS/FAIL/REVIEW/ERROR/MISSING_INPUT và công bố evaluation coverage.
- [ ] Không tự biến các record chưa đánh giá thành PASS hoặc bỏ khỏi mẫu số mà không nói rõ.
- [ ] Dùng khoảng tin cậy/variance **phù hợp sampling design**; Wilson chỉ cho tỷ lệ nhị phân với giả định phù hợp.
- [ ] Với lỗi hiếm, tính cơ hội **không thấy lỗi** ngay khi prevalence giả định khác 0.
- [ ] Chú ý finite population correction nếu sampling không hoàn lại từ frame hữu hạn.
- [ ] Xét cluster correlation, design effect, weighting và effective n; không lấy n danh nghĩa làm mọi đơn vị độc lập.
- [ ] Khi so baseline/current, giữ **cùng rule/schema/normalization/grain/cohort** hoặc ghi rõ mapping đã được duyệt.
- [ ] Công bố **overall**, **within-stratum**, và **standardized** khi có composition drift.
- [ ] Tính cả **effect size và uncertainty**, không chỉ p-value/PSI/KS.
- [ ] Với PSI/JSD, dùng cùng domain/bin và xử lý zero/sparse bins có version.
- [ ] Xử lý multiple testing, sequential monitoring và seasonality để tránh alert storm.
- [ ] Giữ baseline window, source snapshot, `training_data_as_of` và evaluation cutoff để tránh temporal leakage.
- [ ] Cảnh báo theo severity/impact/data product; không diễn giải một tín hiệu thống kê là bằng chứng tự động về lỗi nghiệp vụ.
- [ ] Không dùng hash sampling như chứng cứ an ninh hoặc giải pháp ẩn danh; bảo vệ PII trong membership/evidence.
- [ ] Có owner, review, remediation và khả năng chạy lại bằng run/version mới, **không ghi đè raw hay kết quả lịch sử**.
- [ ] Test cùng fixture SQL–Java, bao gồm tier nhỏ, zero errors, cluster correlation, missing outcomes, replay và policy changes.

## Ghi nhớ

**Cỡ mẫu quyết định độ bất định do chọn mẫu; cách lấy mẫu quyết định liệu kết quả có đại diện cho tổng thể muốn đo hay không.** Mẫu lớn hơn thường giúp thu hẹp sai số ngẫu nhiên dưới giả định phù hợp, nhưng **không sửa được nguồn bị bỏ qua, lỗi đo lường, nonresponse có chọn lọc hay các quan sát phụ thuộc trong cùng file/merchant**. Khi phát hiện phân bố biến động, phải hỏi liệu biến động đến từ **thực tế dữ liệu, thay đổi cơ cấu nguồn hay sai số do thiết kế mẫu**. Trong **DATA_QUALITY**, PostgreSQL và Java giúp chọn mẫu có thể tái hiện, tính tỷ lệ và đo bất định; còn **grain, manifest, trọng số, source cutoff, versioned rules, cohort comparability và bằng chứng kiểm toán** quyết định độ tin cậy của kết luận về chất lượng dữ liệu và drift.




