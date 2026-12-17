# Random sampling, stratified sampling và cluster sampling

Trong **DATA_ANALYTICS**, muốn chuyển câu hỏi “Bao nhiêu phần trăm tin cho thuê được phản hồi trong 24 giờ?” thành một kết luận đáng tin, người phân tích cần biết **ai có cơ hội được chọn vào mẫu**, **đơn vị nào được chọn** và **mỗi quan sát đại diện cho bao nhiêu đơn vị trong tổng thể**. Một tập dữ liệu có hàng nghìn dòng vẫn có thể thiên lệch nếu được thu thập bằng cách thuận tiện; ngược lại, một mẫu có thiết kế xác suất rõ ràng giúp lượng hóa sai số lấy mẫu và hỗ trợ kiểm định giả thuyết, phân khúc hoặc dự báo bằng Python/R.

Bài thuộc chương **Xác suất và lấy mẫu** này giới thiệu và đối chiếu ba phương pháp: **simple random sampling** (lấy mẫu ngẫu nhiên đơn giản), **stratified random sampling** (lấy mẫu ngẫu nhiên phân tầng) và **cluster sampling** (lấy mẫu cụm). Trọng tâm không chỉ là cách gọi hàm `sample()` mà còn là **khung mẫu, xác suất được chọn, trọng số, phương sai, sai lệch chọn mẫu và điều kiện suy rộng**.

Toàn bộ ví dụ là **một nền tảng cho thuê giả định**, với 24 tin được ghi nhận đủ điều kiện trong một kỳ quan sát. Các mã tin, tòa nhà, loại tin và kết quả phản hồi đều được đặt để học tập, **không phải dữ liệu nội bộ hay kết quả đo thực tế**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tổng thể mục tiêu**, **khung mẫu**, **đơn vị chọn mẫu**, **đơn vị quan sát**, **biến kết quả** và **tham số cần ước lượng**.
2. Giải thích và thực hiện ba thiết kế: **SRS không hoàn lại**, **lấy mẫu phân tầng**, **lấy mẫu cụm một giai đoạn**.
3. Chọn thiết kế phù hợp theo mục tiêu đo lường, cấu trúc dữ liệu, chi phí và nhu cầu báo cáo phân nhóm.
4. Tính **xác suất đưa vào mẫu** (`inclusion probability`), trọng số nghịch xác suất và ước lượng tỷ lệ cho từng thiết kế.
5. Phân biệt **phân tầng** với **lấy mẫu cụm**: phân tầng thường lấy đơn vị từ **mọi tầng**, lấy mẫu cụm thường chọn **một phần cụm** rồi quan sát các đơn vị trong cụm được chọn.
6. Nhận biết tác động của **độ giống nhau trong cụm**, hiệu chỉnh tổng thể hữu hạn, kích thước mẫu và thiết kế nhiều giai đoạn đối với độ bất định.
7. Dùng Python/pandas/NumPy và R để rút mẫu có thể tái lập, tính trọng số và đối soát khóa.
8. Viết kết luận đúng phạm vi suy rộng, không nhầm **ngẫu nhiên chọn quan sát** với **ngẫu nhiên phân nhóm thử nghiệm**.

## 2. Chốt câu hỏi, tổng thể và grain trước khi rút mẫu

Câu hỏi ví dụ:

> “Trong tập **24 tin cho thuê đủ điều kiện** của kỳ minh họa, tỷ lệ tin có phản hồi hợp lệ trong vòng 24 giờ kể từ yêu cầu liên hệ đầu tiên là bao nhiêu?”

Quy ước nghiệp vụ:

| Thành phần | Định nghĩa trong bài |
| --- | --- |
| **Tổng thể hữu hạn mục tiêu** | Đúng **24 tin** đủ điều kiện, đã xác minh tại thời điểm chốt ví dụ |
| **Đơn vị chọn mẫu** | Một tin cho thuê, khóa `listing_id` |
| **Đơn vị quan sát** | Một tin, có một kết quả `replied_24h` duy nhất sau khi theo dõi đủ 24 giờ |
| **Biến kết quả** | `replied_24h = 1` nếu yêu cầu liên hệ hợp lệ đầu tiên được phản hồi trong 24 giờ; ngược lại bằng `0` khi cửa sổ theo dõi đã hoàn tất |
| **Tầng (`stratum`)** | `listing_type`: `studio` hoặc `apartment` |
| **Cụm (`cluster`)** | `building_id`: sáu tòa nhà `B01`–`B06` |
| **Tham số cần ước lượng** | Tỷ lệ thực trong 24 tin: `P = T/N`, với `T` là số tin được phản hồi |
| **Cửa sổ và dữ liệu** | Cùng một kỳ minh họa, đã chốt dữ liệu và biết đủ kết quả sau 24 giờ |

Đây là **tỷ lệ tin** được phản hồi, không phải tỷ lệ **người dùng**, **yêu cầu liên hệ**, **phiên truy cập** hay **tòa nhà** được phản hồi. Nếu một tin có nhiều yêu cầu liên hệ, phải tạo kết quả ở grain **một tin** theo quy tắc đã chốt trước khi rút mẫu; không lấy bảng sự kiện nhiều dòng/tin rồi gọi mỗi dòng là một đơn vị ngẫu nhiên.

### 2.1. Những khái niệm không được đánh đồng

- **Tổng thể mục tiêu (*target population*):** tất cả đơn vị mà câu hỏi muốn suy rộng đến.
- **Khung mẫu (*sampling frame*):** danh sách/nguồn có thể dùng để rút mẫu, với khóa và thông tin đủ để tiếp cận đơn vị. Khung mẫu có thể thiếu một phần tổng thể hoặc chứa đơn vị không hợp lệ.
- **Đơn vị chọn mẫu (*sampling unit*):** đối tượng được chọn ngẫu nhiên ở một giai đoạn; có thể là **tin** hoặc **tòa nhà**.
- **Đơn vị phân tích (*analysis unit*):** đối tượng dùng để tính chỉ số cuối, trong bài là **tin**.
- **Tham số tổng thể:** `P` của **toàn bộ 24 tin**, cố định nhưng trong tình huống thật thường chưa biết vì chưa quan sát hết.
- **Thống kê mẫu:** `\hat P` tính từ những đơn vị được chọn, thay đổi từ mẫu này sang mẫu khác.

**Lấy mẫu ngẫu nhiên không tự làm khung mẫu đầy đủ.** Nếu dữ liệu chỉ có các tin của nhà cung cấp lớn, việc rút rất ngẫu nhiên trong danh sách đó vẫn không đại diện cho các tin của nhà cung cấp nhỏ bị bỏ sót.

## 3. Dữ liệu minh họa: 24 tin, sáu tòa nhà, hai loại tin

Để dễ kiểm tra bằng tay, mỗi tòa nhà có **4 tin**. Mã tin `L01`–`L24` là khóa duy nhất. `1` nghĩa là được phản hồi đúng hạn, `0` là không phản hồi đúng hạn sau khi đã quan sát đủ 24 giờ.

| building_id | listing_type | listing_id | `replied_24h` theo thứ tự mã | Số phản hồi / số tin |
| --- | --- | --- | --- | --- |
| B01 | studio | L01, L02, L03, L04 | 1, 1, 1, 0 | **3/4** |
| B02 | studio | L05, L06, L07, L08 | 1, 0, 0, 0 | **1/4** |
| B03 | studio | L09, L10, L11, L12 | 0, 0, 0, 0 | **0/4** |
| B04 | apartment | L13, L14, L15, L16 | 1, 1, 1, 1 | **4/4** |
| B05 | apartment | L17, L18, L19, L20 | 1, 1, 0, 0 | **2/4** |
| B06 | apartment | L21, L22, L23, L24 | 1, 1, 1, 0 | **3/4** |
| **Tổng** | | **24 tin** | | **13/24** |

**Toàn bộ tổng thể giả định** có:

- **12 tin studio**, **4** phản hồi → `4/12 = 33,33%`.
- **12 tin apartment**, **9** phản hồi → `9/12 = 75%`.
- **24 tin**, **13** phản hồi → `13/24 ≈ 54,17%`.

Đây là **đáp án thực của tổng thể đồ chơi**, được tiết lộ để người học kiểm tra các phương pháp. Trong dự án thật, ta thường không biết `13/24` trước khi lấy mẫu; nếu đã có toàn bộ dữ liệu kết quả tin cậy, nên mô tả toàn bộ tổng thể thay vì rút mẫu vô ích.

Mô hình ví dụ có các tòa nhà khá khác nhau về kết quả: `B03` có 0%, `B04` có 100%. Sự tương đồng trong từng tòa nhà sẽ giúp làm rõ **rủi ro độ lệch ngẫu nhiên cao khi chỉ chọn vài cụm**. Trong mẫu minh họa, mỗi tòa nhà chỉ chứa một loại tin; vì thế **loại tin và cấu trúc tòa nhà có liên quan**, chưa thể tách nguyên nhân khác biệt chỉ từ số liệu mô tả.

## 4. Ba thiết kế lấy mẫu nhìn từ cùng một câu hỏi

