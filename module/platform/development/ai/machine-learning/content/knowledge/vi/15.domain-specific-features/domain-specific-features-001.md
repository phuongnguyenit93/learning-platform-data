# Biểu diễn văn bản bằng bag-of-words, n-gram và TF-IDF

## Mục tiêu học tập

Máy học cổ điển thường cần dữ liệu đầu vào ở dạng số. Trong khi đó, văn bản là chuỗi từ, dấu câu và ký tự có độ dài thay đổi. Để dùng các mô hình như Naive Bayes, Logistic Regression, Linear SVM hoặc mô hình phân cụm, ta cần chuyển mỗi văn bản thành một vector đặc trưng có cấu trúc nhất quán. **Bag-of-words (BoW), n-gram và TF-IDF** là những cách biểu diễn văn bản cơ bản, hiệu quả và vẫn được dùng rộng rãi trong phân loại, tìm kiếm và phân tích nội dung.

Sau bài học, bạn có thể:

1. Giải thích cách biến một tập văn bản thành **document-term matrix** (ma trận tài liệu – thuật ngữ).
2. Tạo đặc trưng bằng **bag-of-words**, phân biệt đếm số lần xuất hiện với biểu diễn nhị phân.
3. Dùng **unigram, bigram và character n-gram** để giữ lại một phần thông tin về cụm từ và hình thái ký tự.
4. Tính và diễn giải **TF-IDF**, hiểu vai trò của term frequency, document frequency, inverse document frequency và chuẩn hóa vector.
5. Chọn cấu hình tokenizer, n-gram, ngưỡng tần suất và chuẩn hóa phù hợp với văn bản tiếng Việt.
6. Xây dựng pipeline scikit-learn để fit từ vựng và trọng số chỉ trên tập train, tránh rò rỉ dữ liệu.
7. Đánh giá biểu diễn văn bản theo hiệu năng ngoài mẫu, kích thước ma trận, độ thưa và khả năng giải thích đặc trưng.

Bài thuộc chương **Đặc trưng theo miền** của module **AI_MACHINE_LEARNING**. Biểu diễn văn bản là bước chuyển dữ liệu phi cấu trúc thành đặc trưng số trước khi huấn luyện và so sánh mô hình học máy cổ điển. Một biểu diễn tốt cần phù hợp ngôn ngữ, mục tiêu và dữ liệu triển khai; không có một cấu hình BoW hay TF-IDF tối ưu cho mọi bài toán.

## 1. Từ văn bản sang vector số

Giả sử ta muốn phân loại phản hồi khách hàng thành hai nhóm: tích cực và tiêu cực. Dữ liệu đầu vào có thể là:

| Mã | Văn bản | Nhãn |
| --- | --- | --- |
| D1 | Dịch vụ giao hàng nhanh | Tích cực |
| D2 | Giao hàng chậm và đóng gói kém | Tiêu cực |
| D3 | Dịch vụ nhanh, đóng gói tốt | Tích cực |

Máy tính có thể lưu chuỗi ký tự, nhưng phần lớn mô hình học máy cổ điển không trực tiếp hiểu ý nghĩa của câu. Ta cần xác định một tập đơn vị văn bản (token), tạo từ vựng chung và ánh xạ mỗi tài liệu thành vector.

### 1.1. Token và vocabulary

- **Token** là đơn vị được tách ra từ văn bản, thường là từ, cụm từ hoặc chuỗi ký tự.
- **Tokenization** là quá trình tách văn bản thành token.
- **Vocabulary (từ vựng)** là tập token được chọn từ tập văn bản dùng để fit bộ biến đổi.
- **Document** là một đơn vị văn bản, ví dụ một phản hồi, email, câu hỏi hoặc bài viết.

Ví dụ, nếu tokenizer tách theo từ:

```text
"Dịch vụ giao hàng nhanh"
→ ["dịch", "vụ", "giao", "hàng", "nhanh"]
```

Với ví dụ này, vocabulary chung có thể là:

\[
V=\{\text{dịch},\text{vụ},\text{giao},\text{hàng},\text{nhanh},
\text{chậm},\text{và},\text{đóng},\text{gói},\text{kém},
\text{tốt}\}.
\]

Thứ tự token trong vocabulary được cố định để mọi tài liệu được biểu diễn theo cùng số chiều.

### 1.2. Document-term matrix

**Document-term matrix (DTM)** là ma trận có:

- Mỗi hàng tương ứng với một tài liệu.
- Mỗi cột tương ứng với một token trong vocabulary.
- Giá trị tại ô là số đếm, chỉ báo có/không, hoặc trọng số của token trong tài liệu đó.

Nếu dùng số lần xuất hiện, một phần DTM có thể trông như sau:

| Tài liệu | dịch | vụ | giao | hàng | nhanh | chậm | và | đóng | gói | kém | tốt |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| D2 | 0 | 0 | 1 | 1 | 0 | 1 | 1 | 1 | 1 | 1 | 0 |
| D3 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 1 | 0 | 1 |

Mỗi tài liệu nay là một vector có 11 thành phần. Dữ liệu văn bản dài hoặc vocabulary lớn có thể tạo ma trận rất rộng, nhưng mỗi tài liệu thường chỉ dùng một phần nhỏ từ vựng. Vì thế DTM thường là **ma trận thưa (sparse matrix)**.

## 2. Bag-of-words: biểu diễn bằng số lần xuất hiện

**Bag-of-words** xem tài liệu như một “túi từ”: mô hình quan tâm token nào xuất hiện và xuất hiện bao nhiêu lần, còn thứ tự token trong câu bị bỏ qua.

