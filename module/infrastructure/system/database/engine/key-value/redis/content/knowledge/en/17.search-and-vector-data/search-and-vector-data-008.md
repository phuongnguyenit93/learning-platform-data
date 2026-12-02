# Phân tích văn bản, từ dừng và cấu hình theo ngôn ngữ trong Redis Search

## 1. Mục tiêu bài học và phạm vi

Trong một hệ thống Redis, tìm một key theo tên hoặc đọc giá trị bằng `GET` là công việc khác với **tìm kiếm toàn văn** (*full-text search*). Khi ứng dụng phải tìm sản phẩm theo mô tả, bài viết theo từ khóa hay tài liệu theo nội dung, Redis Search có thể tạo **chỉ mục đảo** (*inverted index*) từ các trường văn bản của những tài liệu được lưu trong Redis.

Trước khi một câu truy vấn tìm được kết quả, công cụ tìm kiếm phải quyết định **văn bản được tách thành những token nào, từ nào bị bỏ qua và từ nào được biến đổi thành dạng gốc**. Nếu cấu hình sai, hệ thống có thể trả thiếu kết quả, trả quá nhiều kết quả hoặc không khớp những cụm từ mà người dùng mong đợi.

Trong chương **Tìm kiếm và vector** của module Redis, bài này tập trung vào ba phần liên quan trực tiếp:

1. **Phân tích văn bản:** tách token, xử lý chữ hoa/chữ thường, dấu câu, các từ có hình thức khác nhau.
2. **Từ dừng (*stop words*):** những từ phổ biến mà index có thể chủ động bỏ qua, cùng cách cấu hình danh sách này.
3. **Ngôn ngữ (*language*):** lựa chọn bộ xử lý phù hợp cho stemming và tokenizer; phân biệt ngôn ngữ của tài liệu với ngôn ngữ của truy vấn.

Sau khi học, bạn có thể tạo index `TEXT` với `FT.CREATE`, thử `FT.SEARCH` và `FT.EXPLAIN`, quyết định dùng `STOPWORDS 0` hay một danh sách tùy chỉnh, áp dụng `LANGUAGE`/`LANGUAGE_FIELD`/`NOSTEM` hợp lý, và tránh giả định không có căn cứ về hỗ trợ tiếng Việt.

> **Điều kiện chạy ví dụ:** Redis phải có chức năng Redis Search với các lệnh `FT.CREATE` và `FT.SEARCH`. Không phải mọi Redis server cũ hoặc cấu hình tối giản đều có sẵn tính năng này. Kiểm tra phiên bản, quyền ACL và cách triển khai Search trước khi thực hành.

## 2. Dòng xử lý từ tài liệu đến kết quả tìm kiếm

Một mô hình đơn giản:

```text
                        Lúc tạo/cập nhật tài liệu
Ứng dụng Java  ---->  HASH hoặc JSON trong Redis
                                  |
                                  v
                          Bộ chỉ mục Redis Search
                                  |
                   +--------------+---------------+
                   |              |               |
              Tokenization    Stop words        Stemming
              tách token      bỏ từ dừng        xử lý dạng từ
                   |              |               |
                   +--------------+---------------+
                                  |
                                  v
                     Inverted index (term -> docs)

                        Lúc thực hiện truy vấn
Người dùng ----> chuẩn hóa/kiểm tra query ----> FT.SEARCH
                                                 |
                                  Phân tích truy vấn theo cấu hình
                                                 |
                                  Tìm term, lọc và xếp hạng kết quả
                                                 |
                                              Response
```

**Điểm cốt lõi:** văn bản ở phía tạo chỉ mục và văn bản ở phía truy vấn cần được xử lý tương thích. Nếu tài liệu được index với một bộ stemmer, còn truy vấn lại sử dụng ngôn ngữ khác, ứng dụng có thể gặp tình trạng **cùng ý nghĩa nhưng khác token được so khớp**.

### 2.1. Index không phải bản sao nguyên văn của document

Giả sử document chứa:

```text
The runners are running in a quiet park.
```

Một pipeline tìm kiếm tiếng Anh có thể:

- Tách từ theo ranh giới token của công cụ.
- Xử lý chữ hoa/chữ thường phục vụ so khớp.
- Bỏ một số từ như `the`, `are`, `in` theo danh sách stop words.
- Biến đổi một số dạng từ gần nhau theo bộ stemmer tiếng Anh.
- Ghi các term đã phân tích vào chỉ mục để tra cứu.

Những biến đổi này **không nhất thiết sửa chuỗi gốc** trong Hash/JSON. Vì vậy `HGET` hoặc `JSON.GET` vẫn có thể đọc bản mô tả được lưu; thứ được thay đổi là cách index biểu diễn văn bản để tìm kiếm.

Không nên dùng bản mô tả thuật toán giản lược ở trên để dự đoán chính xác mọi token: bộ tokenizer, stemmer và danh sách stop words còn phụ thuộc phiên bản và ngôn ngữ.

### 2.2. Ba câu hỏi cần tách riêng

| Câu hỏi | Thành phần chịu trách nhiệm | Ví dụ |
| --- | --- | --- |
| Dấu cách/dấu câu tách văn bản ở đâu? | **Tokenizer** | `"running, walking"` trở thành các token tìm kiếm |
| Từ quá phổ biến có được giữ trong chỉ mục? | **Stop words** | `"the"` có thể bị bỏ |
| Các biến thể của một từ có được coi gần nhau? | **Stemmer** | `run`, `running` có thể liên quan khi dùng ngôn ngữ thích hợp |

Phân tích văn bản không giống **vector embedding**. Embedding mã hóa một đoạn văn bản thành vector số theo mô hình ML; stemming/stop words thuộc đường tìm kiếm từ vựng. Hai kiểu truy vấn có thể được kết hợp trong tìm kiếm hybrid, nhưng không thay thế nhau.

## 3. Chọn kiểu trường: TEXT, TAG, NUMERIC và VECTOR

Redis Search index có thể mô tả nhiều loại trường. Với bài này, trường `TEXT` là quan trọng nhất vì nó tham gia quá trình phân tích từ vựng.

| Loại trường | Dùng để làm gì | Đặc điểm liên quan phân tích văn bản |
| --- | --- | --- |
| `TEXT` | Tìm kiếm mô tả, tiêu đề, nội dung | Tokenization, stemming, stop words và ranking toàn văn |
| `TAG` | Lọc nhãn, category, mã phân loại | Không dùng ngữ nghĩa stemming như TEXT; cú pháp TAG có quy tắc riêng |
| `NUMERIC` | Lọc số, giá, thời điểm | Không phải đối tượng tokenization theo ngôn ngữ |
| `GEO` | Lọc theo tọa độ | Không phân tích văn bản |
| `VECTOR` | Tìm kiếm theo độ gần embedding | Phụ thuộc vector và hàm khoảng cách, không phải stemmer TEXT |

Ví dụ sản phẩm có:

```text
productId    = "p101"
title        = "Running shoes"
description  = "Lightweight running shoes for the road"
category     = "footwear"
priceVnd     = 850000
```

Trong một schema tìm kiếm, có thể chọn `title TEXT`, `description TEXT`, `category TAG` và `priceVnd NUMERIC`. Đừng khai báo `productId` là TEXT chỉ vì nó là một chuỗi: mã định danh thường cần **khớp chính xác**, không cần stemming. Việc lựa chọn TAG hoặc lưu key theo ID sẽ phụ thuộc hành vi truy vấn và yêu cầu dữ liệu.

### 3.1. Vì sao mã kỹ thuật thường không phù hợp với stemming?

Các token như `SKU-001`, `OAuth2`, `HTTP-429`, `RedisJSON` và tên class Java có thể mang ý nghĩa chính xác ở từng ký tự. Nếu áp dụng tokenizer hoặc stemming của ngôn ngữ tự nhiên một cách máy móc, một mã có thể bị tách hoặc biến đổi không mong muốn.

