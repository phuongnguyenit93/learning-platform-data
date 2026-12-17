# Thống kê từ, n-gram và cụm từ theo nhóm hoặc thời gian

## Mục tiêu học tập

Một đội sản phẩm nhận hàng nghìn phản hồi bằng tiếng Việt qua ứng dụng và website. Quản lý muốn biết: **vấn đề “không thanh toán được” có phổ biến hơn ở ứng dụng hay trên web, và có tăng qua các tháng không?** Nếu analyst chỉ đếm từ “thanh” hoặc biểu diễn một word cloud, câu trả lời có thể sai vì tiếng Việt có **từ nhiều âm tiết**, còn số phản hồi của từng kênh và từng tháng có thể khác nhau.

Bài học nằm trong chương **Phân tích văn bản** thuộc **DATA_ANALYTICS**. Phạm vi là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá, đối chiếu thống kê, phân khúc và xu hướng, rồi đưa ra khuyến nghị có căn cứ. Trọng tâm trực tiếp là **thống kê từ, n-gram và cụm từ theo nhóm hoặc thời gian**: chuẩn hóa văn bản, chọn đúng đơn vị đếm và mẫu số, tạo n-gram đúng ranh giới tài liệu, tính tỷ lệ, rồi phân biệt **biến động của ngôn ngữ quan sát** với **biến động thực của vấn đề kinh doanh**.

Sau bài này, người học có thể:

1. Xác định rõ **đơn vị phân tích** (phiếu hỗ trợ, tin nhắn, người dùng, phiên hoặc câu), nhóm, thời gian, ngôn ngữ và tập văn bản hợp lệ.
2. Giải thích vì sao **token**, **từ tiếng Việt**, **n-gram liên tiếp** và **cụm từ có ý nghĩa** không phải những khái niệm hoàn toàn trùng nhau.
3. Thiết lập quy trình làm sạch an toàn: Unicode NFC, chữ hoa/thường, dấu câu, từ nhiều âm tiết, phủ định, emoji, lỗi gõ, PII và bản tin mẫu.
4. Phân biệt **term frequency** (tổng lần xuất hiện), **document frequency** (số tài liệu chứa), **document prevalence** (tỷ lệ tài liệu chứa), **tần suất chuẩn hóa theo số token** và **tỷ lệ nhóm**.
5. Tự tính trên bộ dữ liệu **24 phiếu giả định**: **72 token**, **48 bigram occurrences**, **24 trigram occurrences**, cùng bảng counts theo kênh và tháng.
6. Kiểm tra cụm **“không thanh_toán được”** xuất hiện trong **10/24 phiếu**, ở **app 6/12 = 50%**, **web 4/12 ≈ 33,33%**; trong tháng 1–3 lần lượt **3/8, 3/8, 4/8**.
7. Phân tích khác nhau giữa **tăng tổng số lần nhắc** và **tăng tỷ lệ phản hồi có nhắc** khi lượng phản hồi, kênh hoặc cách lấy mẫu thay đổi.
8. Dùng SQL PostgreSQL, Python/pandas/Counter và R base để tái tạo bảng từ/ngram, chuẩn hóa theo nhóm/tháng và kiểm thử các bất biến.
9. Biết giới hạn của thống kê từ: phủ định, ngữ cảnh, sarcasm, boilerplate, duplicate tickets, nhiều ngôn ngữ, selection bias và multiple comparisons.
10. Thiết kế scorecard, dashboard, kiểm tra định nghĩa metric và diễn giải kết quả có độ bất định thay vì tự suy nguyên nhân từ một bảng từ khóa.

**Tất cả tên phiếu, ngày tháng và số liệu là tình huống giả định để học, không phải thông tin nội bộ hoặc dữ liệu khách hàng thật.** Bài này không có `PRACTICE_CONTEXT` riêng; không sử dụng nội dung cá nhân hoặc dữ liệu sản phẩm thực. Những từ được nối bằng dấu gạch dưới ở ví dụ là **kết quả tách từ thủ công theo quy ước bài học**, không phải câu chữ nguyên bản mà khách hàng sẽ nhìn thấy.

## 1. Từ câu hỏi kinh doanh đến bản thiết kế thống kê

### 1.1. Ba câu hỏi gần giống nhưng mẫu số khác nhau

Một người có thể hỏi:

- **Có bao nhiêu lần** cụm “không thanh toán được” xuất hiện? → *occurrence count*.
- **Có bao nhiêu phiếu hỗ trợ** có nhắc tới vấn đề đó? → *document frequency*.
- **Bao nhiêu phần trăm phiếu trong nhóm** có nhắc tới vấn đề đó? → *document prevalence*.

Các câu hỏi này có thể trả lời khác nhau nếu một phiếu lặp cụm từ ba lần hoặc một nhóm nhận gấp đôi phiếu so với nhóm khác. Trước khi viết truy vấn, chốt **grain** và **mẫu số**.

### 1.2. Data contract của ca minh họa

| Thành phần | Quy ước |
|---|---|
| Business question | Cụm “không thanh toán được” khác nhau giữa `app` và `web`, tháng 01–03/2026 ra sao? |
| Mỗi quan sát | **Một phiếu hỗ trợ có ID duy nhất**, không phải mỗi sự kiện UI hay mỗi lượt nhân viên trả lời |
| Tập phân tích | **24 phiếu giả định**, mỗi kênh 12 phiếu; mỗi kênh có 4 phiếu/tháng |
| Thời gian | Tháng theo `created_at` tại timezone nghiệp vụ `Asia/Ho_Chi_Minh` |
| Nhóm | `channel = app` hoặc `channel = web` |
| Dữ liệu văn bản | `raw_text` để hiển thị; `segmented_text` do ví dụ chuẩn hóa trước để đếm |
| Ngôn ngữ | Tiếng Việt; dấu tiếng Việt được giữ |
| Feature cơ bản | Unigram `n=1`, bigram `n=2`, trigram `n=3` |
| Đơn vị tỷ lệ chính | **Số phiếu chứa cụm / tổng số phiếu hợp lệ trong nhóm-tháng** |
| Trạng thái | Tất cả 24 phiếu được giả định hợp lệ, có nội dung và đã loại dữ liệu riêng tư |
| Bản ghi trùng | Mỗi ID chỉ xuất hiện một lần; câu giống nhau giữa hai ID **không** mặc định là một phiếu trùng |

**Nếu production có nhiều tin nhắn trong một phiếu**, phải quyết định thống kê trên **tin nhắn**, **toàn bộ hội thoại** hay **nội dung do khách gửi**. Không trộn câu trả lời của chatbot/nhân viên với phản hồi của khách mà không đặt scope, vì văn bản mẫu của nhân viên có thể lặp từ khóa hàng nghìn lần.

### 1.3. Chi phí của việc chọn sai grain

Giả sử một khách gửi ba tin trong một phiếu:

```text
"không thanh toán được"
"mình vẫn không thanh toán được"
"vẫn chưa thanh toán được"
```

Nếu đếm **tin nhắn**, có thể thấy vấn đề trong 3/3 tin; nếu đếm **phiếu**, chỉ có **1 phiếu** có vấn đề này. Nếu cộng toàn bộ occurrences, có thể có nhiều lượt nhắc hơn nữa. Không có phép đếm nào tự sai; sai là **dùng đơn vị của phép đếm A để trả lời câu hỏi B**.

**Chính sách nên ghi**: `ticket_id` làm khóa tài liệu, `created_month` làm thời gian và `channel` làm nhóm. Muốn thống kê trên user, cần khóa user ổn định và quy tắc nhiều phiếu/user; không tự coi 24 phiếu là 24 khách hàng.

### 1.4. Quy trình end-to-end

```mermaid
flowchart TD
    A["Câu hỏi: cụm từ nào tăng ở app/web?"] --> B["Khóa grain, group, month, denominator"]
    B --> C["Chọn văn bản thuộc phạm vi, loại PII"]
    C --> D["Normalize + segment từ tiếng Việt"]
    D --> E["Tạo unigram, bigram, trigram từng phiếu"]
    E --> F["Occurrence count, document frequency"]
    F --> G["Join mẫu số theo group/tháng"]
    G --> H["So tỷ lệ, volume và độ bất định"]
    H --> I["Đọc mẫu ngữ cảnh + kiểm nguồn và drift"]
    I --> J["Report giả thuyết, hạn chế, việc xác minh"]
```

Một pipeline tốt cần giữ **bản đồ từ raw text tới token và tài liệu nguồn** để kiểm toán lỗi tách từ. Khi đưa kết quả ra báo cáo, không trích nguyên văn phản hồi có thông tin riêng tư.

## 2. Token, từ tiếng Việt, n-gram và cụm từ

### 2.1. Từ và âm tiết trong tiếng Việt

Tiếng Việt thường dùng dấu cách **giữa các âm tiết**, nhưng nhiều **từ** gồm hai hoặc nhiều âm tiết:

| Dạng người đọc thấy | Tách bằng dấu cách | Tách từ theo bài học |
|---|---|---|
| `đăng nhập` | `đăng`, `nhập` | `đăng_nhập` |
| `thanh toán` | `thanh`, `toán` | `thanh_toán` |
| `tra cứu` | `tra`, `cứu` | `tra_cứu` |
| `giao diện` | `giao`, `diện` | `giao_diện` |

Nếu dùng `str.split()` trực tiếp lên raw Vietnamese text, kết quả thường là **chuỗi âm tiết/whitespace units**, chưa chắc là các từ theo nghĩa ngôn ngữ học. Trong bài, các chuỗi `segmented_text` đã được gắn dấu `_` bằng tay để mô phỏng đầu ra của một bộ tách từ; chỉ khi đó mới dùng `split()` để đếm token.

### 2.2. N-gram là gì?

Với một phiếu đã tách từ:

```text
không thanh_toán được
```

Ta thu được:

- **Unigram (n=1):** `không`, `thanh_toán`, `được`.
- **Bigram (n=2):** `không thanh_toán`, `thanh_toán được`.
- **Trigram (n=3):** `không thanh_toán được`.

Định nghĩa trên token sequence `w_1,\ldots,w_L`:

\[
\operatorname{ngram}_{n,i}
=(w_i,w_{i+1},\ldots,w_{i+n-1}),
\quad 1\le i\le L-n+1.
\]

Với tài liệu có `L` token, số **occurrences** n-gram liên tiếp là:

\[
\boxed{\max(0,L-n+1)}.
\]

**Không tạo n-gram vượt qua ranh giới hai phiếu hoặc hai câu** nếu nhiệm vụ phân tích cần ngữ cảnh của từng câu. Trong bộ toy, mỗi phiếu chỉ có một câu ba token, nên không phát sinh vấn đề dấu câu.

### 2.3. N-gram không tự là “cụm từ có nghĩa”

Các bigram sinh cơ học có thể gồm:

- `không thanh_toán`: mang dấu hiệu phủ định nhưng chưa đủ câu.
- `thanh_toán được`: nếu tách khỏi từ `không`, người đọc có thể hiểu **ngược** nghĩa cả câu.
- `rất chậm`: mô tả trải nghiệm chậm, nhưng không nói vấn đề thuộc `tra_cứu` hay `giao_diện`.

Trigram **`không thanh_toán được`** giữ thông tin ngữ nghĩa đầy đủ hơn một unigram `thanh_toán`. Tuy nhiên, ngữ cảnh vẫn có thể đảo nghĩa: “đã sửa lỗi không thanh toán được” không phải tình trạng hiện tại giống “hôm nay không thanh toán được”.

**N-gram là công cụ liệt kê mẫu liên tiếp; muốn kết luận chủ đề/ý định cần đọc ngữ cảnh, dùng nhãn hoặc kiểm tra chuyên môn.**

### 2.4. Các dạng đếm khác nhau

Với corpus `D` có `N` tài liệu, xét n-gram `g`:

\[
\operatorname{TF}(g)=
\sum_{d\in D}\operatorname{count}(g,d)
\]

là **tổng số lần xuất hiện trong corpus**.

\[
\operatorname{DF}(g)=
\sum_{d\in D}\mathbf 1[
\operatorname{count}(g,d)>0]
\]

là **số tài liệu có ít nhất một lần nhắc**.

\[
\boxed{
\operatorname{DocPrevalence}(g)=
\frac{\operatorname{DF}(g)}{N}
}
\]

là **tỷ lệ tài liệu có nhắc**.

Với số lượng token `T` của corpus:

\[
\operatorname{RatePer1000Tokens}(g)=
1000\,\frac{\operatorname{TF}(g)}{T}.
\]

**TF không bị chặn bởi N**, vì một phiếu có thể lặp một cụm nhiều lần. **DF≤N**. Trong toy 24 phiếu, mỗi token/ngram không lặp trong cùng phiếu nên **TF=DF cho các mẫu đang đếm**; điều này chỉ đúng **do cách dựng dữ liệu**.

### 2.5. Một ví dụ phân biệt TF và DF ngoài bộ toy

Giả sử có **3 phiếu**, n-gram `thanh_toán lỗi` xuất hiện:

- Phiếu A: 3 lần.
- Phiếu B: 1 lần.
- Phiếu C: 0 lần.

Khi đó:

\[
\operatorname{TF}=3+1+0=\boxed{4},
\quad
\operatorname{DF}=\boxed{2},
\quad
\operatorname{Prevalence}=2/3\approx66{,}67\%.
\]

**Đây là một ví dụ độc lập, không cộng vào 24 phiếu ở mục 3.** Nếu báo “4 phiếu gặp lỗi” là sai: chỉ **2 phiếu** có nhắc.

### 2.6. Những lựa chọn chuẩn hóa không trung tính về ngữ nghĩa

- **Giữ phủ định:** `không`, `chưa`, `chẳng`, `không thể` có thể quyết định ý nghĩa. Loại “stopwords” mù quáng sẽ làm `không thanh_toán được` thành `thanh_toán` + `được`.
- **Giữ dấu tiếng Việt:** `lỗi` khác `lõi`; bỏ dấu có thể hợp nhất từ khác nghĩa.
- **Unicode normalization:** dùng NFC nhất quán để ký tự có dấu kết hợp và ký tự dựng sẵn được so như nhau.
- **Punctuation/emoji:** dấu “?”/“!” và emoji có thể biểu thị cảm xúc; quy tắc giữ/bỏ phải theo câu hỏi.
- **Case:** lowercase phù hợp nhiều thống kê, nhưng có thể làm mất phân biệt tên viết tắt/nhãn sản phẩm.
- **Typos/viết tắt:** “ko”, “kh”, “k” có thể mang nghĩa “không”; mapping cần được kiểm trên dữ liệu thật, tránh sửa nhầm.
- **Câu mẫu/boilerplate:** template tự động có thể áp đảo top terms; cần tách nội dung khách gửi với auto replies.

**Phải phiên bản hóa tokenizer, normalization và stopword policy**. Nếu pipeline tách từ thay đổi giữa hai tháng, n-gram count cũng có thể thay dù nội dung thực tế không đổi.

## 3. Dữ liệu học tập: 24 phiếu, 2 nhóm, 3 tháng

### 3.1. Bốn câu mẫu đã tách từ

| Mã mẫu | Câu tiếng Việt | `segmented_text` (3 token) | Ý nghĩa mô tả |
|---|---|---|---|
| **T1** | không đăng nhập được | `không đăng_nhập được` | Gặp trở ngại đăng nhập |
| **T2** | không thanh toán được | `không thanh_toán được` | Gặp trở ngại thanh toán |
| **T3** | tra cứu rất chậm | `tra_cứu rất chậm` | Tra cứu chậm |
| **T4** | giao diện rất chậm | `giao_diện rất chậm` | Giao diện chậm |

**Cách đọc underscore:** `đăng_nhập`, `thanh_toán`, `tra_cứu`, `giao_diện` là **mỗi cụm một token từ**. Đây là mapping minh họa có thể kiểm toán; một tokenizer thực tế có thể chọn segmentation khác, và khi đổi tokenizer phải **tái tính lại toàn bộ chuỗi**.

### 3.2. Danh sách 24 phiếu — mỗi hàng có một ID riêng

| ID | Kênh | Tháng (2026) | Mẫu | `segmented_text` |
|---|---|---|---|---|
| A01 | app | 01 | T1 | `không đăng_nhập được` |
| A02 | app | 01 | T1 | `không đăng_nhập được` |
| A03 | app | 01 | T2 | `không thanh_toán được` |
| A04 | app | 01 | T4 | `giao_diện rất chậm` |
| A05 | app | 02 | T1 | `không đăng_nhập được` |
| A06 | app | 02 | T2 | `không thanh_toán được` |
| A07 | app | 02 | T2 | `không thanh_toán được` |
| A08 | app | 02 | T4 | `giao_diện rất chậm` |
| A09 | app | 03 | T1 | `không đăng_nhập được` |
| A10 | app | 03 | T2 | `không thanh_toán được` |
| A11 | app | 03 | T2 | `không thanh_toán được` |
| A12 | app | 03 | T2 | `không thanh_toán được` |
| W01 | web | 01 | T2 | `không thanh_toán được` |
| W02 | web | 01 | T2 | `không thanh_toán được` |
| W03 | web | 01 | T3 | `tra_cứu rất chậm` |
| W04 | web | 01 | T3 | `tra_cứu rất chậm` |
| W05 | web | 02 | T1 | `không đăng_nhập được` |
| W06 | web | 02 | T2 | `không thanh_toán được` |
| W07 | web | 02 | T3 | `tra_cứu rất chậm` |
| W08 | web | 02 | T3 | `tra_cứu rất chậm` |
| W09 | web | 03 | T2 | `không thanh_toán được` |
| W10 | web | 03 | T3 | `tra_cứu rất chậm` |
| W11 | web | 03 | T3 | `tra_cứu rất chậm` |
| W12 | web | 03 | T3 | `tra_cứu rất chậm` |