Với tài liệu d và token t, term frequency dạng đếm thô là:

\[
\boxed{\operatorname{tf}(t,d)=f(t,d)}
\]

trong đó f(t,d) là số lần token t xuất hiện trong tài liệu d.

Ví dụ:

```text
"giao hàng nhanh, giao hàng đúng hẹn"
→ giao: 2
→ hàng: 2
→ nhanh: 1
→ đúng: 1
→ hẹn: 1
```

Vector BoW lưu các số đếm theo thứ tự vocabulary đã chọn. Token không xuất hiện nhận giá trị 0.

### 2.1. Đếm số lần xuất hiện và biểu diễn nhị phân

Có hai lựa chọn thường gặp:

**Count BoW:** giá trị là số lần token xuất hiện. Token lặp lại nhiều lần có trọng số đếm cao hơn.

**Binary BoW:** chỉ lưu token có xuất hiện hay không:

\[
\operatorname{tf}_{\mathrm{binary}}(t,d)=
\begin{cases}
1,&f(t,d)>0,\\
0,&f(t,d)=0.
\end{cases}
\]

Ví dụ với câu “giao hàng nhanh, giao hàng đúng hẹn”:

| Token | Count BoW | Binary BoW |
| --- | ---: | ---: |
| giao | 2 | 1 |
| hàng | 2 | 1 |
| nhanh | 1 | 1 |
| đúng | 1 | 1 |
| hẹn | 1 | 1 |

Count hữu ích khi số lần lặp có thể phản ánh mức độ nhấn mạnh hoặc chủ đề. Binary phù hợp khi chỉ cần biết token có mặt; nó tránh để một từ lặp nhiều lần chi phối vector.

### 2.2. Ưu điểm và giới hạn của BoW

**Ưu điểm:**

- Đơn giản, dễ triển khai và dễ kiểm tra token nào đóng góp vào dự đoán.
- Phù hợp với nhiều mô hình tuyến tính và xác suất.
- Không cần dữ liệu huấn luyện embedding hoặc mô hình ngôn ngữ lớn.
- Ma trận thưa có thể được lưu và xử lý hiệu quả bằng cấu trúc sparse.

**Giới hạn:**

- Bỏ qua thứ tự từ và cấu trúc cú pháp.
- Hai câu có cùng tập từ nhưng ý nghĩa khác nhau có thể nhận vector giống nhau.
- Không tự hiểu từ đồng nghĩa, ngữ cảnh, mỉa mai hoặc quan hệ ngữ nghĩa.
- Từ vựng có thể rất lớn; từ hiếm, lỗi chính tả và biến thể viết tạo thêm chiều ít được dùng.
- Từ chưa từng xuất hiện trong vocabulary khi fit thường bị bỏ qua lúc transform.

Ví dụ, hai câu “không tốt” và “tốt không” có cùng số đếm unigram cho token “không” và “tốt”. BoW unigram không phân biệt được thứ tự nên có cùng vector. N-gram sẽ bổ sung một phần thông tin này.

## 3. N-gram: giữ lại cụm token liền kề

**N-gram** là chuỗi gồm n token liên tiếp. Trong biểu diễn văn bản:

- **Unigram (1-gram):** từng token riêng lẻ.
- **Bigram (2-gram):** cặp hai token liền kề.
- **Trigram (3-gram):** chuỗi ba token liền kề.

Ví dụ:

```text
"không tốt cho lắm"

Unigram:
["không", "tốt", "cho", "lắm"]

Bigram:
["không tốt", "tốt cho", "cho lắm"]

Trigram:
["không tốt cho", "tốt cho lắm"]
```

### 3.1. Vì sao bigram hữu ích?

Trong phân tích cảm xúc, token “tốt” thường có xu hướng tích cực nhưng “không tốt” lại mang ý nghĩa tiêu cực. Nếu chỉ dùng unigram, mô hình phải suy ra vai trò của “không” và “tốt” từ hai đặc trưng riêng. Bigram “không tốt” cung cấp tín hiệu kết hợp trực tiếp.

So sánh:

| Văn bản | Unigram | Bigram |
| --- | --- | --- |
| “không tốt” | không, tốt | không tốt |
| “tốt không” | tốt, không | tốt không |
| “rất tốt” | rất, tốt | rất tốt |

Bigram không giải quyết toàn bộ ngữ cảnh, nhưng giữ được một phần thứ tự cục bộ.

### 3.2. N-gram làm tăng số chiều

Nếu vocabulary có V unigram, số bigram có thể tăng nhanh theo số cặp xuất hiện trong corpus; về mặt tổ hợp, số chuỗi ứng viên có thể lên tới V², còn trigram có thể lên tới V³. Thực tế chỉ một phần nhỏ xuất hiện, nhưng DTM vẫn có thể rộng hơn đáng kể.

N-gram lớn hơn thường:

- Giữ được cụm từ đặc thù và một phần thứ tự.
- Tạo đặc trưng cụ thể hơn cho cụm phủ định, tên sản phẩm hoặc thuật ngữ.
- Tăng độ thưa, chi phí bộ nhớ và nguy cơ học thuộc cụm hiếm.
- Cần nhiều dữ liệu hơn để ước lượng trọng số ổn định.

Không nên mặc định dùng trigram hoặc n-gram dài vì chúng “giàu thông tin hơn”. Cần so sánh trên validation hoặc cross-validation.

### 3.3. Kết hợp unigram và bigram