Với những trường này, hãy cân nhắc `TAG`, tìm kiếm chính xác hoặc `TEXT NOSTEM` kết hợp quy tắc token hóa/escape rõ ràng.

## 4. Tokenization: tách token trước khi tìm kiếm

**Tokenization** là quá trình xác định những đơn vị từ vựng có thể lập chỉ mục. Trong văn bản tự nhiên, dấu cách và dấu câu thường ảnh hưởng tới ranh giới token; với một số ngôn ngữ như tiếng Trung, cần bộ tách từ chuyên biệt.

```text
Tài liệu: "Redis makes searching easier."
                            |
                            v
Ví dụ logic: ["Redis", "makes", "searching", "easier"]
                            |
                            v
Kiểm tra stop words và stemming
                            |
                            v
Term có thể dùng để tra cứu trong index
```

Danh sách trên nhằm giải thích các bước, **không khẳng định** chính xác cách Redis xử lý từng dấu câu ở mọi phiên bản.

### 4.1. Văn bản UTF-8 không đồng nghĩa có tách từ đúng cho mọi ngôn ngữ

Redis có thể lưu văn bản Unicode/UTF-8. Nhưng **khả năng lưu ký tự** và **khả năng phân tích ngôn ngữ** là hai vấn đề khác nhau:

- Redis có thể lưu chuỗi tiếng Việt có dấu trong `HASH`/`JSON`.
- Bộ tokenizer/stemmer cho tiếng Anh không tự hiểu ngữ pháp và cách tách từ tiếng Việt.
- Một từ tiếng Việt có thể gồm nhiều âm tiết cách nhau bằng dấu cách, ví dụ `"điện thoại"`.
- Câu truy vấn và tài liệu có thể khác nhau ở dấu, chuẩn hóa Unicode, viết hoa, gõ tắt hoặc tên sản phẩm.

Vì vậy, hãy kiểm thử **ngay trên dữ liệu/ngôn ngữ thực tế**. Không suy từ việc tìm được một từ UTF-8 đơn lẻ rằng hệ thống đã xử lý tốt tìm kiếm tiếng Việt.

### 4.2. Truy vấn cũng có cú pháp riêng

`FT.SEARCH` không nhận một “chuỗi thuần” theo nghĩa lúc nào cũng coi mọi dấu là ký tự bình thường. Cú pháp Search có các ký hiệu truy vấn như `@field:term`, ngoặc, dấu trừ hoặc toán tử logic.

Ví dụ:

```redis
FT.SEARCH idx:demo:en-default "running"
FT.SEARCH idx:demo:en-default "@body:running"
FT.SEARCH idx:demo:en-default "@title:shoes"
```

Khi người dùng nhập tự do, ứng dụng cần định nghĩa cách **escape/parameterize** để tránh biến văn bản người dùng thành toán tử tìm kiếm ngoài ý muốn. Lựa chọn dialect và mức hỗ trợ parameter cũng cần khớp phiên bản server.

## 5. Stop words: từ dừng được xử lý ở đâu?

**Stop words** là những từ rất phổ biến, thường ít giúp phân biệt tài liệu trong nhiều bài toán tìm kiếm. Các ví dụ tiếng Anh có thể gồm `the`, `and`, `is`, `in`, `of`.

Theo cơ chế Redis Search, stop words được loại khỏi **quá trình lập chỉ mục** và cũng bị bỏ qua khi **phân tích truy vấn**, trừ khi index được cấu hình phù hợp để giữ chúng.

### 5.1. Lợi ích và đánh đổi

Lợi ích có thể gồm:

- Giảm lượng term rất phổ biến cần lưu trong inverted index.
- Giảm công sức xử lý các term ít có tính phân biệt.
- Làm truy vấn từ khóa dài tập trung hơn vào những từ được coi là mang nội dung chính.

Đánh đổi:

- Những truy vấn chỉ gồm stop words có thể trở nên rỗng hoặc không hữu ích.
- Các cụm từ mà **chính stop word là thành phần mang ý nghĩa** có thể khó tra cứu đúng.
- Danh sách mặc định có thể không phù hợp tên thương hiệu, thuật ngữ kỹ thuật hoặc ngôn ngữ của dữ liệu.

Ví dụ trong tiếng Anh, các cụm tên riêng như `"The Who"` hoặc `"To Be"` có thể cần giữ những từ mà nhiều corpus thông thường muốn bỏ. Với nội dung học tiếng Anh, những từ `the`, `is` và `to` đôi khi chính là đối tượng cần tìm.

### 5.2. Danh sách mặc định không tự là danh sách đúng cho mọi ngôn ngữ

Redis Search có một danh sách stop words mặc định. Tài liệu Redis lưu ý danh sách mặc định được áp dụng cho các full-text index thuộc các ngôn ngữ khác nhau, không phải một bộ từ dừng tối ưu riêng cho tiếng Việt, tiếng Pháp hoặc mọi domain.

Không nên tự kết luận rằng chọn `LANGUAGE french` thì Redis cũng tự mang đến một danh sách stop words tiếng Pháp được thiết kế riêng. **Cấu hình language/stemming** và **cấu hình stop words** là hai khía cạnh cần quyết định riêng.

### 5.3. Stop words không phải danh sách cấm

Từ bị coi là stop word **không phải** từ bị cấm vì lý do bảo mật. Search không phải công cụ lọc nội dung nguy hại, xác thực quyền truy cập hay biện pháp chống lộ dữ liệu.

Một người dùng được phép đọc tài liệu còn có thể lấy nội dung qua API khác tùy quyền. Không dùng `STOPWORDS` để ẩn một trường nhạy cảm hoặc bảo vệ secret.

## 6. FT.CREATE và tùy chọn STOPWORDS

Đây là cấu hình **ở thời điểm tạo index**:

```redis
FT.CREATE indexName ON HASH PREFIX 1 keyPrefix STOPWORDS count word1 word2 ... SCHEMA field TEXT
```

Ví dụ tạo index với danh sách stop words **tùy chỉnh**:

```redis
FT.CREATE idx:demo:en-custom ON HASH PREFIX 1 demo:search:custom: LANGUAGE english STOPWORDS 3 the and or SCHEMA title TEXT body TEXT
```

Trong đó:

- `STOPWORDS 3` nói rằng có **đúng ba** từ đi sau: `the`, `and`, `or`.
- Danh sách custom **thay thế** danh sách stop words mặc định cho index, không phải “bổ sung thêm ba từ vào danh sách mặc định” theo cách hiểu phổ thông.
- `STOPWORDS` phải nằm trong phần tùy chọn của `FT.CREATE`, **trước `SCHEMA`**.
- Những trường `TEXT` thuộc index sẽ chịu ảnh hưởng của lựa chọn stop words tương ứng.

### 6.1. Không dùng stop words

```redis
FT.CREATE idx:demo:en-keep ON HASH PREFIX 1 demo:search:en: LANGUAGE english STOPWORDS 0 SCHEMA title TEXT body TEXT
```

`STOPWORDS 0` tắt cơ chế loại bỏ stop words của index. Dùng khi:

- Từ phổ biến là một phần quan trọng của tên, cú pháp, tiêu đề hoặc câu hỏi.
- Cần tìm những cụm từ có các từ mà danh sách mặc định bỏ qua.
- Domain sử dụng nhiều từ viết tắt hoặc token ngắn mà bạn không muốn loại bỏ theo danh sách mặc định.

Đổi lại, index có thể dùng thêm dung lượng và có những term phổ biến xuất hiện trong nhiều tài liệu. Cần đo thực tế thay vì coi `STOPWORDS 0` luôn nhanh hơn hoặc luôn tốt hơn.

### 6.2. Nếu không ghi STOPWORDS thì sao?

```redis
FT.CREATE idx:demo:en-default ON HASH PREFIX 1 demo:search:en: LANGUAGE english SCHEMA title TEXT body TEXT
```

Khi không chỉ định `STOPWORDS`, Redis Search sử dụng **danh sách mặc định** của engine. Hãy kiểm tra tài liệu và kết quả trên phiên bản đang triển khai thay vì tự duy trì một danh sách mặc định không được kiểm chứng trong code.