~~~mermaid
flowchart TD
  P["Tổng thể: 24 tin / 6 tòa nhà / 2 loại"] --> S["SRS: chọn 8 tin trong 24"]
  P --> T["Phân tầng: tách studio và apartment"]
  P --> C["Lấy mẫu cụm: chọn tòa nhà"]
  T --> T1["Rút 4 studio + 4 apartment"]
  C --> C1["Rút 2 trong 6 tòa nhà"]
  C1 --> C2["Khảo sát cả 4 tin mỗi tòa được chọn"]
  S --> E["Ước lượng tỷ lệ tin phản hồi"]
  T1 --> E
  C2 --> E
~~~

| Thiết kế | **Chọn ngẫu nhiên thứ gì?** | Đơn vị cuối đo kết quả | Độ phủ trong một lần rút |
| --- | --- | --- | --- |
| **Simple random sampling (SRS)** | Chọn **8 tin** trực tiếp từ 24 tin | Tin | Không đảm bảo mọi loại tin/tòa nhà xuất hiện |
| **Stratified sampling** | Trong **mỗi loại tin**, chọn ngẫu nhiên số tin đã phân bổ | Tin | Có tin từ **cả hai tầng** |
| **Cluster sampling một giai đoạn** | Chọn **2 tòa nhà**, sau đó lấy **toàn bộ 4 tin/tòa** | Tin | Chỉ quan sát tin của **hai tòa được chọn** |

Cùng có **8 tin trong mẫu** không có nghĩa ba thiết kế có cùng độ chính xác hoặc cùng cách tính trọng số. Điều quyết định là **cơ chế chọn mẫu**, xác suất bao gồm và mối tương quan giữa các đơn vị.

## 5. Simple random sampling: chọn tin trực tiếp, xác suất bằng nhau

### 5.1. Nguyên tắc rút mẫu ngẫu nhiên đơn giản không hoàn lại

Với **SRS without replacement (SRSWOR)**, từ `N=24` tin ta rút `n=8` tin, và **mọi tập con gồm 8 tin đều có cùng cơ hội** được chọn. Một tin không được rút hai lần. Xác suất một tin bất kỳ được chọn là:

\[
\pi_i=\frac{n}{N}=\frac{8}{24}=\frac13.
\]

**Trọng số thiết kế** (nghịch xác suất được chọn):

\[
w_i=\frac1{\pi_i}=\frac{N}{n}=3.
\]

Một quan sát trong mẫu đại diện khoảng **ba tin trong tổng thể** theo thiết kế. Đây là trọng số để ước lượng, **không** có nghĩa ta biết chính xác hai tin không quan sát có kết quả giống nó.

### 5.2. Một mẫu SRS có thể rút được

Giả sử một lần chọn ngẫu nhiên hợp lệ đã tạo tập:

`{L01, L04, L06, L10, L13, L16, L19, L22}`.

| listing_id | replied_24h |
| --- | ---: |
| L01 | 1 |
| L04 | 0 |
| L06 | 0 |
| L10 | 0 |
| L13 | 1 |
| L16 | 1 |
| L19 | 0 |
| L22 | 1 |
| **Tổng** | **4/8** |

Tỷ lệ mẫu:

\[
\hat P_{\mathrm{SRS}}
=\frac{\sum_{i\in s}y_i}{n}
=\frac48=50\%.
\]

Ước lượng tổng số tin phản hồi theo **Horvitz–Thompson**:

\[
\hat T_{\mathrm{HT}}
=\sum_{i\in s}\frac{y_i}{\pi_i}
=3\times4=12\ \text{tin}.
\]

Với `N=24` đã biết, `\hat P_{\mathrm{HT}}=\hat T_{\mathrm{HT}}/24=50\%`. Giá trị tổng thể minh họa là `13/24≈54,17%`; **mẫu 50% không phải lỗi**. Chênh lệch là điều bình thường khi chỉ quan sát một phần tổng thể.

Danh sách trên là **một mẫu có thể xảy ra**, dùng để tính tay. Code rút mẫu bằng seed ở phần sau **không bắt buộc chọn đúng danh sách này**; chỉ thiết kế và phương pháp tính là giống nhau.

### 5.3. Ưu điểm và hạn chế

**Ưu điểm:** dễ mô tả, mỗi tin có xác suất bằng nhau, tính trung bình/tỷ lệ và phương sai khá trực tiếp khi có khung mẫu đầy đủ.

**Hạn chế:** cần danh sách toàn bộ tin đủ điều kiện; nếu nhóm hiếm chiếm tỷ trọng nhỏ, SRS có thể chọn quá ít hoặc không chọn được tin nhóm đó. Nếu muốn so riêng studio/apartment hoặc các thị trường nhỏ, mẫu SRS tổng thể có thể không đủ cho từng nhóm.

Lấy “8 tin đầu tiên theo ID” hay “8 tin có nhiều lượt xem nhất” **không phải SRS**. Dùng seed cũng **không biến một cách chọn có thiên lệch thành ngẫu nhiên**.

## 6. Stratified sampling: chọn ngẫu nhiên trong mỗi tầng

### 6.1. Xây tầng theo biến đã biết từ trước khi rút mẫu

Với **stratified random sampling**, trước tiên chia tổng thể thành các **tầng loại trừ nhau và bao phủ tất cả đơn vị**; sau đó rút mẫu ngẫu nhiên độc lập trong từng tầng. Trong ví dụ:

- Tầng `studio`: `N_1=12` tin.
- Tầng `apartment`: `N_2=12` tin.
- Tổng `N_1+N_2=24` và không tin nào ở cả hai tầng.

**Tầng phải được xác định bằng thông tin sẵn có trong khung mẫu trước khi nhìn kết quả phản hồi.** Không phân tầng bằng `replied_24h` nếu kết quả đó là thứ đang cần đo và chỉ biết sau khảo sát.

Đặt `W_h=N_h/N` là tỷ trọng tổng thể của tầng `h`. Trong ví dụ:

\[
W_{\mathrm{studio}}=W_{\mathrm{apartment}}=\frac{12}{24}=0{,}5.
\]

Sau khi tính tỷ lệ mẫu `\hat P_h` của từng tầng, ước lượng tỷ lệ tổng:

\[
\hat P_{\mathrm{st}}=\sum_h W_h\hat P_h.
\]

Đây là **trung bình có trọng số theo kích thước tổng thể**, không tự động là trung bình giản đơn các tỷ lệ tầng khi tầng có quy mô khác nhau.

### 6.2. Phân bổ tỷ lệ với kích thước tầng (*proportional allocation*)

Nếu tổng mẫu có `n=8`, vì hai tầng cùng chiếm 50% tổng thể, ta chọn `n_1=4` studio và `n_2=4` apartment bằng SRS độc lập trong từng tầng.

Ví dụ một lần rút **có thể xảy ra**:

| Tầng | Các mã được chọn | Số thành công / n | Tỷ lệ tầng |
| --- | --- | --- | ---: |
| studio | L01, L04, L05, L09 | **2/4** | **50%** |
| apartment | L13, L16, L18, L20 | **3/4** | **75%** |

Ước lượng theo trọng số:

\[
\hat P_{\mathrm{st,prop}}
=0{,}5\times0{,}50+0{,}5\times0{,}75
=0{,}625=62{,}5\%.
\]

Ở đây, xác suất của mỗi tin là `4/12=1/3`, trọng số `3`, nên tỷ lệ mẫu gộp `5/8=62,5%` **tình cờ cũng chính là ước lượng có trọng số**. Với phân bổ **thực sự tỷ lệ**, hai phép tính trùng nhau nếu số lượng các tầng được phân bổ đúng theo tỷ trọng.

Điểm mạnh là **đảm bảo có tin từ hai tầng**, rất hữu ích khi doanh nghiệp muốn theo dõi từng loại bất động sản chứ không chỉ tỷ lệ toàn thị trường.

### 6.3. Phân bổ không tỷ lệ (*disproportionate allocation*)

Giả sử cần tăng quan sát apartment để kiểm tra quy trình loại tin này, nên rút:

- **2 studio** trong 12 tin.
- **6 apartment** trong 12 tin.

Một mẫu khác, **độc lập với ví dụ phân bổ tỷ lệ**:

| Tầng | Các mã được chọn | Thành công / n | `\pi_h=n_h/N_h` | `w_h=1/\pi_h` |
| --- | --- | --- | ---: | ---: |
| studio | L01, L06 | 1/2 = **50%** | 2/12 = 1/6 | **6** |
| apartment | L13, L14, L15, L17, L20, L24 | 4/6 = **66,67%** | 6/12 = 1/2 | **2** |

**Tỷ lệ thô của 8 dòng mẫu**:

\[
\frac{1+4}{2+6}=\frac58=62{,}5\%.
\]

**Tỷ lệ đúng với thiết kế khi suy rộng về 24 tin**:

\[
\hat P_{\mathrm{st,disprop}}
=\frac{12}{24}\frac12+\frac{12}{24}\frac46
=\frac7{12}\approx58{,}33\%.
\]

Có thể kiểm bằng tổng có trọng số:

\[
\hat T_{\mathrm{HT}}=6\times1+2\times4=14,
\quad
\hat P_{\mathrm{st,disprop}}=\frac{14}{24}\approx58{,}33\%.
\]

**Vì sao không dùng 62,5%?** Trong mẫu, apartment chiếm **6/8 = 75%**, nhưng trong tổng thể chỉ chiếm **12/24 = 50%**. Không áp trọng số sẽ biến phân bổ mẫu có chủ đích thành cơ cấu tổng thể giả.