Trong scikit-learn, `ngram_range=(1, 2)` yêu cầu tạo cả unigram và bigram. `ngram_range=(2, 2)` chỉ tạo bigram; `ngram_range=(1, 1)` là unigram mặc định.

Một ví dụ:

```python
from sklearn.feature_extraction.text import CountVectorizer

documents = [
    "không tốt",
    "rất tốt",
    "dịch vụ không tốt",
]

vectorizer = CountVectorizer(ngram_range=(1, 2))
X_bow = vectorizer.fit_transform(documents)

print(vectorizer.get_feature_names_out())
print(X_bow.toarray())
```

`toarray()` chỉ dùng được ở đây vì ví dụ có ba tài liệu và vocabulary rất nhỏ. Với dữ liệu thật, không nên chuyển toàn bộ DTM sparse sang dense chỉ để xem hoặc lưu.

## 4. Character n-gram

N-gram không nhất thiết phải là chuỗi từ. **Character n-gram** tạo đặc trưng từ các chuỗi ký tự liên tiếp. Ví dụ, với chuỗi “máy” và n=2, các bigram ký tự có thể là “má”, “áy” (cách xử lý khoảng trắng/biên từ tùy analyzer).

Character n-gram hữu ích khi:

- Văn bản có lỗi chính tả, biến thể viết hoặc từ mới.
- Tên riêng, mã sản phẩm, địa chỉ hoặc chuỗi ngắn có nhiều dạng.
- Ngôn ngữ có hình thái từ phong phú.
- Không có bộ tách từ phù hợp hoặc muốn dùng tín hiệu ký tự bổ sung.

Trong scikit-learn:

- `analyzer="char"` tạo n-gram ký tự trên toàn chuỗi.
- `analyzer="char_wb"` tạo n-gram ký tự trong ranh giới từ, thường thêm khoảng trắng ở biên từ.

Ví dụ:

```python
from sklearn.feature_extraction.text import TfidfVectorizer

texts = [
    "giao hàng nhanh",
    "giao hang nhanh",
    "giao hàng chậm",
]

char_vectorizer = TfidfVectorizer(
    analyzer="char",
    ngram_range=(3, 5),
    min_df=1,
)
X_char = char_vectorizer.fit_transform(texts)
print("Shape:", X_char.shape)
```

Hai chuỗi “hàng” và “hang” khác dấu nhưng vẫn chia sẻ bigram ký tự “ng”. Với n-gram dài từ 3 đến 5 ký tự, chúng có thể không còn n-gram chung. Điều này cho thấy khả năng nhận diện biến thể phụ thuộc khoảng n được chọn. Character n-gram có thể giúp nhận diện một số lỗi gõ, nhưng cũng có thể làm mất khác biệt ngữ nghĩa nếu dấu thanh là yếu tố phân biệt quan trọng. Không nên bỏ dấu tiếng Việt chỉ vì muốn tăng mức trùng ký tự; hãy đánh giá theo nhiệm vụ.

Character n-gram thường tạo nhiều đặc trưng và có thể chiếm bộ nhớ. Nên giới hạn khoảng n, cân nhắc `min_df`, `max_df` và so sánh với word n-gram.

## 5. TF-IDF: giảm trọng số từ quá phổ biến

BoW đếm token nhưng không phân biệt mức độ hữu ích của chúng. Một từ xuất hiện trong gần mọi tài liệu, chẳng hạn từ thông dụng theo miền, có thể ít giúp phân biệt tài liệu. **TF-IDF** kết hợp tần suất token trong một tài liệu với mức độ hiếm của token trong toàn bộ tập tài liệu.

TF-IDF gồm hai thành phần:

- **TF (term frequency):** mức độ xuất hiện của token trong tài liệu hiện tại.
- **IDF (inverse document frequency):** trọng số giảm khi token xuất hiện trong nhiều tài liệu.

### 5.1. Term frequency (TF)

Phiên bản đơn giản nhất dùng số đếm thô:

\[
\operatorname{tf}(t,d)=f(t,d).
\]

Có thể dùng TF nhị phân, TF chuẩn hóa theo độ dài tài liệu hoặc TF có log. Một biến thể thường gặp là sublinear TF:

\[
\operatorname{tf}_{\mathrm{sublinear}}(t,d)=
\begin{cases}
1+\log f(t,d),&f(t,d)>0,\\
0,&f(t,d)=0.
\end{cases}
\]

Sublinear TF giảm ảnh hưởng của việc một từ lặp lại rất nhiều lần. Đây là lựa chọn cấu hình, không phải bắt buộc.

### 5.2. Document frequency (DF)

Document frequency là số tài liệu có chứa token t, bất kể token xuất hiện một hay nhiều lần trong mỗi tài liệu:

\[
\boxed{
\operatorname{df}(t)=
\left|\{d:t\in d\}\right|.
}
\]

Nếu một từ xuất hiện 10 lần trong D1 nhưng không xuất hiện ở tài liệu nào khác, DF của từ đó bằng 1 chứ không phải 10.

### 5.3. Inverse document frequency (IDF)

Một công thức phổ biến là:

\[
\operatorname{idf}(t)=
\log\frac{N}{\operatorname{df}(t)},
\]

trong đó N là tổng số tài liệu. Token xuất hiện ở mọi tài liệu có IDF bằng 0 theo công thức này; token hiếm có IDF lớn hơn.

Trong scikit-learn, `TfidfVectorizer` mặc định dùng IDF có làm trơn:

\[
\boxed{
\operatorname{idf}(t)=
\log\left(\frac{1+N}{1+\operatorname{df}(t)}\right)+1.
}
\]