**Hai phiếu có nội dung y hệt nhau nhưng ID khác nhau vẫn được đếm là hai phiếu** trong toy. Trong thực tế, phải kiểm tra **duplicate records** do retry, import hoặc ticket merge, nhưng không gộp phản hồi giống nhau của **hai khách khác nhau** chỉ vì text trùng.

### 3.3. Kiểm tra số phiếu theo nhóm/tháng

| Kênh | Tháng 01 | Tháng 02 | Tháng 03 | Tổng |
|---|---:|---:|---:|---:|
| **app** | **4** | **4** | **4** | **12** |
| **web** | **4** | **4** | **4** | **12** |
| **Tổng** | **8** | **8** | **8** | **24** |

Tất cả phiếu trong toy có **3 token, 2 bigram occurrences và 1 trigram occurrence**. Vậy:

\[
\boxed{
\text{Unigram occurrences}=24\times3=72
},
\]

\[
\boxed{
\text{Bigram occurrences}=24\times2=48
},
\]

\[
\boxed{
\text{Trigram occurrences}=24\times1=24
}.
\]

Đây là **tổng occurrences của mọi loại n-gram**, không phải số **loại n-gram duy nhất**. Phải phân biệt vocabulary size với total counts.

### 3.4. Đếm số phiếu theo mã mẫu

| Kênh / tháng | T1 | T2 | T3 | T4 | Tổng |
|---|---:|---:|---:|---:|---:|
| app / 01 | 2 | 1 | 0 | 1 | **4** |
| app / 02 | 1 | 2 | 0 | 1 | **4** |
| app / 03 | 1 | 3 | 0 | 0 | **4** |
| web / 01 | 0 | 2 | 2 | 0 | **4** |
| web / 02 | 1 | 1 | 2 | 0 | **4** |
| web / 03 | 0 | 1 | 3 | 0 | **4** |
| **Tổng** | **5** | **10** | **7** | **2** | **24** |

Ví dụ tính trực tiếp T2:

\[
\operatorname{count}(T2)
=1+2+3+2+1+1=\boxed{10}.
\]

T1: `2+1+1+0+1+0=5`; T3: `0+0+0+2+2+3=7`; T4: `1+1+0+0+0+0=2`.

**Cần giữ bảng mẫu này làm nguồn đối soát xuyên suốt SQL/Python/R**: mọi phép tính thống kê phải khớp với đúng 24 IDs; không sinh thêm phản hồi hoặc ngầm lọc riêng một nhóm.

## 4. Tính thủ công unigram, bigram và trigram

### 4.1. Unigram: tám token duy nhất

Từ số lần mỗi mẫu xuất hiện `T1=5`, `T2=10`, `T3=7`, `T4=2`:

- T1 đóng góp `không,đăng_nhập,được`: mỗi token tăng **5**.
- T2 đóng góp `không,thanh_toán,được`: mỗi token tăng **10**.
- T3 đóng góp `tra_cứu,rất,chậm`: mỗi token tăng **7**.
- T4 đóng góp `giao_diện,rất,chậm`: mỗi token tăng **2**.

| Token | Corpus TF (lượt token) | Document frequency (phiếu) | Tỷ lệ 24 phiếu có chứa |
|---|---:|---:|---:|
| **không** | **15** | **15** | **62,50%** |
| **được** | **15** | **15** | **62,50%** |
| **thanh_toán** | **10** | **10** | **41,67%** |
| **rất** | **9** | **9** | **37,50%** |
| **chậm** | **9** | **9** | **37,50%** |
| **tra_cứu** | **7** | **7** | **29,17%** |
| **đăng_nhập** | **5** | **5** | **20,83%** |
| **giao_diện** | **2** | **2** | **8,33%** |
| **Tổng lượt unigram** | **72** | — | — |

Kiểm tra:

\[
\boxed{15+15+10+9+9+7+5+2=72}.
\]

**Số loại unigram khác nhau là 8, không phải 72**. Không cộng cột DF để suy số phiếu, bởi một phiếu chứa ba token nên được tính vào **nhiều** DF.

### 4.2. Vì sao không nên loại “không” theo stopword list chung?

Trong corpus này, **`không` là một trong hai token phổ biến nhất**, nhưng nó là **dấu phủ định**:

```text
không thanh_toán được
không đăng_nhập được
```

Nếu bỏ `không`, n-gram trở thành:

```text
thanh_toán được
đăng_nhập được
```

Hai chuỗi còn lại có thể bị hiểu là **thao tác thành công**. Vì vậy danh sách stopwords được thiết kế cho tìm kiếm thông tin tổng quát **không tự phù hợp với phân tích sự cố**. Nếu cần rút gọn vocabulary, hãy kiểm chất lượng các cụm liên quan trước và sau normalization.

### 4.3. Bigram: bảy loại, 48 lượt

Từ bốn mẫu, có bảy bigram khác nhau:

| Bigram | Cách tính | TF | DF |
|---|---|---:|---:|
| **không thanh_toán** | T2 | **10** | 10 |
| **thanh_toán được** | T2 | **10** | 10 |
| **rất chậm** | T3 + T4 | **9** | 9 |
| **tra_cứu rất** | T3 | **7** | 7 |
| **không đăng_nhập** | T1 | **5** | 5 |
| **đăng_nhập được** | T1 | **5** | 5 |
| **giao_diện rất** | T4 | **2** | 2 |
| **Tổng bigram occurrences** | — | **48** | — |

\[
\boxed{10+10+9+7+5+5+2=48}.
\]

**Không lấy bigram `thanh_toán được` làm bằng chứng thanh toán thành công**: nó xuất hiện trong câu **`không thanh_toán được`**. Đây là một ví dụ vì sao **trigram** giữ ngữ cảnh tốt hơn cho một số câu hỏi.

### 4.4. Trigram: bốn mẫu bằng đúng bốn loại

| Trigram | TF | DF | Document prevalence |
|---|---:|---:|---:|
| **không thanh_toán được** | **10** | 10 | **41,67%** |
| **tra_cứu rất chậm** | **7** | 7 | **29,17%** |
| **không đăng_nhập được** | **5** | 5 | **20,83%** |
| **giao_diện rất chậm** | **2** | 2 | **8,33%** |
| **Tổng** | **24** | — | — |

\[
\boxed{10+7+5+2=24}.
\]

Trong toy, mỗi phiếu có đúng một trigram, nên các tỷ lệ ở đây **tình cờ cộng thành 100%**. Trong corpus văn bản thật:

- Một phiếu dài có thể chứa **nhiều trigram khác nhau**.
- Một phiếu có thể chứa **hai vấn đề** cùng lúc.
- Các prevalence **không cần** và thường **không** cộng thành 100%.
- Một n-gram có thể xuất hiện lặp nhiều lần trong một phiếu, khi đó TF>DF.

### 4.5. “Rất chậm” có nghĩa khác theo bigram và trigram

Bigram **`rất chậm`** xuất hiện **9 lần**, nhưng bị phân thành:

\[
\operatorname{count}(
\text{`tra_cứu rất chậm`})=7,
\]

\[
\operatorname{count}(
\text{`giao_diện rất chậm`})=2.
\]

Nếu quản lý chỉ thấy top bigram **“rất chậm”**, họ chưa biết nên cải thiện **tra cứu** hay **giao diện**. Trigram đưa thêm ngữ cảnh hoạt động cần kiểm tra.

**Tuy nhiên, một câu mẫu có cụm “rất chậm” không định lượng độ trễ thực tế**. Để khuyến nghị tối ưu hiệu suất, phải đối chiếu với latency logs, phân vị thời gian và trải nghiệm người dùng; từ khóa là tín hiệu định hướng điều tra.

### 4.6. Tỷ lệ theo vị trí n-gram và tỷ lệ phiếu khác nhau

Với unigram `không`:

\[
\operatorname{ShareOfTokens}(\text{`không`})
=15/72\approx\boxed{20{,}83\%}.
\]

Nhưng:

\[
\operatorname{DocPrevalence}(\text{`không`})
=15/24=\boxed{62{,}5\%}.
\]

Với bigram `rất chậm`:

\[
\operatorname{ShareOfBigramPositions}
=9/48=\boxed{18{,}75\%},
\]

trong khi:

\[
\operatorname{DocPrevalence}(\text{`rất chậm`})
=9/24=\boxed{37{,}5\%}.
\]

Với trigram `không thanh_toán được`:

\[
\operatorname{ShareOfTrigramPositions}
=10/24=\boxed{41{,}67\%}.
\]

**Cùng một numerator nhưng ba denominator tạo ba câu hỏi khác nhau.** Không so ShareOfTokens của một từ với DocPrevalence của một cụm như thể đều là tỷ lệ phiếu.

### 4.7. Quy tắc kiểm toán tổng số n-gram

Nếu mỗi tài liệu `d` có `L_d` token sau tách từ:

\[
\boxed{
\sum_g TF_n(g)
=\sum_{d\in D}\max(0,L_d-n+1).
}
\]

Với toy mọi `L_d=3`:

- `n=1`: `24×3=72`.
- `n=2`: `24×2=48`.
- `n=3`: `24×1=24`.
- `n=4`: `24×0=0`.

**Nếu code đếm được 71 unigram hoặc 49 bigram**, nhiều khả năng có lỗi tokenization, ranh giới tài liệu hoặc duplicate. Đây là phép kiểm chất lượng hữu ích vì có thể tính mà không cần biết từng từ trong báo cáo.

## 5. So sánh n-gram giữa hai kênh

### 5.1. Không so chỉ bằng số lượt khi kích thước nhóm khác nhau

Trong toy, cả hai kênh có **12 phiếu**, nên raw counts và prevalence có cùng thứ tự. Nhưng khi **app có 12 phiếu, web có 120 phiếu** trong một kịch bản khác, 20 lượt xuất hiện ở web có thể ít phổ biến hơn 6 lượt ở app. Vì vậy cần ít nhất:

\[
\boxed{
p(g\mid kênh)=
\frac{\#\{\text{phiếu của kênh chứa }g\}}
{\#\{\text{phiếu hợp lệ của kênh}\}}.
}
\]

Trong bảng chính của bài, hai nhóm có cùng size 12 nên dễ kiểm toán số học. Điều ấy **không chứng minh** mọi tập dữ liệu kênh đều cân bằng.

### 5.2. Cụm “không thanh_toán được”: app và web

Từ bảng mã mẫu:

\[
\operatorname{DF}_{app}(\text{T2})
=1+2+3=\boxed{6},
\]

\[
\operatorname{DF}_{web}(\text{T2})
=2+1+1=\boxed{4}.
\]

Mẫu số đều là 12:

\[
p_{app}=\frac6{12}=\boxed{50\%},
\]

\[
p_{web}=\frac4{12}\approx\boxed{33{,}33\%}.
\]

Chênh tỷ lệ **app − web**:

\[
\boxed{
50\%-33{,}33\%\approx16{,}67
\text{ điểm phần trăm (pp)}.
}
\]

Tỷ số prevalence:

\[
\boxed{
\frac{6/12}{4/12}=1{,}5.
}
\]

**Không nói “app bị lỗi thanh toán nhiều hơn web 50%” như kết luận về tất cả người dùng.** Trong bộ **phiếu hỗ trợ giả định**, tỷ lệ có nhắc T2 ở app gấp 1,5 lần web. Dữ liệu phản hồi là một **mẫu được chọn lọc bởi hành vi gửi ticket**, không phải toàn bộ giao dịch thành công/thất bại trên từng kênh.

### 5.3. Cụm “rất chậm”: web khác app thế nào?

Các mẫu T3/T4 chứa bigram `rất chậm`.

- **App:** T4=2, T3=0 → **2/12 ≈ 16,67%** phiếu có `rất chậm`.
- **Web:** T3=7, T4=0 → **7/12 ≈ 58,33%** phiếu có `rất chậm`.

Chênh web − app:

\[
\boxed{
7/12-2/12=5/12\approx41{,}67\text{ pp}.
}
\]

Tuy vậy, trigram cụ thể cho thấy:

- Web nói **`tra_cứu rất chậm`** (7/12).
- App nói **`giao_diện rất chậm`** (2/12).

**Nếu chỉ lập báo cáo bigram “rất chậm” rồi kết luận hai nhóm bị cùng một lỗi**, rất có thể đội điều tra sẽ đi sai hướng. Phân tích theo cụm đủ dài hoặc đọc ngữ cảnh giúp tách hai loại vấn đề.

### 5.4. Bảng so sánh nhóm có mẫu số tường minh

| Cụm từ / n-gram | App (n=12) | Web (n=12) | App % | Web % | Chênh app−web |
|---|---:|---:|---:|---:|---:|
| `không thanh_toán được` | **6** | **4** | **50,00%** | **33,33%** | **+16,67 pp** |
| `không đăng_nhập được` | **4** | **1** | **33,33%** | **8,33%** | **+25,00 pp** |
| `tra_cứu rất chậm` | **0** | **7** | **0,00%** | **58,33%** | **−58,33 pp** |
| `giao_diện rất chậm` | **2** | **0** | **16,67%** | **0,00%** | **+16,67 pp** |
| Bigram `rất chậm` | **2** | **7** | **16,67%** | **58,33%** | **−41,67 pp** |

**Cột chênh dùng điểm phần trăm**. Nếu viết “tăng 16,67%” thay cho “chênh 16,67 pp”, người đọc có thể hiểu thành relative change, vốn là số khác. Nên ghi cả numerator/denominator.

### 5.5. Cần phân biệt tỷ lệ trong ticket với tỷ lệ trong toàn bộ người dùng

Giả sử app có 1.000.000 phiên nhưng 12 tickets được lấy mẫu; web có 10.000 phiên nhưng cũng 12 tickets. Khi ấy tỷ lệ **6/12 và 4/12** chỉ so trong tập tickets, không nói điều gì chắc chắn về **xác suất một phiên gặp lỗi**. Muốn đo lỗi thanh toán thật cần:

- Số payment attempts và payment failures ở mỗi kênh.
- Cơ chế đo success/failure và dedup theo transaction ID.
- Quy trình người dùng quyết định gửi ticket.
- Coverage của support channel/app version.

**Text analytics giúp phát hiện vấn đề đang được phản ánh**, nhưng không thay thế telemetry hoặc thí nghiệm khi cần đo prevalence trong toàn bộ người dùng.

### 5.6. So nhóm với nhiều cụm từ có thể gây “cherry-picking”

Nếu analyst thử hàng nghìn n-gram và chỉ trình bày những cụm có chênh lớn nhất, kết quả dễ chứa nhiều dao động ngẫu nhiên. Nên:

1. Chọn trước **một số nhóm/cụm theo câu hỏi kinh doanh** nếu có giả thuyết.
2. Nếu làm discovery, ghi đó là **khám phá giả thuyết**, không phải kết luận xác nhận.
3. Dùng minimum document frequency và **confidence intervals** phù hợp.
4. Với nhiều phép kiểm định, xem xét **FDR (Benjamini–Hochberg)** hoặc thiết kế validation độc lập.
5. Kiểm **sample-size, multiple tickets/user, sự phụ thuộc theo ngày và channel mix**.

Với **6/12 so 4/12**, mẫu quá nhỏ để đưa ra kết luận chắc chắn về khác biệt population. Chênh 16,67 pp là **mô tả chính xác 24 phiếu**, không tự là hiệu ứng thống kê đáng tin.

## 6. Thống kê theo thời gian: số lượt, tỷ lệ và xu hướng

### 6.1. Tỷ lệ cụm T2 qua ba tháng

Từ 24 phiếu:

| Tháng 2026 | Tổng phiếu | Phiếu có T2 | Document prevalence |
|---|---:|---:|---:|
| **01** | **8** | **3** | **37,50%** |
| **02** | **8** | **3** | **37,50%** |
| **03** | **8** | **4** | **50,00%** |
| **Tổng** | **24** | **10** | **41,67%** |

Tỷ lệ tháng 03 trừ tháng 02:

\[
\boxed{
50\%-37{,}5\%=+12{,}5\text{ pp}.
}
\]

Relative change từ tháng 02 sang tháng 03:

\[
\frac{0{,}50-0{,}375}{0{,}375}
=\frac13\approx\boxed{+33{,}33\%}.
\]

**+12,5 pp và +33,33% là hai cách mô tả khác nhau của cùng một thay đổi tỷ lệ**. Không gọi 12,5 pp là “tăng 12,5%” nếu không muốn người đọc nhầm.

### 6.2. Nhìn từng kênh thay vì một đường tổng

| Kênh | Tháng 01 | Tháng 02 | Tháng 03 |
|---|---:|---:|---:|
| **app**: T2 / 4 phiếu | **1/4 = 25%** | **2/4 = 50%** | **3/4 = 75%** |
| **web**: T2 / 4 phiếu | **2/4 = 50%** | **1/4 = 25%** | **1/4 = 25%** |
| **Gộp**: T2 / 8 phiếu | **3/8 = 37,5%** | **3/8 = 37,5%** | **4/8 = 50%** |

Trong toy, tỷ lệ T2 ở **app tăng qua ba tháng**, còn web giảm từ tháng 01 rồi đứng ở 25%. Tổng gộp có thể **che biến động trái chiều giữa kênh**. Dù dữ liệu mỗi kênh/tháng có cùng mẫu số 4 trong toy, ngoài thực tế còn cần kiểm tỷ trọng kênh, chiến dịch thu thập phản hồi và thay đổi sản phẩm.

### 6.3. Cụm tra cứu chậm trên web qua thời gian

Ở web, `tra_cứu rất chậm` xuất hiện:

\[
\text{Tháng 01: }2/4=\boxed{50\%},
\]

\[
\text{Tháng 02: }2/4=\boxed{50\%},
\]

\[
\text{Tháng 03: }3/4=\boxed{75\%}.
\]

Đây là tăng **25 pp** từ tháng 02 sang 03 trong nhóm web của toy. Một phần trong thực tế có thể do **search latency tăng**, cũng có thể do **lượt khách gặp lỗi chọn gửi ticket nhiều hơn**, thay đổi từ ngữ hoặc thay đổi volume/mix. Nên kiểm chứng với thời gian phản hồi tra cứu ở hệ thống tương ứng.

### 6.4. Raw count tăng không nhất thiết prevalence tăng

**Kịch bản minh họa khác, không nhập vào 24 phiếu**:

- Tháng A: 10 phiếu, 4 phiếu có cụm `thanh_toán lỗi` → **40%**.
- Tháng B: 100 phiếu, 20 phiếu có cụm `thanh_toán lỗi` → **20%**.

Raw count tăng từ **4 lên 20** (gấp 5), nhưng **tỷ lệ phiếu nhắc giảm từ 40% xuống 20%**. Nếu chỉ vẽ absolute mentions, dashboard có thể khiến người xem hiểu nhầm tỷ trọng vấn đề tăng.

**Luôn báo cùng lúc numerator và denominator**, nhất là khi traffic/ticket volume biến động theo chiến dịch, sự cố, thời vụ hoặc thay đổi form hỗ trợ.

### 6.5. Nhìn tháng chưa hoàn chỉnh

Nếu hôm nay là ngày thứ 10 của tháng, số phiếu của tháng hiện tại **không so trực tiếp với cả tháng trước**. Những lựa chọn:

- Chỉ so các **tháng đã hoàn chỉnh**.
- So **cùng số ngày đầu tháng** ở các kỳ khác nhau, nếu hợp lý.
- Dùng daily/weekly rate sau khi tính exposure, điều chỉnh weekday và holiday.
- Gắn nhãn **provisional** cho tháng đang diễn ra; không mô tả như full-month trend.

Trong toy cả tháng 01–03 đã hoàn chỉnh và có 8 phiếu mỗi tháng, nên không có vấn đề incomplete period. Nhưng **các giả định này cần được kiểm tra ở dữ liệu thực**.

### 6.6. Thời gian nào dùng để gán tháng?

Một ticket có:

```text
created_at = 2026-02-28 23:50 +07
ingested_at = 2026-03-01 00:10 +07
```

Nếu mục tiêu là **phản hồi khách tạo theo tháng**, ticket thuộc **tháng 02**, không phải tháng 03. Nếu mục tiêu là **data pipeline freshness**, ingestion timestamp lại quan trọng. Đừng gộp chúng vào một trường:

- `created_at`: thời điểm nguồn nghiệp vụ.
- `ingested_at`: thời điểm ETL/warehouse nhận.
- `as_of_at`: snapshot báo cáo đã khóa.

**Replay/backfill có thể tạo “tăng n-gram” giả đúng ngày tải lại dữ liệu** nếu báo theo ingestion month.

### 6.7. Tỷ lệ không phải bằng chứng causal

Trong toy, tỷ lệ T2 ở app tăng từ **25%** (tháng 01) lên **75%** (tháng 03). Chỉ từ bảng đó **không thể suy bản cập nhật app gây lỗi thanh toán**, vì:

- Không có dữ liệu về bản phát hành thực và phân nhóm rollout.
- Không có mẫu khách không gửi ticket.
- Chỉ có **4 phiếu app mỗi tháng**.
- Có thể thay đổi thông điệp/giao diện support, campaign hoặc lượng giao dịch.

Đây là **một tín hiệu ưu tiên kiểm tra**: đối soát payment error logs, app versions, số giao dịch và funnel trước khi gán nguyên nhân.

## 7. Tiền xử lý tiếng Việt và kiểm soát chất lượng dữ liệu

### 7.1. Đường đi từ raw text đến n-gram

```mermaid
flowchart LR
    A["Raw text + ticket_id"] --> B["Kiểm phạm vi người viết và dữ liệu"]
    B --> C["Loại/che PII theo chính sách"]
    C --> D["Normalize Unicode, case, khoảng trắng"]
    D --> E["Sentence split khi cần"]
    E --> F["Vietnamese word segmentation"]
    F --> G["Tokenize, giữ phủ định"]
    G --> H["N-gram trong từng câu/ticket"]
    H --> I["Occurrence count + unique ticket IDs"]
    I --> J["Join mẫu số theo channel/tháng"]
```

Một pipeline có thể kiểm toán nên giữ bản đồ từ raw text tới tokens và nguồn tài liệu tương ứng, nhưng **không xuất phản hồi có thông tin riêng tư vào báo cáo**. Chỉ dùng dữ liệu được phép, ẩn danh trước khi trích mẫu; không gọi dịch vụ NLP bên ngoài nếu quyền xử lý dữ liệu không cho phép.

### 7.2. Unicode, lowercasing và khoảng trắng

Hai chuỗi tiếng Việt **nhìn giống nhau** có thể dùng các mã Unicode khác nhau: một ký tự có dấu dựng sẵn hoặc chữ cơ sở + dấu combining. Trong Python có thể dùng `unicodedata.normalize("NFC", text)` để chuẩn hóa. Ngoài ra:

- Chuẩn hóa tab, newline và chuỗi nhiều dấu cách.
- Lowercase khi bài toán cho phép; tên riêng/nhãn sản phẩm đôi khi cần giữ hoa.
- Ghi quy tắc với dấu câu, URL, số điện thoại, emoji và mã giao dịch.
- Giữ dấu tiếng Việt: `lỗi` khác `lõi` và nhiều cặp từ khác nghĩa.
- Mọi mapping “ko”, “k0”, “kh”, “không” cần được **đánh giá trên mẫu thật**, tránh hợp nhất sai.

**Một tokenizer chạy khác phiên bản ở tháng 03 có thể tạo “n-gram tăng” giả tạo** dù câu chữ nguồn không đổi. Phải lưu phiên bản segmentation và chuẩn hóa, hoặc backfill toàn bộ lịch sử dưới một pipeline.

### 7.3. Ranh giới câu, tin nhắn và người viết

Ví dụ:

```text
Tôi không thanh toán được. Giao diện lại rất chậm!
```

Nếu nối mọi token trước khi sinh bigram, có thể xuất hiện cặp `được giao_diện` **băng qua hai câu**, ít có nghĩa. Nếu một ticket chứa cả tin người dùng và mẫu phản hồi tự động của nhân viên, một thống kê gộp có thể tạo nhiều cụm không phải phản ánh vấn đề thật.

**Khuyến nghị:** chốt ranh giới cho phép n-gram (câu, tin nhắn, ticket), chỉ lấy đúng người viết/phạm vi nội dung, và gắn metadata `speaker`/`message_type` khi cần. Toy có một câu mỗi ticket, không có cross-sentence grams.

### 7.4. Boilerplate và câu mẫu tự động

Một phần nội dung thường lặp:

```text
Xin chào quý khách, chúng tôi đã tiếp nhận yêu cầu.
Mã yêu cầu: ...
Vui lòng giữ liên hệ để nhận hỗ trợ.
```

Nếu nạp cả câu tự động, top tokens có thể phản ánh **template hỗ trợ**, không phải vấn đề khách báo. Thay vì thêm chúng vào stopwords một cách tùy tiện, cần tách **message_source**; loại form labels, signature, menu kỹ thuật theo rule có version, và công bố phần corpus bị lọc.

### 7.5. Duplicate records khác phản hồi trùng nội dung

Hai tình huống:

1. **Một `ticket_id` bị ingest hai lần** do retry → dedup theo business key/snapshot, tránh nhân count.
2. **Hai khách khác nhau viết cùng câu** nhưng có hai ticket IDs → thường **giữ cả hai** nếu mục tiêu đo số phiếu, không xóa vì text trùng.

Nếu một người gửi nhiều phiếu cùng một vấn đề, có thể báo thêm `unique_users_with_phrase`, nhưng chỉ khi có user ID và quyền xử lý hợp lệ. **Số ticket không mặc nhiên bằng số người.**

### 7.6. Thống kê độ dài tài liệu

Nếu tháng 01 có phiếu dài trung bình 5 token, tháng 03 là 100 token, tổng TF của nhiều cụm có thể tăng **do văn bản dài hơn**, dù số phiếu chứa cụm không đổi. Nên theo dõi:

- Tổng token và phân phối độ dài phiếu.
- `TF/total_tokens` hoặc `TF/eligible_ngram_positions`.
- `DF/number_of_eligible_documents`.
- Tỷ lệ missing/empty texts, bot templates và nội dung không phải tiếng Việt.

Trong toy mọi phiếu có 3 token, nên tổng **72/48/24** dễ kiểm. Với dữ liệu thật, **TF và DF thường khác nhau**.

### 7.7. Quality gates trước khi xuất biểu đồ

1. Tổng bản ghi raw và số IDs duy nhất khớp.
2. Tháng/nhóm không rỗng hoặc có chính sách xử lý missing rõ ràng.
3. Raw text → segmented text được kiểm bằng mẫu đã ẩn danh.
4. Các từ phủ định và ngữ nghĩa lĩnh vực không bị loại do stopwords.
5. Số n-gram windows bằng `\sum_d\max(0,L_d-n+1)`.
6. `DF(g)≤N` và `TF(g)≥DF(g)` đối với mỗi term/ngram.
7. Mẫu số **lấy từ bảng tài liệu** thay vì số dòng token/ngram.
8. Các tháng so sánh dùng **cùng tokenizer, selection policy và timezone**.
9. Khi top n-gram thay đổi, đọc mẫu ngữ cảnh trước khi khuyến nghị.
10. Lưu phiên bản pipeline và snapshot để tái tạo kết quả.

## 8. Frequency, TF-IDF và suy luận từ một corpus nhỏ

### 8.1. Nên chọn metric nào?

| Câu hỏi | Metric chính | Giới hạn |
|---|---|---|
| Bao nhiêu lượt cụm được viết? | TF/occurrence count | Bị chi phối bởi phiếu dài/lặp nhiều lần |
| Bao nhiêu phiếu có nhắc vấn đề? | DF/unique ticket IDs | Không nói mức độ nghiêm trọng |
| Bao nhiêu % phiếu của app nhắc cụm? | DF app / số phiếu app | Selection bias của kênh hỗ trợ |
| Ngôn ngữ chiếm bao nhiêu trong corpus? | TF/tổng token hoặc positions | Không phải tỷ lệ khách gặp vấn đề |
| Từ nào phân biệt tài liệu trong tìm kiếm? | TF-IDF | Không phải tác động kinh doanh |
| Có chủ đề thanh toán nào đang phổ biến? | Lexicon/topic classification | Cần gộp diễn đạt và kiểm ngữ cảnh |

**Không dùng word cloud làm căn cứ duy nhất** cho quyết định sản phẩm; biểu đồ từ phổ biến thường thiếu denominator, thời gian, provenance và câu gốc.

### 8.2. TF-IDF chỉ là một dạng trọng số

Một định nghĩa IDF có smoothing:

\[
\boxed{
\operatorname{IDF}(g)=
\log\left(\frac{1+N}{1+\operatorname{DF}(g)}\right)+1.
}
\]

Với `N=24` và trigram `không thanh_toán được` xuất hiện ở 10 ticket:

\[
\operatorname{IDF}
=\log(25/11)+1\approx\boxed{1{,}821}.
\]

Với trigram `giao_diện rất chậm` xuất hiện ở 2 ticket:

\[
\operatorname{IDF}
=\log(25/3)+1\approx\boxed{3{,}120}.
\]

Trigram hiếm có IDF **cao hơn**, không có nghĩa vấn đề giao diện **phổ biến hơn** hoặc gây thiệt hại lớn hơn. Nếu câu hỏi là **tỷ lệ phiếu có lỗi thanh toán**, `DF/N` phù hợp hơn TF-IDF. Các thư viện còn có thể dùng normalize TF/IDF khác nhau; báo rõ `smooth_idf`, `norm` và tokenization.

### 8.3. N-gram và chủ đề/ý định không đồng nghĩa

Các cụm:

- `không thanh_toán được`.
- `thanh_toán thất_bại`.
- `trả_tiền bị lỗi`.

có thể cùng thuộc **chủ đề thanh toán**, nhưng chúng là **n-gram khác nhau**. Nếu bài toán cần tỷ lệ **phiếu có vấn đề thanh toán**, phải xây lexicon/categorizer với mapping, đánh giá false positives/false negatives rồi **dedup ở cấp ticket×topic**. Một phiếu chứa hai cụm đồng nghĩa vẫn chỉ nên tính **một phiếu** cho prevalence topic đó.

### 8.4. Chênh 6/12 và 4/12 có chắc chắn không?

Trong bộ toy, **chênh lệch 16,67 pp** là chính xác theo 24 phiếu. Nếu tạm xem 12 phiếu mỗi kênh là mẫu Bernoulli độc lập, standard error xấp xỉ của hiệu tỷ lệ:

\[
\widehat{SE}(\hat p_{app}-\hat p_{web})
=\sqrt{
\frac{0{,}5(1-0{,}5)}{12}
+\frac{(1/3)(1-1/3)}{12}
}
\approx\boxed{0{,}198}.
\]

Chênh `0,167` nhỏ hơn SE `0,198`. Với **cỡ mẫu rất nhỏ**, không nên chỉ dùng normal/Wald interval; có thể dùng Wilson/Newcombe intervals, Fisher exact hoặc bootstrap phù hợp và trình bày hạn chế. Nếu nhiều ticket đến từ cùng khách, giả định độc lập cũng không đúng.

**Cần tách rõ:** mô tả 24 phiếu là một việc; suy rộng tới toàn bộ người dùng app/web là việc khác, đòi hỏi thiết kế lấy mẫu và dữ liệu nền đáng tin. Một phép kiểm định không sửa được selection bias.

### 8.5. Multiple-testing khi tìm hàng nghìn n-gram

Nếu thử mọi 1–5-gram theo hàng trăm segment/tháng rồi chỉ báo những cụm có p-value nhỏ, dashboard sẽ có nhiều **khác biệt do nhiễu**. Nên:

1. Chọn bộ từ/cụm ưu tiên theo **câu hỏi kinh doanh** trước khi nhìn kết quả.
2. Nếu làm discovery, công bố đó là **khám phá giả thuyết**.
3. Có minimum support (DF tối thiểu) và báo tỉ lệ có denominator.
4. Với nhiều phép kiểm định, cân nhắc FDR/Benjamini–Hochberg và kiểm assumptions.
5. Dùng holdout thời gian sau để xác nhận pattern mới; không dùng cùng tập data vừa phát hiện vừa xác nhận.

**P-value nhỏ không chứng minh ý nghĩa thực tiễn hay nguyên nhân**. Một mẫu từ khóa mới có thể chỉ do update form hỗ trợ.

### 8.6. Channel mix có thể làm tổng tỷ lệ thay đổi dù mỗi kênh đứng yên

Giả sử ở thời điểm `m`:

\[
\boxed{
p_{\mathrm{all},m}
=\sum_{c\in\{app,web\}}w_{c,m}p_{c,m},
\quad
w_{c,m}=\frac{N_{c,m}}{\sum_{c'}N_{c',m}}.
}
\]

Trong toy `w_{app,m}=w_{web,m}=1/2` ở cả ba tháng. Nhưng ở **kịch bản độc lập**:

- Tháng A: app **10 phiếu**, web **90 phiếu**.
- Tháng B: app **90**, web **10**.
- Tỷ lệ cụm ở app giữ **60%**, web giữ **10%** ở cả hai tháng.

Tổng A:

\[
p_A=(10\times0{,}6+90\times0{,}1)/100
=\boxed{15\%}.
\]

Tổng B:

\[
p_B=(90\times0{,}6+10\times0{,}1)/100
=\boxed{55\%}.
\]

**Tổng tăng 40 pp** dù tỷ lệ từng kênh không đổi. Đó là **composition/mix shift**, không tự là sự gia tăng vấn đề trong mỗi kênh. **Không gộp 100 phiếu của kịch bản này vào dữ liệu toy 24 phiếu.**

### 8.7. Khi nào dùng chi-square, Fisher hoặc hồi quy?

- **Chi-square**: kiểm liên hệ của bảng nhóm×có/không có cụm khi số quan sát độc lập và expected cells phù hợp.
- **Fisher exact**: có thể phù hợp với bảng 2×2 nhỏ, nhưng vẫn cần định nghĩa mẫu và khả năng suy rộng.
- **Logistic regression**: mô tả liên hệ của việc có cụm với channel, month, version; chú ý separation, clustering, autocorrelation và việc chọn covariates.
- **Hierarchical model**: có thể chia sẻ thông tin khi nhiều nhóm thưa, nhưng cần đủ dữ liệu và nêu assumptions.

Trong toy chỉ **24 phiếu**, nhiều cells chỉ 0–1. Một mô hình phức tạp không tạo thêm thông tin và không tự kết luận causal effect của channel hay release.

### 8.8. Chọn độ dài n-gram theo câu hỏi

| Mục tiêu | N-gram / phương pháp | Hạn chế |
|---|---|---|
| Khám phá từ vựng phổ biến | 1-gram | Mất phủ định và bối cảnh |
| Cặp từ liên tiếp | 2-gram | `thanh_toán được` có thể bị hiểu ngược |
| Vấn đề có dạng ba token | 3-gram | Dễ sparse khi wording đa dạng |
| Cụm sản phẩm/kỹ thuật dài | 3–5-gram | Cần corpus lớn và tokenizer ổn định |
| Chủ đề rộng, nhiều cách diễn đạt | Lexicon/classifier/topic model | Cần gán nhãn và validation |

**N-gram càng dài càng dễ thưa**. Một pattern ít xuất hiện có thể có IDF cao nhưng tỷ lệ lỗi thực rất thấp. Luôn gắn metric với quyết định: điều tra sản phẩm, tìm kiếm tài liệu hay phân nhóm phản hồi.

## 9. SQL PostgreSQL: tái tạo 24 phiếu và n-gram

### 9.1. Nguyên tắc khi triển khai trong SQL

SQL phù hợp khi đã có:

- Một bảng **ticket/document-level** sạch, đúng ID/grain và thời gian.
- Một cột `segmented_text` chuẩn hóa bởi tokenizer tiếng Việt ở tầng NLP upstream.
- Metadata kênh, tháng, nguồn và version.

**PostgreSQL có hàm tách chuỗi theo khoảng trắng, nhưng nó không tự làm đúng Vietnamese word segmentation từ raw text.** Vì thế ví dụ này **chỉ tách `segmented_text` đã được tạo theo bảng mục 3**. Các truy vấn tạo **TEMP VIEW**, chỉ dùng bộ dữ liệu giả định; không truy cập bảng sản xuất.

### 9.2. Khởi tạo đúng 24 ticket IDs

Chạy các đoạn SQL 9.2 → 9.3 → 9.4 trong **cùng một PostgreSQL session**; TEMP VIEW không tồn tại ở session mới.

```sql
CREATE TEMP VIEW toy_text_docs AS
SELECT
    src.ticket_id,
    src.channel,
    src.month_start,
    src.template_code,
    CASE src.template_code
      WHEN 'T1' THEN 'không đăng_nhập được'
      WHEN 'T2' THEN 'không thanh_toán được'
      WHEN 'T3' THEN 'tra_cứu rất chậm'
      WHEN 'T4' THEN 'giao_diện rất chậm'
    END::text AS segmented_text
FROM (VALUES
    ('A01','app',DATE '2026-01-01','T1'),
    ('A02','app',DATE '2026-01-01','T1'),
    ('A03','app',DATE '2026-01-01','T2'),
    ('A04','app',DATE '2026-01-01','T4'),
    ('A05','app',DATE '2026-02-01','T1'),
    ('A06','app',DATE '2026-02-01','T2'),
    ('A07','app',DATE '2026-02-01','T2'),
    ('A08','app',DATE '2026-02-01','T4'),
    ('A09','app',DATE '2026-03-01','T1'),
    ('A10','app',DATE '2026-03-01','T2'),
    ('A11','app',DATE '2026-03-01','T2'),
    ('A12','app',DATE '2026-03-01','T2'),
    ('W01','web',DATE '2026-01-01','T2'),
    ('W02','web',DATE '2026-01-01','T2'),
    ('W03','web',DATE '2026-01-01','T3'),
    ('W04','web',DATE '2026-01-01','T3'),
    ('W05','web',DATE '2026-02-01','T1'),
    ('W06','web',DATE '2026-02-01','T2'),
    ('W07','web',DATE '2026-02-01','T3'),
    ('W08','web',DATE '2026-02-01','T3'),
    ('W09','web',DATE '2026-03-01','T2'),
    ('W10','web',DATE '2026-03-01','T3'),
    ('W11','web',DATE '2026-03-01','T3'),
    ('W12','web',DATE '2026-03-01','T3')
) AS src(
    ticket_id, channel, month_start, template_code
);

SELECT
    COUNT(*) AS n_docs,
    COUNT(DISTINCT ticket_id) AS n_distinct_ids,
    COUNT(*) FILTER (WHERE channel='app') AS n_app,
    COUNT(*) FILTER (WHERE channel='web') AS n_web
FROM toy_text_docs;
-- Kỳ vọng: n_docs=24, n_distinct_ids=24,
-- n_app=12, n_web=12.
```

Đếm ticket theo tháng/nhóm và theo template:

```sql
SELECT
    channel,
    TO_CHAR(month_start,'YYYY-MM') AS month,
    COUNT(*) AS n_docs
FROM toy_text_docs
GROUP BY channel,month_start
ORDER BY channel,month_start;
-- Mỗi channel-month có 4 ticket.

SELECT template_code,COUNT(*) AS n_docs
FROM toy_text_docs
GROUP BY template_code
ORDER BY template_code;
-- T1=5, T2=10, T3=7, T4=2.
```

**Bảng này là nguồn denominator**, không lấy mẫu số từ số token rows. Mỗi ticket có một `template_code` theo toy; khi áp dụng thực tế, người dùng có thể nhắc nhiều vấn đề trong cùng ticket.

### 9.3. Tạo token rows có thứ tự và ranh giới phiếu

```sql
CREATE TEMP VIEW toy_text_tokens AS
SELECT
    d.ticket_id,
    d.channel,
    d.month_start,
    x.token::text AS token,
    x.pos::integer AS token_pos
FROM toy_text_docs d
CROSS JOIN LATERAL regexp_split_to_table(
    d.segmented_text,
    '[[:space:]]+'
) WITH ORDINALITY AS x(token,pos);

SELECT
    COUNT(*) AS token_occurrences,
    COUNT(DISTINCT token) AS vocab_size,
    COUNT(DISTINCT ticket_id) AS docs_with_tokens
FROM toy_text_tokens;
-- Kỳ vọng: 72 token occurrences,
-- 8 distinct unigrams, 24 ticket IDs.
```

**`WITH ORDINALITY` giữ vị trí token trong từng ticket**. Nếu mất vị trí trước khi tạo bigram, một GROUP BY không thể tự biết từ nào đứng liền sau từ nào. `regexp_split_to_table` có thể tạo token rỗng nếu input/normalization không như mong đợi; trong toy không có khoảng trắng bất thường.

### 9.4. Sinh n-gram bằng LEAD, không nối xuyên tài liệu

```sql
CREATE TEMP VIEW toy_text_ngrams AS
WITH token_windows AS (
    SELECT
        ticket_id,
        channel,
        month_start,
        token_pos,
        token,
        LEAD(token,1) OVER (
          PARTITION BY ticket_id
          ORDER BY token_pos
        ) AS next_token,
        LEAD(token,2) OVER (
          PARTITION BY ticket_id
          ORDER BY token_pos
        ) AS next2_token
    FROM toy_text_tokens
)
SELECT
    ticket_id,channel,month_start,
    1::integer AS n,
    token::text AS gram,
    token_pos AS start_pos
FROM token_windows

UNION ALL

SELECT
    ticket_id,channel,month_start,
    2::integer AS n,
    (token || ' ' || next_token)::text AS gram,
    token_pos AS start_pos
FROM token_windows
WHERE next_token IS NOT NULL

UNION ALL

SELECT
    ticket_id,channel,month_start,
    3::integer AS n,
    (token || ' ' || next_token ||
     ' ' || next2_token)::text AS gram,
    token_pos AS start_pos
FROM token_windows
WHERE next_token IS NOT NULL
  AND next2_token IS NOT NULL;

SELECT
    n,
    COUNT(*) AS occurrences,
    COUNT(DISTINCT gram) AS distinct_ngrams
FROM toy_text_ngrams
GROUP BY n
ORDER BY n;
-- Kỳ vọng:
-- n=1: occurrences=72, distinct_ngrams=8
-- n=2: occurrences=48, distinct_ngrams=7
-- n=3: occurrences=24, distinct_ngrams=4.
```

**Chú ý `PARTITION BY ticket_id`**: không được để `LEAD` kéo token cuối của W03 sang token đầu W04. Với nhiều câu/tin nhắn trong ticket, cần thêm `sentence_id` hoặc `message_id` vào khóa partition nếu không cho n-gram vượt ranh giới ấy.

### 9.5. Top unigram và bigram

```sql
SELECT
    n,
    gram,
    COUNT(*) AS occurrences_tf,
    COUNT(DISTINCT ticket_id) AS document_frequency
FROM toy_text_ngrams
WHERE n IN (1,2)
GROUP BY n,gram
ORDER BY n,occurrences_tf DESC,gram;
```

Các kết quả cần kiểm:

- Unigram `không=15`, `được=15`, `thanh_toán=10`, `rất=9`, `chậm=9`.
- Bigram `không thanh_toán=10`, `thanh_toán được=10`, `rất chậm=9`, `tra_cứu rất=7`.
- Với toy **TF=DF** cho mỗi gram vì mỗi gram chỉ xuất hiện tối đa một lần trong mỗi ticket.

### 9.6. Trigram và document prevalence toàn bộ corpus

```sql
WITH corpus_size AS (
    SELECT COUNT(*)::numeric AS n_docs
    FROM toy_text_docs
)
SELECT
    g.gram,
    COUNT(*) AS occurrences_tf,
    COUNT(DISTINCT g.ticket_id) AS document_frequency,
    ROUND(
      100.0*COUNT(DISTINCT g.ticket_id)/
      NULLIF(s.n_docs,0),2
    ) AS document_prevalence_pct
FROM toy_text_ngrams g
CROSS JOIN corpus_size s
WHERE g.n=3
GROUP BY g.gram,s.n_docs
ORDER BY document_frequency DESC,g.gram;
-- T2 trigram: 10/24=41.67%
-- T3: 7/24=29.17%
-- T1: 5/24=20.83%
-- T4: 2/24=8.33%.
```

**Không tính `COUNT(*)` của trigram rows làm denominator cho tỷ lệ tickets nếu một tài liệu có nhiều trigrams**. Đúng là `COUNT(DISTINCT ticket_id)` từ bảng tài liệu theo cùng scope.

### 9.7. Document prevalence theo channel

```sql
WITH denominators AS (
    SELECT channel,COUNT(*)::numeric AS n_docs
    FROM toy_text_docs
    GROUP BY channel
),
phrase_docs AS (
    SELECT
        channel,
        COUNT(DISTINCT ticket_id) AS n_with_phrase
    FROM toy_text_ngrams
    WHERE n=3
      AND gram='không thanh_toán được'
    GROUP BY channel
)
SELECT
    d.channel,
    d.n_docs,
    COALESCE(p.n_with_phrase,0) AS n_with_phrase,
    ROUND(
      100.0*COALESCE(p.n_with_phrase,0)/
      NULLIF(d.n_docs,0),2
    ) AS prevalence_pct
FROM denominators d
LEFT JOIN phrase_docs p USING (channel)
ORDER BY d.channel;
-- app: 6 / 12 = 50.00%
-- web: 4 / 12 = 33.33%.
```

**LEFT JOIN denominators** bảo toàn nhóm không có cụm, ví dụ app có 0 phiếu `tra_cứu rất chậm`. Nếu dùng INNER JOIN từ bảng phrase counts, một nhóm 0 có thể **biến mất khỏi biểu đồ**, tạo ấn tượng là “không có dữ liệu” thay vì tỷ lệ 0%.

### 9.8. Document prevalence theo cả channel và tháng

```sql
WITH denominators AS (
    SELECT
        channel,month_start,
        COUNT(*)::numeric AS n_docs
    FROM toy_text_docs
    GROUP BY channel,month_start
),
numerators AS (
    SELECT
        channel,month_start,
        COUNT(DISTINCT ticket_id) AS n_with_phrase
    FROM toy_text_ngrams
    WHERE n=3
      AND gram='không thanh_toán được'
    GROUP BY channel,month_start
)
SELECT
    d.channel,
    TO_CHAR(d.month_start,'YYYY-MM') AS month,
    d.n_docs,
    COALESCE(n.n_with_phrase,0) AS tickets_with_phrase,
    ROUND(
      100.0*COALESCE(n.n_with_phrase,0)/
      NULLIF(d.n_docs,0),2
    ) AS prevalence_pct
FROM denominators d
LEFT JOIN numerators n
  ON n.channel=d.channel
 AND n.month_start=d.month_start
ORDER BY d.channel,d.month_start;
```

Kỳ vọng:

| Kênh | Tháng | Số phiếu chứa T2 | Tổng phiếu | Prevalence |
|---|---|---:|---:|---:|
| app | 2026-01 | 1 | 4 | **25%** |
| app | 2026-02 | 2 | 4 | **50%** |
| app | 2026-03 | 3 | 4 | **75%** |
| web | 2026-01 | 2 | 4 | **50%** |
| web | 2026-02 | 1 | 4 | **25%** |
| web | 2026-03 | 1 | 4 | **25%** |

**Đây là bảng group×time thật sự trả lời câu hỏi**, thay vì chỉ liệt kê top phrases trên toàn corpus.

### 9.9. Mẫu số theo từng tháng toàn hệ thống

```sql
WITH d AS (
    SELECT month_start,
           COUNT(*)::numeric AS n_docs
    FROM toy_text_docs
    GROUP BY month_start
),
p AS (
    SELECT month_start,
           COUNT(DISTINCT ticket_id) AS n_with_phrase
    FROM toy_text_ngrams
    WHERE n=3
      AND gram='không thanh_toán được'
    GROUP BY month_start
)
SELECT
    TO_CHAR(d.month_start,'YYYY-MM') AS month,
    d.n_docs,
    COALESCE(p.n_with_phrase,0) AS phrase_docs,
    ROUND(
      100.0*COALESCE(p.n_with_phrase,0)/
      NULLIF(d.n_docs,0),2
    ) AS prevalence_pct
FROM d
LEFT JOIN p USING (month_start)
ORDER BY d.month_start;
-- 2026-01: 3/8 = 37.50%
-- 2026-02: 3/8 = 37.50%
-- 2026-03: 4/8 = 50.00%.
```

### 9.10. Chỉ thống kê văn bản đủ điều kiện

Ví dụ định hướng cho một hệ thống thật (chỉ là **schema minh họa**, không khẳng định bảng tồn tại):

```sql
-- Logical example; tailor data sources and as-of policy.
WITH eligible_docs AS (
    SELECT
        ticket_id,channel,
        DATE_TRUNC(
          'month',
          created_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        segmented_customer_text
    FROM support_ticket_snapshots
    WHERE snapshot_as_of=:as_of_at
      AND created_at>=:start_at
      AND created_at<:end_at
      AND language_code='vi'
      AND sender_role='customer'
      AND is_eligible=TRUE
)
SELECT
    channel,month_start,
    COUNT(DISTINCT ticket_id) AS eligible_tickets
FROM eligible_docs
GROUP BY channel,month_start;
```

Để dùng trong production còn cần kiểm: **một hàng/ticket tại as-of**, policy ticket merge, customer-only scope, PII handling, annotation status, tokenization version, period completeness và so khớp giữa event timestamp với ingestion timestamp.

**Không tự lấy `regexp_split_to_table(raw_customer_text)` làm tách từ tiếng Việt production**. Phải dùng cột segmented/annotated từ NLP pipeline, hoặc công bố rõ nghiên cứu đang đếm whitespace units (âm tiết), không phải từ.

### 9.11. Kiểm lỗi silent từ việc thiếu văn bản

Khi một ticket không có `segmented_text` hoặc chỉ có khoảng trắng:

- Nó có thể **vẫn nằm trong denominator** nếu data contract xác định “tất cả eligible tickets”.
- Hoặc được loại cả numerator/denominator nếu contract yêu cầu “tickets with usable text”.
- Hai lựa chọn trả lời **hai câu hỏi khác nhau**.

Nên báo cả:

\[
\operatorname{TextCoverage}
=\frac{\text{số eligible tickets có text dùng được}}
{\text{tổng eligible tickets}}.
\]

Nếu coverage thay đổi từ 95% xuống 50% sau release, tỷ lệ n-gram theo text-only sample có thể không đại diện cho mọi phiếu. **Không lặng lẽ đổi denominator giữa các kỳ**.

## 10. Python/pandas: đếm từ, n-gram và so nhóm/tháng

### 10.1. Mục đích và yêu cầu môi trường

Các đoạn code dùng **Python 3, pandas** và thư viện chuẩn `collections`, `unicodedata`; phần biểu đồ cần matplotlib, TF-IDF tùy chọn cần scikit-learn. **Không cần file ngoài.** Chạy theo thứ tự trong môi trường thực hành để tái tạo đúng bộ **24 phiếu** và các phép tính tay.

**Đây là mã thực hành của bài học; Worker không thực thi Python trong nhiệm vụ viết Markdown.** Các lệnh `assert` giúp người học kiểm các kết quả sau khi chạy.

### 10.2. Tạo dữ liệu đúng 24 ticket IDs

```python
import pandas as pd
import unicodedata
from collections import Counter

TEMPLATES = {
    "T1": "không đăng_nhập được",
    "T2": "không thanh_toán được",
    "T3": "tra_cứu rất chậm",
    "T4": "giao_diện rất chậm",
}

ROWS = [
    ("A01","app","2026-01","T1"),
    ("A02","app","2026-01","T1"),
    ("A03","app","2026-01","T2"),
    ("A04","app","2026-01","T4"),
    ("A05","app","2026-02","T1"),
    ("A06","app","2026-02","T2"),
    ("A07","app","2026-02","T2"),
    ("A08","app","2026-02","T4"),
    ("A09","app","2026-03","T1"),
    ("A10","app","2026-03","T2"),
    ("A11","app","2026-03","T2"),
    ("A12","app","2026-03","T2"),
    ("W01","web","2026-01","T2"),
    ("W02","web","2026-01","T2"),
    ("W03","web","2026-01","T3"),
    ("W04","web","2026-01","T3"),
    ("W05","web","2026-02","T1"),
    ("W06","web","2026-02","T2"),
    ("W07","web","2026-02","T3"),
    ("W08","web","2026-02","T3"),
    ("W09","web","2026-03","T2"),
    ("W10","web","2026-03","T3"),
    ("W11","web","2026-03","T3"),
    ("W12","web","2026-03","T3"),
]

docs = pd.DataFrame(
    ROWS,
    columns=["ticket_id","channel","month","template"]
)

def normalize_segmented(text):
    nfc = unicodedata.normalize("NFC",text)
    return " ".join(nfc.lower().split())

docs["segmented_text"] = (
    docs["template"].map(TEMPLATES)
    .map(normalize_segmented)
)
docs["raw_text"] = (
    docs["segmented_text"].str.replace(
        "_"," ",regex=False
    )
)
docs["tokens"] = docs["segmented_text"].str.split()
docs["token_count"] = docs["tokens"].map(len)

assert len(docs)==24
assert docs["ticket_id"].is_unique
assert docs["segmented_text"].notna().all()
assert docs["token_count"].eq(3).all()
assert docs.groupby("channel").size().to_dict()=={
    "app":12,"web":12
}
assert docs.groupby("month").size().to_dict()=={
    "2026-01":8,
    "2026-02":8,
    "2026-03":8,
}
assert docs["template"].value_counts().to_dict()=={
    "T2":10,"T3":7,"T1":5,"T4":2
}

print(docs[[
    "ticket_id","channel","month",
    "segmented_text","token_count"
]])
```

**`str.split()` ở đây chỉ đúng vì `segmented_text` đã được tách từ thủ công**. Đừng copy thao tác ấy rồi nói đã tạo được tokenizer tiếng Việt cho raw text. Trong production cần bộ tách từ phù hợp, kiểm PII và version hóa đầu ra.

### 10.3. Hàm n-gram không nối xuyên phiếu

```python
def ngrams_from_tokens(tokens,n):
    if n<1:
        raise ValueError("n must be positive")
    if len(tokens)<n:
        return []
    return [
        " ".join(tokens[i:i+n])
        for i in range(len(tokens)-n+1)
    ]

example=["không","thanh_toán","được"]
assert ngrams_from_tokens(example,1)==[
    "không","thanh_toán","được"
]
assert ngrams_from_tokens(example,2)==[
    "không thanh_toán",
    "thanh_toán được"
]
assert ngrams_from_tokens(example,3)==[
    "không thanh_toán được"
]
assert ngrams_from_tokens(example,4)==[]
```

**Hàm tạo n-gram trong một token sequence**; gọi riêng cho từng ticket nên không ghép nhầm từ cuối của A01 và từ đầu của A02.

### 10.4. Bảng occurrences ở cấp token và vị trí

```python
gram_rows=[]
for d in docs.itertuples(index=False):
    for n in (1,2,3):
        grams=ngrams_from_tokens(d.tokens,n)
        for start_pos,gram in enumerate(grams,1):
            gram_rows.append({
                "ticket_id":d.ticket_id,
                "channel":d.channel,
                "month":d.month,
                "n":n,
                "gram":gram,
                "start_pos":start_pos,
            })

grams_df=pd.DataFrame(gram_rows)

assert len(grams_df)==72+48+24
assert grams_df.groupby("n").size().to_dict()=={
    1:72,2:48,3:24
}
assert grams_df.groupby("n")["gram"].nunique().to_dict()=={
    1:8,2:7,3:4
}
assert grams_df["ticket_id"].nunique()==24
assert grams_df["n"].isin([1,2,3]).all()

print(grams_df.head(12))
```

**`len(grams_df)=144` là tổng n-gram occurrences của cả ba độ dài**, không phải 144 ticket hoặc 144 loại cụm.

### 10.5. TF/DF trên từng unigram/bigram/trigram

```python
gram_stats=(
    grams_df.groupby(["n","gram"])
    .agg(
        tf=("ticket_id","size"),
        df=("ticket_id","nunique"),
    )
    .sort_values(
        ["n","tf","df"],
        ascending=[True,False,False],
    )
)

assert int(gram_stats.loc[(1,"không"),"tf"])==15
assert int(gram_stats.loc[(1,"được"),"tf"])==15
assert int(gram_stats.loc[(1,"thanh_toán"),"tf"])==10
assert int(gram_stats.loc[(1,"tra_cứu"),"tf"])==7
assert int(gram_stats.loc[(1,"giao_diện"),"tf"])==2
assert int(gram_stats.loc[(2,"rất chậm"),"tf"])==9
assert int(gram_stats.loc[(2,"không thanh_toán"),"tf"])==10
assert int(gram_stats.loc[(3,"không thanh_toán được"),"tf"])==10
assert int(gram_stats.loc[(3,"tra_cứu rất chậm"),"tf"])==7
assert (gram_stats["df"]<=24).all()
assert (gram_stats["tf"]>=gram_stats["df"]).all()
assert (gram_stats["tf"]==gram_stats["df"]).all()
assert int(gram_stats.xs(1,level="n")["tf"].sum())==72
assert int(gram_stats.xs(2,level="n")["tf"].sum())==48
assert int(gram_stats.xs(3,level="n")["tf"].sum())==24

print(gram_stats.to_string())
```

**`tf==df` đúng trong toy vì không n-gram nào lặp trong cùng ticket**, không phải thuộc tính bắt buộc của văn bản thật. Quality gate chung chỉ cần `TF≥DF`.

### 10.6. Kiểm bằng Counter độc lập với groupby

```python
unigram_counter=Counter()
bigram_counter=Counter()
trigram_counter=Counter()

for tokens in docs["tokens"]:
    unigram_counter.update(
        ngrams_from_tokens(tokens,1)
    )
    bigram_counter.update(
        ngrams_from_tokens(tokens,2)
    )
    trigram_counter.update(
        ngrams_from_tokens(tokens,3)
    )

assert sum(unigram_counter.values())==72
assert sum(bigram_counter.values())==48
assert sum(trigram_counter.values())==24
assert len(unigram_counter)==8
assert len(bigram_counter)==7
assert len(trigram_counter)==4
assert unigram_counter["không"]==15
assert bigram_counter["rất chậm"]==9
assert trigram_counter["không thanh_toán được"]==10

print("Top unigram:",unigram_counter.most_common())
print("Top bigram:",bigram_counter.most_common())
print("Top trigram:",trigram_counter.most_common())
```

**Hai cách tính độc lập (pandas và Counter) cho cùng 72/48/24**. Đây là phép kiểm thử chéo hữu ích trước khi mở rộng pipeline.

### 10.7. Đánh dấu mỗi phiếu có chứa cụm T2

```python
target="không thanh_toán được"
matched_ids=set(
    grams_df.loc[
        (grams_df["n"]==3)&
        (grams_df["gram"]==target),
        "ticket_id"
    ]
)

docs["has_t2"]=docs["ticket_id"].isin(matched_ids)

assert len(matched_ids)==10
assert int(docs["has_t2"].sum())==10
assert docs.loc[
    docs["template"].eq("T2"),
    "has_t2"
].all()
assert not docs.loc[
    docs["template"].ne("T2"),
    "has_t2"
].any()
```

**Dùng membership ở cấp `ticket_id`** thay vì cộng trực tiếp n-gram rows. Nếu cụm lặp ba lần trong một phiếu, `has_t2=True` vẫn chỉ đóng góp **một phiếu** cho document prevalence.

### 10.8. So sánh nhóm app và web

```python
by_channel=(
    docs.groupby("channel")
    .agg(
        n_docs=("ticket_id","size"),
        phrase_docs=("has_t2","sum"),
    )
)
by_channel["prevalence"]=(
    by_channel["phrase_docs"]
    /by_channel["n_docs"]
)

assert by_channel.loc["app","n_docs"]==12
assert by_channel.loc["web","n_docs"]==12
assert by_channel.loc["app","phrase_docs"]==6
assert by_channel.loc["web","phrase_docs"]==4
assert abs(by_channel.loc["app","prevalence"]-.50)<1e-12
assert abs(by_channel.loc["web","prevalence"]-1/3)<1e-12

diff_pp=100*(
    by_channel.loc["app","prevalence"]
    -by_channel.loc["web","prevalence"]
)
assert abs(diff_pp-100/6)<1e-10

print(by_channel)
print("Difference app-web (percentage points):",diff_pp)
```

Kết quả **6/12=50% app**, **4/12≈33,33% web**, chênh **+16,67 pp**. Không suy ra đây là chênh tỷ lệ lỗi thực trong mọi giao dịch.

### 10.9. So tỷ lệ theo tháng và theo kênh×tháng

```python
by_month=(
    docs.groupby("month")
    .agg(
        n_docs=("ticket_id","size"),
        phrase_docs=("has_t2","sum"),
    )
)
by_month["prevalence"]=(
    by_month["phrase_docs"]
    /by_month["n_docs"]
)

by_channel_month=(
    docs.groupby(["channel","month"])
    .agg(
        n_docs=("ticket_id","size"),
        phrase_docs=("has_t2","sum"),
    )
)
by_channel_month["prevalence"]=(
    by_channel_month["phrase_docs"]
    /by_channel_month["n_docs"]
)

assert by_month["n_docs"].tolist()==[8,8,8]
assert by_month["phrase_docs"].tolist()==[3,3,4]
assert by_channel_month.loc[
    "app","phrase_docs"
].tolist()==[1,2,3]
assert by_channel_month.loc[
    "web","phrase_docs"
].tolist()==[2,1,1]
assert by_channel_month["n_docs"].eq(4).all()

print("All channels by month:")
print(by_month)
print("Channel x month:")
print(by_channel_month)
```

**`docs.groupby` lấy mẫu số từ đúng số tài liệu hợp lệ**, không chỉ từ các ticket có target phrase. Nếu chia num_maches cho num_matches, mọi nhóm được quan sát sẽ có “prevalence 100%” giả.

### 10.10. Bigram “rất chậm” và trigram ngữ cảnh

```python
slow_phrase_ids=set(
    grams_df.loc[
        (grams_df["n"]==2)&
        (grams_df["gram"]=="rất chậm"),
        "ticket_id"
    ]
)
docs["has_very_slow"]=docs["ticket_id"].isin(
    slow_phrase_ids
)

slow_counts=docs.groupby("channel")[
    "has_very_slow"
].sum().to_dict()

assert len(slow_phrase_ids)==9
assert slow_counts=={"app":2,"web":7}
assert int(gram_stats.loc[
    (3,"tra_cứu rất chậm"),"df"
])==7
assert int(gram_stats.loc[
    (3,"giao_diện rất chậm"),"df"
])==2
print(slow_counts)
```

**Hai vấn đề tra cứu chậm và giao diện chậm không nên bị gộp thành một giải pháp** chỉ vì chúng cùng chứa bigram “rất chậm”.

### 10.11. Vẽ tỷ lệ có kèm mẫu số

```python
import matplotlib.pyplot as plt

fig,ax=plt.subplots(figsize=(8,4))
for channel in ["app","web"]:
    s=by_channel_month.loc[channel].sort_index()
    ax.plot(
        s.index,
        100*s["prevalence"],
        marker="o",
        label=channel,
    )

ax.set(
    xlabel="Tháng 2026",
    ylabel="% phiếu có 'không thanh_toán được'",
    title="Document prevalence theo kênh",
    ylim=(0,100),
)
ax.legend()
plt.tight_layout()
plt.show()
```

Trong báo cáo nên ghi **n=4 phiếu/kênh-tháng** cạnh biểu đồ. Đường từ 25% lên 75% trông mạnh nhưng chỉ là **1 phiếu → 3 phiếu**; không biến nó thành kết luận chắc chắn về xu hướng toàn hệ thống.

### 10.12. Kiểm số cửa sổ n-gram bằng công thức

```python
for n in (1,2,3,4):
    expected=int(
        docs["token_count"]
        .map(lambda L:max(0,L-n+1))
        .sum()
    )
    observed=int(
        len(grams_df.loc[grams_df["n"].eq(n)])
    )
    assert expected==observed
    print("n=",n,"window count=",expected)
```

Với `n=4`, không có n-gram vì mỗi phiếu chỉ có ba token; **đó là kết quả đúng theo định nghĩa**, không phải lỗi missing data.

### 10.13. TF-IDF tùy chọn với scikit-learn

Phần này chỉ chạy nếu môi trường có `scikit-learn`. Cùng một `segmented_text`:

```python
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

vectorizer=TfidfVectorizer(
    tokenizer=str.split,
    token_pattern=None,
    lowercase=False,
    ngram_range=(1,3),
    smooth_idf=True,
    sublinear_tf=False,
    norm=None,
)
matrix=vectorizer.fit_transform(
    docs["segmented_text"]
)
features=vectorizer.get_feature_names_out()
idf_map=dict(zip(features,vectorizer.idf_))

assert matrix.shape[0]==24
assert matrix.shape[1]==8+7+4
assert np.isclose(
    idf_map["không thanh_toán được"],
    np.log(25/11)+1,
)
assert np.isclose(
    idf_map["giao_diện rất chậm"],
    np.log(25/3)+1,
)
print("N-gram vocabulary size:",len(features))
print("IDF T2:",idf_map["không thanh_toán được"])
```

**TF-IDF hữu ích để tạo feature tìm kiếm/ML**, không thay thế tỷ lệ phiếu chứa vấn đề. Không có scikit-learn vẫn thực hiện đầy đủ bài học với pandas và Counter.

### 10.14. Báo bất định bằng Wilson interval

```python
import math

def wilson(k,n,z=1.96):
    if n<=0 or k<0 or k>n:
        raise ValueError("invalid k/n")
    p=k/n
    denominator=1+z*z/n
    center=(p+z*z/(2*n))/denominator
    half=z/denominator*math.sqrt(
        p*(1-p)/n+z*z/(4*n*n)
    )
    return center-half,center+half

ci_app=wilson(6,12)
ci_web=wilson(4,12)
assert ci_app[0]<=.50<=ci_app[1]
assert ci_web[0]<=1/3<=ci_web[1]
print("App Wilson 95%:",ci_app)
print("Web Wilson 95%:",ci_web)
```

**Không lấy việc hai interval riêng chồng lấp/không chồng lấp làm phép kiểm định chính thức của hiệu tỷ lệ**. Muốn CI cho difference dùng Newcombe hoặc phương pháp phù hợp; nhưng điều kiện lấy mẫu đại diện/độc lập vẫn phải được xem xét.

### 10.15. Từ xu hướng từ khóa đến kiểm chứng sản phẩm

Ứng dụng trong toy có T2 **1/4→2/4→3/4** qua ba tháng, nhưng từ đó **không chứng minh release app gây lỗi thanh toán**. Cần đối chiếu:

- Payment attempts/failures được ghi nhận độc lập.
- App version, thời điểm rollout và nhóm so sánh phù hợp.
- Ticket submission behavior và tỷ trọng kênh support.
- Dữ liệu đủ lớn, các kỳ đủ trưởng thành và kiểm mùa vụ.

**N-gram trend là tín hiệu điều tra, không tự là causal inference.**

## 11. R base: tái tạo từ/ngram và tỷ lệ theo nhóm/tháng

Các đoạn R **không dùng package bổ sung**, chỉ cần base R và file nguồn UTF-8. Tự tạo lại đúng 24 ticket theo mục 3; **không sử dụng dữ liệu sản phẩm thực và không cần đọc CSV bên ngoài**. Chạy từng đoạn trong cùng môi trường R để giữ các biến trung gian. Worker không chạy R trong bước viết tài liệu.

### 11.1. Khởi tạo ID, channel, month và template

```r
templates_r <- c(
  T1="không đăng_nhập được",
  T2="không thanh_toán được",
  T3="tra_cứu rất chậm",
  T4="giao_diện rất chậm"
)

ticket_ids <- c(
  sprintf("A%02d",1:12),
  sprintf("W%02d",1:12)
)
channels <- c(
  rep("app",12),
  rep("web",12)
)
months <- rep(
  c(
    rep("2026-01",4),
    rep("2026-02",4),
    rep("2026-03",4)
  ),2
)
template_codes <- c(
  "T1","T1","T2","T4",
  "T1","T2","T2","T4",
  "T1","T2","T2","T2",
  "T2","T2","T3","T3",
  "T1","T2","T3","T3",
  "T2","T3","T3","T3"
)

docs_r <- data.frame(
  ticket_id=ticket_ids,
  channel=channels,
  month=months,
  template_code=template_codes,
  stringsAsFactors=FALSE
)
docs_r$segmented_text <- unname(
  templates_r[docs_r$template_code]
)
docs_r$raw_text <- gsub(
  "_"," ",docs_r$segmented_text,fixed=TRUE
)
docs_r$tokens <- strsplit(
  docs_r$segmented_text," +"
)
docs_r$n_tokens <- vapply(
  docs_r$tokens,length,integer(1)
)

stopifnot(
  nrow(docs_r)==24L,
  !anyDuplicated(docs_r$ticket_id),
  all(docs_r$n_tokens==3L),
  all(table(docs_r$channel)==12L),
  all(table(docs_r$month)==8L),
  all(table(docs_r$template_code)==c(5L,10L,7L,2L))
)

print(docs_r[c(
  "ticket_id","channel","month","segmented_text"
)])
```

**`strsplit` ở đây đọc các token đã nối bằng underscore**, không tự làm Vietnamese word segmentation. Trong production hãy tạo `segmented_text` bằng một pipeline được kiểm thử và ghi version.

### 11.2. Hàm n-gram riêng cho một tài liệu

```r
ngrams_r <- function(tokens,n) {
  if (n<1) stop("n must be >=1")
  if (length(tokens)<n) return(character(0))
  vapply(
    seq_len(length(tokens)-n+1),
    function(i) {
      paste(tokens[i:(i+n-1)],collapse=" ")
    },
    character(1)
  )
}

example_r <- c("không","thanh_toán","được")
stopifnot(
  identical(ngrams_r(example_r,1),example_r),
  identical(
    unname(ngrams_r(example_r,2)),
    c("không thanh_toán","thanh_toán được")
  ),
  identical(
    unname(ngrams_r(example_r,3)),
    "không thanh_toán được"
  ),
  length(ngrams_r(example_r,4))==0L
)
```

### 11.3. Bảng occurrences có ID, n, gram và tháng

```r
gram_parts <- list()
j <- 0L
for (i in seq_len(nrow(docs_r))) {
  for (n in 1:3) {
    gram_values <- ngrams_r(
      docs_r$tokens[[i]],n
    )
    j <- j+1L
    gram_parts[[j]] <- data.frame(
      ticket_id=rep(docs_r$ticket_id[i],
                    length(gram_values)),
      channel=rep(docs_r$channel[i],
                  length(gram_values)),
      month=rep(docs_r$month[i],
                length(gram_values)),
      n=rep(n,length(gram_values)),
      gram=gram_values,
      stringsAsFactors=FALSE
    )
  }
}
grams_r_df <- do.call(rbind,gram_parts)
rownames(grams_r_df) <- NULL

stopifnot(
  nrow(grams_r_df)==144L,
  identical(
    as.integer(table(grams_r_df$n)),
    c(72L,48L,24L)
  )
)

vocab_by_n <- tapply(
  grams_r_df$gram,
  grams_r_df$n,
  function(x) length(unique(x))
)
stopifnot(
  identical(
    unname(as.integer(vocab_by_n)),
    c(8L,7L,4L)
  )
)

print(table(grams_r_df$n))
print(vocab_by_n)
```

**Tạo các data.frames riêng cho từng ticket**, nên n-gram không nối qua ranh giới phiếu. Trong dữ liệu nhiều câu, cần thêm sentence boundary nếu muốn giữ ngữ nghĩa.

### 11.4. Đếm TF và DF độc lập

```r
tf_r <- aggregate(
  ticket_id~n+gram,
  data=grams_r_df,
  FUN=length
)
names(tf_r)[names(tf_r)=="ticket_id"] <- "tf"

unique_doc_gram <- unique(
  grams_r_df[c("ticket_id","n","gram")]
)
df_r <- aggregate(
  ticket_id~n+gram,
  data=unique_doc_gram,
  FUN=length
)
names(df_r)[names(df_r)=="ticket_id"] <- "df"

stats_r <- merge(
  tf_r,df_r,by=c("n","gram"),
  all=TRUE
)

stopifnot(
  all(stats_r$tf>=stats_r$df),
  all(stats_r$df<=24),
  sum(stats_r$tf[stats_r$n==1])==72,
  sum(stats_r$tf[stats_r$n==2])==48,
  sum(stats_r$tf[stats_r$n==3])==24
)

get_tf <- function(n,gram) {
  values <- stats_r$tf[
    stats_r$n==n & stats_r$gram==gram
  ]
  stopifnot(length(values)==1L)
  values[[1]]
}

stopifnot(
  get_tf(1,"không")==15,
  get_tf(1,"được")==15,
  get_tf(1,"thanh_toán")==10,
  get_tf(2,"rất chậm")==9,
  get_tf(3,"không thanh_toán được")==10,
  get_tf(3,"tra_cứu rất chậm")==7
)
print(stats_r[order(stats_r$n,-stats_r$tf),])
```

**TF và DF ở đây trùng nhau vì mỗi ticket chỉ có một mẫu câu ngắn**, không tự đúng trên hội thoại dài. Cách tính DF dùng `unique(ticket_id,n,gram)` nên nếu một gram lặp trong một ticket, DF vẫn chỉ tăng một.

### 11.5. Document prevalence theo nhóm, tháng và nhóm×tháng

```r
t2_ids <- unique(
  grams_r_df$ticket_id[
    grams_r_df$n==3 &
    grams_r_df$gram=="không thanh_toán được"
  ]
)
docs_r$has_t2 <- docs_r$ticket_id %in% t2_ids
docs_r$t2_indicator <- as.integer(docs_r$has_t2)

group_n <- table(docs_r$channel)
group_t2 <- tapply(
  docs_r$t2_indicator,docs_r$channel,sum
)
group_rate <- group_t2/group_n

stopifnot(
  length(t2_ids)==10L,
  group_n[["app"]]==12L,
  group_n[["web"]]==12L,
  group_t2[["app"]]==6L,
  group_t2[["web"]]==4L,
  isTRUE(all.equal(
    unname(group_rate[["app"]]),.5
  )),
  isTRUE(all.equal(
    unname(group_rate[["web"]]),1/3
  ))
)

num_by_group_month <- xtabs(
  t2_indicator~channel+month,
  data=docs_r
)
den_by_group_month <- xtabs(
  ~channel+month,
  data=docs_r
)
rates <- num_by_group_month/den_by_group_month

stopifnot(
  all(num_by_group_month["app",]==c(1,2,3)),
  all(num_by_group_month["web",]==c(2,1,1)),
  all(den_by_group_month==4),
  all(colSums(num_by_group_month)==c(3,3,4)),
  all(colSums(den_by_group_month)==c(8,8,8))
)

print("Group prevalence:")
print(group_rate)
print("Group x month numerator:")
print(num_by_group_month)
print("Group x month prevalence:")
print(rates)
```

**`num_by_group_month` là số ticket chứa cụm**, không phải tổng occurrence nếu cụm lặp trong một ticket. Nếu muốn occurrences, cần thống kê riêng trên `grams_r_df`.

### 11.6. Vẽ tỷ lệ theo tháng trong base R

```r
month_names <- colnames(rates)
matplot(
  x=seq_along(month_names),
  y=t(100*rates),
  type="b",
  pch=c(16,1),
  lty=c(1,2),
  xaxt="n",
  ylim=c(0,100),
  xlab="Thang 2026",
  ylab="% ticket chua T2",
  main="Document prevalence theo channel"
)
axis(
  1,at=seq_along(month_names),
  labels=month_names
)
legend(
  "topleft",
  legend=rownames(rates),
  pch=c(16,1),
  lty=c(1,2)
)
```

**Gắn n=4 phiếu/kênh-tháng vào phần mô tả đồ thị**. Điểm 75% là 3/4 phiếu, không được trình bày như một kết quả với độ chính xác cao.

### 11.7. Đối soát token windows tổng quát bằng R

```r
for (n in 1:4) {
  expected <- sum(
    pmax(0,docs_r$n_tokens-n+1)
  )
  observed <- sum(grams_r_df$n==n)
  stopifnot(expected==observed)
  cat("n=",n," windows=",expected,"\n")
}
```

Với `n=4` có 0 grams theo định nghĩa. Nếu muốn n-gram dài hơn, cần tài liệu đủ dài và xử lý sentence boundaries.

### 11.8. TF-IDF smoothing bằng toán học base R

Không cần cài thư viện:

```r
n_docs <- nrow(docs_r)
idf_smoothed <- function(df,n_docs) {
  log((1+n_docs)/(1+df))+1
}

idf_t2 <- idf_smoothed(10,n_docs)
idf_t4 <- idf_smoothed(2,n_docs)

stopifnot(
  abs(idf_t2-(log(25/11)+1))<1e-12,
  abs(idf_t4-(log(25/3)+1))<1e-12,
  idf_t4>idf_t2
)

print(c(
  idf_payment=idf_t2,
  idf_ui_slow=idf_t4
))
```

**IDF cao vì hiếm trong corpus không tự là độ ưu tiên kinh doanh cao**. Muốn ưu tiên công việc cần kết hợp severity, số người bị ảnh hưởng, doanh thu, SLA và dữ kiện độc lập phù hợp.

### 11.9. Cách phân biệt câu mô tả và kết luận cần kiểm chứng

**Đúng:** “Trong bộ 24 phiếu giả định, T2 có ở 6/12 phiếu app và 4/12 phiếu web.”

**Chưa đủ căn cứ:** “App có lỗi thanh toán nhiều hơn web trong toàn bộ người dùng.”

**Đúng:** “Trong ba tháng giả định, tỷ lệ phiếu app nhắc T2 tăng 25%→50%→75%.”

**Chưa đủ căn cứ:** “Bản cập nhật app gây ra việc tăng lỗi thanh toán.”

**Đúng:** “Các cụm từ này đề xuất kiểm tra payment telemetry, version rollout và dữ liệu support source.”

## 12. Từ bảng n-gram thành báo cáo ra quyết định

### 12.1. Scorecard tối thiểu nên hiện những gì?

Một dashboard text analytics dành cho Product/Ops có thể gồm:

| Thành phần | Giá trị toy | Cách hiểu |
|---|---|---|
| Tập tài liệu | **24 phiếu hỗ trợ** | Mỗi phiếu một ID duy nhất |
| Thời gian | **Tháng 01–03/2026** | Tháng tạo phiếu theo timezone nghiệp vụ |
| Kênh | **app 12; web 12** | Phân khúc theo nơi phản hồi |
| Mỗi kênh-tháng | **4 phiếu** | Mẫu rất nhỏ |
| Bộ tách từ | **Presegmented Vietnamese toy** | Không giả định có package NLP thực |
| Tổng unigram occurrences | **72** | 8 loại unigram |
| Tổng bigram occurrences | **48** | 7 loại bigram |
| Tổng trigram occurrences | **24** | 4 loại trigram |
| T2 toàn bộ | **10/24 = 41,67%** | Cụm `không thanh_toán được` |
| T2 app | **6/12 = 50%** | Chỉ trên phiếu app |
| T2 web | **4/12 = 33,33%** | Chỉ trên phiếu web |
| T2 tháng 01→03 | **3/8 → 3/8 → 4/8** | 37,5%→37,5%→50% |
| T3 trên web | **7/12 = 58,33%** | Cụm `tra_cứu rất chậm` |
| T4 trên app | **2/12 = 16,67%** | Cụm `giao_diện rất chậm` |

**Tối thiểu phải có cả numerator và denominator**. Chỉ hiển thị đường “T2 tăng 33%” mà thiếu số 3/8→4/8 dễ khiến người xem tin một thay đổi rất nhỏ là sự cố lớn.

### 12.2. Một bảng issue-by-channel giúp định hướng kiểm tra

| Tín hiệu văn bản | App | Web | Khuyến nghị kiểm tra, không kết luận |
|---|---:|---:|---|
| “không thanh_toán được” | **6/12** | **4/12** | Payment attempts/failures theo channel/version |
| “không đăng_nhập được” | **4/12** | **1/12** | Login auth failures và client errors |
| “tra_cứu rất chậm” | **0/12** | **7/12** | Search latency trên web, P95/P99 và frontend |
| “giao_diện rất chậm” | **2/12** | **0/12** | Rendering/client performance của app |

Trong toy, thứ tự ưu tiên có thể là **điều tra thanh toán ở app và độ trễ tra cứu trên web**, nhưng không có đủ dữ liệu để xếp hạng **thiệt hại thực** giữa hai vấn đề. Một cụm xuất hiện 7 lần có thể ít nghiêm trọng hơn một lỗi hiếm làm mất nhiều đơn hàng; cần kết hợp dữ liệu tác động và severity.

### 12.3. Một đoạn executive summary có căn cứ

> “Chúng tôi phân tích **24 phiếu hỗ trợ giả định** theo kênh `app`/`web` và tháng 01–03/2026, với mỗi kênh có **12 phiếu**. Văn bản tiếng Việt đã được tách từ theo quy tắc thống nhất để không nhầm `thanh_toán` thành hai âm tiết `thanh` và `toán`. Corpus có **72 lượt unigram, 48 lượt bigram và 24 lượt trigram**; những con số này là số lần xuất hiện, không phải số khách hàng. Cụm `không thanh_toán được` có trong **10/24 phiếu**, gồm **6/12 phiếu app (50%)** và **4/12 phiếu web (33,33%)**. Tỷ lệ phiếu chứa cụm này theo tháng là **3/8, 3/8, 4/8**, tương ứng **37,5%, 37,5% và 50%**. Ở kênh app, tỷ lệ tăng **1/4→2/4→3/4** theo từng tháng, nhưng mỗi kỳ chỉ có bốn phiếu nên **chưa đủ bằng chứng để khẳng định xu hướng ở population**. Bigram `rất chậm` có 9 phiếu; trigram cho thấy **7 phiếu web nhắc tra cứu chậm** và **2 phiếu app nhắc giao diện chậm**, do đó nên điều tra hai chức năng riêng. Chúng tôi đề xuất đối chiếu payment error telemetry, search latency, client performance và kiểm tra thay đổi form/ticket volume. **Các tỷ lệ này mô tả những phiếu được gửi**, không chứng minh tỷ lệ lỗi ở tất cả người dùng hoặc tác động nhân quả của bản phát hành.”

**Tránh viết “từ thanh toán tăng 50% nên doanh thu giảm”** nếu chưa có dữ liệu thanh toán và doanh thu phù hợp.

### 12.4. Khi câu hỏi kinh doanh thay đổi, metric cần thay đổi

**Câu hỏi A:** “Bao nhiêu khách phản ánh?” → dùng `unique_users_with_issue`, không chỉ ticket DF.

**Câu hỏi B:** “Có bao nhiêu giao dịch thật gặp lỗi?” → dùng **payment failure telemetry** và mẫu số attempts hợp lệ, không chỉ text n-gram.

**Câu hỏi C:** “Lỗi nào đang tạo backlog hỗ trợ?” → nối nhãn vấn đề với SLA, ticket resolution time và queue state.

**Câu hỏi D:** “Vấn đề nào tăng từ tháng trước?” → dùng document prevalence và raw counts cùng channel/time comparability.

**Câu hỏi E:** “Cần truy vấn tìm kiếm các phiếu tương tự?” → n-gram và TF-IDF/embedding có thể giúp retrieval; đánh giá bằng relevant tickets, precision@K, recall@K.

**Một pipeline đếm n-gram không tự trả lời tất cả năm câu hỏi**. Nó cung cấp các thành phần cần được nối với entity, trạng thái và business facts theo đúng grain.

### 12.5. Mẫu metadata cho một chỉ tiêu theo nhóm/tháng

Một bản ghi có thể gồm:

```text
metric_name: ticket_document_prevalence
gram: "không thanh_toán được"
n: 3
group_name: channel
group_value: app
period: "2026-03"
numerator_ticket_count: 3
denominator_eligible_tickets: 4
prevalence: 0.75
source: synthetic_support_tickets
grain: canonical_ticket_id
time_basis: ticket_created_at
timezone: Asia/Ho_Chi_Minh
text_scope: customer_text_only
normalization: unicode_nfc + lowercase + whitespace
tokenizer_version: toy_manually_segmented_v1
as_of_at: <set by reporting pipeline>
data_quality_status: <set by data owner>
```

**Các trường trong dấu `<...>` là metadata cần cấu hình khi triển khai thật**, không phải giá trị đã tồn tại. Không đưa raw message, PII, email hoặc số điện thoại vào scorecard tổng hợp.

### 12.6. Một workflow giám sát cụm từ theo tháng

```mermaid
flowchart TD
    A["Eligible customer tickets at as-of"] --> B["NFC/segment/tokenizer v1"]
    B --> C["Document-level unigram/ngram table"]
    C --> D["DF theo channel, month"]
    D --> E["Denominators từ document spine"]
    E --> F["Rates + raw count + text coverage"]
    F --> G{"Change lớn và đủ evidence?"}
    G -->|Chưa| H["Theo dõi, thu thêm dữ liệu"]
    G -->|Có| I["Đọc ngữ cảnh, QA template/source"]
    I --> J["So payment/search/client telemetry"]
    J --> K["Đề xuất giả thuyết, mức ưu tiên"]
    K --> L["Theo dõi trước/sau và phản hồi từ owner"]
```

Đối với cảnh báo tự động khi n-gram tăng, nên tránh rule cứng `3→4` phiếu tạo “critical incident” chỉ vì +33% relative change. Cần ngưỡng theo **volume, prevalence, confidence/uncertainty và severity**, đồng thời xét thay đổi nguồn đo.

## 13. Sai lầm phổ biến trong thống kê n-gram theo nhóm/tháng

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Dùng `str.split()` trên raw Vietnamese rồi gọi là tách từ chuẩn | Dấu cách tách âm tiết | Có word segmentation, kiểm output |
| Đếm `thanh` và `toán` như hai khái niệm độc lập | Mất từ nhiều âm tiết | Dùng token `thanh_toán` hoặc mapping thích hợp |
| Loại `không` như stopword | Đảo ngược ý nghĩa “không thanh toán được” | Giữ phủ định/ngữ cảnh |
| Chỉ đếm `thanh_toán được` | Bỏ qua `không` đứng trước | Xem trigram hoặc sentence-level context |
| Coi n-gram luôn là phrase có nghĩa | Có nhiều kết hợp cơ học | Human review + phrase rules |
| Nối tất cả phiếu thành một chuỗi trước khi đếm | Sinh n-gram vượt ranh giới ticket | Tokenize từng document |
| Nối token qua dấu chấm theo mặc định | Sinh cặp không có nghĩa | Sentence split nếu task cần |
| Đếm agent templates cùng phản hồi khách | Boilerplate áp đảo | Tách sender/source |
| Xóa tất cả câu trùng vì text giống nhau | Nhiều khách có thể báo cùng lỗi | Dedup business ID, không dedup text mù quáng |
| Coi mỗi ticket là một khách | Một khách có nhiều tickets | Unique-user metric khi cần |
| Coi TF là số tickets | Một ticket lặp phrase nhiều lần | Dùng DF/unique IDs |
| Lấy denominator từ n-gram rows | Phiếu dài có nhiều rows | Lấy từ document spine |
| Dùng total token count làm denominator cho prevalence | Mẫu số sai đơn vị | DF / số eligible tickets |
| Cộng document prevalence của các cụm như xác suất loại trừ nhau | Một ticket chứa nhiều cụm | Dùng topic-level dedup nếu cần |
| Lấy n-gram count theo ingestion month | Replay/backfill tạo thay đổi thời gian giả | Gán tháng theo business event time |
| So tháng chưa hoàn thành với tháng đủ ngày | Mẫu số/exposure khác | Cùng cửa sổ hoặc gắn provisional |
| Đếm kênh app/web nhưng không so tổng tickets | Khác volume gây hiểu sai | Báo counts và prevalence |
| Báo +12,5% khi từ 37,5% lên 50% | Nhầm relative % với pp | Ghi +12,5 pp hoặc +33,33% relative |
| Chỉ xem tổng khi kênh có xu hướng khác nhau | Che khác biệt app/web | Breakdown group×time |
| Không theo dõi channel mix | Tổng thay đổi do composition | Standardize hoặc phân rã mix |
| Nhìn 6/12 vs 4/12 rồi kết luận app lỗi hơn | Support tickets không đại diện tất cả giao dịch | So telemetry và selection mechanism |
| Nhìn 1/4→3/4 rồi tuyên bố trend chắc chắn | Mỗi kỳ chỉ 4 phiếu | Nêu cỡ mẫu và uncertainty |
| So sánh n-gram trước/sau khi tokenizer đổi | Measurement break | Version/backfill cùng tokenizer |
| Đổi cách lọc phiếu mà không thông báo | Nổi cụm mới do corpus khác | Chốt eligibility/version |
| Gộp nhiều ngôn ngữ mà không chuẩn hóa | Vocabulary không so được | Phân loại language/locale |
| Bỏ dấu tiếng Việt để giảm vocabulary | Hợp nhất các từ khác nghĩa | Giữ dấu, mapping có kiểm định |
| Chuẩn hóa viết tắt bằng từ điển đoán mò | Sinh false positive phrase | Annotated tests, error analysis |
| Dùng TF-IDF thay DF khi hỏi bao nhiêu phiếu | IDF là trọng số tương đối | Báo DF/N |
| Coi IDF cao là vấn đề nghiêm trọng | Rare term không đồng nghĩa severity | Kết hợp impact/severity |
| Tự cộng các cụm đồng nghĩa thành số ticket | Một ticket có thể chứa nhiều phrase | Dedup ticket×topic |
| Kiểm định hàng trăm n-gram rồi báo p nhỏ nhất | Multiple testing/selection | FDR, holdout, pre-specified questions |
| Bỏ qua missing/empty messages | Sample text-only có bias | Báo text coverage |
| Xuất trích dẫn raw có email/số điện thoại | Rò dữ liệu cá nhân | Redact + access control |
| Dùng kết quả text để gán nguyên nhân release | Không có counterfactual | Thu thập rollout/telemetry/causal design |
| Chỉ trưng word cloud không có bảng số liệu | Không kiểm chứng được tỷ lệ | Scorecard có numerator, denominator, definition |
| Không lưu tokenization version và as-of | Không tái tạo lịch sử | Audit metadata |

### 13.1. Dùng thống kê để đặt giả thuyết có thể kiểm chứng

**Quan sát:** “Cụm T2 ở app tăng trong 3 tháng toy.”

**Giả thuyết:** “Có thể một thay đổi ở payment flow tạo ra nhiều vấn đề được khách phản ánh hơn.”

**Bằng chứng cần tìm:** payment failures theo app version, successful payment attempts, rollout cohort, support ticket submission rate, thời điểm lỗi và cách ghi nhận.

**Không được viết:** “Thống kê n-gram chứng minh bản cập nhật thanh toán bị lỗi.” Từ khóa chỉ là một lớp bằng chứng **quan sát và chọn lọc**.

## 14. Bài tập tự luyện

**Bài 1–10, 12–14 và 17** sử dụng đúng **24 phiếu** trong mục 3. **Bài 11, 15–16** nêu các tình huống độc lập để luyện khái niệm; không cộng vào corpus 24 phiếu. **Bài 18–20** là bài thiết kế/diễn giải, không đòi dữ liệu ngoài. Phần tự đối chiếu ở cuối bài, người học nên tự tính trước khi mở.

### Bài 1 — Số phiếu, số token và tổng cửa sổ n-gram

Với 24 phiếu và mỗi phiếu có ba token theo `segmented_text`, tính tổng số unigram occurrences, bigram occurrences và trigram occurrences. Các con số này có phải số **loại n-gram duy nhất** không?

### Bài 2 — Top unigram

Từ các mẫu T1=5, T2=10, T3=7, T4=2, hãy tính TF của `không`, `được`, `thanh_toán`, `tra_cứu`, `rất` và `chậm`. Từ đó suy tổng lượt unigram và số loại unigram.

### Bài 3 — Bigram và ngữ nghĩa

Tính số lần xuất hiện các bigram `không thanh_toán`, `thanh_toán được`, `rất chậm`, `tra_cứu rất` và `giao_diện rất`. Tại sao không được diễn giải `thanh_toán được` đơn lẻ là thanh toán thành công?

### Bài 4 — Tần suất trigram

Lập bảng TF, DF và document prevalence cho bốn trigram T1–T4 trên 24 phiếu. Vì sao bốn document prevalences này cộng thành 100% **ở toy**, nhưng không phải quy tắc chung?

### Bài 5 — Phân biệt TF và DF

Trong **ví dụ khác**, có ba phiếu; phrase `thanh_toán lỗi` xuất hiện 3 lần ở phiếu A, 1 lần ở B, 0 lần ở C. Tính **TF, DF và document prevalence**. Có thể báo “4 phiếu” không?

### Bài 6 — Mẫu số token và mẫu số phiếu

Với unigram `không` TF=15, tổng 72 token và 24 phiếu, tính **share of tokens** và **document prevalence**. Với bigram `rất chậm` TF=9, tổng 48 bigram positions, tính **share of bigram positions** và prevalence phiếu.

### Bài 7 — So kênh app và web

Trigram T2 `không thanh_toán được` xuất hiện ở **6/12 phiếu app** và **4/12 phiếu web**. Tính hai prevalence, chênh **điểm phần trăm**, tỷ số prevalence. Có thể kết luận xác suất một giao dịch app bị lỗi cao hơn web không?

### Bài 8 — “Rất chậm” thuộc tính năng nào?

Bigram `rất chậm` có ở bao nhiêu phiếu app và web? Trigram nào tạo ra các occurrences ấy? Nếu giao việc điều tra latency, tại sao cần trigram thay vì chỉ nhìn bigram?

### Bài 9 — Cụm T2 theo tháng

Tháng 01, 02 và 03 mỗi tháng có tám phiếu. Số phiếu chứa T2 là **3, 3, 4**. Tính prevalence từng tháng, chênh **pp** và thay đổi **% tương đối** tháng 03 so tháng 02. Hai số đó có giống nhau không?

### Bài 10 — Phân rã group×time

Tính số phiếu chứa T2 và prevalence **ở app và web riêng theo từng tháng**. Vì sao chỉ báo đường tổng 37,5%→37,5%→50% có thể che sự khác nhau giữa hai kênh?

### Bài 11 — Raw counts tăng nhưng prevalence giảm

**Kịch bản độc lập:** tháng A có 10 phiếu và 4 phiếu chứa cụm; tháng B có 100 phiếu và 20 phiếu chứa cụm. Tính raw-count relative change và prevalence change. Một dashboard chỉ báo số lượt cụm sẽ gây hiểu sai gì?

### Bài 12 — N-gram và ranh giới phiếu

Giả sử tài liệu D1 có `không thanh_toán được`, D2 có `tra_cứu rất chậm`. Sinh riêng bigram cho từng tài liệu. Nếu ghép toàn bộ token D1+D2 rồi sinh bigram, có thêm một cặp sai ngữ cảnh nào? Vì sao pipeline phải partition theo `ticket_id`?

### Bài 13 — Stopword và phủ định tiếng Việt

Một pipeline bỏ `không` và `rất` trước khi sinh n-gram. Hãy cho thấy câu T2 sẽ trở thành các token gì và vì sao có nguy cơ đảo nghĩa. Khi nào stopword removal có thể hợp lý?

### Bài 14 — IDF smoothing

Dùng `IDF(g)=\log((1+N)/(1+DF(g)))+1` với `N=24`. Tính IDF của T2 (`DF=10`) và T4 (`DF=2`). Cụm nào có IDF cao hơn? Có phải nó là vấn đề nghiêm trọng hơn không?

### Bài 15 — Created time hay ingested time?

**Tình huống riêng:** một phiếu được tạo lúc **28/02/2026 23:50+07**, warehouse nhận lúc **01/03/2026 00:10+07**. Theo báo cáo tháng tạo phiếu, ticket thuộc tháng nào? Nếu gom theo ingestion month, biểu đồ có thể bị sai gì?

### Bài 16 — Composition/mix shift

**Kịch bản độc lập:** tháng A có 10 ticket app và 90 web; tháng B có 90 app và 10 web. Prevalence trong app luôn 60%, web luôn 10%. Tính tỷ lệ gộp ở mỗi tháng và giải thích tại sao có thể tăng mạnh dù không tăng ở kênh nào.

### Bài 17 — Độ bất định với 12 phiếu mỗi kênh

Chênh prevalence T2 app-web là **16,67 pp**. Vì sao điều này chưa đủ để tuyên bố app bị lỗi thanh toán nhiều hơn web trong toàn bộ người dùng? Nêu ít nhất bốn loại dữ liệu/kiểm tra cần bổ sung.

### Bài 18 — Thiết kế truy vấn SQL đúng mẫu số

Bạn có bảng `documents(ticket_id,channel,month,segmented_text)` và bảng `ngrams(ticket_id,n,gram)` có **nhiều rows/ticket**. Hãy mô tả cách tính **tỷ lệ phiếu trong từng channel-month** có chứa cụm T2, kể cả nhóm có 0 matching tickets. Vì sao phải có `LEFT JOIN` từ nhóm phiếu?

### Bài 19 — Checklist chất lượng text analytics

Thiết kế tối thiểu **tám bước** từ raw Vietnamese customer messages đến báo cáo theo nhóm/thời gian: privacy, Unicode, segmentation, dedup, ngram boundaries, TF/DF, denominator, text coverage, time window, audit/QA.

### Bài 20 — Executive summary cho Product/Ops

Viết 8–10 câu gồm: nguồn/cỡ mẫu, phạm vi kênh/tháng, quy tắc tách từ, T2 theo app/web/tháng, cụm liên quan “rất chậm”, giới hạn số liệu nhỏ/selection bias và kế hoạch kiểm chứng bằng telemetry. Không tuyên bố release gây lỗi hoặc công ty thật đã có vấn đề.

## 15. Đáp án và giải thích

<details>
<summary>Mở đáp án sau khi tự tính và đối chiếu</summary>

**Bài 1.** Mỗi phiếu có 3 token:

\[
\operatorname{UnigramOccurrences}=24\times3=\boxed{72},
\]

\[
\operatorname{BigramOccurrences}=24\times2=\boxed{48},
\]

\[
\operatorname{TrigramOccurrences}=24\times1=\boxed{24}.
\]

Đây là **số lần xuất hiện**. Vocabulary của toy có **8 loại unigram**, **7 loại bigram**, **4 loại trigram**. Không nói “72 từ khác nhau” khi corpus chỉ có tám token khác nhau.

**Bài 2.** `không=T1+T2=5+10=\boxed{15}`; `được=T1+T2=\boxed{15}`; `thanh_toán=T2=\boxed{10}`; `tra_cứu=T3=\boxed{7}`; `rất=T3+T4=7+2=\boxed{9}`; `chậm=T3+T4=\boxed{9}`. Hai token còn lại `đăng_nhập=5` và `giao_diện=2`. Tổng `15+15+10+7+9+9+5+2=\boxed{72}`, gồm **8 loại token**. Vì không token nào lặp trong cùng phiếu toy, unigram TF và DF tình cờ bằng nhau.

**Bài 3.** `không thanh_toán=10`, `thanh_toán được=10`, `rất chậm=T3+T4=7+2=\boxed{9}`, `tra_cứu rất=7`, `giao_diện rất=2`. Thêm `không đăng_nhập=5` và `đăng_nhập được=5` để có tổng `10+10+9+7+2+5+5=\boxed{48}`, gồm **7 loại bigram**. Cụm `thanh_toán được` nằm **sau “không”** trong câu `không thanh_toán được`, nên không thể gọi là giao dịch thành công.

**Bài 4.** Mỗi phiếu chứa đúng một trigram:

| Trigram | TF | DF | DF/24 |
|---|---:|---:|---:|
| T1 — `không đăng_nhập được` | 5 | 5 | 20,83% |
| T2 — `không thanh_toán được` | 10 | 10 | 41,67% |
| T3 — `tra_cứu rất chậm` | 7 | 7 | 29,17% |
| T4 — `giao_diện rất chậm` | 2 | 2 | 8,33% |

TF total `5+10+7+2=24`, và các prevalence cộng **100%** vì **mỗi phiếu toy chỉ có đúng một trigram**, không phải quy luật với phản hồi tự do dài hơn. Trong dữ liệu thật một phiếu có thể chứa nhiều phrases và xuất hiện trong nhiều DF.

**Bài 5.** Ca độc lập: TF `3+1+0=\boxed{4}` lần; DF `1+1+0=\boxed{2}` phiếu; prevalence `2/3≈\boxed{66,67\%}`. Không được báo “4 phiếu” vì **chỉ A và B** có nhắc cụm. TF có thể lớn hơn DF khi cùng một phiếu lặp từ.

**Bài 6.** Với `không`: token share `15/72=\boxed{20,83\%}`, document prevalence `15/24=\boxed{62,5\%}`. Với `rất chậm`: share of bigram positions `9/48=\boxed{18,75\%}`, document prevalence `9/24=\boxed{37,5\%}`. Khác biệt vì **mẫu số token/positions** khác **mẫu số phiếu**. Không trộn metric trong cùng biểu đồ mà không chú thích đơn vị.

**Bài 7.** `p_{app}=6/12=\boxed{50\%}`; `p_{web}=4/12≈\boxed{33,33\%}`. Chênh app−web **+16,67 điểm phần trăm**. Tỷ số `(6/12)/(4/12)=\boxed{1,5}`. Dữ liệu chỉ mô tả **mẫu phiếu hỗ trợ được chọn**, không đo xác suất payment failure của tất cả giao dịch. Cần độc lập kiểm với payment telemetry, mẫu số attempts và behavior gửi ticket.

**Bài 8.** Bigram `rất chậm` có **2/12 phiếu app** và **7/12 phiếu web**. App đến từ **T4 = `giao_diện rất chậm`**, web từ **T3 = `tra_cứu rất chậm`**. Trigram phân biệt **giao diện** với **tra cứu** — hai đường điều tra khác nhau; chỉ bigram rất dễ kết luận nhầm một nhóm lỗi chung.

**Bài 9.** Prevalence tháng 01=`3/8=\boxed{37,5\%}`; tháng 02=`3/8=37,5\%`; tháng 03=`4/8=\boxed{50\%}`. Chênh tháng 03–02 **+12,5 pp**. Relative change `(50-37,5)/37,5=\boxed{33,33\%}`. **+12,5 pp không phải +12,5%**; số 33,33% là thay đổi so với tỷ lệ gốc.

**Bài 10.** Kênh app có T2 **1/4=25%** tháng 01, **2/4=50%** tháng 02, **3/4=75%** tháng 03. Web có **2/4=50%**, **1/4=25%**, **1/4=25%**. Tổng tháng là **3/8=37,5%**, **3/8=37,5%**, **4/8=50%**. Đường tổng không thể hiện web giảm rồi đứng yên trong khi app tăng. Với mỗi cell chỉ 4 phiếu, đây là **mô tả toy**, chưa phải xu hướng đáng tin trong population.

**Bài 11.** Ca độc lập: raw matching tickets **4→20**, gấp 5 hay **+400%** so với 4. Prevalence **4/10=40% → 20/100=20%**, giảm **20 pp**, tức **−50% relative**. Dashboard chỉ báo số mentions tăng +400% sẽ che việc **tỷ lệ phiếu chứa cụm thực ra giảm một nửa** vì tổng tickets tăng gấp 10.

**Bài 12.** D1 bigrams: `không thanh_toán`, `thanh_toán được`. D2: `tra_cứu rất`, `rất chậm`. Nếu nối hai tài liệu rồi tạo bigram, sẽ sinh thêm `được tra_cứu` **vượt biên tài liệu**, không xuất hiện như một cụm trong bất kỳ phiếu nào. Phải tạo windows riêng trên từng `ticket_id`, và có thể cần `sentence_id` nếu một phiếu có nhiều câu.

**Bài 13.** T2 `không thanh_toán được` sẽ còn tokens `thanh_toán` và `được` nếu bỏ `không`; bigram `thanh_toán được` có thể bị hiểu là giao dịch thành công. Bỏ `rất` cũng làm T3/T4 bớt tín hiệu mức độ phản ánh. Stopword removal có thể hữu ích để tìm kiếm rộng hoặc giảm nhiễu sau khi **đã kiểm tác động với bộ ngữ cảnh thực**, nhưng không được bỏ phủ định trong phân tích sự cố.

**Bài 14.** T2 `IDF=\log((1+24)/(1+10))+1=\log(25/11)+1≈\boxed{1,821}`. T4 `IDF=\log((1+24)/(1+2))+1=\log(25/3)+1≈\boxed{3,120}`. T4 có IDF cao hơn vì **hiếm hơn (2/24)**, không chứng minh T4 ảnh hưởng nhiều khách hoặc nghiêm trọng hơn. Đây là trọng số cho biểu diễn văn bản, không phải business risk score.

**Bài 15.** Ticket được **tạo trong tháng 02/2026** theo timezone `+07`; warehouse nhận trong **tháng 03**. Nếu báo theo `ingested_at` thay vì `created_at`, tháng 03 có thể bị **tăng count giả** do ingestion delay/backfill, còn tháng 02 giảm. Chốt time basis theo câu hỏi và lưu cả hai timestamp để QA freshness.

**Bài 16.** Ca độc lập: tháng A tỷ lệ gộp `(10×0,60+90×0,10)/100=\boxed{15\%}`. Tháng B `(90×0,60+10×0,10)/100=\boxed{55\%}`. Tăng **+40 pp** dù app luôn 60%, web luôn 10%. Nguyên nhân là **tỷ trọng app/web thay đổi từ 10/90 sang 90/10**, không phải prevalence trong từng channel tăng. Nên báo nhóm riêng hoặc chuẩn hóa theo cùng cơ cấu.

**Bài 17.** Có ít nhất các vấn đề: (1) chỉ **12 phiếu/kênh**, uncertainty rất lớn; (2) phiếu không phải mẫu ngẫu nhiên của mọi người dùng/giao dịch; (3) một khách có thể gửi nhiều phiếu; (4) số giao dịch và tỷ lệ gửi ticket giữa app/web khác nhau; (5) khác biệt app versions, sản phẩm, payment methods, campaign và date mix; (6) nhãn phrase có thể bỏ sót cách diễn đạt khác; (7) duplicate imports và tokenizer changes. Cần kiểm **payment failure rates theo attempts**, text coverage, độc lập của IDs, các kỳ đủ lớn, intervals và segmentation QA trước khi kết luận.

**Bài 18.** Một cách mô tả SQL đúng:

```sql
-- Logical example only; not a confirmed production schema.
WITH denominators AS (
  SELECT channel,month,COUNT(DISTINCT ticket_id) AS n_docs
  FROM documents
  GROUP BY channel,month
),
phrase_docs AS (
  SELECT d.channel,d.month,
         COUNT(DISTINCT d.ticket_id) AS n_with
  FROM documents d
  JOIN ngrams g ON g.ticket_id=d.ticket_id
  WHERE g.n=3
    AND g.gram='không thanh_toán được'
  GROUP BY d.channel,d.month
)
SELECT
  x.channel,x.month,x.n_docs,
  COALESCE(p.n_with,0) AS n_with_phrase,
  COALESCE(p.n_with,0)::numeric/
      NULLIF(x.n_docs,0) AS prevalence
FROM denominators x
LEFT JOIN phrase_docs p
  ON p.channel=x.channel
 AND p.month=x.month;
```

**`LEFT JOIN` giữ cả nhóm không có match** với numerator 0; denominator lấy từ **documents**. `COUNT(DISTINCT ticket_id)` ngăn một phiếu lặp phrase tăng số phiếu. Trong dữ liệu thực cần thêm eligibility, as-of, tokenizer version, scope và chính sách duplicate ID; query chỉ minh họa logic.

**Bài 19.** Một pipeline tối thiểu: (1) chọn customer-authored messages và data contracts; (2) xử lý privacy/PII; (3) dedup đúng ticket ID; (4) chuẩn Unicode NFC/case/space; (5) Vietnamese word segmentation có version; (6) sentence/ticket boundaries; (7) tạo 1–3 grams; (8) tính TF và DF riêng; (9) lấy denominator từ bảng eligible documents; (10) gắn channel/month theo created time; (11) kiểm text coverage và source/template drift; (12) phân tích uncertainty, đọc ngữ cảnh và đối chiếu telemetry; (13) lưu snapshot/code/version. Không cần tất cả công cụ NLP mới làm đúng bước 1–10.

**Bài 20.** Ví dụ:

> “Báo cáo xem xét **24 phiếu hỗ trợ giả định** gồm 12 app và 12 web, thu trong ba tháng 01–03/2026. Nội dung tiếng Việt được chuẩn hóa và tách từ trước khi đếm, vì `thanh_toán` phải được xét như một token thay vì hai âm tiết rời. Corpus có **72 lượt unigram, 48 lượt bigram và 24 lượt trigram**. Cụm `không thanh_toán được` được nhắc trong **10/24 phiếu**, gồm **6/12 phiếu app (50%)** và **4/12 phiếu web (33,33%)**. Theo tháng, prevalence của cụm này là **3/8, 3/8, 4/8** tương ứng **37,5%, 37,5%, 50%**. Trong app, số phiếu chứa cụm tăng **1/4→2/4→3/4**, nhưng **chỉ bốn phiếu mỗi tháng**, nên cần thận trọng với xu hướng. Bigram `rất chậm` xuất hiện ở 9 phiếu, nhưng trigram cho thấy **7 phiếu web nhắc tra cứu chậm** và **2 phiếu app nhắc giao diện chậm**, gợi ý hai hướng điều tra riêng. Đây là số liệu mô tả **mẫu tickets**, không phải tỷ lệ lỗi của tất cả người dùng, cũng không chứng minh tác động của một release. Đề nghị kiểm nghiệm bằng payment failure logs, search latency, client performance và thay đổi trải nghiệm gửi ticket; đồng thời giám sát corpus coverage và phiên bản tokenizer. Các giá trị này hoàn toàn là **dữ liệu học tập**, không phải phát hiện production.”

</details>

## Checklist trước khi công bố thống kê từ và n-gram

- [ ] Câu hỏi kinh doanh đã nói rõ cần **số lượt nhắc**, **số phiếu**, **tỷ lệ phiếu** hay **số khách hàng**.
- [ ] Có định nghĩa **document grain**: ticket, message, user hoặc conversation.
- [ ] Có khóa ID canonical và chính sách khi một case tạo nhiều events/messages.
- [ ] Có phân biệt **người gửi** (khách/agent/chatbot) và phạm vi văn bản.
- [ ] Đã áp dụng quyền truy cập, tối thiểu hóa dữ liệu và ẩn/loại PII phù hợp.
- [ ] Có chốt timeframe, timezone, `created_at` vs `ingested_at`, as-of.
- [ ] Đã báo số tài liệu raw, eligible, empty/missing và text coverage.
- [ ] Đã kiểm số records trùng `ticket_id` và không dedup câu giống nhau của các phiếu hợp lệ khác nhau.
- [ ] Unicode được chuẩn hóa thống nhất (ví dụ NFC), có rule với chữ hoa, khoảng trắng và dấu câu.
- [ ] **Giữ dấu tiếng Việt** trừ khi có lý do và kiểm thử riêng.
- [ ] **Tách từ tiếng Việt** trước khi dùng `split()` để đếm word n-gram.
- [ ] Tokenizer/normalization/stopwords có version cố định qua các nhóm/tháng.
- [ ] Không loại `không/chưa/chẳng` mà không kiểm tác động lên nghĩa phủ định.
- [ ] Từng n-gram được tạo **trong một document/sentence boundary** được công bố.
- [ ] Tổng occurrences của n-gram thỏa `\sum_d\max(0,L_d-n+1)`.
- [ ] **TF** đếm occurrences, **DF** đếm unique documents, không lẫn mẫu số.
- [ ] Với mọi gram, `0≤DF≤N` và `TF≥DF`.
- [ ] Đã tách **vocabulary size** khỏi tổng occurrence count.
- [ ] Khi tính document prevalence, denominator lấy từ **eligible documents**, không từ n-gram rows.
- [ ] Có hiện các nhóm/tháng **0 matching docs** bằng `LEFT JOIN` hay calendar/document spine.
- [ ] Không gọi rate per 1.000 tokens là phần trăm phiếu.
- [ ] Có báo **numerator và denominator**, số lượt và tỷ lệ khi so group/time.
- [ ] Khi so tỷ lệ, phân biệt **percentage points** và relative percent change.
- [ ] Đã xét channel mix, ngày tháng chưa hoàn chỉnh và thay đổi volume.
- [ ] Đã kiểm template/support form, source schema, replay/backfill và tokenizer drift.
- [ ] Đã xem ngữ cảnh của bigram có thể bị phủ định bởi token trước đó.
- [ ] Không tự xem n-gram như một topic/intent khi chưa có từ điển hoặc classifier đã kiểm.
- [ ] Khi gộp nhiều phrase thành topic, đã dedup `ticket_id×topic`.
- [ ] Đã đọc mẫu ngữ cảnh bằng nội dung được phép/đã ẩn danh trước khi ra khuyến nghị.
- [ ] Có cỡ mẫu, khoảng bất định phù hợp và cảnh báo selection bias.
- [ ] Khi thử nhiều phrases/segments, có cách kiểm multiple-testing và holdout.
- [ ] Không suy suy causal effect từ chênh tỷ lệ n-gram quan sát.
- [ ] Nếu muốn đo lỗi sản phẩm, đã xác định nguồn telemetry độc lập và mẫu số kinh doanh.
- [ ] Có số liệu giả định của toy đúng: **24 phiếu = app 12 + web 12 = 8×3 tháng**.
- [ ] Có bốn mẫu câu T1/T2/T3/T4 tương ứng **5/10/7/2 phiếu**.
- [ ] Đã xác minh **72 unigram occurrences, 48 bigram occurrences, 24 trigram occurrences**.
- [ ] Đã xác minh số **loại n-gram 8/7/4**, khác số occurrences.
- [ ] Token `không=15`, `được=15`, `thanh_toán=10`, `rất=9`, `chậm=9`.
- [ ] Bigram `rất chậm=9` có nguồn T3=7 và T4=2.
- [ ] T2 `không thanh_toán được` có ở **10/24 phiếu = 41,67%**.
- [ ] T2 ở app **6/12=50%**, web **4/12=33,33%**, chênh **+16,67 pp**.
- [ ] T2 theo tháng **3/8, 3/8, 4/8**, prevalence **37,5%, 37,5%, 50%**.
- [ ] T2 app theo tháng **1/4, 2/4, 3/4**; web **2/4, 1/4, 1/4**.
- [ ] Đã ghi chú mỗi kênh-tháng chỉ có **4 phiếu**, không suy rộng quá mức.
- [ ] Có đối chiếu SQL/Python/R cùng một bộ tài liệu, không trộn ca minh họa độc lập.
- [ ] Có audit metadata `metric_version,tokenizer_version,source_scope,as_of_at` để tái tạo.
- [ ] Đã phân biệt tài liệu viết hoàn tất tại STEP 4 với Content QA chuyên môn STEP 6 chưa thực hiện.

## Ghi nhớ

**Thống kê từ và n-gram chỉ hữu ích khi biết chính xác đang đếm cái gì và chia cho mẫu số nào.** Với dữ liệu giả định **24 phiếu tiếng Việt** thuộc **app/web** trong ba tháng 01–03/2026, một quy trình tách từ nhất quán sinh **72 lượt unigram, 48 lượt bigram và 24 lượt trigram**, nhưng chỉ có **8 loại unigram, 7 loại bigram và 4 loại trigram**. Cụm `không thanh_toán được` xuất hiện trong **10/24 phiếu**, gồm **6/12 phiếu app (50%)** và **4/12 phiếu web (33,33%)**; theo tháng số phiếu chứa cụm là **3/8, 3/8, 4/8**, tức **37,5%, 37,5%, 50%**. Bigram `rất chậm` có ở **9 phiếu**, song trigram giúp phân biệt **tra_cứu rất chậm** (7 phiếu web) và **giao_diện rất chậm** (2 phiếu app). **TF** là tổng lượt xuất hiện, **DF** là số tài liệu có chứa và **document prevalence=DF/N**; không dùng TF-IDF thay cho tỷ lệ phản hồi. Khi so nhóm/thời gian phải giữ **Vietnamese segmentation, dấu phủ định, document boundaries, phạm vi nguồn, timezone, eligibility, denominator và version ổn định**. Những tỷ lệ từ tập tickets nhỏ chỉ là **tín hiệu để kiểm chứng bằng telemetry và ngữ cảnh**, không tự là tỷ lệ lỗi của mọi người dùng hoặc bằng chứng nhân quả. Trong **DATA_ANALYTICS**, khuyến nghị tốt xuất phát từ **số đếm có thể đối soát, cách diễn giải có độ bất định và một kế hoạch xác minh nguồn dữ liệu phù hợp**.