**Không được cộng các ví dụ lấy mẫu ở mục 5, 6.2 và 6.3 như ba nguồn độc lập.** Chúng là ba tình huống minh họa **riêng** trên cùng tổng thể; có thể có những tin trùng nhau giữa các ví dụ.

### 6.4. Khi nào chọn phân tầng?

Phân tầng phù hợp khi:

- Cần **ước lượng riêng** cho loại bất động sản, thị trường, hạng người bán hoặc một nhóm ít gặp.
- Có biến phân tầng đáng tin, biết **`N_h` trước khi rút** và có khung mẫu đủ cho từng tầng.
- Kết quả kỳ vọng **khác nhau giữa các tầng**; mỗi tầng khá đồng nhất ở nội bộ có thể cải thiện độ chính xác của ước lượng tổng.
- Muốn **oversample nhóm nhỏ** để có đủ số quan sát cho kiểm định/kiểm tra, rồi điều chỉnh trọng số khi suy rộng.

**Phân tầng không đảm bảo luôn làm giảm phương sai ở mọi cấu hình mẫu.** Hiệu quả phụ thuộc mức khác biệt giữa tầng, phân bổ `n_h`, phương sai trong mỗi tầng và chi phí. Với `n_h` rất nhỏ, ước lượng phương sai mỗi tầng cũng có thể không ổn định.

## 7. Cluster sampling: chọn tòa nhà trước, quan sát tin sau

### 7.1. Thiết kế lấy mẫu cụm một giai đoạn

Với **one-stage cluster sampling**, đơn vị được rút ngẫu nhiên ở bước đầu là **cụm**, trong ví dụ là tòa nhà. Có **`G=6` tòa**, rút **`g=2` tòa** bằng SRS không hoàn lại, sau đó quan sát **toàn bộ bốn tin** của hai tòa được chọn.

Vì mỗi cụm có bốn tin, mẫu gồm `2×4=8` tin. Một ví dụ có thể rút là:

| Tòa được chọn | Các tin trong tòa | Phản hồi | Tỷ lệ trong tòa |
| --- | --- | --- | ---: |
| **B02** | L05–L08 | **1/4** | **25%** |
| **B04** | L13–L16 | **4/4** | **100%** |
| **Gộp hai tòa** | **8 tin** | **5/8** | **62,5%** |

Với **cụm bằng nhau và chọn tòa SRS**, xác suất mỗi tòa được chọn là `g/G=2/6=1/3`. Mọi tin trong tòa được chọn đều được quan sát, nên xác suất một tin bất kỳ lọt vào mẫu là `1/3`, trọng số **3**.

\[
\hat T_{\mathrm{HT}}
=\frac{G}{g}\sum_{c\in s}t_c
=\frac62(1+4)=15\ \text{tin},
\quad
\hat P_{\mathrm{cl}}=\frac{15}{24}=62{,}5\%.
\]

Trong ví dụ **các tòa có cùng bốn tin**, có thể dùng trực tiếp `5/8`. Nếu số tin mỗi tòa khác nhau, **không** mặc định trung bình đơn giản tỷ lệ tòa là tỷ lệ tin của tổng thể.

### 7.2. Lấy mẫu cụm khác phân tầng ở đâu?

- **Phân tầng:** chia 24 tin thành hai tầng `studio` và `apartment`, sau đó **rút tin từ cả hai tầng**.
- **Lấy mẫu cụm:** chia 24 tin thành sáu tòa, sau đó **chỉ rút hai tòa** và lấy **toàn bộ tin trong hai tòa được rút**.

Trong phân tầng, việc lấy quan sát từ **mọi tầng** giúp đảm bảo đại diện các nhóm định nghĩa trước. Trong lấy mẫu cụm, các cụm không được chọn **không được quan sát trực tiếp**; kết luận phụ thuộc việc các cụm chọn ngẫu nhiên có đại diện được sự khác biệt giữa tòa hay không.

Với ví dụ, B02 chỉ có 25% phản hồi, B04 đạt 100%. Nếu lựa chọn tình cờ trúng B03 và B04, kết quả cũng khác. **Không nên coi 8 tin của hai tòa là 8 quan sát độc lập theo SRS** khi tính sai số chuẩn.

### 7.3. Vì sao lấy mẫu cụm có thể tiết kiệm chi phí nhưng giảm hiệu quả thống kê?

Nếu thu thập kết quả thủ công đòi hỏi truy cập/đối soát với ban quản lý từng tòa, chọn **hai tòa** thay vì liên hệ ngẫu nhiên **tám tòa khác nhau** có thể giảm chi phí đi lại và phối hợp. Đổi lại, các tin cùng tòa có thể **giống nhau** về quy trình phản hồi, người quản lý và hệ thống nhận tin, nên mang ít thông tin độc lập hơn 8 tin trải rộng toàn bộ khung mẫu.

Với mục tiêu giảm phương sai, thường muốn các cụm được chọn **nhiều và đa dạng**, trong khi thành viên trong cụm không quá giống nhau. Với chi phí cố định, một phương án có thể lấy **nhiều cụm, ít tin mỗi cụm** thay vì ít cụm và tất cả tin; đó là lấy mẫu **hai giai đoạn**.

## 8. Cluster sampling hai giai đoạn và cụm không cùng cỡ

**Two-stage cluster sampling** gồm:

1. Chọn cụm (ví dụ tòa nhà) bằng cơ chế xác suất được ghi nhận.
2. Trong các cụm được chọn, tiếp tục rút **một phần tin** từ danh sách tin của mỗi tòa.

Nếu chọn `g` tòa trong tổng `G` tòa bằng SRS, rồi chọn `k_c` tin trong `M_c` tin của tòa `c` bằng SRS, thì trong thiết kế cân đối đơn giản:

\[
\pi_i=\underbrace{\frac{g}{G}}_{\text{xác suất chọn tòa}}
\times
\underbrace{\frac{k_c}{M_c}}_{\text{xác suất chọn tin nếu tòa được chọn}},
\quad
w_i=\frac1{\pi_i}.
\]

Đây là xác suất **bao gồm biên** của một tin khi cơ chế giai đoạn hai được xác định như trên; phải dùng đúng xác suất thực tế khi có rút khác tỷ lệ hoặc thiết kế phức tạp. Ví dụ nếu rút 2/6 tòa và 2/4 tin ở mỗi tòa được chọn, `\pi_i=(2/6)(2/4)=1/6`, `w_i=6`. Mẫu cuối có 4 tin trong tình huống đó, không phải 8.

### 8.1. Cụm có kích thước khác nhau

Giả sử tòa A có 50 tin, tòa B có 5 tin. Nếu chọn mỗi tòa với xác suất như nhau rồi lấy **toàn bộ tin**, số tin trong mẫu là ngẫu nhiên theo tòa được chọn. Khi ước lượng **tổng** với xác suất cụm đã biết, có thể dùng:

\[
\hat T_{\mathrm{HT}}
=\sum_{c\in s}\frac{t_c}{\pi_c},
\]

với `t_c` là **tổng phản hồi** trong cụm và `\pi_c` là xác suất đưa cụm vào mẫu. Nếu tổng số tin `N` biết và được xác minh, `\hat P=\hat T_{\mathrm{HT}}/N` là ước lượng tỷ lệ theo tổng. Không áp dụng máy móc `\operatorname{mean}(\text{tỷ lệ từng tòa})` nếu mục tiêu là **tỷ lệ tin**; đó là đại lượng khác (“tòa trung bình”).

Nếu `N` chưa biết và phải ước lượng cả tử số, mẫu số, tỷ lệ có thể là **ratio estimator** `\hat T_y/\hat T_N`, với đặc tính sai lệch và phương sai khác ước lượng tổng chia `N` đã biết. Chọn cụm **theo xác suất tỷ lệ kích thước (PPS)** cũng có thể phù hợp, nhưng cần ghi đúng kích thước dùng để rút và xác suất bao gồm thực tế.

**Không tự viết “mỗi tin có xác suất bằng nhau”** trong thiết kế cụm nếu kích thước cụm, giai đoạn chọn và cơ chế chọn cụm khác nhau.

## 9. Bảng so sánh ba phương pháp

| Tiêu chí | SRS | Phân tầng (*stratified*) | Lấy mẫu cụm (*cluster*) |
| --- | --- | --- | --- |
| Đơn vị rút trực tiếp | Tin | Tin **trong từng tầng** | Tòa/cụm, có thể rồi rút tin |
| Cần khung mẫu | Danh sách tin toàn bộ | Danh sách tin + nhãn tầng + kích thước tầng | Danh sách cụm; cần tin trong cụm được chọn |
| Bảo đảm nhóm loại tin có trong mẫu | Không | **Có** nếu phân bổ `n_h>0` | Không |
| Có thể giảm chi phí thu thập phân tán | Không nhất thiết | Không nhất thiết | **Thường có** nếu thu thập theo địa bàn/tòa |
| Độ chính xác khi có cấu trúc nhóm | Tốt làm baseline | Có thể tăng nếu các tầng khác nhau và chọn đúng phân bổ | Có thể giảm nếu đơn vị cùng cụm tương quan dương |
| Trọng số cơ bản | `N/n` | `N_h/n_h` | Nghịch xác suất bao gồm của cụm × giai đoạn hai |
| Phân tích phương sai | SRSWOR và hiệu chỉnh hữu hạn | Cộng phương sai có trọng số theo tầng | Phải tính biến thiên **giữa các cụm**, hoặc dùng phần mềm survey |
| Rủi ro cần theo dõi | Khung mẫu thiếu, nhóm nhỏ bị rơi | Sai nhãn tầng, trọng số khi oversample | Chọn quá ít cụm, kích thước cụm khác nhau, ICC cao |