Việc cộng 1 giúp xử lý ổn định hơn khi có giá trị biên và giữ IDF dương. Có nhiều quy ước IDF khác nhau; khi so sánh kết quả, cần nêu công thức và cấu hình thư viện.

### 5.4. Trọng số TF-IDF

Trọng số trước chuẩn hóa là tích TF và IDF:

\[
\boxed{
\operatorname{tfidf}(t,d)=
\operatorname{tf}(t,d)\times\operatorname{idf}(t).
}
\]

Trực giác:

- Từ xuất hiện nhiều trong một tài liệu có TF cao.
- Từ xuất hiện ở ít tài liệu có IDF cao.
- Từ xuất hiện trong hầu hết tài liệu có IDF thấp hơn.
- Một token hiếm trong toàn corpus nhưng xuất hiện trong tài liệu đang xét có thể nhận trọng số cao.

### 5.5. Ví dụ tính tay

Cho ba tài liệu:

| Tài liệu | Nội dung |
| --- | --- |
| D1 | mèo ăn cá |
| D2 | mèo uống sữa |
| D3 | chó ăn cá |

Vocabulary gồm: mèo, chó, ăn, uống, cá, sữa.

DTM theo số đếm:

| Tài liệu | mèo | chó | ăn | uống | cá | sữa |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| D1 | 1 | 0 | 1 | 0 | 1 | 0 |
| D2 | 1 | 0 | 0 | 1 | 0 | 1 |
| D3 | 0 | 1 | 1 | 0 | 1 | 0 |

Tổng số tài liệu N=3. Document frequency:

| Token | DF |
| --- | ---: |
| mèo | 2 |
| chó | 1 |
| ăn | 2 |
| uống | 1 |
| cá | 2 |
| sữa | 1 |

Với công thức IDF có làm trơn của scikit-learn:

\[
\operatorname{idf}(\text{mèo})
=\log\frac{1+3}{1+2}+1
=\log\frac43+1
\approx1{,}288.
\]

Với token “chó” chỉ xuất hiện ở một tài liệu:

\[
\operatorname{idf}(\text{chó})
=\log\frac{1+3}{1+1}+1
=\log2+1
\approx1{,}693.
\]

Vì “chó” xuất hiện trong ít tài liệu hơn “mèo”, IDF của nó cao hơn. Với TF thô, trọng số chưa chuẩn hóa trong D3 là:

| Token | TF | IDF xấp xỉ | TF-IDF chưa chuẩn hóa |
| --- | ---: | ---: | ---: |
| chó | 1 | 1,693 | 1,693 |
| ăn | 1 | 1,288 | 1,288 |
| cá | 1 | 1,288 | 1,288 |

Trong `TfidfVectorizer`, mặc định các vector tài liệu còn được chuẩn hóa L2. Khi đó mỗi vector thường có độ dài Euclid bằng 1 (trừ vector toàn 0), giúp giảm ảnh hưởng của độ dài tài liệu khi so sánh bằng cosine similarity hoặc dùng mô hình tuyến tính. Vì có bước chuẩn hóa, trọng số cuối cùng trong thư viện không chỉ là tích TF × IDF ở bảng trên.

### 5.6. TF-IDF không hiểu ngữ nghĩa

TF-IDF đánh trọng số theo thống kê xuất hiện, không hiểu từ đồng nghĩa hoặc quan hệ khái niệm. “Xe hơi” và “ô tô” có thể mang nghĩa gần nhau nhưng được coi là hai token khác nhau nếu không có bước xử lý bổ sung. Một lỗi chính tả hiếm có thể có IDF cao dù không mang ý nghĩa hữu ích.

TF-IDF cũng không tự phân biệt “không tốt” với “tốt” nếu chỉ dùng unigram. Kết hợp n-gram có thể giúp mô hình học cụm “không tốt” như một đặc trưng riêng.

## 6. Xử lý văn bản tiếng Việt

Văn bản tiếng Việt cần chú ý cách tách từ. Khoảng trắng thường ngăn cách âm tiết, nhưng một từ có thể gồm nhiều âm tiết. Ví dụ “sinh viên”, “học máy”, “xử lý” có thể được xử lý thành nhiều token nếu chỉ tách theo khoảng trắng.

### 6.1. Tokenization mặc định và word segmentation

`CountVectorizer` và `TfidfVectorizer` mặc định dùng word analyzer dựa trên biểu thức chính quy để tách token. Cách này thuận tiện nhưng **không phải bộ tách từ tiếng Việt chuyên biệt**. Cụm nhiều âm tiết có thể bị tách thành các phần riêng.

Có hai hướng:

1. Dùng tokenization mặc định, rồi bổ sung bigram/trigram để mô hình nhìn thấy các cụm âm tiết liền kề.
2. Dùng một công cụ word segmentation tiếng Việt phù hợp với dữ liệu, rồi đưa kết quả đã tách từ vào vectorizer.

Ví dụ văn bản đã được phân đoạn có thể được biểu diễn:

```text
"sinh viên học máy"
→ "sinh_viên học_máy"
```

Khi dùng tokenizer tùy chỉnh, cần bảo đảm quy trình phân đoạn giống nhau giữa train, validation, test và dữ liệu triển khai. Không fit một bộ tách từ dựa trên nhãn test hoặc dùng thông tin tương lai.

### 6.2. Một số lưu ý quan trọng