### 6.3. Vì sao chỉnh query thôi chưa đủ?

Nếu một term đã **bị loại bỏ trong quá trình index**, việc chỉ bật một tùy chọn ở phía truy vấn không thể tự tạo lại những posting list chưa từng được ghi.

Trong một số phiên bản, `FT.SEARCH` có tùy chọn `NOSTOPWORDS` ở query-time. Tuy nhiên, tùy chọn này **đã được đánh dấu deprecated từ Redis 8.0**; không nên coi nó là giải pháp bền vững để đảo ngược cấu hình stop words ở cấp index.

Nếu ứng dụng thật sự cần truy vấn các từ đã bị loại khi index, hãy **tạo và xây lại index với chính sách stop words phù hợp**, thay vì mong một cờ query-time khôi phục dữ liệu chỉ mục đã bị lược bỏ.

## 7. Stemming: biến thể từ và dạng gốc

**Stemming** là quá trình ánh xạ các biến thể từ về một dạng gần gốc theo các quy tắc của từng ngôn ngữ. Ví dụ tiếng Anh `running`, `runs` và `run` có quan hệ hình thái; một stemmer phù hợp có thể giúp truy vấn một dạng từ tìm ra những biến thể liên quan.

Stemming **không đồng nghĩa**:

- Dịch thuật: `phone` không tự được dịch thành `điện thoại`.
- Sửa lỗi chính tả: `redis` không tự trở thành `redsi`.
- Đồng nghĩa theo nghĩa: `car` và `automobile` không tự tương đương chỉ nhờ stemmer.
- Embedding ngữ nghĩa: `"giày chạy bộ"` và `"running shoes"` không tự kết nối ngữ nghĩa vì cùng một stem.

### 7.1. NOSTEM ở cấp trường

Khi khai báo một trường `TEXT`, có thể đặt `NOSTEM`:

```redis
FT.CREATE idx:demo:nostem ON HASH PREFIX 1 demo:search:nostem: LANGUAGE english STOPWORDS 0 SCHEMA title TEXT description TEXT NOSTEM
```

Trong schema trên:

- `title TEXT` có thể dùng stemming của language đã cấu hình.
- `description TEXT NOSTEM` **không dùng stemming** cho trường đó.
- `NOSTEM` không tự biến `description` thành trường `TAG` hoặc khớp nguyên chuỗi; tokenization và cú pháp tìm kiếm TEXT vẫn tồn tại.
- `STOPWORDS 0` vẫn là quyết định **ở cấp index** và tác động độc lập với `NOSTEM`.

Khi mô hình hóa mã kỹ thuật có ngữ nghĩa đúng từng chữ, `NOSTEM` có thể tránh biến thể từ không mong muốn, nhưng muốn **khớp chính xác cả mã** vẫn nên xem xét kiểu `TAG` hoặc chiến lược indexing riêng.

### 7.2. VERBATIM ở phía truy vấn

`FT.SEARCH` có thể nhận `VERBATIM` để **không mở rộng truy vấn bằng stemming**:

```redis
FT.SEARCH idx:demo:en-default "running" NOCONTENT
FT.SEARCH idx:demo:en-default "running" VERBATIM NOCONTENT
```

Hai kết quả có thể khác nhau tùy các term đã được index và bộ stemmer. `VERBATIM` chỉ tác động cách diễn giải truy vấn; nó **không giống** việc index ngay từ đầu tất cả trường với `NOSTEM` và không tự đảo ngược stem đã lưu trong index.

### 7.3. Chọn NOSTEM theo domain

| Dữ liệu | Lựa chọn cần cân nhắc | Vì sao |
| --- | --- | --- |
| Bài viết tiếng Anh tự nhiên | TEXT với language phù hợp | Có thể hữu ích khi các từ biến hình thái |
| Mã sản phẩm, class Java, tên API | TAG hoặc TEXT NOSTEM | Tránh biến đổi từ làm sai định danh |
| Mô tả kỹ thuật hỗn hợp | Tách trường toàn văn và trường định danh | Một policy khó phù hợp mọi token |
| Văn bản tiếng Việt đã tách từ ngoài Redis | TEXT NOSTEM, STOPWORDS theo thiết kế | Không áp một stemmer ngôn ngữ khác lên dữ liệu tùy ý |

## 8. Cấu hình LANGUAGE khi tạo index

Một schema Search có thể chỉ định ngôn ngữ mặc định cho quá trình xử lý TEXT:

```redis
FT.CREATE idx:demo:english ON HASH PREFIX 1 demo:search:english: LANGUAGE english SCHEMA title TEXT description TEXT
```

Nếu không chỉ định, Redis Search dùng mặc định **english** cho ngữ cảnh xử lý ngôn ngữ theo tài liệu.

`LANGUAGE` cần tên ngôn ngữ được engine hỗ trợ; đó **không phải** trường tùy ý như `"vi-VN"` mà bạn có thể đặt bất kỳ tên nào.

### 8.1. Ngôn ngữ được hỗ trợ phụ thuộc phiên bản

Danh sách stemmer/language được Redis công bố có nhiều ngôn ngữ như `english`, `french`, `german`, `spanish`, `portuguese`, `chinese` và các ngôn ngữ khác. Danh sách có thể mở rộng theo phiên bản Redis Search.

**Điểm cần nhớ cho ứng dụng tiếng Việt:** tài liệu ngôn ngữ chính thức được kiểm tra cho bài này **không liệt kê `vietnamese` như một giá trị LANGUAGE/stemmer được hỗ trợ**. Vì vậy, không đưa lệnh:

```redis
FT.CREATE idx:demo:bad ON HASH PREFIX 1 demo:search:bad: LANGUAGE vietnamese SCHEMA body TEXT
```

vào hướng dẫn triển khai như một cấu hình bảo đảm hoạt động; đó là **ví dụ cần tránh** trên những phiên bản không hỗ trợ language này. Nếu tương lai engine bổ sung ngôn ngữ mới, hãy kiểm tra tài liệu đúng phiên bản trước khi sử dụng.

Không nên chỉ chuyển sang `LANGUAGE english` rồi tuyên bố tiếng Việt đã được phân tích đúng. English stemmer không tự giải quyết bài toán ghép âm tiết, chuẩn hóa dấu hay từ ghép tiếng Việt.

### 8.2. LANGUAGE_FIELD cho tài liệu đa ngôn ngữ

Nếu một index chứa các tài liệu nhiều ngôn ngữ, có thể chỉ định trường dữ liệu lưu tên language:

```redis
FT.CREATE idx:demo:multilang ON HASH PREFIX 1 demo:search:ml: LANGUAGE english LANGUAGE_FIELD lang STOPWORDS 0 SCHEMA title TEXT body TEXT
```

Thêm hai tài liệu:

```redis
HSET demo:search:ml:1 lang english title "Running in the park" body "Runners enjoy the morning"
HSET demo:search:ml:2 lang french title "Courir au parc" body "Les coureurs aiment le matin"
```

`LANGUAGE_FIELD lang` báo cho Search rằng tài liệu có thuộc tính chứa language để lựa chọn cách phân tích ở **lúc lập chỉ mục**. Những giá trị trong `lang` phải là tên ngôn ngữ được Redis hỗ trợ; nếu dữ liệu cung cấp giá trị không hợp lệ, quá trình indexing có thể lỗi hoặc không cho kết quả mong muốn theo phiên bản.

**Lưu ý:** `LANGUAGE_FIELD` không phải một thuật toán tự động nhận diện tiếng Pháp/tiếng Anh từ nội dung văn bản. Ứng dụng chịu trách nhiệm gắn metadata ngôn ngữ đúng. Với tài liệu có nội dung trộn ngôn ngữ trong cùng một trường TEXT, một giá trị language cho toàn document có thể không diễn tả được mọi token.

### 8.3. LANGUAGE phía FT.SEARCH

Truy vấn có thể chỉ định language:

```redis
FT.SEARCH idx:demo:multilang "@body:runners" LANGUAGE english NOCONTENT
FT.SEARCH idx:demo:multilang "@body:coureurs" LANGUAGE french NOCONTENT
```

Phía index và phía query cần dùng quy tắc ngôn ngữ tương thích. `LANGUAGE english` ở truy vấn điều khiển cách query được phân tích/biến đổi; nó **không tự chỉ lọc tài liệu có metadata `lang = english`**. Nếu cần lọc ngôn ngữ như một điều kiện nghiệp vụ, hãy index metadata ngôn ngữ thêm dưới dạng trường phù hợp (chẳng hạn `TAG`) và lọc rõ ràng.

### 8.4. Không trộn language và stop words thành một cấu hình

| Cấu hình | Phạm vi | Vai trò |
| --- | --- | --- |
| `LANGUAGE english` trong FT.CREATE | Mặc định của index | Chọn xử lý ngôn ngữ/stemming |
| `LANGUAGE_FIELD lang` | Theo document | Lấy language từ một trường metadata |
| `LANGUAGE french` trong FT.SEARCH | Theo truy vấn | Phân tích truy vấn bằng ngôn ngữ được chỉ định |
| `NOSTEM` trong khai báo TEXT | Theo field | Không stemming tại trường đó |
| `STOPWORDS 0` | Theo index | Không loại stop words |
| `STOPWORDS n ...` | Theo index | Dùng danh sách stop words tùy chỉnh |

Đây là những trục cấu hình **riêng biệt**. Thay đổi một trục không bảo đảm các trục còn lại tự phù hợp.

## 9. Lab A: so sánh index có stop words mặc định và index không có stop words

Ví dụ sau dùng dữ liệu **tiếng Anh** để quan sát cơ chế một cách có thể kiểm chứng, thay vì giả định Redis đã có bộ phân tích tiếng Việt.

### 9.1. Tạo hai index nhìn vào cùng nhóm Hash

```redis
FT.CREATE idx:demo:en-default ON HASH PREFIX 1 demo:search:en: LANGUAGE english SCHEMA title TEXT body TEXT
FT.CREATE idx:demo:en-keep ON HASH PREFIX 1 demo:search:en: LANGUAGE english STOPWORDS 0 SCHEMA title TEXT body TEXT
```

Hai index cùng theo dõi những key có prefix `demo:search:en:` nhưng áp dụng **chính sách stop words khác nhau**. Tạo riêng các tên index để có thể so sánh cùng tài liệu đầu vào.

> Nếu chạy lại lệnh `FT.CREATE` khi index đã tồn tại, Redis có thể báo lỗi “index already exists”. Không tự xóa index production chỉ để chạy lại bài lab; dùng môi trường thử nghiệm hoặc tên index khác.

### 9.2. Thêm dữ liệu

```redis
HSET demo:search:en:1 title "A quick guide" body "The runner is running in the park"
HSET demo:search:en:2 title "Park trails" body "People run through the park"
HSET demo:search:en:3 title "Cooking lessons" body "Baking is different from running"
```

Nếu index được tạo trước khi ghi Hash, Redis Search sẽ cập nhật chỉ mục khi các Hash được ghi. Nếu bạn tạo index sau khi dữ liệu tồn tại, khả năng index quét dữ liệu cũ phụ thuộc cú pháp/tùy chọn và phiên bản; hãy chờ tiến trình indexing hoàn tất trước khi kết luận số match.

### 9.3. Kiểm tra tìm kiếm theo thuật ngữ nội dung

```redis
FT.SEARCH idx:demo:en-default "@body:running" NOCONTENT
FT.SEARCH idx:demo:en-keep "@body:running" NOCONTENT
FT.SEARCH idx:demo:en-default "@title:park" NOCONTENT
```

Kết quả có thể được phân biệt bởi stemming và phân bố term trong index. Mục tiêu là đối chiếu **tập document ID**, không dự đoán điểm ranking hoặc thứ tự tuyệt đối nếu chưa khai báo sort.

### 9.4. Truy vấn một stop word

```redis
FT.SEARCH idx:demo:en-default "the" NOCONTENT
FT.SEARCH idx:demo:en-keep "the" NOCONTENT
```

Trong index mặc định, `the` nằm trong nhóm từ phổ biến có thể bị loại khỏi chỉ mục và query; tìm riêng từ này có thể không trả kết quả hữu ích theo hành vi parser của phiên bản đang chạy. Index `STOPWORDS 0` cho phép giữ và truy vấn term này.

**Kỳ vọng cốt lõi:** cùng một tập Hash, chính sách stop words khiến những term nào được đưa vào inverted index khác nhau. Không khẳng định một thứ tự hoặc thông báo cụ thể của Redis CLI vì còn phụ thuộc phiên bản và dialect.

### 9.5. FT.EXPLAIN để quan sát cách phân tích truy vấn

```redis
FT.EXPLAIN idx:demo:en-default "running"
FT.EXPLAIN idx:demo:en-default "@body:running"
FT.EXPLAIN idx:demo:en-keep "the"
```

`FT.EXPLAIN` giúp xem cây truy vấn và cách engine diễn giải các term; đây là công cụ chẩn đoán hữu ích khi một từ bị biến đổi hoặc bỏ qua. Dạng cây giải thích có thể khác giữa các phiên bản, vì vậy không nên viết test phụ thuộc một chuỗi `FT.EXPLAIN` cố định.

Khi muốn xem thông tin schema/index, có thể gọi:

```redis
FT.INFO idx:demo:en-default
FT.INFO idx:demo:en-keep
```

Kết hợp `FT.INFO` với tài liệu cấu hình để xác nhận index nào đang hoạt động, số tài liệu đã index và các tùy chọn có thể được engine công bố.

## 10. Lab B: stemming và trường NOSTEM

### 10.1. Tạo schema có hai trường xử lý khác nhau

```redis
FT.CREATE idx:demo:stemming ON HASH PREFIX 1 demo:search:stem: LANGUAGE english STOPWORDS 0 SCHEMA body TEXT exactText TEXT NOSTEM
```

Ghi tài liệu:

```redis
HSET demo:search:stem:1 body "The runners were running" exactText "The runners were running"
HSET demo:search:stem:2 body "A person runs every morning" exactText "A person runs every morning"
```

Trường `body` được index với khả năng stemming tiếng Anh; `exactText` tắt stemming nhưng **vẫn là trường TEXT**.

### 10.2. So sánh truy vấn

```redis
FT.SEARCH idx:demo:stemming "@body:running" NOCONTENT
FT.SEARCH idx:demo:stemming "@exactText:running" NOCONTENT
FT.SEARCH idx:demo:stemming "@body:running" VERBATIM NOCONTENT
```

Chú ý:

- Kết quả của `body` và `exactText` có thể khác vì stemmer tạo ra/khớp những dạng từ khác nhau.
- `VERBATIM` giới hạn query expansion, không sửa cách tài liệu đã được index.
- Một số thay đổi rất nhỏ về từ có thể được stemmer đưa về cùng gốc; một số cặp từ nhìn có vẻ liên quan lại không được đưa về chung gốc. Cần đo với bộ từ thực tế.

### 10.3. Vì sao đây không phải kiểm thử ngữ nghĩa?

Nếu người dùng nhập `"exercise"` mà tài liệu chỉ chứa `"running"`, stemming **không có nhiệm vụ** suy ra ý nghĩa “tập thể dục” từ khái niệm “chạy bộ”. Những truy vấn đồng nghĩa, viết sai, đa ngôn ngữ hoặc tìm theo ý nghĩa cần các giải pháp bổ sung như từ điển đồng nghĩa, n-gram, logic ứng dụng, hoặc vector search/hybrid search.

## 11. Lab C: chiến lược cho tài liệu tiếng Việt

### 11.1. Không có stemmer tiếng Việt thì thiết kế thế nào?

Với các phiên bản Redis Search mà danh sách chính thức **không có `vietnamese`**, một lựa chọn khởi đầu có kiểm soát là:

1. Giữ **nội dung gốc** tiếng Việt để hiển thị và phục vụ nghiệp vụ.
2. Có một trường **dành riêng cho tìm kiếm** được ứng dụng tiền xử lý theo quy tắc thống nhất.
3. Dùng `TEXT NOSTEM` cho trường tìm kiếm khi không muốn áp các phép stemming ngoại ngữ.
4. Dùng `STOPWORDS 0` hoặc một danh sách stop words được đánh giá bằng dữ liệu tiếng Việt thật.
5. Áp dụng cùng pipeline chuẩn hóa cho **tài liệu và truy vấn**.

Lưu ý: `NOSTEM` **không phải** một tokenizer tiếng Việt. Nếu pipeline cần tách từ/ngữ nghĩa tiếng Việt, hãy dùng bộ tách từ hoặc NLP chuyên dụng ở tầng ứng dụng và đo chất lượng trên tập truy vấn tiếng Việt thực tế.

### 11.2. Ví dụ chỉ mục trên trường chuẩn hóa

```redis
FT.CREATE idx:demo:vi ON HASH PREFIX 1 demo:search:vi: STOPWORDS 0 SCHEMA title TEXT NOSTEM searchText TEXT NOSTEM category TAG
```

Ghi hai tài liệu:

```redis
HSET demo:search:vi:1 title "Điện thoại thông minh" searchText "dien thoai thong minh camera pin" category "electronics"
HSET demo:search:vi:2 title "Máy tính xách tay" searchText "may tinh xach tay pin ban phim" category "electronics"
```

Trường `searchText` ở ví dụ dùng văn bản **không dấu** đã được chuẩn hóa thủ công cho mục đích minh họa. Không suy từ ví dụ này rằng chuyển tiếng Việt sang không dấu luôn là lựa chọn đúng: bỏ dấu có thể tạo những từ khác nghĩa, mất tín hiệu ranking và gây nhầm lẫn ở tên riêng.

Truy vấn:

```redis
FT.SEARCH idx:demo:vi "@searchText:(dien thoai)" NOCONTENT
FT.SEARCH idx:demo:vi "@searchText:pin" NOCONTENT
FT.SEARCH idx:demo:vi "@category:{electronics}" NOCONTENT
```

Các truy vấn dựa trên token của `searchText` hoặc category, **không** dựa trên stemmer tiếng Việt không tồn tại trong cấu hình mẫu. Với một index thật, thử nghiệm nên kiểm tra khả năng khớp chính xác, bỏ dấu, lỗi gõ, tách từ nhiều âm tiết và mức độ liên quan khi xếp hạng.

### 11.3. Mô hình dual-field để bảo toàn dữ liệu gốc

```text
Document
  title       = "Điện thoại thông minh"  (bản gốc để hiển thị)
  searchText  = "dien thoai thong minh"  (trường phục vụ tìm kiếm)
  category    = "electronics"           (TAG để lọc)
```

**Rủi ro phải quản lý:**

- Hai trường phải được cập nhật nhất quán khi tài liệu thay đổi.
- Cả nguồn và truy vấn phải dùng cùng thuật toán chuẩn hóa.
- Cách tách từ phải được version hóa nếu thay đổi, để có thể xây lại index.
- Search theo chuỗi không dấu có thể đưa ra kết quả không phù hợp hoặc bỏ lỡ các biến thể chữ viết.
- Không dùng chữ tiếng Việt không dấu làm tên người dùng/địa chỉ đã được chuẩn hóa cho mọi mục đích nghiệp vụ.

### 11.4. Stop words tiếng Việt cần được đo chứ không tự đoán

Những từ rất phổ biến trong câu có thể là stop words trong một corpus, nhưng lại là từ khóa có giá trị ở corpus khác. Với tài liệu học ngôn ngữ, tin pháp lý hoặc tên sản phẩm, loại bỏ một từ ngắn có thể làm sai kết quả.

Quy trình hợp lý:

1. Thu thập một bộ **câu truy vấn thực tế** và tài liệu có nhãn liên quan.
2. Đề xuất danh sách từ dừng bằng phân tích tần suất và đánh giá domain.
3. So sánh `STOPWORDS 0` với chính sách tùy chỉnh trên **hai index** cùng dữ liệu.
4. Đo precision/recall, tỷ lệ truy vấn không có kết quả, kích thước index và latency.
5. Chọn chính sách theo dữ liệu quan sát; lưu version để tái lập phép thử.

## 12. Tài liệu đa ngôn ngữ và giới hạn của LANGUAGE_FIELD

Với dữ liệu chứa tiếng Anh, Pháp và Việt, không nên tự dùng một `LANGUAGE_FIELD` để biểu diễn cả ba khi engine chưa hỗ trợ Vietnamese.

Một số phương án kiến trúc:

| Phương án | Ưu điểm | Điểm phải kiểm soát |
| --- | --- | --- |
| Một index, `LANGUAGE_FIELD` cho ngôn ngữ được hỗ trợ | Dễ quản lý cùng một corpus | Language metadata đúng; query language khớp; tài liệu đa ngôn ngữ khó xử lý |
| Index riêng theo ngôn ngữ | Dễ tùy chỉnh stemming/stop words | Nhiều index, thêm công việc routing/merge kết quả |
| Trường normalized dùng `NOSTEM` | Chủ động pipeline tiền xử lý | Không tự có phân tích ngôn ngữ chuẩn; dễ mất thông tin |
| Hybrid lexical + vector | Bổ sung tìm kiếm theo ý nghĩa | Cần embedding model, đánh giá chất lượng, chi phí và quyền dữ liệu |

Nếu app dùng `LANGUAGE_FIELD`, hãy kiểm tra giá trị của trường trước khi ghi tài liệu. Không đặt `lang=vietnamese` và kỳ vọng Redis Search tự hoạt động khi chưa có hỗ trợ. Với nội dung trộn nhiều ngôn ngữ trong cùng document, có thể cần tách trường hoặc tách index tùy nghiệp vụ.

### 12.1. LANGUAGE trong FT.SEARCH không phải bộ lọc locale

`FT.SEARCH idx query LANGUAGE french` nhằm điều khiển phân tích query bằng French stemmer. Nó không tự thêm điều kiện `@lang:{french}`.

Nếu cần chỉ trả tài liệu tiếng Pháp, hãy lập chỉ mục thuộc tính ngôn ngữ dưới dạng TAG trong schema phù hợp:

```redis
FT.CREATE idx:demo:ml-filter ON HASH PREFIX 1 demo:search:mlf: LANGUAGE english LANGUAGE_FIELD lang STOPWORDS 0 SCHEMA title TEXT body TEXT lang TAG
```

Với index đó, một truy vấn có điều kiện TAG và LANGUAGE có thể là:

```redis
FT.SEARCH idx:demo:ml-filter "@lang:{french} @body:coureurs" LANGUAGE french NOCONTENT
```

Ở đây `@lang:{french}` **lọc metadata**, còn `LANGUAGE french` **điều khiển xử lý query**. Hai điều kiện có trách nhiệm khác nhau.

## 13. Những cấu hình thường xuyên bị nhầm lẫn

| Tình huống | Sai lầm | Hướng xử lý đúng |
| --- | --- | --- |
| Cần giữ từ `the` để tìm tên riêng | Chỉ bật query option trên index đã bỏ `the` | Xây lại index với `STOPWORDS 0` hoặc policy thích hợp |
| Không muốn stemming trên mã | Coi `NOSTEM` là khớp nguyên toàn bộ mã | Xét `TAG` hoặc xử lý mã chính xác; `NOSTEM` chỉ tắt stemming |
| Dữ liệu tiếng Việt | Dùng `LANGUAGE vietnamese` khi engine không hỗ trợ | Kiểm tra danh sách language; tiền xử lý hoặc giải pháp khác |
| Ngôn ngữ Pháp/Anh trong một index | Chỉ dựa vào tên tài liệu để đoán language | Lưu metadata và dùng `LANGUAGE_FIELD` đúng |
| Cần lọc đúng tài liệu French | Chỉ thêm `LANGUAGE french` tại query | Thêm field TAG/điều kiện lọc ngôn ngữ |
| Từ đồng nghĩa | Mong stemming hiểu `car = automobile` | Dùng synonyms/embedding hoặc logic tìm kiếm bổ sung |
| Unicode có dấu | Tưởng lưu UTF-8 là đủ để có NLP tốt | Kiểm thử tokenization, dấu, normalize và tách từ |
| Tìm kiếm vector | Nghĩ STOPWORDS thay đổi vector đã tính | STOPWORDS thuộc lexical index; embedding là pipeline riêng |
| Kết quả không ổn định | Chỉ nhìn thứ tự khi không có sort rõ ràng | Đánh giá tập ID, score, query và version engine |