**Phương pháp tốt nhất phụ thuộc câu hỏi và chi phí.** Phân tầng không phải phiên bản “luôn tốt hơn” của SRS, còn lấy mẫu cụm không phải “phân tầng nhưng bỏ bớt tầng”. Hai thiết kế khác nhau ở **mục tiêu và cơ chế chọn**.

## 10. Từ xác suất đưa vào mẫu đến trọng số và ước lượng

### 10.1. Trọng số thiết kế

Với thiết kế xác suất có `\pi_i>0` cho mọi đơn vị thuộc tổng thể mục tiêu:

\[
w_i=\frac{1}{\pi_i},\qquad
\hat T_{\mathrm{HT}}=\sum_{i\in s}w_i y_i.
\]

Nếu `N` là số tin trong tổng thể đã biết, ước lượng tỷ lệ là:

\[
\hat P_{\mathrm{HT}}=\frac{\hat T_{\mathrm{HT}}}{N}.
\]

Ở thiết kế tự trọng số (*self-weighting*) khi các `w_i` bằng nhau, trung bình mẫu bằng ước lượng tỷ lệ có trọng số. **Khi chọn mẫu không tỷ lệ giữa các tầng hoặc xác suất chọn khác nhau, trung bình thô thường không phù hợp để suy rộng**.

### 10.2. Nhìn lại các ví dụ chọn mẫu độc lập

| Thiết kế và tình huống | Số tin quan sát | Phản hồi quan sát | Tỷ lệ mẫu thô | Ước lượng có trọng số |
| --- | ---: | ---: | ---: | ---: |
| SRS 8/24 | 8 | 4 | **50%** | **50%** |
| Phân tầng 4 studio + 4 apartment | 8 | 5 | **62,5%** | **62,5%** |
| Phân tầng 2 studio + 6 apartment | 8 | 5 | **62,5%** | **58,33%** |
| Cụm B02 + B04, hai cụm bằng nhau | 8 | 5 | **62,5%** | **62,5%** |
| **Tổng thể giả định để kiểm tra** | **24** | **13** | **54,17%** | **Không phải ước lượng mẫu** |

Việc ba ví dụ khác nhau cùng có tỷ lệ thô 62,5% là **tình huống cố ý minh họa**. Chúng không nói rằng ba thiết kế sẽ thường xuyên cho cùng kết quả. Mỗi phương pháp cần tính và đánh giá sai số **theo đúng thiết kế rút mẫu**, không dựa riêng vào trị số `\hat P`.

### 10.3. Có nên chuẩn hóa trọng số để chúng cộng thành số dòng mẫu?

Trong một số mô hình phân tích hoặc biểu đồ, người ta có thể **chuẩn hóa trọng số**. Nhưng khi ước lượng **tổng số tin phản hồi**, trọng số thiết kế nguyên gốc và khung tổng thể đã biết giúp tính `\hat T` một cách có ý nghĩa. Nếu chuẩn hóa `\sum w_i=n` rồi dùng tổng có trọng số như tổng số tin của toàn khung mẫu, kết quả sẽ sai thang.

Phải ghi rõ mình đang tính **tổng**, **trung bình/tỷ lệ** hay **thống kê mô hình**, và hàm xử lý trọng số có chuẩn hóa nội bộ hay không.

## 11. Sai số lấy mẫu và hiệu chỉnh tổng thể hữu hạn

**Sai số lấy mẫu** là sự biến động do chỉ quan sát một phần tổng thể theo cơ chế ngẫu nhiên. Nó khác với:

- **Sai lệch bao phủ:** khung mẫu thiếu nhóm tin.
- **Sai lệch không phản hồi khảo sát:** một phần tin được chọn nhưng không thu thập được kết quả.
- **Sai lệch đo lường:** nhãn `replied_24h` sai, cửa sổ 24 giờ chưa hoàn tất.
- **Sai lệch lựa chọn không xác suất:** chỉ chọn tin có sẵn hoặc người tình nguyện.

Không nên gọi mọi chênh lệch giữa số mẫu và sự thật là “độ lệch thống kê” theo nghĩa **bias**. Một **ước lượng không chệch theo thiết kế** vẫn có thể cao hoặc thấp hơn tham số tổng thể trong một lần rút cụ thể.

### 11.1. Phương sai ước lượng tỷ lệ với SRS không hoàn lại

Với `y_i` là cờ 0/1 và `s^2` là phương sai mẫu (mẫu số `n-1`), ước lượng phương sai trung bình SRSWOR:

\[
\widehat{\mathrm{Var}}(\hat P_{\mathrm{SRS}})
=\left(1-\frac nN\right)\frac{s^2}{n},
\quad
s^2=\frac{\sum_{i\in s}(y_i-\bar y)^2}{n-1}.
\]

Hệ số `1-n/N` là **finite population correction (FPC)** cho thiết kế lấy mẫu không hoàn lại. Với mẫu SRS minh họa `N=24`, `n=8`, `\bar y=0,5`:

\[
s^2=\frac{8}{7}(0{,}5)(0{,}5)=\frac{2}{7},
\]

\[
\widehat{\mathrm{Var}}(\hat P)
=\left(1-\frac8{24}\right)\frac{2/7}{8}
=\frac1{42}\approx0{,}02381,
\quad
\widehat{SE}\approx0{,}1543.
\]

Đây là **khoảng 15,43 điểm phần trăm sai số chuẩn ước lượng**, không phải xác suất sai 15,43%. Không dùng trực tiếp công thức này cho mẫu cụm, vì các đơn vị trong cùng cụm không được rút **độc lập như SRS của tin**.

**Cảnh báo quan trọng:** `n=8` rất nhỏ. Khoảng `\hat P\pm1,96SE` chỉ là xấp xỉ chuẩn thường gặp, **không bảo đảm độ phủ 95% tốt** cho mẫu nhị phân nhỏ; nếu cần suy luận nghiêm túc phải dùng phương pháp khoảng tin cậy phù hợp với thiết kế và đánh giá tính khả thi. Không trình bày các con số minh họa này thành mức chính xác của một KPI thật.

### 11.2. Phương sai cho phân tầng độc lập

Nếu rút SRSWOR **độc lập trong từng tầng**, với `n_h` quan sát từ `N_h` đơn vị, mẫu số tổng thể `N=\sum_h N_h` và phương sai mẫu trong tầng `s_h^2`:

\[
\widehat{\mathrm{Var}}(\hat P_{\mathrm{st}})
=\sum_h
\left(\frac{N_h}{N}\right)^2
\left(1-\frac{n_h}{N_h}\right)\frac{s_h^2}{n_h}.
\]

Công thức cho thấy cả **tỷ trọng tầng**, **cỡ mẫu tầng** và **độ phân tán trong tầng** đều quyết định độ chính xác. Tầng chỉ có `n_h=1` không đủ dữ liệu để tính phương sai mẫu `s_h^2` từ chính tầng đó; phải thay đổi thiết kế, dùng thông tin bổ sung hoặc phương pháp phù hợp, không ép phương sai bằng 0.

### 11.3. Phương sai lấy mẫu cụm một giai đoạn bằng nhau

Với **`G` cụm bằng nhau**, lấy **`g` cụm SRSWOR** và lấy toàn bộ tin trong mỗi cụm, tỷ lệ toàn bộ có thể ước lượng bằng **trung bình các tỷ lệ cụm**. Gọi `\bar y_c` là tỷ lệ trong cụm và `s^2_{\bar y_c}` là phương sai mẫu của các **tỷ lệ cụm được chọn**:

\[
\widehat{\mathrm{Var}}(\hat P_{\mathrm{cl}})
=\left(1-\frac gG\right)
\frac{s^2_{\bar y_c}}{g}.
\]

Ví dụ hai cụm B02 và B04 có tỷ lệ `0,25` và `1,00`; trung bình là `0,625`, phương sai mẫu giữa hai tỷ lệ `s^2_{\bar y_c}=0,28125`:

\[
\widehat{\mathrm{Var}}(\hat P_{\mathrm{cl}})
=\left(1-\frac26\right)\frac{0{,}28125}{2}
=0{,}09375,\qquad
\widehat{SE}\approx0{,}3062.
\]

Sai số chuẩn ước lượng ở đây khoảng **30,62 điểm phần trăm**, nhưng **chỉ hai cụm** nên bản thân ước lượng phương sai **rất không ổn định**. Đừng dùng một ví dụ có hai cụm để khẳng định “cluster sampling luôn kém hơn SRS một số lần cố định”. Nó chỉ minh họa vì sao cần **đơn vị suy luận đúng là cụm** khi thiết kế chọn cụm.

### 11.4. Intracluster correlation và design effect

**Intracluster correlation (ICC)** mô tả mức tương quan của kết quả giữa các đơn vị trong cùng cụm. Khi tin trong một tòa có quy trình quản lý chung, ICC có thể dương. Công thức xấp xỉ thường dùng cho thiết kế cụm **cùng cỡ `m`**, trong những giả định đơn giản:

\[
DEFF\approx1+(m-1)\rho,
\]

với `\rho` là ICC. Nếu **giả định minh họa** `m=4` và `\rho=0,4`, thì `DEFF≈2,2`. Điều này **không** phải ICC ước lượng từ 24 tin của bài, mà là một ví dụ giải thích vì sao số tin hiệu dụng có thể thấp hơn số tin đã khảo sát.

`DEFF` thực tế còn chịu ảnh hưởng bởi kích thước cụm khác nhau, trọng số khác nhau, phân tầng, FPC và cách ước lượng. Không lấy công thức xấp xỉ trên làm phép tính chính thức cho mọi thiết kế.

## 12. Lập kế hoạch cỡ mẫu theo mục đích

Không nên chọn “100 người là đủ” hoặc “10% tổng thể là đủ” khi chưa có mức chính xác mục tiêu. Với mục tiêu ước lượng một **tỷ lệ** theo SRS, công thức gần đúng phổ biến khi tổng thể lớn là:

\[
n_0\approx\frac{z^2p_0(1-p_0)}{e^2},
\]

trong đó:

- `z` là mốc chuẩn gần đúng của mức tin cậy mong muốn, ví dụ `1,96` cho mức hai phía 95% trong xấp xỉ chuẩn.
- `p_0` là tỷ lệ dự kiến hoặc giá trị bảo thủ `0,5` nếu chưa có thông tin.
- `e` là **sai số biên mục tiêu theo tỷ lệ**, ví dụ `0,05` tương đương 5 điểm phần trăm.

Với tổng thể hữu hạn `N` và SRSWOR, một điều chỉnh thường dùng:

\[
n\approx\frac{n_0}{1+(n_0-1)/N}.
\]

Sau đó làm tròn lên và kiểm tra điều kiện thực tế. Các công thức này là **xấp xỉ lập kế hoạch**, không đảm bảo đạt chính xác mục tiêu với mọi tỷ lệ/mẫu nhỏ. Khi lấy mẫu cụm hoặc phân bổ phức tạp, cần đưa **design effect**, mức không phản hồi, nhóm cần báo riêng, chi phí và cách ước lượng phương sai vào thiết kế. Nếu chỉ có sáu cụm trong khung mà cần suy luận cho cụm, số cụm khả dụng có thể là ràng buộc quan trọng hơn tổng số tin.

**Lấy mẫu nhiều hơn không sửa được khung thiếu có hệ thống.** Một triệu bản ghi từ một nền tảng chỉ phủ một loại người bán không tự đại diện cho tất cả người bán ngoài nền tảng.

## 13. Python/pandas/NumPy: rút ba loại mẫu từ cùng tổng thể

Mã Python sau **tự chứa**, tạo đúng 24 tin giả định ở mục 3. Nó minh họa **rút mẫu thực sự bằng bộ sinh số ngẫu nhiên có seed**, nên các mã được chọn **có thể khác** các bộ mẫu tính tay ở mục 5–7. Chỉ kiểm tra các **bất biến của thiết kế** và giá trị tổng thể, không ép kết quả của mỗi mẫu bằng con số tính tay.

~~~python
import numpy as np
import pandas as pd

# 1) Khung mẫu giả định: một hàng / listing_id, sáu tòa x bốn tin.
population = pd.DataFrame({
    "listing_id": [f"L{i:02d}" for i in range(1, 25)],
    "building_id": np.repeat(
        ["B01", "B02", "B03", "B04", "B05", "B06"], 4
    ),
    "listing_type": np.repeat(
        ["studio", "studio", "studio",
         "apartment", "apartment", "apartment"], 4
    ),
    "replied_24h": [
        1, 1, 1, 0,  # B01: 3/4
        1, 0, 0, 0,  # B02: 1/4
        0, 0, 0, 0,  # B03: 0/4
        1, 1, 1, 1,  # B04: 4/4
        1, 1, 0, 0,  # B05: 2/4
        1, 1, 1, 0,  # B06: 3/4
    ],
})

N = len(population)
G = population["building_id"].nunique()
assert N == 24
assert G == 6
assert population["listing_id"].is_unique
assert not population[["listing_id", "building_id", "listing_type"]].isna().any().any()
assert population["replied_24h"].isin([0, 1]).all()
assert population.groupby("building_id").size().eq(4).all()
assert population.groupby("listing_type").size().to_dict() == {
    "apartment": 12, "studio": 12
}
assert int(population["replied_24h"].sum()) == 13

# Seed giúp tái lập trong một môi trường/thư viện tương thích.
rng = np.random.default_rng(20261215)
true_rate = population["replied_24h"].mean()  # 13/24 (chỉ biết vì là ví dụ)

# 2) SRSWOR: rút 8 trong 24 listing_id.
srs_ids = rng.choice(population["listing_id"].to_numpy(),
                     size=8, replace=False)
srs = population.loc[
    population["listing_id"].isin(srs_ids)
].copy()
srs["pi"] = 8 / N
srs["weight"] = 1.0 / srs["pi"]
srs_est = float((srs["weight"] * srs["replied_24h"]).sum() / N)
assert len(srs) == 8 and srs["listing_id"].is_unique
assert np.isclose(srs_est, srs["replied_24h"].mean())

# 3) Phân tầng: SRSWOR độc lập trong từng listing_type.
def draw_stratified(frame, allocation, generator):
    parts = []
    for stratum, sample_n in allocation.items():
        candidates = frame.loc[
            frame["listing_type"].eq(stratum)
        ]
        if not (0 < sample_n <= len(candidates)):
            raise ValueError("Cỡ mẫu tầng không hợp lệ")
        selected_ids = generator.choice(
            candidates["listing_id"].to_numpy(),
            size=sample_n, replace=False
        )
        part = candidates.loc[
            candidates["listing_id"].isin(selected_ids)
        ].copy()
        part["N_h"] = len(candidates)
        part["n_h"] = sample_n
        part["pi"] = part["n_h"] / part["N_h"]
        part["weight"] = 1.0 / part["pi"]
        parts.append(part)
    return pd.concat(parts, ignore_index=True)

strat_proportional = draw_stratified(
    population, {"studio": 4, "apartment": 4}, rng
)
strat_disproportional = draw_stratified(
    population, {"studio": 2, "apartment": 6}, rng
)

def ht_rate(sample, population_size):
    return float(
        (sample["weight"] * sample["replied_24h"]).sum()
        / population_size
    )

prop_est = ht_rate(strat_proportional, N)
disprop_est = ht_rate(strat_disproportional, N)
disprop_raw = float(strat_disproportional["replied_24h"].mean())

assert len(strat_proportional) == 8
assert len(strat_disproportional) == 8
assert strat_proportional["listing_id"].is_unique
assert strat_disproportional["listing_id"].is_unique
assert np.isclose(prop_est, strat_proportional["replied_24h"].mean())
assert np.isclose(strat_disproportional["weight"].sum(), N)
assert 0 <= disprop_est <= 1

# 4) Cluster one-stage: rút 2 trong 6 tòa, khảo sát toàn bộ tin của tòa.
selected_buildings = rng.choice(
    population["building_id"].unique(), size=2, replace=False
)
cluster_sample = population.loc[
    population["building_id"].isin(selected_buildings)
].copy()
cluster_sample["pi"] = 2 / G
cluster_sample["weight"] = 1.0 / cluster_sample["pi"]
cluster_est = ht_rate(cluster_sample, N)

assert cluster_sample["building_id"].nunique() == 2
assert len(cluster_sample) == 8  # Vì mỗi tòa có 4 tin.
assert cluster_sample["listing_id"].is_unique
assert np.isclose(cluster_est, cluster_sample["replied_24h"].mean())

# 5) Số liệu ước lượng từng thiết kế, KHÔNG cộng các mẫu với nhau.
results = pd.DataFrame([
    ("Population (đối chiếu)", N, true_rate),
    ("SRS 8/24", len(srs), srs_est),
    ("Stratified 4+4", len(strat_proportional), prop_est),
    ("Stratified 2+6 (weighted)",
     len(strat_disproportional), disprop_est),
    ("Cluster 2 buildings", len(cluster_sample), cluster_est),
], columns=["design", "sample_listings", "estimated_reply_rate"])

print(results.to_string(index=False))
print("\nStratified 2+6: raw =", disprop_raw,
      ", weighted =", disprop_est)
print("Selected cluster IDs:", selected_buildings.tolist())

# 6) Phương sai SRSWOR, chỉ dùng công thức cho mẫu SRS thực sự.
sample_variance = srs["replied_24h"].var(ddof=1)
srs_se = np.sqrt((1 - len(srs) / N) *
                 sample_variance / len(srs))

# Phương sai thiết kế cụm: đơn vị tính là TÒA (mỗi cụm cỡ bằng nhau).
cluster_means = cluster_sample.groupby(
    "building_id"
)["replied_24h"].mean()
g = len(cluster_means)
cluster_se = np.sqrt(
    (1 - g / G) * cluster_means.var(ddof=1) / g
)
print("SRS SE estimate:", srs_se)
print("Cluster SE estimate (2 cụm, rất bất ổn):", cluster_se)
~~~

### 13.1. Đọc đúng kết quả code