- **Giữ dấu tiếng Việt:** mặc định không bỏ dấu. “ma”, “má”, “mà”, “mã” có thể khác nghĩa; bỏ dấu có thể gộp các token không tương đương.
- **Chữ hoa/thường:** `lowercase=True` mặc định đưa chữ về chữ thường. Điều này thường hợp lý cho phân loại chung, nhưng có thể mất tín hiệu viết hoa trong tên riêng hoặc mã.
- **Token một ký tự:** token pattern mặc định của scikit-learn thường chỉ giữ token có ít nhất hai ký tự chữ/số. Nếu token một ký tự có ý nghĩa, cần cấu hình `token_pattern` phù hợp hoặc tokenizer riêng.
- **Dấu câu và biểu tượng:** cần quyết định giữ emoji, hashtag, URL, mã đơn hàng hay ký hiệu tiền tệ theo mục tiêu. Không nên xóa hết theo thói quen.
- **Stop words:** loại từ dừng có thể giảm chiều, nhưng phải cẩn trọng với từ phủ định như “không”, “chưa”, “chẳng”, “đừng”. Xóa các từ này có thể đảo ý nghĩa câu.
- **Chuẩn hóa chính tả:** chỉ sửa lỗi hoặc chuẩn hóa biến thể nếu quy tắc có căn cứ và được áp dụng nhất quán.

### 6.3. Ví dụ dùng tokenizer tùy chỉnh cho văn bản đã phân đoạn

Nếu dữ liệu đã được tách từ và các từ nhiều âm tiết được nối bằng dấu gạch dưới, có thể dùng `str.split`:

```python
from sklearn.feature_extraction.text import TfidfVectorizer

segmented_texts = [
    "sinh_viên học_máy",
    "giảng_viên dạy học_máy",
    "sinh_viên học thống_kê",
]

vectorizer = TfidfVectorizer(
    tokenizer=str.split,
    token_pattern=None,
    ngram_range=(1, 2),
)
X_text = vectorizer.fit_transform(segmented_texts)
print(vectorizer.get_feature_names_out())
```

Đây chỉ là ví dụ với chuỗi đã được phân đoạn trước. Nếu đầu vào chưa phân đoạn, `str.split` không tự hiểu ranh giới từ ghép tiếng Việt.

## 7. Các tham số quan trọng của CountVectorizer và TfidfVectorizer

| Tham số | Tác dụng | Cân nhắc |
| --- | --- | --- |
| `ngram_range` | Chọn khoảng n-gram, ví dụ (1, 2) | N-gram lớn làm vocabulary tăng nhanh |
| `min_df` | Bỏ token xuất hiện ở ít hơn ngưỡng tài liệu | Có thể loại lỗi gõ nhưng cũng có thể bỏ tín hiệu hiếm |
| `max_df` | Bỏ token xuất hiện ở tỷ lệ/số tài liệu vượt ngưỡng | Có thể giảm từ quá phổ biến; phải kiểm tra từ phủ định |
| `max_features` | Giới hạn số đặc trưng theo tần suất corpus | Giảm bộ nhớ nhưng có thể bỏ token quan trọng |
| `binary` | Dùng có/không thay cho số đếm trong CountVectorizer | Hữu ích khi số lần lặp không quan trọng |
| `sublinear_tf` | Dùng 1 + log(TF) thay cho TF thô trong TF-IDF | Giảm ảnh hưởng của lặp nhiều lần |
| `use_idf` | Có dùng IDF hay không | Tắt thì gần với TF có chuẩn hóa |
| `smooth_idf` | Làm trơn IDF | Mặc định True trong scikit-learn |
| `norm` | Chuẩn hóa vector theo L1, L2 hoặc không chuẩn hóa | L2 là mặc định của TfidfVectorizer |
| `lowercase` | Chuyển văn bản về chữ thường | Có thể làm mất tín hiệu chữ hoa |
| `strip_accents` | Bỏ dấu theo Unicode normalization | Thận trọng với tiếng Việt |
| `analyzer` | `word`, `char` hoặc `char_wb` | Chọn theo loại tín hiệu cần giữ |

`min_df` và `max_df` có thể là số nguyên (số tài liệu) hoặc số thực (tỷ lệ tài liệu). Ví dụ `min_df=2` giữ token xuất hiện trong ít nhất hai tài liệu; `max_df=0.95` loại token xuất hiện trong hơn 95% tài liệu dùng để fit.

Các ngưỡng này chỉ được học từ tập fit. Đừng chọn `min_df`, `max_df` hoặc `max_features` bằng cách nhìn kết quả test rồi điều chỉnh cho đến khi metric tốt hơn; hãy dùng validation hoặc cross-validation.

## 8. Xây dựng pipeline phân loại văn bản bằng scikit-learn

Pipeline kết hợp vectorizer và mô hình giúp bảo đảm từ vựng, document frequency và IDF được học từ đúng phần dữ liệu huấn luyện. Đây là điểm quan trọng để tránh leakage.

### 8.1. Ví dụ TF-IDF + Logistic Regression

Giả sử có hai biến:

- `texts`: danh sách câu/phản hồi văn bản.
- `labels`: nhãn phân loại tương ứng.

Mã ví dụ:

```python
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline


X_train, X_test, y_train, y_test = train_test_split(
    texts,
    labels,
    test_size=0.2,
    random_state=42,
    stratify=labels,
)

model = Pipeline(steps=[
    ("tfidf", TfidfVectorizer(
        ngram_range=(1, 2),
        min_df=2,
        max_df=0.95,
        sublinear_tf=True,
        max_features=50000,
    )),
    ("classifier", LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
    )),
])

# Vocabulary và IDF chỉ được fit trên X_train.
model.fit(X_train, y_train)

predictions = model.predict(X_test)
print(classification_report(y_test, predictions))
```