## 14. Kiểm tra và gỡ lỗi truy vấn

Khi một câu tìm kiếm bất ngờ không khớp, đừng vội sửa dữ liệu. Hãy theo thứ tự:

1. **Xác nhận key/index đúng:** `FT.INFO idx`, `TYPE key`, schema field và prefix đang dùng.
2. **Xác nhận dữ liệu được index:** Hash/JSON thực có trường `TEXT` đúng tên không? Có bị `NOINDEX`, thiếu key hoặc chưa index xong không?
3. **Kiểm tra query syntax:** có ký tự đặc biệt cần escape không, query có bị parser xem là phép toán khác không?
4. **Kiểm tra stop words:** term có nằm trong danh sách mặc định/tùy chỉnh không?
5. **Kiểm tra stemming và language:** index language, document language, query LANGUAGE có tương thích không?
6. **So sánh với VERBATIM/NOSTEM:** xem vấn đề có liên quan mở rộng từ hay không.
7. **Dùng FT.EXPLAIN hoặc FT.PROFILE nếu cần:** quan sát cách parse và thực thi, theo khả năng của phiên bản Redis.
8. **Đối chiếu tập dữ liệu chuẩn:** kiểm tra vài truy vấn tiếng Việt/Anh/Pháp đã có expected match.

### 14.1. Một kết quả có thể không khớp vì nhiều nguyên nhân

Ví dụ người dùng tìm `"điện thoại"` nhưng không thấy tài liệu:

- Trường `searchText` chứa biểu diễn không dấu nhưng query chưa được chuẩn hóa tương ứng.
- Tài liệu đã được lưu nhưng chưa vào đúng index.
- Cú pháp query chứa dấu/ký tự mà tokenizer xử lý khác mong đợi.
- Cấu hình stop words tùy chỉnh loại nhầm một token.
- Search index được xây bằng policy cũ, còn client vừa thay đổi cách normalize.
- Bộ tokenization không tách cụm nhiều âm tiết theo kỳ vọng.

Vì vậy phải quan sát **pipeline đầu vào, index và query**, không tự kết luận “Redis không hỗ trợ Unicode” chỉ từ một câu không ra kết quả.

## 15. Thực hành Java với Spring Data Redis

Trong ứng dụng Java, nên coi Search là một API truy vấn có **schema và parser**, không đơn giản là `jedis.get(key)`. Tùy phiên bản, Jedis, Lettuce và các thư viện liên quan có API Search chuyên dụng; ví dụ sau minh họa gửi lệnh Redis trực tiếp qua `StringRedisTemplate` khi driver hỗ trợ `execute`.

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisSearchTextGateway {
    private final StringRedisTemplate redis;

    public RedisSearchTextGateway(StringRedisTemplate redis) {
        this.redis = Objects.requireNonNull(redis);
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    /**
     * Thuc hien truy van TEXT theo field da duoc chi muc.
     * Query phai duoc tao tu cac token da kiem soat, khong ghep
     * truc tiep chuoi nhap tu do cua nguoi dung neu chua escape.
     */
    public Object searchBody(String index, String safeQuery, String language) {
        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute("FT.SEARCH",
                utf8(index),
                utf8("@body:(" + safeQuery + ")"),
                utf8("LANGUAGE"),
                utf8(language),
                utf8("NOCONTENT"),
                utf8("LIMIT"),
                utf8("0"),
                utf8("10"))
        );
    }
}
```

Ví dụ sử dụng với **query đã được kiểm tra**:

```java
RedisSearchTextGateway gateway = new RedisSearchTextGateway(stringRedisTemplate);
Object response = gateway.searchBody(
    "idx:demo:multilang",
    "runners",
    "english"
);
```

`stringRedisTemplate` ở đây là bean Spring được ứng dụng cung cấp. Kiểu phản hồi `Object` được dùng có chủ đích vì lệnh `FT.SEARCH` có thể trả mảng RESP2, map/structure RESP3 hoặc các kiểu do driver chuyển đổi. Một hệ thống production nên dùng lớp adapter/DTO được kiểm thử với phiên bản server và client cụ thể.

### 15.1. Tách ngôn ngữ khỏi dữ liệu người dùng

Không cho client gửi tùy ý `LANGUAGE` rồi làm hệ thống lỗi do tên không được hỗ trợ. Ví dụ xác thực đơn giản:

```java
import java.util.Set;

public final class SearchLanguages {
    private static final Set<String> ENABLED =
        Set.of("english", "french", "german");

    public static String checked(String requested) {
        if (requested == null || !ENABLED.contains(requested)) {
            throw new IllegalArgumentException("Unsupported search language");
        }
        return requested;
    }
}
```

Danh sách trên là **allowlist ví dụ theo sản phẩm**, không phải danh sách đầy đủ ngôn ngữ Redis hỗ trợ. Với dữ liệu tiếng Việt, ứng dụng có thể định tuyến sang một index đã tiền xử lý, chứ không cố truyền `LANGUAGE vietnamese` nếu Redis không hỗ trợ.

### 15.2. Query injection và escaping

Trường `safeQuery` trong ví dụ được xem là **đã chuẩn hóa/escape**. Không ghép thẳng:

```java
// KHONG DUNG truc tiep chuoi raw cua nguoi dung trong cu phap Search.
// String query = "@body:(" + rawUserText + ")";
```

Thay vào đó, dùng API query builder hoặc parameterization được client/version hỗ trợ. Giới hạn số token, chiều dài query và độ sâu toán tử để tránh truy vấn tốn chi phí hoặc làm lộ tài liệu ngoài phạm vi cho phép.

### 15.3. Tự động hóa kiểm thử chất lượng

Một bộ test tích hợp nên có:

- Dữ liệu tiếng Anh chứa biến thể hình thái và stop words phổ biến.
- Dữ liệu tiếng Việt có dấu/không dấu, từ ghép nhiều âm tiết và tên sản phẩm.
- Dữ liệu đa ngôn ngữ có metadata `lang`.
- Truy vấn chỉ có stop word, truy vấn có từ khóa định danh kỹ thuật.
- Kết quả kỳ vọng theo **ID tài liệu**, không phụ thuộc score/ranking khi không cần.
- Thử trên đúng Redis phiên bản triển khai, không chỉ unit test mô phỏng parser.

## 16. Thay đổi chính sách phân tích văn bản và xây lại index

**Phân tích văn bản ảnh hưởng dữ liệu đã lập chỉ mục.** Nếu bạn thay danh sách stop words, stemmer, cách normalize hoặc schema field, không đủ chỉ cập nhật một biến cấu hình trong service Java.

Một quy trình thay đổi an toàn có thể là:

1. Ghi nhận cấu hình hiện tại: `FT.INFO`, định nghĩa index, bộ stop words, language và pipeline tiền xử lý.
2. Tạo một **index mới có tên khác** với policy mới; không xóa index đang phục vụ sản xuất khi chưa có đường quay lui.
3. Index lại dữ liệu hiện có theo chính sách mới; kiểm tra hoàn tất và tiến độ cập nhật.
4. So sánh kết quả hai index trên bộ query mẫu và traffic quan sát được.
5. Đo kích thước index, latency, memory, số query không có kết quả, precision/recall.
6. Chuyển ứng dụng sang index mới khi đã kiểm chứng; theo dõi sai lệch và sẵn sàng rollback.
7. Chỉ thu hồi index cũ khi không còn client phụ thuộc và có quyền vận hành thích hợp.

**Lưu ý:** `FT.DROPINDEX` mặc định xóa **index**, còn tùy chọn xóa luôn documents có tác dụng khác và có thể nguy hiểm. Không đưa lệnh cleanup phá hủy vào bài lab như một bước bắt buộc trên môi trường dùng chung.

## 17. Tìm kiếm toàn văn và vector trong cùng ứng dụng

Redis có thể hỗ trợ chỉ mục TEXT và VECTOR trong cùng hệ thống, nhưng chúng xử lý dữ liệu ở những tầng khác nhau:

```text
             "giày chạy bộ"
                   |
       +-----------+------------+
       |                        |
 Lexical preprocessing      Embedding model
 token/stopword/stemming    vector số
       |                        |
     TEXT index              VECTOR index
       |                        |
       +-----------+------------+
                   |
          kết hợp/lọc/xếp hạng
                   |
            kết quả trả về