**Các con số cố định** từ tổng thể tự tạo luôn là `N=24`, `G=6` và `T=13`. **Các tỷ lệ mẫu** do `rng.choice()` rút có thể khác mẫu tính tay trong mục 5–7, dù vẫn giữ kích thước, xác suất và công thức ước lượng tương ứng.

Mỗi cuộc rút có một cơ chế rõ: `replace=False` bảo đảm **không hoàn lại** trong đơn vị rút tương ứng. Khi phân tầng, **mỗi tầng có một lần rút độc lập** trong cùng generator; các tin thuộc hai tầng không lẫn nhau. Khi lấy mẫu cụm, chỉ các **mã tòa** được chọn ngẫu nhiên, rồi tất cả tin thuộc tòa đó được đưa vào mẫu. **Không** gọi `population.sample(n=8)` rồi gắn nhãn “cluster sampling”.

**Về seed:** seed làm ví dụ có thể lặp lại trong môi trường tương thích, không phải bằng chứng rằng khung mẫu đầy đủ hoặc phép chọn đại diện cho mọi tập tin trong thực tế. Trong báo cáo thật nên lưu **phiên bản Python/NumPy**, danh sách đơn vị có cơ hội chọn, tham số rút, seed, thời điểm snapshot và danh sách ID đã chọn.

### 13.2. Trọng số khi phân tầng không tỷ lệ

Code gắn `N_h/n_h` cho từng dòng ở đúng tầng. Trong mẫu `2+6`:

| Tầng | `N_h` | `n_h` | Xác suất đưa vào mẫu | Trọng số |
| --- | ---: | ---: | ---: | ---: |
| studio | 12 | 2 | `2/12` | 6 |
| apartment | 12 | 6 | `6/12` | 2 |

Khi tổng các trọng số là `2×6+6×2=24`, phép tính `sum(weight×replied_24h)/24` có ý nghĩa mở rộng mẫu về tổng thể mục tiêu. Nếu một tầng có `n_h=0`, không thể dùng công thức này để ước lượng tổng thể **mà không có thông tin hoặc giả định bổ sung**: các tin tầng đó có xác suất quan sát bằng 0.

## 14. R: cùng thiết kế với `sample()` và trọng số

Ví dụ R dưới đây cũng **tự chứa**, tạo đúng tổng thể 24 tin và thực hiện ba cơ chế rút mẫu. Các tập ID được chọn có thể **khác Python** dù cùng ghi seed số, vì hai hệ sử dụng thuật toán sinh số và cơ chế chọn khác nhau.

~~~r
population <- data.frame(
  listing_id = sprintf("L%02d", 1:24),
  building_id = rep(sprintf("B%02d", 1:6), each = 4),
  listing_type = rep(c("studio", "apartment"), each = 12),
  replied_24h = c(
    1, 1, 1, 0,  1, 0, 0, 0,  0, 0, 0, 0,
    1, 1, 1, 1,  1, 1, 0, 0,  1, 1, 1, 0
  )
)

stopifnot(
  nrow(population) == 24L,
  !anyDuplicated(population$listing_id),
  sum(population$replied_24h) == 13,
  length(unique(population$building_id)) == 6L,
  all(table(population$building_id) == 4L)
)

N <- nrow(population)
G <- length(unique(population$building_id))
set.seed(20261215)

# 1) SRS trực tiếp theo listing_id.
srs <- population[sample(seq_len(N), size = 8, replace = FALSE), ]
srs$pi <- 8 / N
srs$weight <- 1 / srs$pi
srs_est <- sum(srs$weight * srs$replied_24h) / N
stopifnot(
  nrow(srs) == 8L,
  isTRUE(all.equal(srs_est, mean(srs$replied_24h)))
)

# 2) Phân tầng: rút SRS độc lập trong từng tầng.
draw_stratified <- function(frame, allocation) {
  parts <- lapply(names(allocation), function(stratum) {
    group <- frame[frame$listing_type == stratum, , drop = FALSE]
    n_h <- allocation[[stratum]]
    stopifnot(n_h > 0, n_h <= nrow(group))
    picked <- group[sample(seq_len(nrow(group)), n_h,
                           replace = FALSE), , drop = FALSE]
    picked$N_h <- nrow(group)
    picked$n_h <- n_h
    picked$pi <- picked$n_h / picked$N_h
    picked$weight <- 1 / picked$pi
    picked
  })
  do.call(rbind, parts)
}

prop <- draw_stratified(
  population, c(studio = 4, apartment = 4)
)
disprop <- draw_stratified(
  population, c(studio = 2, apartment = 6)
)

ht_rate <- function(data, total_N) {
  sum(data$weight * data$replied_24h) / total_N
}
prop_est <- ht_rate(prop, N)
disprop_est <- ht_rate(disprop, N)
disprop_raw <- mean(disprop$replied_24h)

stopifnot(
  nrow(prop) == 8L,
  nrow(disprop) == 8L,
  isTRUE(all.equal(prop_est, mean(prop$replied_24h))),
  isTRUE(all.equal(sum(disprop$weight), as.numeric(N)))
)

# 3) Lấy mẫu cụm một giai đoạn: 2/6 tòa, tất cả 4 tin/tòa.
selected_buildings <- sample(
  unique(population$building_id), size = 2, replace = FALSE
)
cluster <- population[
  population$building_id %in% selected_buildings, ,
  drop = FALSE
]
cluster$pi <- 2 / G
cluster$weight <- 1 / cluster$pi
cluster_est <- ht_rate(cluster, N)

stopifnot(
  nrow(cluster) == 8L,
  length(unique(cluster$building_id)) == 2L,
  isTRUE(all.equal(cluster_est, mean(cluster$replied_24h)))
)

# Chỉ báo cáo từng phương án; không gộp các mẫu thành một mẫu lớn.
print(data.frame(
  design = c("Population", "SRS", "Stratified proportional",
             "Stratified disproportionate", "Cluster"),
  sample_n = c(N, nrow(srs), nrow(prop), nrow(disprop),
               nrow(cluster)),
  estimated_rate = c(mean(population$replied_24h),
                     srs_est, prop_est, disprop_est, cluster_est)
))
cat("Disproportionate raw rate:", disprop_raw, "\n")

# Phương sai SRSWOR từ giá trị 0/1.
srs_se <- sqrt((1 - nrow(srs) / N) *
               var(srs$replied_24h) / nrow(srs))

# Chỉ dùng cho trường hợp tất cả tòa có 4 tin và lấy toàn tòa.
cluster_means <- aggregate(
  replied_24h ~ building_id, data = cluster, FUN = mean
)
g <- nrow(cluster_means)
cluster_se <- sqrt((1 - g / G) *
                   var(cluster_means$replied_24h) / g)
print(c(srs_se = srs_se, cluster_se = cluster_se))
~~~

R có các công cụ chuyên cho phân tích khảo sát phức tạp (ví dụ gói `survey`), nhưng **không được thay “trọng số trung bình” bằng “đã suy luận thống kê đúng”**. Khi cần khoảng tin cậy, kiểm định hoặc mô hình hóa trên mẫu phân tầng/cụm thực, phải khai báo **tầng, PSU/cụm, FPC và trọng số** đúng thiết kế; các lệnh `mean()`/`sd()` thuần túy trên từng dòng thường không cho sai số chuẩn đúng.

## 15. Những vấn đề dữ liệu không thể chữa bằng seed hoặc trọng số đơn giản

### 15.1. Thiếu và trùng đơn vị trong khung mẫu

Nếu một tin bị ghi hai dòng trong khung, xác suất được rút của **tin thật** có thể tăng so với tin xuất hiện một lần. Nếu một số loại tin không có mặt trong danh sách, chúng có **xác suất được chọn bằng 0**. Cả hai trường hợp cần kiểm tra/hoàn thiện khung trước khi rút; đổi seed không giải quyết được.

Trong dữ liệu thực, các tin thử nghiệm, bot, tin đã hết hạn hoặc tin không thuộc kỳ có thể không đủ điều kiện. Quy tắc loại phải được áp dụng **trước khi chốt N**, đồng thời lưu số tin bị loại và lý do để đối soát.

### 15.2. Không phản hồi khi thu thập dữ liệu

**Khác biệt thuật ngữ:** `replied_24h = 0` là **kết quả kinh doanh đã xác minh** (tin không được phản hồi trong cửa sổ), không phải **việc tin được chọn mẫu nhưng thiếu dữ liệu khảo sát**. Nếu tin được chọn nhưng pipeline không thu được log/không biết kết quả, tình trạng là **`outcome_missing`**, không được điền `replied_24h=0`.

Nếu xác suất thu thập dữ liệu thành công khác nhau giữa tòa/loại tin, mẫu quan sát cuối có thể bị **nonresponse bias** dù việc chọn ban đầu ngẫu nhiên. Có thể cần theo dõi tỷ lệ phản hồi thu thập theo tầng, điều chỉnh trọng số dựa trên thông tin quan sát được hoặc điều tra dữ liệu thiếu; việc điều chỉnh chỉ có cơ sở khi **giả định về cơ chế thiếu** đủ tin cậy. Nếu tin khó phản hồi đồng thời cũng dễ bị thiếu log, hiệu chỉnh đơn giản có thể không sửa được thiên lệch.

### 15.3. Nhầm ngẫu nhiên lấy mẫu với ngẫu nhiên thử nghiệm