Các tham số trong ví dụ chỉ là **điểm bắt đầu**, không phải cấu hình tối ưu chung. `min_df=2` có thể loại token chỉ xuất hiện trong một tài liệu; với dữ liệu nhỏ hoặc lớp hiếm, có thể cần `min_df=1`. `class_weight="balanced"` chỉ nên dùng khi phù hợp với mất cân bằng lớp và mục tiêu đánh giá.

### 8.2. Vì sao Pipeline giúp tránh leakage?

Vectorizer học hai loại thông tin từ dữ liệu:

- Vocabulary: những token nào được giữ và chỉ số cột tương ứng.
- IDF: mỗi token xuất hiện trong bao nhiêu tài liệu của tập fit.

Nếu fit vectorizer trên toàn bộ văn bản trước khi chia train/test, vocabulary và IDF đã dùng thông tin từ phân phối test. Dù không sử dụng nhãn test, đây vẫn là leakage từ tập đánh giá vào quá trình tiền xử lý.

Với Pipeline, `fit` trên train sẽ fit vectorizer rồi fit classifier. Khi dự đoán, Pipeline chỉ gọi `transform` bằng vocabulary và IDF đã học; token chưa thấy trong train được bỏ qua theo cấu hình vectorizer.

Trong cross-validation, truyền toàn bộ Pipeline vào `cross_validate` hoặc `GridSearchCV`. Mỗi fold sẽ fit vocabulary/IDF riêng trên phần train của fold đó.

### 8.3. Đánh giá theo đúng mục tiêu

Với phân loại văn bản, accuracy có thể gây hiểu lầm nếu một lớp chiếm ưu thế. Cần xem:

- Precision, recall và F1 theo từng lớp.
- Macro-F1 khi muốn các lớp có trọng số ngang nhau.
- PR-AUC nếu lớp dương hiếm và việc phát hiện lớp đó quan trọng.
- Confusion matrix để xem loại nhầm lẫn nào phổ biến.
- Calibration nếu xác suất dự đoán được dùng để ra quyết định theo ngưỡng.

Nếu nhiều văn bản đến từ cùng một khách hàng, cuộc hội thoại hoặc nguồn tài liệu, cân nhắc chia train/test theo nhóm. Nếu triển khai theo thời gian, nên đánh giá trên giai đoạn tương lai so với train để mô phỏng drift từ vựng.

## 9. Ma trận thưa và quản lý kích thước đặc trưng

Với N tài liệu và V token, ma trận DTM có N × V ô. Tuy nhiên, mỗi tài liệu chỉ chứa một phần nhỏ vocabulary, nên phần lớn ô bằng 0. Dùng sparse matrix giúp lưu những phần tử khác 0 thay vì lưu mọi ô.

### Vì sao cần giữ sparse?

- Giảm bộ nhớ khi vocabulary lớn.
- Hỗ trợ phép nhân ma trận và huấn luyện mô hình tuyến tính hiệu quả.
- Tránh tạo ma trận dense rất lớn gây tốn RAM hoặc hết bộ nhớ.

Ví dụ:

```python
from sklearn.feature_extraction.text import TfidfVectorizer

texts = [
    "dịch vụ giao hàng nhanh",
    "giao hàng chậm",
    "đóng gói tốt",
]

vectorizer = TfidfVectorizer(ngram_range=(1, 2))
X = vectorizer.fit_transform(texts)

print("Shape:", X.shape)
print("Sparse type:", type(X).__name__)
print("Non-zero entries:", X.nnz)
print("Density:", X.nnz / (X.shape[0] * X.shape[1]))
```

Không gọi `X.toarray()` cho tập dữ liệu lớn. Nếu cần xem một vài dòng, có thể lấy một mẫu nhỏ hoặc xem `X[i]` và tên đặc trưng tương ứng.

### Kiểm tra các đặc trưng đã học

Sau khi fit Pipeline, có thể xem các token trong vocabulary và hệ số mô hình tuyến tính:

```python
vectorizer = model.named_steps["tfidf"]
classifier = model.named_steps["classifier"]

feature_names = vectorizer.get_feature_names_out()

# Với phân loại nhị phân, hệ số dương thường đẩy dự đoán về lớp classifier.classes_[1].
weights = classifier.coef_[0]
top_positive = weights.argsort()[-10:][::-1]
top_negative = weights.argsort()[:10]

print("Lớp:", classifier.classes_)
print("Đặc trưng nghiêng về lớp thứ hai:")
print([(feature_names[i], weights[i]) for i in top_positive])
print("Đặc trưng nghiêng về lớp thứ nhất:")
print([(feature_names[i], weights[i]) for i in top_negative])
```

Ví dụ này áp dụng cho mô hình nhị phân và hệ số của Logistic Regression. Với nhiều lớp, cấu trúc `coef_` có nhiều hàng; cần diễn giải từng hàng theo `classes_`. Hệ số lớn cho biết mối liên hệ trong mô hình đã fit, không chứng minh token gây ra nhãn.

## 10. Chọn giữa BoW, n-gram và TF-IDF