```

**Từ dừng và stemming** ảnh hưởng đến nhánh lexical. **Embedding** thường được tính ngoài Redis theo mô hình ML riêng; Redis quản lý dữ liệu vector và truy vấn khoảng cách theo schema vector.

Nếu mô hình embedding được huấn luyện để hiểu tiếng Việt, điều đó **không làm Redis Search đột nhiên có stemmer tiếng Việt**. Ngược lại, cấu hình `STOPWORDS 0` cho TEXT cũng không tự thay đổi vector embedding đã tính.

Trong tìm kiếm sản phẩm, một thiết kế có thể dùng:

- TAG để lọc danh mục và điều kiện nghiệp vụ.
- TEXT để khớp từ khóa tên sản phẩm, mã kỹ thuật.
- VECTOR để gợi ý theo ý nghĩa mô tả.
- Chính sách ranking phối hợp theo metric đã được đánh giá.

Chọn chiến lược theo mục tiêu recall, precision, chi phí tính embedding, giới hạn latency và mức độ quan trọng của việc khớp tên/mã chính xác.

## 18. Các lỗi thiết kế và cách xử lý

| Nhầm lẫn | Hậu quả | Hướng giải quyết |
| --- | --- | --- |
| Tưởng TEXT tìm kiếm là so sánh chuỗi gốc | Bất ngờ khi dấu câu/từ dạng khác bị biến đổi | Hiểu tokenizer, stemming, stop words |
| Cho rằng STOPWORDS chỉ hoạt động ở truy vấn | Không hiểu vì sao không thể tìm từ đã bị loại khi index | Cấu hình đúng lúc tạo index và xây lại index |
| Tự định nghĩa `STOPWORDS 3` nhưng chỉ đưa 2 từ | Lệnh tạo index lỗi | Số `count` phải bằng số từ theo sau |
| Tưởng STOPWORDS custom cộng vào danh sách mặc định | Dự đoán sai term bị bỏ | Hiểu custom list thay thế danh sách mặc định |
| Bật `STOPWORDS 0` trên production không đo | Có thể tăng tài nguyên index | So sánh benchmark/quality trước |
| Dùng `NOSTEM` để tắt tất cả xử lý TEXT | Vẫn có tokenization và parsing | Chọn TAG/exact-match khi phù hợp |
| Mong stemmer xử lý đồng nghĩa hoặc dịch | Không tìm ra tài liệu cùng ý nghĩa khác từ | Synonyms, embedding, hybrid hoặc logic bổ sung |
| Dùng `LANGUAGE vietnamese` không kiểm tra hỗ trợ | Lỗi lệnh hoặc indexing | Kiểm tra tài liệu version; tiền xử lý ngoài Redis |
| Dùng LANGUAGE french để lọc chỉ document French | Trả tài liệu ngôn ngữ khác | Thêm field TAG để lọc locale |
| Gán language sai cho document | Index/query stemming không khớp | Kiểm tra metadata và LANGUAGE_FIELD |
| Tự tin rằng Unicode có dấu được tìm hoàn hảo | Tìm kiếm tiếng Việt thiếu từ ghép/nhầm dấu | Test với corpus Việt; chuẩn hóa/tách từ nhất quán |
| Trộn tên kỹ thuật vào field ngôn ngữ tự nhiên | Stemming/tokenization làm sai identifier | Index TAG hoặc trường riêng NOSTEM |
| Tự thay pipeline normalize nhưng không reindex | Index cũ và truy vấn mới không tương thích | Version pipeline và tái lập chỉ mục |
| Dùng NOSTOPWORDS query-time thay cho STOPWORDS 0 | Không phục hồi term đã bỏ khi index; tùy chọn deprecated | Cấu hình index đúng và migrate |
| Dùng kết quả test phụ thuộc score cố định | Flaky khi engine/ranking thay đổi | Test invariant và tập ID mục tiêu |

## 19. Bài thực hành tổng hợp

Thực hiện trên Redis có hỗ trợ Search, với key/index prefix `demo:search:` và `idx:demo:`. Không xóa index đang dùng chung khi chạy lại thử nghiệm.

### Bài 1 — Tạo hai index có policy stop words khác nhau

```redis
FT.CREATE idx:demo:lab-default ON HASH PREFIX 1 demo:search:lab: LANGUAGE english SCHEMA body TEXT
FT.CREATE idx:demo:lab-no-stop ON HASH PREFIX 1 demo:search:lab: LANGUAGE english STOPWORDS 0 SCHEMA body TEXT
```

Ghi tài liệu:

```redis
HSET demo:search:lab:1 body "The runner and the coach"
HSET demo:search:lab:2 body "A guide to the forest"
```

So sánh:

```redis
FT.SEARCH idx:demo:lab-default "the" NOCONTENT
FT.SEARCH idx:demo:lab-no-stop "the" NOCONTENT
```

**Kỳ vọng cần kiểm chứng:** hai index có chính sách khác nhau đối với token `the`. Không dựa vào thứ tự ranking; kiểm tra sự hiện diện của term khi query và các thông báo parser trên bản Redis đang dùng.

### Bài 2 — Stop words tùy chỉnh

```redis
FT.CREATE idx:demo:lab-custom ON HASH PREFIX 1 demo:search:custom-lab: STOPWORDS 2 alpha beta SCHEMA body TEXT
HSET demo:search:custom-lab:1 body "alpha gamma beta"
FT.SEARCH idx:demo:lab-custom "gamma" NOCONTENT
FT.SEARCH idx:demo:lab-custom "alpha" NOCONTENT
```

**Kỳ vọng:** `gamma` vẫn là term tìm kiếm; `alpha` là từ đã được cấu hình để bỏ. Giải thích vì sao custom list ở đây không đơn thuần “thêm alpha và beta vào mặc định”.

### Bài 3 — Field NOSTEM

```redis
FT.CREATE idx:demo:lab-stem ON HASH PREFIX 1 demo:search:lab-stem: LANGUAGE english STOPWORDS 0 SCHEMA natural TEXT literal TEXT NOSTEM
HSET demo:search:lab-stem:1 natural "runners running" literal "runners running"
FT.SEARCH idx:demo:lab-stem "@natural:running" NOCONTENT
FT.SEARCH idx:demo:lab-stem "@literal:running" NOCONTENT
```

**Kỳ vọng:** so sánh cách tìm match trong hai field. Không kết luận mọi dạng từ đều được stem về cùng một gốc.

### Bài 4 — Kiểm tra ngôn ngữ và query

```redis
FT.CREATE idx:demo:lab-ml ON HASH PREFIX 1 demo:search:lab-ml: LANGUAGE english LANGUAGE_FIELD lang STOPWORDS 0 SCHEMA body TEXT
HSET demo:search:lab-ml:en lang english body "Runners run quickly"
HSET demo:search:lab-ml:fr lang french body "Les coureurs courent rapidement"
FT.SEARCH idx:demo:lab-ml "@body:runners" LANGUAGE english NOCONTENT
FT.SEARCH idx:demo:lab-ml "@body:coureurs" LANGUAGE french NOCONTENT
```

**Kỳ vọng:** query được phân tích theo language do client chỉ định. `LANGUAGE` không phải một điều kiện lọc `lang` tự động.

### Bài 5 — Văn bản tiếng Việt đã tiền xử lý

```redis
FT.CREATE idx:demo:lab-vi ON HASH PREFIX 1 demo:search:lab-vi: STOPWORDS 0 SCHEMA title TEXT NOSTEM searchText TEXT NOSTEM
HSET demo:search:lab-vi:1 title "Giày chạy bộ" searchText "giay chay bo the thao"
HSET demo:search:lab-vi:2 title "Áo khoác" searchText "ao khoac chong mua"
FT.SEARCH idx:demo:lab-vi "@searchText:(giay chay bo)" NOCONTENT
```

**Kỳ vọng:** truy vấn được so khớp theo dữ liệu `searchText` đã chuẩn hóa, không phải do Redis đang sử dụng `LANGUAGE vietnamese`.

### Bài 6 — Quan sát khi một từ bị bỏ

```redis
FT.EXPLAIN idx:demo:lab-default "the"
FT.EXPLAIN idx:demo:lab-no-stop "the"
FT.INFO idx:demo:lab-default
```

**Kỳ vọng:** dùng thông tin engine để phân biệt cấu hình và cách query được phân tích. Kết quả chính xác của cây explain phụ thuộc phiên bản, nên ghi chú khác biệt thay vì cố áp một output cố định.

## 20. Bài tập thiết kế: tìm kiếm sản phẩm đa ngôn ngữ

Một nền tảng thương mại điện tử có sản phẩm tiếng Việt, tiếng Anh và tiếng Pháp. Dữ liệu mẫu:

```text
id          = p104
titleVi     = "Giày chạy bộ nam"
titleEn     = "Men's running shoes"
titleFr     = "Chaussures de course pour homme"
sku         = "RUN-2026-104"
category    = "footwear"
```

Yêu cầu:

1. Người dùng tiếng Anh tìm `"running"` có thể thấy kết quả liên quan.
2. Người dùng tiếng Pháp tìm bằng từ tiếng Pháp.
3. Người dùng tiếng Việt tìm `"giày chạy bộ"` hoặc bản gõ không dấu theo chính sách đã thử nghiệm.
4. Tìm đúng `SKU` không bị stemmer diễn giải sai.
5. Hệ thống có thể bổ sung vector search để tăng recall ngữ nghĩa.

**Gợi ý thiết kế:**

- Tạo các trường `titleEn` và `titleFr` dùng cấu hình ngôn ngữ/field thích hợp; có thể tách index theo ngôn ngữ nếu yêu cầu khác biệt lớn.
- Với `titleVi`, giữ bản gốc và cân nhắc một trường normalized riêng, pipeline tách từ nhất quán, `TEXT NOSTEM` và stop words được đánh giá.
- Index `sku` bằng kiểu hoặc chiến lược phục vụ khớp chính xác, không trộn cùng đường tìm kiếm mô tả tự nhiên.
- Index `category` bằng `TAG` khi đây là thuộc tính lọc.
- Đo độ phủ từ khóa và chất lượng embedding trên một tập câu hỏi thực; không cộng điểm lexical và vector bằng hệ số tùy ý mà chưa đánh giá.

### Câu hỏi phân tích

1. Vì sao `STOPWORDS 0` có thể cải thiện việc tìm tên riêng nhưng làm tăng chi phí index?
2. `LANGUAGE english` khác `LANGUAGE_FIELD lang` như thế nào?
3. Vì sao chọn `LANGUAGE french` ở query không tự lọc chỉ tài liệu tiếng Pháp?
4. Với dữ liệu tiếng Việt, lưu UTF-8 đúng có đủ để bảo đảm kết quả tốt hay không?
5. Nếu thay thuật toán bỏ dấu và tách từ ở Java, tại sao phải nghĩ tới reindex?
6. `NOSTEM` có biến TEXT thành so khớp chính xác nguyên chuỗi không?
7. Nếu query chỉ có các stop words đã bị bỏ khỏi index, cần giải quyết ở bước nào?
8. Khi nào dùng vector search để bổ trợ, và khi nào cần ưu tiên khớp identifier chính xác?

## 21. Checklist trước khi đưa vào production

1. **Đã kiểm tra hỗ trợ Search?** Lệnh `FT.CREATE`, `FT.SEARCH` và các tùy chọn có trên Redis bản thực tế.
2. **Đã chọn kiểu field?** TEXT cho ngôn ngữ tự nhiên; TAG cho dữ liệu cần lọc/khớp chính xác; VECTOR cho embeddings.
3. **Đã hiểu tokenizer?** Cách tách từ, dấu câu, Unicode và ngữ nghĩa token phù hợp corpus thật.
4. **Stop words có chủ đích?** Giữ mặc định, thay custom hoặc tắt bằng `STOPWORDS 0` đều phải được đo.
5. **Đã cấu hình trước SCHEMA?** `STOPWORDS` thuộc cấu hình tạo index; count khớp số từ truyền vào.
6. **Đã kiểm tra stemming?** Sử dụng language được hỗ trợ, `NOSTEM` cho field phù hợp và `VERBATIM` khi cần phân tích.
7. **Có dữ liệu đa ngôn ngữ?** Dùng `LANGUAGE_FIELD` khi hợp lý, đồng thời xử lý metadata và query language.
8. **Tiếng Việt đã có chiến lược riêng?** Không giả định `LANGUAGE vietnamese` được hỗ trợ; test tiền xử lý/tách từ.
9. **Tách lang filter khỏi query language?** Lọc locale qua trường metadata được index nếu nghiệp vụ cần.
10. **Không dùng query option thay reindex?** Term bị loại lúc indexing không tự hồi phục khi sửa phía search.
11. **Query người dùng đã được bảo vệ?** Escape/parameterization, ACL, quyền theo tenant, giới hạn độ phức tạp.
12. **Đánh giá chất lượng?** Dùng tập truy vấn có nhãn, so sánh match ID, precision/recall và latency.
13. **Có kế hoạch migration?** Tạo index song song, đánh giá, chuyển traffic và rollback trước khi xóa index cũ.
14. **Không nhầm lexical với vector?** Stemming/stop words không tự tạo ngữ nghĩa embedding và ngược lại.
15. **Quan sát hệ thống?** Theo dõi thời gian index, số document, kích thước index, throughput và truy vấn không ra kết quả.

## 22. Tài liệu tham khảo chính thức

- Redis — [FT.CREATE](https://redis.io/docs/latest/commands/ft.create/): cấu hình `LANGUAGE`, `LANGUAGE_FIELD`, `STOPWORDS` và schema.
- Redis — [FT.SEARCH](https://redis.io/docs/latest/commands/ft.search/): `LANGUAGE`, `VERBATIM` và cú pháp tìm kiếm.
- Redis — [Stop words](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/stopwords/): danh sách từ dừng, tùy chỉnh và `STOPWORDS 0`.
- Redis — [Stemming](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/stemming/): ngôn ngữ và cách stemming được hỗ trợ.
- Redis — [Field and type options](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/field-and-type-options/): `TEXT`, `NOSTEM` và các tùy chọn field.

**Kết luận:** chất lượng tìm kiếm toàn văn không chỉ phụ thuộc lệnh `FT.SEARCH`, mà bắt đầu ở **cách phân tích văn bản khi tạo index**. Tokenization quyết định term; stop words quyết định term nào bị bỏ; language và stemmer quyết định cách xử lý biến thể từ. Với dữ liệu tiếng Việt hoặc đa ngôn ngữ, cần kiểm chứng hỗ trợ thực tế, tiền xử lý nhất quán, giữ bản gốc và đo kết quả trên tập truy vấn có nhãn. Khi thiết kế đúng các lớp này, Redis Search có thể kết hợp hiệu quả tìm kiếm từ khóa, lọc thuộc tính và vector search trong ứng dụng Java.