- **Random sampling:** chọn **ai được đo** từ tổng thể để ước lượng tham số và khả năng suy rộng.
- **Random assignment:** phân **ai nhận can thiệp nào** trong A/B test để hỗ trợ suy luận nhân quả, nếu thực hiện và phân tích đúng thiết kế.

Rút mẫu ngẫu nhiên **không** khiến mối liên hệ “apartment có tỷ lệ phản hồi cao hơn studio” trở thành bằng chứng **loại tin gây ra** chênh lệch. Ngược lại, một thử nghiệm ngẫu nhiên trên nhóm người tình nguyện có thể có cơ sở cho ước lượng tác động trong nhóm đó, nhưng chưa chắc đại diện cho toàn thị trường.

### 15.4. Nhiều thời điểm và tính đầy đủ của kết quả 24 giờ

Nếu một tin vừa được gửi yêu cầu liên hệ cách đây 2 giờ, không nên ghi `replied_24h=0` rồi so với những tin đã có đủ 24 giờ. Cần xác định:

- Mốc bắt đầu: thời gian gửi **yêu cầu liên hệ đầu tiên** đủ điều kiện.
- Mốc kết thúc: sau **24 giờ** kể từ mốc bắt đầu.
- Thời điểm sự kiện xảy ra, thời điểm nhập kho và mốc **watermark/as-of**.
- Trạng thái **complete / pending / unknown** của kết quả theo dõi.

Chỉ các tin có cửa sổ đã hoàn thành và nguồn đủ tin cậy mới được coi là có kết quả nhị phân đã xác nhận, hoặc phải có phương pháp xử lý dữ liệu kiểm duyệt (*censoring*) riêng. Không tự điền kết quả thiếu bằng 0.

## 16. Chọn thiết kế nào cho bài toán DATA_ANALYTICS?

### 16.1. Khi mục tiêu là tỷ lệ toàn bộ tin

Nếu đã có danh sách tin hoàn chỉnh và có thể truy cập dữ liệu kết quả với chi phí tương tự cho mọi tin, **SRS** là baseline dễ triển khai, dễ mô tả. Tuy nhiên, nếu nền tảng cần báo riêng studio và apartment, **stratified sampling** giúp chủ động bảo đảm số quan sát cho từng loại.

### 16.2. Khi cần đảm bảo nhóm nhỏ được đo

Giả sử thị trường thứ ba chỉ chiếm 2% tổng số tin. SRS nhỏ có thể không chọn đủ tin từ đó để ước lượng riêng. **Phân tầng** với `n_h` tối thiểu phù hợp giúp có mẫu nhóm, nhưng khi suy rộng tỷ lệ tổng thị trường cần **trọng số theo `N_h`**, không lấy tỷ lệ thô của mẫu oversample làm tỷ lệ thật.

### 16.3. Khi chi phí thu thập theo tòa/địa bàn rất cao

Nếu phải đối soát thủ công với đơn vị quản lý tòa, **cluster sampling** giúp tập trung nguồn lực. Thiết kế nên cân nhắc chọn **nhiều cụm hơn**, đặc biệt khi hành vi trong một tòa giống nhau. Khi báo sai số chuẩn cần dùng phương pháp survey-aware theo **PSU** thay vì coi mọi tin là các đơn vị SRS độc lập.

### 16.4. Khi mục tiêu là A/B test hoặc so sánh tác động chính sách

Nếu thử nghiệm được triển khai theo tòa, việc phân can thiệp cho từng tin trong cùng tòa có thể gây **lan truyền tác động**. Có thể phải **randomize theo tòa** rồi phân tích ở mức cụm/điều chỉnh tương quan cụm; đây là **cluster-randomized experiment**, khác mục tiêu của **cluster sampling** để đo tỷ lệ tổng thể. Cả hai liên quan đến cụm nhưng không được thay thế khái niệm cho nhau.

## 17. Quy trình từ câu hỏi đến mẫu có thể kiểm toán

| Bước | Việc phải làm | Bằng chứng bàn giao |
| --- | --- | --- |
| **1. Chốt câu hỏi** | Định nghĩa outcome, grain, kỳ, ngưỡng 24 giờ, đơn vị báo cáo | Metric contract |
| **2. Chốt tổng thể** | Danh sách tin đủ điều kiện, trùng/thiếu ID, phạm vi nhà cung cấp/thị trường | `N` và tệp/bảng khung mẫu snapshot |
| **3. Đánh giá cấu trúc** | Có tầng loại tin? Có cụm tòa? Kích thước các nhóm? | `N_h`, `G`, `M_c` |
| **4. Chọn thiết kế** | SRS, stratified hoặc cluster; xác định số tin/cụm theo chi phí và mục tiêu chính xác | Kế hoạch chọn mẫu |
| **5. Ghi xác suất** | `\pi_i` và trọng số, cách phân bổ tầng/cụm | Bảng thiết kế với ID và trọng số |
| **6. Rút mẫu** | Dùng PRNG có seed, không hoàn lại nếu đã quy định | Danh sách ID được chọn và tham số rút |
| **7. Thu thập & kiểm tra** | Khóa/đối tượng đúng, kết quả đầy đủ sau 24 giờ, nguồn đến muộn | Bảng ngoại lệ và tỷ lệ thiếu theo tầng/cụm |
| **8. Ước lượng** | Tính `\hat P`, tổng, sai số chuẩn và khoảng tin cậy **đúng thiết kế** | Bảng KPI và bất định |
| **9. Đối soát** | Số tin, trọng số, xác suất >0, số cụm, nhóm, phạm vi | Checklist kiểm thử |
| **10. Công bố** | Ghi tổng thể suy rộng, n, nhóm, kỳ, thiết kế, hạn chế | Báo cáo có thể tái lập |

**Không nên chỉ lưu seed.** Nếu khung mẫu thay đổi thứ tự hoặc thêm tin mới, cùng seed có thể rút tập khác. Lưu **snapshot của khung mẫu, phiên bản thuật toán, thứ tự/ID và danh sách được chọn** là cần thiết để kiểm toán một chiến dịch lấy mẫu thật.

## 18. Bài tập thực hành

Các bài tập dùng **chính bộ 24 tin giả định** và các mẫu **tính tay riêng biệt** ở mục 5–7; khi đề nói đến một mẫu, không kết hợp nó với mẫu khác. Hãy tự giải trước khi mở đáp án.

### Bài 1 — Xác định tổng thể và đơn vị

Với câu hỏi “Tỷ lệ tin phản hồi trong 24 giờ”, hãy ghi:

1. Tổng thể mục tiêu và `N`.
2. Đơn vị rút và đơn vị phân tích trong SRS.
3. Đơn vị rút giai đoạn đầu trong cluster sampling.
4. Vì sao không nên lấy bảng **nhiều yêu cầu liên hệ trên mỗi tin** làm khung mẫu trực tiếp?

### Bài 2 — SRS không hoàn lại

Mẫu `{L01, L04, L06, L10, L13, L16, L19, L22}` có 4 tin phản hồi. Tính `\pi_i`, `w_i`, tỷ lệ SRS và ước lượng tổng số tin phản hồi của 24 tin. Chênh lệch so với tham số tổng thể đồ chơi là bao nhiêu **điểm phần trăm**?

### Bài 3 — Phân tầng tỷ lệ

Chọn 4 studio và 4 apartment như ví dụ: studio **2/4**, apartment **3/4**. Tính tỷ lệ theo tầng và tỷ lệ chung có trọng số. Giải thích vì sao trong phân bổ **4+4** của tổng thể **12+12**, trung bình thô bằng kết quả trọng số.

### Bài 4 — Phân tầng không tỷ lệ

Trong mẫu **2 studio + 6 apartment**, studio có **1/2** phản hồi và apartment có **4/6** phản hồi. Hãy tính:

1. Tỷ lệ thô của 8 tin.
2. Trọng số của mỗi loại tin.
3. Ước lượng đúng tỷ lệ trên toàn bộ 24 tin.
4. Vì sao hai tỷ lệ thô và có trọng số khác nhau?

### Bài 5 — Lấy mẫu cụm

Rút hai tòa **B02** và **B04**, khảo sát cả 8 tin, có **5/8** phản hồi. Xác suất bao gồm của mỗi tin là bao nhiêu khi mọi tòa có cùng bốn tin? Ước lượng tổng số tin phản hồi và tỷ lệ toàn bộ. Có được dùng công thức sai số chuẩn SRS của 8 tin một cách máy móc không?

### Bài 6 — Thiết kế cụm hai giai đoạn

Trong một tình huống riêng, vẫn có **6 tòa × 4 tin**, ta rút ngẫu nhiên **2 tòa** rồi chọn ngẫu nhiên **2 trong 4 tin** của mỗi tòa được chọn. Tính xác suất bao gồm của một tin, trọng số và số tin cuối. Đây là one-stage hay two-stage cluster sampling?

### Bài 7 — Cụm không cùng kích thước

Một khung mẫu khác có tòa A **50 tin** và tòa B **5 tin**. Người phân tích lấy một tòa ngẫu nhiên với cơ hội bằng nhau, quan sát toàn bộ, rồi báo **trung bình hai tỷ lệ tòa** là tỷ lệ **tin** của toàn bộ khung. Cách làm có vấn đề gì? Nếu đã biết `N` và xác suất chọn cụm, cần xét ước lượng theo hướng nào?

### Bài 8 — Kết quả thiếu và sai lệch chọn mẫu