| Biểu diễn | Khi nào nên thử | Hạn chế cần nhớ |
| --- | --- | --- |
| Count BoW unigram | Baseline đơn giản, số lần từ xuất hiện có ý nghĩa | Bỏ thứ tự, từ phổ biến có thể chi phối |
| Binary BoW | Chỉ cần biết token có xuất hiện | Bỏ thông tin số lần lặp |
| Word n-gram | Cần cụm từ, phủ định, tên sản phẩm | Tăng số chiều và độ thưa |
| Character n-gram | Lỗi chính tả, biến thể ký tự, tên riêng | Vocabulary lớn, có thể nhạy với nhiễu |
| TF-IDF unigram | Muốn giảm trọng số token phổ biến | Không giữ thứ tự và không hiểu ngữ nghĩa |
| TF-IDF word n-gram | Phân loại văn bản với cụm từ đặc trưng | Cần chọn n-gram và ngưỡng tần suất |
| Kết hợp word và char | Văn bản có cả ngữ nghĩa từ và biến thể viết | Pipeline phức tạp hơn, cần đánh giá lợi ích |

Một chiến lược baseline hợp lý:

1. Bắt đầu bằng TF-IDF unigram.
2. Thử thêm bigram.
3. Thử character n-gram nếu dữ liệu có nhiều lỗi chính tả, mã hoặc biến thể viết.
4. So sánh count với TF-IDF nếu tần suất lặp có ý nghĩa.
5. Điều chỉnh `min_df`, `max_df`, `max_features` và regularization của mô hình bằng validation/CV.
6. Chốt cấu hình rồi đánh giá một lần trên test độc lập.

Không có quy tắc rằng TF-IDF luôn tốt hơn count. Một số bài toán, đặc biệt khi số lần xuất hiện có ý nghĩa hoặc mô hình xác suất dùng count, có thể hoạt động tốt với CountVectorizer. Hãy để thiết kế đánh giá trả lời.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Fit vectorizer trên toàn bộ dữ liệu trước khi chia | Vocabulary và IDF biết phân phối test | Đặt vectorizer trong Pipeline, fit trên train/fold train |
| Chỉ dùng unigram cho câu có phủ định | Mất thứ tự cụm “không tốt”, “chưa hài lòng” | Thử bigram hoặc n-gram phù hợp |
| Dùng n-gram quá dài với ít dữ liệu | Vocabulary phình to, đặc trưng hiếm và overfit | Bắt đầu với (1,1)/(1,2), đánh giá trước khi tăng n |
| Bỏ dấu tiếng Việt không kiểm tra | Gộp các từ khác nghĩa | Giữ dấu mặc định, chỉ bỏ khi có căn cứ |
| Dùng stop-word list loại từ phủ định | Đảo hoặc làm yếu tín hiệu cảm xúc | Giữ “không”, “chưa”, “chẳng” và kiểm tra danh sách |
| Dùng tokenizer mặc định nhưng nghĩ đã tách từ tiếng Việt | Cụm nhiều âm tiết bị chia thành token riêng | Phân đoạn từ trước hoặc thử bigram |
| Chọn `min_df` quá cao | Bỏ thuật ngữ hiếm nhưng quan trọng | Đánh giá theo kích thước corpus và lớp hiếm |
| Chuyển sparse matrix sang dense trên tập lớn | Tốn RAM hoặc hết bộ nhớ | Giữ định dạng sparse và dùng estimator hỗ trợ sparse |
| Cho rằng IDF cao nghĩa token quan trọng về ngữ nghĩa | Từ hiếm do lỗi gõ cũng có IDF cao | Kiểm tra dữ liệu, từ vựng và hiệu năng |
| Chỉ xem accuracy | Bỏ sót lỗi ở lớp ít mẫu | Báo precision/recall/F1 và confusion matrix |
| Chia ngẫu nhiên các câu cùng hội thoại vào train/test | Rò rỉ thông tin theo nguồn/nhóm | Chia theo nhóm hoặc thời gian khi phù hợp |

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tạo Bag-of-Words

Cho ba tài liệu:

- D1: “mèo ăn cá”
- D2: “mèo uống sữa”
- D3: “chó ăn cá”

1. Tạo vocabulary gồm tất cả token.
2. Viết document-term matrix theo số đếm.
3. Viết vector nhị phân của D1.
4. Nêu một thông tin mà BoW unigram không giữ lại.

### Bài 2 — N-gram

Cho hai câu “không tốt” và “tốt không”.

1. Hai câu có vector unigram giống nhau không?
2. Bigram của mỗi câu là gì?
3. Nêu lý do bigram có thể hữu ích trong phân loại cảm xúc.

### Bài 3 — Tính TF-IDF

Với corpus D1 “mèo ăn cá”, D2 “mèo uống sữa”, D3 “chó ăn cá”, dùng công thức IDF có làm trơn của scikit-learn:

\[
\operatorname{idf}(t)=\log\left(\frac{1+N}{1+\operatorname{df}(t)}\right)+1.
\]

1. Tính DF của “mèo”, “chó”, “ăn”, “uống”, “cá”, “sữa”.
2. Tính IDF xấp xỉ của “mèo” và “chó”.
3. Với TF thô, tính trọng số TF-IDF chưa chuẩn hóa của ba token trong D3.
4. Vì sao vector sau `TfidfVectorizer` mặc định có thể khác các trọng số chưa chuẩn hóa vừa tính?

### Bài 4 — Xử lý tiếng Việt

Một bộ phân loại phản hồi có các câu chứa “sinh viên”, “học máy”, “không hài lòng”, “chưa tốt”.

1. Vì sao tách theo khoảng trắng có thể chưa đủ để biểu diễn từ ghép?
2. Nêu hai cách xử lý để giữ cụm từ.
3. Vì sao không nên xóa từ “không” trong stop-word list?
4. Khi nào character n-gram có thể bổ sung tín hiệu hữu ích?