Trong một mẫu ngẫu nhiên 100 tin, 10 tin không có log đủ để xác định `replied_24h`. Có nên gắn tất cả thành `0` rồi báo tỷ lệ trên 100 không? Hãy nêu ít nhất ba kiểm tra hoặc hành động trước khi công bố.

### Bài 9 — Random sampling và A/B test

Một dự án muốn chứng minh việc thay giao diện nhắn tin **gây ra** tỷ lệ phản hồi cao hơn. Chỉ rút SRS 1.000 tin rồi so các tin tự chọn giao diện mới và cũ có đủ để kết luận nhân quả không? Giải thích ranh giới của random sampling và random assignment.

### Bài 10 — Chọn thiết kế cho tình huống kinh doanh

Bạn cần báo cáo **tỷ lệ phản hồi chung** và **tỷ lệ riêng cho studio/apartment**, nhưng số tin studio ở thị trường mới rất ít; khảo sát thủ công theo tòa có chi phí cao. Hãy đề xuất một phương án thiết kế có cân nhắc phân tầng và cụm; nêu những thông tin phải lưu để phân tích trọng số và độ bất định đúng.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** Tổng thể là **24 tin đủ điều kiện**, `N=24`. Trong SRS, rút và phân tích **tin**, `listing_id` duy nhất. Trong one-stage cluster, giai đoạn đầu rút **tòa nhà** rồi quan sát các tin bên trong. Nếu lấy mỗi yêu cầu liên hệ làm một dòng mà không đổi câu hỏi, tin có nhiều yêu cầu có nhiều cơ hội được chọn, làm sai phân phối của **tin**.

**Bài 2:** `\pi_i=8/24=1/3`, `w_i=3`. Tỷ lệ `4/8=50%`; `\hat T=3×4=12` tin. Tổng thể minh họa `13/24≈54,17%`, nên mẫu thấp hơn khoảng **4,17 điểm phần trăm**. Chênh lệch của một lần rút không chứng minh thiết kế có sai lệch hệ thống.

**Bài 3:** Studio `2/4=50%`, apartment `3/4=75%`. Vì `W_1=W_2=0,5`, tỷ lệ gộp `0,5×50%+0,5×75%=62,5%`. Phân bổ mẫu `4/8` và tỷ trọng tổng thể `12/24` cùng bằng 50% ở mỗi tầng nên tỷ lệ mẫu thô cũng bằng **5/8=62,5%**.

**Bài 4:** Tỷ lệ thô `5/8=62,5%`. Studio `w=12/2=6`, apartment `w=12/6=2`. Tổng thành công có trọng số `1×6+4×2=14`; ước lượng `14/24=58,33%`. Mẫu có **75% apartment**, trong khi tổng thể chỉ có **50%**, nên tỷ lệ thô bị chi phối quá mức bởi tầng apartment.

**Bài 5:** `\pi_i=2/6=1/3` vì mọi tòa có bốn tin và lấy toàn bộ tin của tòa được chọn; `w=3`. `\hat T=3×5=15` tin, `\hat P=15/24=62,5%`. Không dùng sai số chuẩn SRS trên 8 dòng vì đơn vị được rút trực tiếp là **tòa**, hai tòa có thể có kết quả tương quan nội cụm; cần phương sai theo thiết kế cụm.

**Bài 6:** `\pi_i=(2/6)(2/4)=1/6`, trọng số **6**, số tin cuối **2×2=4**. Đây là **two-stage cluster sampling**: rút tòa rồi rút tin trong tòa.

**Bài 7:** Trung bình tỷ lệ tòa không trọng số mô tả **tòa trung bình**, trong khi 50 tin của tòa A phải có trọng số lớn hơn 5 tin của tòa B khi mục tiêu là tỷ lệ **tin**. Với cụm được chọn theo xác suất đã biết và lấy toàn bộ tin, dùng ước lượng tổng kiểu **Horvitz–Thompson theo tòa**, rồi chia cho tổng `N=55` đã xác minh nếu muốn tỷ lệ tin; phương sai phải tính ở cấp cụm.

**Bài 8:** **Không.** Thiếu log không phải bằng chứng không phản hồi trong 24 giờ. Kiểm tra thời điểm kết thúc cửa sổ, độ đầy đủ pipeline, nguyên nhân thiếu, tỷ lệ thiếu theo tầng/tòa và khả năng thiếu có liên quan đến kết quả. Có thể chờ backfill, cách ly `unknown`, công bố kết quả tạm với phạm vi rõ hoặc phân tích nonresponse theo thiết kế có giả định phù hợp; không điền 0 vô điều kiện.

**Bài 9:** Không đủ. SRS giúp chọn đơn vị để **mô tả/suy rộng**, không loại nhiễu giữa những người tự chọn giao diện. Để lập luận nhân quả cần **random assignment** vào giao diện mới/cũ hoặc phương pháp nhân quả phù hợp, xác định đơn vị phân ngẫu nhiên và phân tích sự phụ thuộc cụm nếu có.

**Bài 10:** Có thể phân tầng theo loại tin/địa bàn và **oversample nhóm studio hiếm** nếu cần ước lượng riêng; khi chi phí theo tòa cao, cân nhắc lấy mẫu **nhiều tòa** trong các tầng rồi rút một phần tin trong tòa (thiết kế nhiều giai đoạn có phân tầng). Cần lưu `N_h`, danh sách/tỷ trọng tòa, kích thước cụm, cơ chế PPS hay SRS, số cụm và tin chọn, `\pi_i`, `w_i`, seed, ID được chọn, nonresponse, FPC, mốc chốt; phân tích phải phản ánh **tầng + cụm + trọng số** chứ không coi các tin độc lập SRS.

</details>

## 19. Checklist trước khi công bố kết quả lấy mẫu

- [ ] Tôi đã định nghĩa rõ **tổng thể mục tiêu, khung mẫu, grain, biến kết quả và kỳ đo**.
- [ ] Mỗi `listing_id` trong khung mẫu duy nhất, không trộn bot/test/đơn vị ngoài phạm vi.
- [ ] Tôi đã ghi rõ mẫu là **SRS, stratified, one-stage cluster hay two-stage cluster**; không chỉ ghi “random”.
- [ ] Mỗi đơn vị thuộc tổng thể suy rộng có **xác suất đưa vào mẫu dương và xác định được**.
- [ ] Tôi không nhầm **biến tầng** với **biến kết quả**, hoặc nhầm **nhóm phân tầng** với **cụm được rút**.
- [ ] Với phân tầng, biết `N_h` và `n_h`, có số quan sát đủ trong nhóm cần báo.
- [ ] Với oversample, tôi dùng **trọng số phù hợp**, không báo mean thô là tỷ lệ toàn tổng thể.
- [ ] Với cụm, tôi lưu **PSU/cluster ID**, kích thước cụm và số cụm; không dùng SE của SRS trên các tin như thể độc lập.
- [ ] Nếu có nhiều giai đoạn hoặc PPS, tôi lưu xác suất thực tế **từng giai đoạn** và xác suất bao gồm cuối.
- [ ] Tôi kiểm tra **khung thiếu/trùng, nonresponse thu thập, trạng thái 24 giờ chưa hoàn tất và dữ liệu đến muộn**.
- [ ] Tôi đối soát `n`, `N`, số tầng, số cụm, số tin trong cụm, khóa trùng và tổng trọng số theo mục tiêu.
- [ ] Tôi ghi **seed, thuật toán, snapshot khung mẫu, ngày chạy và danh sách ID được chọn** để tái lập.
- [ ] Tôi không gộp các tình huống lấy mẫu minh họa độc lập để tạo một mẫu chung giả.
- [ ] Nếu công bố khoảng tin cậy/kiểm định, tôi dùng **phương pháp đúng thiết kế** và nêu hạn chế với mẫu rất nhỏ.
- [ ] Tôi không suy luận **nhân quả** từ việc rút mẫu ngẫu nhiên; phân biệt với phân nhóm ngẫu nhiên trong A/B test.
- [ ] Tôi nêu rõ mẫu đại diện cho **những đơn vị nào** và không suy rộng vượt ngoài khung đã xác minh.

## 20. Ghi nhớ

**Random sampling** chọn trực tiếp đơn vị từ tổng thể; **stratified sampling** chia tổng thể thành các tầng rồi lấy mẫu ngẫu nhiên **trong mỗi tầng**; **cluster sampling** rút các **cụm** trước rồi quan sát toàn bộ hoặc một phần đơn vị trong cụm. Ba cách đều có thể là thiết kế xác suất, nhưng cơ chế chọn, chi phí, độ chính xác và cách tính sai số khác nhau.

Với tổng thể giả định **24 tin**, tỷ lệ phản hồi thực là **13/24 ≈ 54,17%**. Những mẫu tính tay cho kết quả **50%, 62,5%, 58,33% hoặc 62,5%** tùy thiết kế và quan sát được; sự khác biệt không có nghĩa phương pháp nào “đã đo sai”. Điều cần kiểm tra là **đơn vị chọn, xác suất bao gồm, trọng số, phương sai thiết kế, độ đầy đủ khung và ý nghĩa của tỷ lệ được báo**. Khi các điều kiện này minh bạch, kết quả lấy mẫu mới có thể làm nền tảng tin cậy cho phân tích và khuyến nghị dựa trên dữ liệu trong **DATA_ANALYTICS**.