### Bài 5 — Tránh leakage

Một nhóm gọi `fit_transform` trên toàn bộ văn bản, sau đó chia DTM thành train và test để huấn luyện Logistic Regression.

1. Có vấn đề gì với vocabulary và IDF?
2. Viết lại quy trình bằng Pipeline.
3. Cross-validation cần đặt vectorizer ở đâu?

### Bài 6 — Chọn cấu hình

Bạn cần phân loại 5.000 phản hồi ngắn bằng tiếng Việt. Dữ liệu có một số lỗi gõ, nhiều câu phủ định và một số lớp hiếm.

Đề xuất baseline và ít nhất hai cấu hình để so sánh. Nêu cách chọn n-gram, `min_df`, cách giữ từ phủ định, phương pháp chia dữ liệu và các metric cần báo cáo. Giải thích vì sao không nên quyết định cấu hình chỉ dựa trên accuracy.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Vocabulary: {mèo, chó, ăn, uống, cá, sữa}. DTM theo thứ tự đó:

| Tài liệu | mèo | chó | ăn | uống | cá | sữa |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| D1 | 1 | 0 | 1 | 0 | 1 | 0 |
| D2 | 1 | 0 | 0 | 1 | 0 | 1 |
| D3 | 0 | 1 | 1 | 0 | 1 | 0 |

Vector nhị phân D1 giống vector đếm vì mỗi token chỉ xuất hiện một lần: [1,0,1,0,1,0]. BoW unigram không giữ thứ tự từ.

**Bài 2.** Hai câu có cùng unigram: {không, tốt}. Bigram lần lượt là “không tốt” và “tốt không”. Bigram giữ thứ tự cục bộ, giúp phân biệt cụm phủ định.

**Bài 3.** DF: mèo=2, chó=1, ăn=2, uống=1, cá=2, sữa=1. IDF(mèo) = ln(4/3)+1 ≈ 1,288; IDF(chó) = ln(4/2)+1 ≈ 1,693. Trong D3, TF của chó, ăn, cá đều bằng 1 nên TF-IDF chưa chuẩn hóa lần lượt ≈ 1,693; 1,288; 1,288. Vector mặc định được chuẩn hóa L2, vì vậy các trọng số được chia cho norm của vector.

**Bài 4.** (1) Một từ nhiều âm tiết có thể bị tách thành token âm tiết riêng. (2) Dùng bigram hoặc word segmentation tiếng Việt trước vectorizer. (3) “Không” đảo nghĩa của cụm; loại nó có thể biến ý tiêu cực thành tín hiệu tích cực. (4) Character n-gram hữu ích với lỗi gõ, biến thể chính tả, tên riêng hoặc chuỗi mã.

**Bài 5.** `fit_transform` toàn bộ văn bản khiến vocabulary và IDF đã sử dụng phân phối test. Dùng Pipeline gồm TfidfVectorizer và classifier, chia văn bản trước rồi gọi fit trên train. Khi cross-validation, truyền toàn Pipeline để mỗi fold fit vectorizer trên fold train riêng.

**Bài 6.** Có thể bắt đầu bằng TF-IDF unigram, sau đó so sánh word n-gram (1,2) và character n-gram (ví dụ 3–5 ký tự); giữ dấu và từ phủ định, cân nhắc tokenizer/word segmentation. Dùng `min_df` thấp vừa phải vì dữ liệu không lớn và có lớp hiếm; điều chỉnh trong cross-validation. Chia theo khách hàng/hội thoại nếu có nhóm liên quan, hoặc theo thời gian nếu mục tiêu là dự báo tương lai. Báo macro-F1, precision/recall theo lớp, confusion matrix và PR-AUC cho lớp hiếm; accuracy một mình có thể cao dù mô hình bỏ sót lớp ít mẫu.

</details>

## Tổng kết

- **Bag-of-words** chuyển văn bản thành vector số đếm hoặc chỉ báo xuất hiện theo một vocabulary chung; cách này đơn giản nhưng bỏ qua thứ tự và ngữ nghĩa.
- **N-gram** giữ các chuỗi token liền kề như bigram “không tốt”, còn **character n-gram** khai thác mẫu ký tự để xử lý một số biến thể và lỗi gõ.
- **TF-IDF** nhân TF với IDF để tăng trọng số tương đối cho token có tính phân biệt trong corpus; công thức IDF và chuẩn hóa cần được nêu rõ.
- Với tiếng Việt, cần chú ý word segmentation, dấu, token một ký tự, từ phủ định và cách xử lý dấu câu; tokenizer mặc định không thay thế một bộ tách từ tiếng Việt chuyên biệt.
- DTM thường rất thưa; hãy giữ sparse matrix, giới hạn vocabulary có căn cứ và không chuyển toàn bộ dữ liệu lớn sang dense.
- Fit vocabulary, IDF và mọi bước chọn ngưỡng **chỉ trên train hoặc fold train** bằng Pipeline; đánh giá trên validation/test độc lập theo metric phù hợp với lớp và mục tiêu.

BoW, n-gram và TF-IDF là những nền tảng tốt để biến văn bản thành đặc trưng cho học máy cổ điển. Chất lượng biểu diễn phụ thuộc vào cách tách token, ngôn ngữ, dữ liệu và mục tiêu; hãy bắt đầu từ baseline dễ kiểm tra, sau đó thử nghiệm có kiểm soát và đo khả năng khái quát hóa trên dữ liệu chưa thấy.
