# Chỉ mục đảo, term dictionary, posting list và vị trí token

## Mục tiêu và bối cảnh

Khi người dùng gõ `"brown fox"`, Elasticsearch không cần mở mọi document để dò chuỗi ký tự từ đầu đến cuối. Nó sử dụng **chỉ mục đảo (inverted index)** do Lucene xây dựng để tìm nhanh những document chứa các *term* liên quan, rồi kết hợp các danh sách kết quả, kiểm tra vị trí token và tính mức độ liên quan.

Bài học thuộc chương **Lucene và lưu trữ** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng đến việc sử dụng Elasticsearch để lập chỉ mục và tìm kiếm toàn văn, làm việc với mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Bài này đi sâu vào cấu trúc cốt lõi phía sau **tìm kiếm từ vựng**: `term dictionary`, `posting list` và `token position`. Những cấu trúc này giải thích nhiều hành vi của `match`, `term`, `match_phrase` và cách cấu hình `index_options`.

Sau bài này, bạn có thể:

1. Mô tả cách analyzer biến văn bản thành các token và cách Lucene tạo term cho từng trường.
2. Tự xây một inverted index nhỏ, gồm term dictionary, danh sách document, tần suất và vị trí token.
3. Giải thích cách truy vấn AND/OR và phrase/proximity tìm kiếm nhờ postings và positions.
4. Phân biệt `positions` với `offsets`, `term vectors`, `_source` và `doc_values`.
5. Dùng `_analyze`, `_termvectors` và các truy vấn `_search` để quan sát hành vi trên Elasticsearch.
6. Hiểu tác động của segment, mapping và lựa chọn lưu trữ đối với dung lượng, độ chính xác và hiệu năng.

> **Phạm vi:** Các ví dụ diễn giải inverted index cho trường văn bản thông thường. Elasticsearch cũng hỗ trợ nhiều cơ chế lập chỉ mục khác như BKD trees cho một số kiểu số/địa lý, doc values cho truy cập theo cột và cấu trúc vector cho kNN. Không nên xem mọi kiểu dữ liệu trong Elasticsearch đều được lưu dưới dạng posting list văn bản giống nhau.

## 1. Từ tìm theo document sang tìm theo term

### 1.1. Hai hướng tổ chức dữ liệu

Giả sử có ba tài liệu:

| Nhãn minh họa | Nội dung trường `body` |
|---|---|
| A | `Quick brown fox jumps` |
| B | `Quick blue fox runs` |
| C | `Brown fox sleeps` |

Một cách tổ chức hướng theo document có thể hình dung như sau:

~~~text
A -> "Quick brown fox jumps"
B -> "Quick blue fox runs"
C -> "Brown fox sleeps"
~~~

Nếu chỉ có cấu trúc này, câu hỏi “document nào chứa `fox`?” có thể buộc hệ thống xem văn bản từng document. Với quy mô lớn và nhiều lượt truy vấn, việc quét như vậy rất tốn kém.

**Chỉ mục đảo** đổi chiều quan hệ: từ “document → các term” thành “term → những document có term”.

~~~text
body:blue  -> [B]
body:brown -> [A, C]
body:fox   -> [A, B, C]
body:jumps -> [A]
body:quick -> [A, B]
body:runs  -> [B]
body:sleeps-> [C]
~~~

Đây là **mô hình logic**, chưa phải định dạng byte thực tế của Lucene. Trong một index Lucene, dictionary và postings được tổ chức theo field và theo segment, có các kỹ thuật nén, skip và quản lý metadata. A/B/C chỉ là nhãn dùng trong bài học; chúng **không phải** `_id` hay doc ID nội bộ mà Lucene thực sự gán cho document.

### 1.2. Term là gì?

Một **term** có thể hiểu là một đơn vị từ vựng được lập chỉ mục trong **một field cụ thể**. Ví dụ:

~~~text
body:fox
title:fox
category:book
~~~

Ba mục này là các term khác nhau vì đường truy cập còn chứa **tên field**. Việc `fox` xuất hiện ở `body` không tự động làm `title:fox` khớp.

Đối với field `text`, term thường hình thành sau khi analyzer xử lý văn bản. Đối với field `keyword`, toàn bộ giá trị có thể được dùng như một đơn vị chính xác (sau xử lý normalizer nếu được cấu hình). Do vậy, cùng chuỗi JSON đầu vào nhưng mapping hoặc analyzer khác nhau có thể tạo ra các tập term khác nhau.

Trong Lucene, việc lưu field, term và postings là nền tảng để các truy vấn truy xuất document mà không cần quét toàn bộ nội dung gốc.

## 2. Tạo token: bước trước khi xây chỉ mục đảo

### 2.1. Chuỗi xử lý analyzer

Ở mức khái niệm, pipeline phân tích một field `text` có thể gồm:

~~~mermaid
flowchart LR
    I["Chuỗi đầu vào"] --> C["Char filters<br/>tùy chọn"]
    C --> T["Tokenizer"]
    T --> F["Token filters<br/>lowercase, stop, synonym..."]
    F --> O["Token stream<br/>term + position + offset"]
    O --> D["Term dictionary"]
    O --> P["Posting lists<br/>và dữ liệu vị trí"]
~~~

- **Char filter** xử lý ký tự đầu vào, ví dụ chuyển đổi mẫu ký tự hoặc chuẩn hóa một số dạng văn bản.
- **Tokenizer** chia văn bản thành token.
- **Token filter** có thể đổi chữ hoa/thường, giữ/bỏ token, stem từ, tạo từ đồng nghĩa hoặc thay đổi đặc tính khác của token stream.
- **Token stream** mang thông tin gồm ký tự term, vị trí tương đối, vị trí ký tự trong chuỗi và một số thuộc tính khác; không phải mọi thuộc tính đều nhất thiết được ghi xuống postings.

Ví dụ dùng tokenizer `standard` và filter `lowercase`:

~~~text
Đầu vào: "Quick brown fox jumps"

Token     Vị trí (position)    Offset [start, end)
quick     0                    [0, 5)
brown     1                    [6, 11)
fox       2                    [12, 15)
jumps     3                    [16, 21)
~~~

**Position** thể hiện thứ tự token trong luồng. **Offset** chỉ vị trí bắt đầu/kết thúc trong chuỗi ký tự; `[start, end)` nghĩa là bao gồm chỉ số đầu, không bao gồm chỉ số cuối.

Với ví dụ ASCII ở trên, việc đếm ký tự đơn giản. Khi dùng Unicode phức tạp, cách Elasticsearch/Lucene báo offset thường dựa trên **UTF-16 code unit**, không thể mặc định tương đương byte UTF-8 hoặc số ký tự người dùng nhìn thấy.

### 2.2. Token không đồng nghĩa với từ theo ngôn ngữ tự nhiên

Một tokenizer dựa trên ranh giới dấu câu/khoảng trắng có thể coi những thành phần của một cụm tiếng Việt là các token riêng, dù chúng thuộc cùng một từ đa âm tiết. Ví dụ `"công nghệ thông tin"` có thể được tách theo từng tiếng nếu không có bộ phân tích tiếng Việt thích hợp.

Vì vậy, hiệu quả của inverted index phụ thuộc mạnh vào **phân tích văn bản đầu vào**, đặc biệt ở:

- Tiếng Việt có/không dấu, từ ghép, viết tắt và biến thể cách viết.
- Từ đồng nghĩa hoặc cách gọi sản phẩm khác nhau.
- Lỗi gõ, tên riêng, thuật ngữ công nghệ.
- Cấu hình analyzer lúc index so với search analyzer khi truy vấn.

**Ví dụ:** nếu index tạo term `elastic` và `search`, nhưng câu người dùng nhập không được xử lý tương thích, query có thể không tìm được document như mong muốn. Lỗi khi đó nằm ở mapping/analyzer hoặc logic truy vấn, không nhất thiết do thiếu dữ liệu.

### 2.3. Vị trí token không phải lúc nào cũng tăng đúng 1

Với pipeline đơn giản, positions thường là `0, 1, 2...`. Nhưng khi filter bỏ stopword, khoảng cách vị trí giữa những token còn lại có thể lớn hơn 1. Một số filter xử lý synonym hoặc token graph còn có thể tạo **nhiều token cùng vị trí**, hoặc một token đại diện cho nhiều vị trí.

Ví dụ minh họa giả định analyzer bỏ `the` nhưng giữ khoảng trống vị trí:

~~~text
Chuỗi gốc: "the quick fox"
the: position 0  -> bị bỏ
quick: position 1
fox: position 2
~~~

Kết quả không phải nhất thiết chuẩn hóa lại thành `quick@0`, `fox@1`. Chính khoảng trống vị trí có thể ảnh hưởng truy vấn cụm từ khi analyzer ở phía tìm kiếm cũng tham gia xử lý.

Đừng suy ra vị trí từ số thứ tự hiển thị của token: hãy quan sát thuộc tính `position` thực tế qua `_analyze` hoặc `_termvectors`.

## 3. Term dictionary: từ term đến metadata của posting list

### 3.1. Từ điển term chứa gì?

**Term dictionary** cung cấp cách tra cứu term trong từng field: term nào tồn tại, các thống kê như `docFreq`/`totalTermFreq` khi codec hỗ trợ, và thông tin để truy cập dữ liệu postings tương ứng.

Ở mô hình của ba document:

~~~text
Từ điển term cho field body (thứ tự từ vựng)

blue
brown
fox
jumps
quick
runs
sleeps
~~~

Tra cứu `body:fox` bắt đầu từ dictionary, không cần duyệt lại các chuỗi `body` gốc.

Term dictionary thường được tổ chức để hỗ trợ việc tìm kiếm term một cách hiệu quả, khai thác prefix và nén. Lucene sử dụng cấu trúc từ điển term theo các khối và một **term index** để định vị các khối; chi tiết có thể khác theo **Lucene version và codec**. Ví dụ, có phiên bản dùng cấu trúc FST cho một phần term index, còn codec đời mới có thể dùng một cấu trúc trie chuyên dụng. Khi học khái niệm, nên nhớ vai trò tra cứu thuật ngữ; không coi một cấu trúc file hay cây cụ thể là bất biến ở mọi phiên bản.

### 3.2. Phân biệt document frequency và total term frequency

Hai thống kê thường gặp:

- **Document frequency (df):** số document chứa term ít nhất một lần.
- **Total term frequency (ttf):** tổng số lần term xuất hiện trong các document được xét.

Ví dụ ba document ban đầu:

| Term | Danh sách document | `df` | `ttf` |
|---|---|---:|---:|
| blue | B | 1 | 1 |
| brown | A, C | 2 | 2 |
| fox | A, B, C | 3 | 3 |
| quick | A, B | 2 | 2 |
| runs | B | 1 | 1 |

Ở ví dụ này mỗi term chỉ xuất hiện tối đa một lần trong một document, nên nhiều dòng có `df = ttf`.

Nếu đổi nội dung A thành `"Quick quick fox"` thì đối với `quick`:

~~~text
Posting quick:
  A -> freq=2, positions=[0, 1]
  B -> freq=1, positions=[0]

df(quick)  = 2  (có mặt trong A và B)
ttf(quick) = 3  (hai lần trong A, một lần trong B)
~~~

**Ghi chú:** các thống kê Lucene được tính trong bối cảnh segment/shard và có thể phản ánh cả đặc tính của document đã xóa nhưng chưa được merge dọn sạch. Không nên hiểu `df` lấy từ một API shard-local như một phép đếm doanh nghiệp chính xác trên toàn cluster.

### 3.3. Prefix, wildcard và từ điển term

Một truy vấn prefix có thể tìm nhiều term bắt đầu bằng một chuỗi. Nhưng “tìm term trong dictionary” và “tìm document trong postings” là hai giai đoạn khác nhau. Một prefix quá rộng có thể mở rộng thành nhiều term, dẫn đến chi phí truy vấn cao dù dictionary cho phép tra term hiệu quả.

Vì vậy, không nên mặc định dùng wildcard đầu chuỗi hoặc fuzzy query rất rộng trên field nhiều thuật ngữ mà không benchmark. Tùy mục tiêu autocomplete, có thể dùng `search_as_you_type`, n-gram, prefix hoặc cấu hình chuyên dụng; mỗi lựa chọn thay đổi số lượng term và dung lượng index.

## 4. Posting list: term xuất hiện ở những document nào?

### 4.1. Posting là gì?

Mỗi term có **posting list**, tức một dãy các **posting**. Ở mức khái niệm, một posting có thể chứa:

~~~text
(term = body:fox)
  -> (docID, frequency, positions, [offsets/payloads nếu được lập chỉ mục])
~~~

Document ID nội bộ trong Lucene khác `_id` công khai ở REST API. Nó có thể thay đổi khi segment được merge và document được viết lại. Không lưu Lucene doc ID để làm khóa nghiệp vụ bền vững trong hệ thống ngoài.

Lucene thường tổ chức postings theo doc ID tăng dần để có thể tiến nhanh trong danh sách, giao/cộng các kết quả và tận dụng kỹ thuật nén/skip. Định dạng nhị phân cụ thể phụ thuộc codec và phiên bản; Lucene không lưu nguyên văn chuỗi JSON như bảng dưới đây.

### 4.2. Posting list đầy đủ cho bộ dữ liệu nhỏ

Với analyzer chuyển chữ thường và giữ các token theo thứ tự:

| Term | Posting list logic |
|---|---|
| `blue` | B: freq 1, positions [1] |
| `brown` | A: freq 1, positions [1]; C: freq 1, positions [0] |
| `fox` | A: freq 1, positions [2]; B: freq 1, positions [2]; C: freq 1, positions [1] |
| `jumps` | A: freq 1, positions [3] |
| `quick` | A: freq 1, positions [0]; B: freq 1, positions [0] |
| `runs` | B: freq 1, positions [3] |
| `sleeps` | C: freq 1, positions [2] |

Với `body:fox`:

~~~text
             term dictionary              posting list

body:fox ---------------------------> [A, f=1, pos=[2]]
                                        [B, f=1, pos=[2]]
                                        [C, f=1, pos=[1]]
~~~

Bảng chỉ hiển thị dữ liệu cần cho bài toán. Postings thực tế có thể tách doc ID/tần suất khỏi vị trí và metadata khác để nén, lưu trữ và giải mã hiệu quả.

### 4.3. AND: giao các posting list

Giả sử truy vấn yêu cầu document chứa **cả** `quick` và `fox`:

~~~text
P(quick) = [A, B]
P(fox)   = [A, B, C]
             |
             +----> Giao = [A, B]
~~~

Về ý tưởng, Lucene có thể duyệt các posting list đã sắp xếp, chỉ giữ doc ID cùng xuất hiện. Với danh sách dài, skip/block-max và cấu trúc truy vấn giúp tối ưu việc bỏ qua hoặc chấm điểm những document không hứa hẹn, tùy trường hợp.

**Không thể kết luận document nào có cụm `"quick fox"` chỉ từ kết quả giao**; A và B chứa cả hai term nhưng chúng có một từ nằm giữa.

### 4.4. OR: hợp các posting list

Với `brown OR blue`:

~~~text
P(brown) = [A, C]
P(blue)  = [B]
Hợp       = [A, B, C]
~~~

Trong Elasticsearch, việc AND/OR ở cấp `match` phụ thuộc `operator`, còn truy vấn `bool` phối hợp `must`, `should`, `filter` và `must_not` với các quy tắc riêng. Posting list là nền để thực hiện, nhưng logic Query DSL quyết định cách kết hợp.

### 4.5. Tần suất ảnh hưởng relevance scoring ra sao?

Khi một term xuất hiện nhiều lần trong một document, tần suất có thể đóng góp vào **BM25** hoặc thuật toán similarity khác. Tuy nhiên, việc một document có tần suất cao **không bảo đảm** đứng đầu:

- Term hiếm và term phổ biến có mức độ phân biệt khác nhau, liên quan tới inverse document frequency.
- Độ dài trường và cơ chế chuẩn hóa ảnh hưởng điểm.
- Boost của field, query composition, filter và cách tính score có thể thay đổi thứ tự.
- Một số cấu hình field/index không lưu frequencies hoặc norms, dẫn đến thông tin tính điểm khác đi.

Đối với `fox` xuất hiện ở cả A/B/C, bản thân term này ít giúp phân biệt hơn `jumps` chỉ xuất hiện ở A trong tập tài liệu mẫu. Đây là trực giác về IDF, chưa phải công thức điểm cụ thể.

## 5. Vị trí token: vì sao phrase query cần thông tin thứ tự?

### 5.1. Vị trí là chỉ số trong token stream

Tập vị trí của từng document:

~~~text
A: quick@0  brown@1  fox@2  jumps@3
B: quick@0  blue@1   fox@2  runs@3
C: brown@0  fox@1   sleeps@2
~~~

Một posting list chỉ chứa doc ID sẽ giúp biết document có term. Nhưng để biết hai term **liền nhau theo thứ tự**, công cụ tìm kiếm cần thêm **position**.

Với cụm `"brown fox"` và khoảng cách cho phép bằng 0:

- A: `brown@1`, `fox@2` → liền nhau, **khớp**.
- B: không có `brown` → **không khớp**.
- C: `brown@0`, `fox@1` → liền nhau, **khớp**.

Với cụm `"quick fox"`:

- A: `quick@0`, `fox@2` → có một token ở giữa, không khớp phrase chính xác.
- B: `quick@0`, `fox@2` → không khớp phrase chính xác.
- C: không có `quick` → không khớp.

Với `slop=1`, một số khoảng cách một token có thể được chấp nhận, nên A/B trở thành ứng viên khớp. Slop cũng có quy tắc với thứ tự, chuyển vị và token graph; không nên tự quy về “bỏ tối đa N từ” cho mọi trường hợp.

### 5.2. Phân biệt phrase query và boolean query

Hai câu truy vấn gần giống nhau về văn bản nhưng khác về ngữ nghĩa:

~~~json
{
  "query": {
    "match": {
      "body": {
        "query": "brown fox",
        "operator": "and"
      }
    }
  }
}
~~~

Truy vấn trên yêu cầu cả hai term có mặt ở field; nó **không yêu cầu kề nhau**. Trong tập mẫu, A và C đều khớp; khi có document chứa `"brown dog fox"`, document đó vẫn có thể khớp kiểu AND.

~~~json
{
  "query": {
    "match_phrase": {
      "body": {
        "query": "brown fox",
        "slop": 0
      }
    }
  }
}
~~~

Truy vấn phrase kiểm tra vị trí theo thứ tự, vì vậy document `"brown dog fox"` không khớp khi `slop=0`.

### 5.3. Position khác offset

Hai thuộc tính thường đi kèm nhưng phục vụ mục đích khác nhau:

| Thuộc tính | Ví dụ của token `fox` trong A | Công dụng |
|---|---|---|
| **Position** | 2 | Tìm cụm từ, khoảng cách tương đối và thứ tự token |
| **Start offset** | 12 | Vị trí bắt đầu trong chuỗi |
| **End offset** | 15 | Vị trí kết thúc trong chuỗi |
| **Frequency** | 1 | Đếm số lần term xuất hiện trong document |

**Positions** trả lời “term thứ mấy trong dòng token?”. **Offsets** trả lời “đoạn ký tự nào tạo ra token này?”. Highlighting có thể cần offsets để trích đoạn đúng; phrase queries chủ yếu dựa vào positions.

Nếu analyzer thay đổi văn bản, offset cần được diễn giải theo quy tắc của analyzer và đặc điểm encoding. Không nên dùng position để cắt substring của `_source`.

### 5.4. Vị trí trong nhiều giá trị của một field

Elasticsearch cho phép field có nhiều giá trị:

~~~json
{
  "body": ["quick brown", "fox jumps"]
}
~~~

Khi các giá trị được phân tích trong một field, Elasticsearch có thể chèn **khoảng cách vị trí** giữa chúng (`position_increment_gap`). Điều này giúp một phrase query không dễ vô tình nối cuối giá trị thứ nhất với đầu giá trị thứ hai như thể là một câu liền nhau.

Cấu hình gap, analyzer và kiểu field ảnh hưởng hành vi thực tế. Nếu dữ liệu là nhiều phần độc lập, cần xem xét việc để phrase search băng qua ranh giới các phần có thật sự đúng nghiệp vụ không.

### 5.5. Synonym và token graph: không thể chỉ nhớ một chuỗi vị trí

Ví dụ `"nyc"` có thể tương đương `"new york city"`, nhưng hai cách diễn đạt có số token khác nhau. Với bộ lọc synonym dạng graph và truy vấn phrase, token stream có thể chứa nhiều đường đi hợp lệ. Elasticsearch/Lucene sử dụng thông tin vị trí, độ dài vị trí và rewrite phù hợp, chứ không đơn thuần so khớp một dãy số tăng 1.

Đây là lý do cần thử analyzer với dữ liệu thực, đặc biệt tiếng Việt, địa danh, tên riêng và cụm từ đồng nghĩa; đừng chọn một filter synonym chỉ vì truy vấn đơn từ đã hoạt động.

## 6. Những gì được lưu trong inverted index?

### 6.1. `index_options`

Đối với những kiểu field dựa trên term và có hỗ trợ thiết lập này, `index_options` xác định lượng thông tin được ghi trong inverted index.

| `index_options` | Dữ liệu có trong postings | Hệ quả chính |
|---|---|---|
| `docs` | Document nào chứa term | Hỗ trợ kiểm tra sự tồn tại của term; không có term frequency/position theo cấu hình |
| `freqs` | Doc IDs và term frequency | Cung cấp tần suất để tính điểm khi similarity cần |
| `positions` | Doc IDs, frequencies, positions | Cơ sở cho phrase và proximity queries |
| `offsets` | Doc IDs, frequencies, positions, offsets | Có thêm vị trí ký tự, hữu ích cho một số cơ chế highlighting |

Các mức cao hơn bao gồm thông tin của mức trước. Trong **index thông thường**, `text` thường dùng `positions` mặc định; nhưng **một số index mode đặc biệt** có thể có mặc định khác. Nên kiểm tra tài liệu và mapping của phiên bản Elasticsearch đang chạy, nhất là khi làm việc với chế độ lưu trữ dạng cột hoặc các kiểu field chuyên biệt.

Ví dụ khai báo rõ dữ liệu vị trí:

~~~json
{
  "mappings": {
    "properties": {
      "body": {
        "type": "text",
        "index_options": "positions"
      }
    }
  }
}
~~~

Giảm thông tin index có thể tiết kiệm một phần dung lượng, đổi lại một số kiểu truy vấn hoặc tính score không còn hoạt động như trước. Chẳng hạn, không thể yêu cầu phrase search chuẩn trên field không có positions và kỳ vọng Elasticsearch tự suy lại thứ tự term từ doc ID.

### 6.2. `term_vector` không phải là “bật posting list”

**Postings với positions** là cấu trúc phục vụ truy vấn tìm kiếm. **Term vectors** là cấu trúc theo **document → thông tin term**; Elasticsearch có thể lưu riêng để tiện lấy lại thông tin term, tần suất, vị trí hoặc offsets của document, tùy cấu hình.

Một số lựa chọn:

~~~text
term_vector: no                       # Mặc định: không lưu riêng term vector
term_vector: yes                      # Lưu danh sách term theo document
term_vector: with_positions           # Thêm positions
term_vector: with_offsets             # Thêm offsets
term_vector: with_positions_offsets   # Thêm cả positions và offsets
~~~

Nếu thiết lập `term_vector: no`, các postings vẫn có thể chứa positions vì `index_options` được cấu hình độc lập. Một phrase query không đòi bạn phải lưu term vectors. API `_termvectors` có thể **tạo thông tin động từ nguồn và analyzer khi có thể**, kể cả khi không lưu term vectors trước đó; vì vậy kết quả API không tự chứng minh field đang có stored term vectors.

Lưu term vectors có thêm chi phí dung lượng; chỉ bật khi thực sự cần cho tính năng hoặc kiểu highlighting được lựa chọn, và đã đo lợi ích.

### 6.3. Phân biệt các cấu trúc phục vụ cách đọc khác nhau

| Cấu trúc | Hướng truy cập chính | Dùng cho |
|---|---|---|
| **Inverted index / postings** | Field + term → danh sách document | Match/term, điều kiện từ vựng, phrase/proximity |
| **Term vectors** | Document + field → các term và metadata | Phân tích term/document, một số cách highlight |
| **Doc values** | Document + field → giá trị dạng cột | Sorting, aggregation, script và một số phương thức truy xuất |
| **`_source` / stored fields** | Document → dữ liệu để hiển thị/trả về | Fetch document, hiển thị dữ liệu gốc theo cấu hình |
| **Norms** | Một số metadata liên quan đến field/document | Tính similarity theo độ dài/trọng số field khi áp dụng |

Một field có thể tham gia nhiều cách lưu trữ cùng lúc. Ví dụ `title` có thể được index thành tokens để tìm toàn văn, được trả ở `_source` và có subfield `title.keyword` để sort/aggregation. Bởi vậy, kích thước chỉ mục **không bằng** kích thước JSON gốc cộng một danh sách term đơn giản.

**Đặc biệt:** cấu trúc dành cho vector search hoặc giá trị số/địa lý có thể khác cơ chế term postings; những khả năng ấy vẫn nằm trong cùng sản phẩm Elasticsearch nhưng không nên đồng nhất về layout vật lý.

## 7. Segment, shard và cách Lucene tổ chức dữ liệu

### 7.1. Một primary shard là một Lucene index

Ở cấp lưu trữ tìm kiếm, một shard Elasticsearch dựa trên một Lucene index. Lucene index gồm nhiều **segment**. Mỗi segment chứa các dữ liệu được lập chỉ mục của một tập document, bao gồm từ điển term và postings liên quan.

~~~mermaid
flowchart TB
    E["Elasticsearch index"] --> S1["Primary shard 0<br/>Lucene index"]
    E --> S2["Primary shard 1<br/>Lucene index"]
    S1 --> A["Segment A<br/>term dictionary + postings"]
    S1 --> B["Segment B<br/>term dictionary + postings"]
    S2 --> C["Segment C<br/>term dictionary + postings"]
    S2 --> D["Segment D<br/>term dictionary + postings"]
~~~

Sơ đồ chỉ minh họa index có hai primary shards, không mô tả replica. Replica shard cũng có dữ liệu chỉ mục để phục vụ tìm kiếm và dự phòng, nhưng không phải “một posting list dùng chung qua toàn cluster”.

### 7.2. Term dictionary theo segment, không phải một bảng duy nhất toàn cluster

Có thể tưởng tượng segment A có `fox -> [doc 1, doc 3]` và segment B có `fox -> [doc 2]`. Khi tìm `fox` trong một shard, Lucene cần phối hợp kết quả từ các segment đang được đọc, có tính đến document đã xóa/không còn hợp lệ.

Từ đó:

- **Doc IDs nội bộ thuộc ngữ cảnh segment/reader.** Sau merge, ID có thể được gán lại.
- Tài liệu được cập nhật thường tương đương việc thay thế bản cũ bằng bản mới theo cơ chế index nội bộ; bản cũ có thể chưa biến mất vật lý ngay.
- **Search refresh** mở góc nhìn tìm kiếm mới cho thay đổi gần đây.
- **Segment merge** hợp nhất các segment phù hợp, bỏ bớt dữ liệu không còn sống và tối ưu layout theo chính sách Lucene/Elasticsearch.
- **Flush/translog** liên quan đến checkpoint và độ bền, không đồng nghĩa với refresh hay merge.

Vì các segment có tính **bất biến (immutable)** theo mô hình cốt lõi, việc cập nhật thường không sửa trực tiếp một posting trong segment đã ghi như sửa một ô trong bảng. Điều này giải thích tại sao số lượng segment, chi phí merge và lượng xóa chưa được dọn ảnh hưởng dung lượng, I/O và hiệu năng.

### 7.3. Định dạng vật lý phụ thuộc codec/version

Trong một codec Lucene cụ thể, dữ liệu có thể được chia ra các tệp kiểu:

~~~text
.tim   term dictionary
.tip   term index
.doc   doc IDs, frequencies và skip data
.pos   token positions
.pay   payloads và một số dữ liệu offsets
~~~

Đây là **ví dụ về định dạng codec Lucene**, không phải API công khai mà ứng dụng cần mở/ghi, và không bảo đảm tên tệp/nội dung không đổi trong mọi bản Lucene. Lucene có thể dùng block packing, nén chênh lệch doc ID và nhiều kỹ thuật khác để tiết kiệm dung lượng. Khi học cấu trúc, hiểu **dictionary trỏ tới postings** quan trọng hơn ghi nhớ từng đuôi file.

**Không chỉnh sửa hoặc xóa thủ công file segment trong data path** để “tối ưu dictionary” hay “xóa posting” của Elasticsearch. Quản trị index, shard, snapshot/restore và vòng đời lưu trữ phải đi qua API và cơ chế được sản phẩm hỗ trợ.

## 8. Lab REST API: tự nhìn thấy token, term và positions

Lab sử dụng index mới trong môi trường thực hành. Lệnh dưới đây tương thích cú pháp **Kibana Dev Tools Console** của Elasticsearch thông dụng. Tài khoản thực hành cần quyền quản lý index, ghi và đọc dữ liệu. Không chạy lên index production.

### 8.1. Tạo mapping

Để kết quả dễ dự đoán, bài lab dùng tokenizer `standard` và filter `lowercase`, giữ stopwords thay vì xóa chúng. Trường `body` được cấu hình lưu positions trong postings; đồng thời lưu term vectors với positions và offsets để tiện quan sát. Cấu hình term vectors là **phục vụ bài lab**, không phải điều kiện bắt buộc của phrase search.

~~~http
PUT /lucene_postings_demo
{
  "settings": {
    "analysis": {
      "analyzer": {
        "demo_lowercase": {
          "tokenizer": "standard",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "body": {
        "type": "text",
        "analyzer": "demo_lowercase",
        "index_options": "positions",
        "term_vector": "with_positions_offsets"
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
~~~

Với cluster đã có index cùng tên, request tạo sẽ lỗi. Hãy dùng index lab mới hoặc thực hiện trong môi trường được phép quản lý dữ liệu. Việc thay đổi analyzer hoặc `index_options` của field đã index có thể yêu cầu tạo index mới và reindex.

### 8.2. Dùng `_analyze` để quan sát token stream

~~~http
POST /lucene_postings_demo/_analyze
{
  "field": "body",
  "text": "Quick brown fox jumps"
}
~~~

Phản hồi rút gọn minh họa:

~~~json
{
  "tokens": [
    {"token": "quick", "start_offset": 0, "end_offset": 5, "type": "<ALPHANUM>", "position": 0},
    {"token": "brown", "start_offset": 6, "end_offset": 11, "type": "<ALPHANUM>", "position": 1},
    {"token": "fox", "start_offset": 12, "end_offset": 15, "type": "<ALPHANUM>", "position": 2},
    {"token": "jumps", "start_offset": 16, "end_offset": 21, "type": "<ALPHANUM>", "position": 3}
  ]
}
~~~

Tên `type` hay metadata phụ thuộc tokenizer/version, nhưng những token ASCII và positions trong ví dụ được thiết kế để dễ đối chiếu. Nếu thấy kết quả khác, đọc lại mapping/analyzer thực tế trước khi suy luận.

### 8.3. Thêm ba document

~~~http
PUT /lucene_postings_demo/_doc/1?refresh=true
{
  "body": "Quick brown fox jumps",
  "category": "story"
}
~~~

~~~http
PUT /lucene_postings_demo/_doc/2?refresh=true
{
  "body": "Quick blue fox runs",
  "category": "story"
}
~~~

~~~http
PUT /lucene_postings_demo/_doc/3?refresh=true
{
  "body": "Brown fox sleeps",
  "category": "story"
}
~~~

Ở đây `_id` là `1`, `2`, `3` để dễ đọc kết quả. **Chúng không nhất thiết là Lucene doc IDs**. `refresh=true` khiến tài liệu sẵn sàng cho search ngay sau lệnh ghi trong lab, nhưng làm tăng chi phí nếu dùng dày đặc ở hệ thống thực tế. Với production, ưu tiên chiến lược refresh phù hợp workload.

### 8.4. Quan sát term vectors và positions

~~~http
POST /lucene_postings_demo/_termvectors/1
{
  "fields": ["body"],
  "positions": true,
  "offsets": true,
  "term_statistics": true,
  "field_statistics": true
}
~~~

Trong phản hồi, hãy tìm dạng dữ liệu như sau (đã rút gọn và minh họa):

~~~json
{
  "term_vectors": {
    "body": {
      "terms": {
        "brown": {
          "term_freq": 1,
          "tokens": [
            {"position": 1, "start_offset": 6, "end_offset": 11}
          ]
        },
        "fox": {
          "term_freq": 1,
          "tokens": [
            {"position": 2, "start_offset": 12, "end_offset": 15}
          ]
        }
      }
    }
  }
}
~~~

Bạn sẽ thấy dữ liệu term khác ngoài hai term được trích ở ví dụ. Khi bật `term_statistics`, API có thể trả `doc_freq` và `ttf`; các thống kê này **ở phạm vi shard và mang tính tương đối**, không dùng thay cho số đếm chính xác trên toàn cluster. Tài liệu đã xóa nhưng chưa được dọn sạch và cách lựa chọn shard cũng có thể làm số liệu khác trực giác.

Thử thêm:

~~~http
POST /lucene_postings_demo/_termvectors/2
{
  "fields": ["body"],
  "positions": true,
  "offsets": true
}
~~~

Document 2 sẽ có `quick@0`, `blue@1` và `fox@2`. Đối chiếu với bảng posting list ở phần trước.

### 8.5. AND so với phrase

**Truy vấn AND:**

~~~http
GET /lucene_postings_demo/_search
{
  "_source": ["body"],
  "query": {
    "match": {
      "body": {
        "query": "quick fox",
        "operator": "and"
      }
    }
  }
}
~~~

Kỳ vọng tìm thấy document `1` và `2` vì cả hai có `quick` và `fox`.

**Phrase chính xác:**

~~~http
GET /lucene_postings_demo/_search
{
  "_source": ["body"],
  "query": {
    "match_phrase": {
      "body": {
        "query": "quick fox",
        "slop": 0
      }
    }
  }
}
~~~

Kỳ vọng **không có hit** vì `quick@0` và `fox@2` không liền nhau trong cả hai document.

**Phrase cho phép một vị trí giãn cách:**

~~~http
GET /lucene_postings_demo/_search
{
  "_source": ["body"],
  "query": {
    "match_phrase": {
      "body": {
        "query": "quick fox",
        "slop": 1
      }
    }
  }
}
~~~

Kỳ vọng document `1` và `2` có thể khớp vì giữa hai term có đúng một token. Thứ tự và điểm score giữa hai hit không phải mục tiêu của ví dụ.

**Phrase `brown fox`:**

~~~http
GET /lucene_postings_demo/_search
{
  "_source": ["body"],
  "query": {
    "match_phrase": {
      "body": "brown fox"
    }
  }
}
~~~

Kỳ vọng `1` và `3`. Trường hợp này cho thấy phrase sử dụng vị trí chứ không phải chỉ tập term của document.

### 8.6. Phân biệt truy vấn `term` và `match`

~~~http
GET /lucene_postings_demo/_search
{
  "query": {
    "term": {
      "body": "quick"
    }
  }
}
~~~

Trong analyzer của lab, term được lưu là `quick` viết thường. Truy vấn `term` trên field `text` dùng giá trị term cung cấp, **không phân tích toàn văn đầu vào giống `match`**.

~~~http
GET /lucene_postings_demo/_search
{
  "query": {
    "term": {
      "body": "Quick"
    }
  }
}
~~~

Với index và cách lập chỉ mục đã tạo, `"Quick"` viết hoa thường không khớp term `quick` viết thường trong ví dụ. Trong khi đó:

~~~http
GET /lucene_postings_demo/_search
{
  "query": {
    "match": {
      "body": "Quick"
    }
  }
}
~~~

`match` phân tích chuỗi truy vấn theo analyzer thích hợp, vì vậy có thể tìm được những document chứa `quick`. Đây là khác biệt quan trọng khi chọn Query DSL.

### 8.7. Kiểm tra phiên bản mapping và cấu hình

~~~http
GET /lucene_postings_demo/_mapping
~~~

Trong kết quả, tìm `body.index_options` và `body.term_vector`. Nếu triển khai thử một index khác với `index_options: docs`, cần hiểu rằng bạn đã bỏ tần suất và vị trí ở cấp postings; phrase query sử dụng positions sẽ không còn đủ dữ liệu. Không nhất thiết phải tạo index đó để hoàn thành bài lab.

## 9. Các lỗi hiểu sai thường gặp

**Hiểu sai 1 — “Posting list luôn là danh sách `_id` bên ngoài API.”**  
Không đúng. Lucene dùng doc ID nội bộ trong segment/reader. `_id` của Elasticsearch là định danh ứng dụng dùng khi gọi API; việc cập nhật/merge có thể làm doc ID nội bộ thay đổi.

**Hiểu sai 2 — “Term dictionary lưu lại toàn bộ văn bản gốc.”**  
Không đúng. Dictionary phục vụ tra term và điều hướng tới postings. Muốn hiển thị văn bản gốc, Elasticsearch dùng dữ liệu lưu trữ thích hợp như `_source` hoặc stored fields theo cấu hình. Từ token hóa không thể luôn phục hồi chính xác dấu cách, chữ hoa và thứ tự ký tự ban đầu.

**Hiểu sai 3 — “Có postings chứa doc ID thì đủ để tìm phrase.”**  
Không đúng. Phrase/proximity cần positions hoặc một cơ chế tương đương phù hợp. Chỉ biết hai term cùng xuất hiện không cho biết chúng có kề nhau.

**Hiểu sai 4 — “Position là vị trí ký tự.”**  
Không đúng. Position biểu thị vị trí token; offset là khoảng ký tự. Với từ đồng nghĩa, stopword, nhiều giá trị và analyzer phức tạp, quan hệ giữa token, position và offset có thể không tuyến tính như ví dụ đơn giản.

**Hiểu sai 5 — “Muốn phrase search phải bật `term_vector`.”**  
Không đúng. `index_options: positions` trong postings và việc lưu riêng term vectors là hai quyết định khác nhau. Stored term vectors chủ yếu giúp truy xuất metadata term của từng document cho các trường hợp cần thiết.

**Hiểu sai 6 — “Mỗi Elasticsearch index có một term dictionary duy nhất.”**  
Không đúng ở cấp vật lý. Elasticsearch phân chia index thành shard; từng shard dùng Lucene index gồm nhiều segment. Dictionary và postings được tổ chức theo segment và field, rồi kết quả được phối hợp khi truy vấn.

**Hiểu sai 7 — “Lặp lại term nhiều lần luôn giúp document thắng.”**  
Không đúng. BM25 còn xét document frequency, độ dài field và các yếu tố khác. Có thể có boost, filter và lựa chọn similarity khác trong mapping/query.

**Hiểu sai 8 — “Thay analyzer sẽ sửa ngay term dictionary cũ.”**  
Không đúng. Dữ liệu đã index có term được sinh từ analyzer lúc ghi. Việc đổi analyzer cho dữ liệu cũ thường cần tạo index phù hợp và reindex; thay cách phân tích lúc query không tự viết lại postings hiện hữu.

## 10. Hệ quả cho thiết kế và vận hành Elasticsearch

### 10.1. Chọn mapping theo cách người dùng tìm kiếm

| Yêu cầu | Gợi ý |
|---|---|
| Tìm toàn văn theo tên/mô tả | Field `text` với analyzer phù hợp |
| Lọc chính xác mã sản phẩm/trạng thái | Field `keyword` hoặc kiểu dữ liệu chuyên dụng |
| Tìm cụm từ theo thứ tự | Bảo đảm positions sẵn có và analyzer đúng ngôn ngữ |
| Sắp xếp/tổng hợp theo giá trị chính xác | `doc_values`/multi-field tương ứng, không dựa vào token của `text` |
| Phân tích từng token trong tài liệu | `_analyze` và `_termvectors` khi cần; cân nhắc lưu term vectors |
| Highlight theo vị trí từ trong văn bản | Xem cơ chế highlighter và nhu cầu offsets/term vectors phù hợp |
| Truy vấn từ đồng nghĩa nhiều từ | Thiết kế synonym graph và search analyzer, kiểm thử phrase |
| Gợi ý tiền tố thường xuyên | Benchmark prefix, n-gram hoặc search-as-you-type có kiểm soát |

### 10.2. Nhiều term và nhiều positions nghĩa là nhiều dữ liệu index

Một analyzer phát sinh rất nhiều token (ví dụ n-gram dày đặc) có thể tăng kích thước term dictionary và postings. Giữ positions, offsets hoặc stored term vectors đều có thể tăng chi phí lưu trữ. Ngược lại, cắt giảm dữ liệu postings để tiết kiệm dung lượng có thể làm mất chức năng phrase và làm giảm thông tin scoring.

Cần đo trên workload thực tế:

- Số document và độ dài phân bố của field.
- Số lượng term phân biệt và mức lặp.
- Tỷ lệ truy vấn single term, phrase, fuzzy, prefix và multi-field.
- Throughput ghi và tỷ lệ cập nhật/xóa.
- Số segment, tốc độ merge, tải CPU/I/O, bộ nhớ và độ trễ tìm kiếm.
- Chi phí disk theo mapping và analyzer đang dùng.

Không có một cấu hình “nhỏ nhất” và “nhanh nhất” đồng thời đúng cho mọi ứng dụng.

### 10.3. Shard và segment ảnh hưởng cả truy vấn lẫn vận hành

Postings của một term nằm trong các cấu trúc theo segment; hệ thống có thể phải phối hợp kết quả giữa segment và shard. Nhiều shard/segment không đồng nghĩa nhanh hơn vô điều kiện. Shard quá nhỏ/nhiều có overhead; shard lớn gây thách thức khi recovery và di chuyển dữ liệu. Merge giúp kiểm soát số segment nhưng có chi phí tài nguyên.

Nên theo dõi các chỉ số về indexing, search, merge, segment count và tài nguyên, đồng thời đánh giá việc thay đổi shard/mapping trên tập dữ liệu giống production. Đừng chạy force merge thường xuyên trên index đang ghi chỉ vì muốn “gộp postings”; cần hiểu tác động và khuyến nghị cho từng trường hợp.

### 10.4. Đừng biến cấu trúc Lucene thành API tích hợp nghiệp vụ

Định danh ổn định cho ứng dụng nên là `_id` hoặc khóa nghiệp vụ được lưu rõ ràng, không dựa vào doc ID trong postings. Ứng dụng Java/Spring Data Elasticsearch nên dùng REST/Java client hoặc abstraction phù hợp để tìm kiếm và lấy document; việc mở trực tiếp tệp `.tim`, `.doc`, `.pos` của data path không phải cách tích hợp.

Bảo mật và snapshot cũng áp dụng ở cấp cluster/index được hỗ trợ. Các thuật ngữ `term`/`posting` giải thích hoạt động search, không thay thế thiết kế quyền truy cập, refresh/recovery hay chính sách sao lưu.

## 11. Bài tập kiểm tra hiểu biết

### Bài 1 — Tự xây inverted index

Với ba document:

~~~text
D1: "red green red"
D2: "green blue"
D3: "red blue blue"
~~~

Giả sử analyzer lowercase, tách theo khoảng trắng, position bắt đầu từ 0. Hãy viết posting list cho từng term, kèm frequency và positions; tính `df` và `ttf`.

**Đáp án tham khảo:**

| Term | Postings | `df` | `ttf` |
|---|---|---:|---:|
| `red` | D1: freq 2, pos [0,2]; D3: freq 1, pos [0] | 2 | 3 |
| `green` | D1: freq 1, pos [1]; D2: freq 1, pos [0] | 2 | 2 |
| `blue` | D2: freq 1, pos [1]; D3: freq 2, pos [1,2] | 2 | 3 |

### Bài 2 — AND/OR và phrase

Vẫn với D1–D3 ở trên, hãy tìm:

1. Document khớp `red AND green`.
2. Document khớp `red OR green`.
3. Document khớp cụm `"green red"` với slop 0.
4. Document khớp cụm `"red green"` với slop 0.

**Đáp án:** (1) D1; (2) D1, D2, D3; (3) D1 vì `green@1` đứng ngay trước `red@2`; (4) D1 vì `red@0` đứng ngay trước `green@1`. Đây là ví dụ cho thấy document có thể chứa cả hai cụm theo các vị trí khác nhau.

### Bài 3 — Vì sao truy vấn hỏng?

Một field `body` được cấu hình `index_options: docs` và bạn gửi `match_phrase` cho cụm hai từ. Hãy giải thích thiếu dữ liệu gì và hai hướng xử lý.

**Gợi ý:** postings thiếu positions. Nếu chức năng phrase là yêu cầu sản phẩm, tạo index/mapping phù hợp có positions rồi reindex dữ liệu. Nếu chỉ cần cả hai từ cùng xuất hiện, cân nhắc truy vấn kết hợp term/`match` với AND, nhưng đó là ngữ nghĩa khác phrase.

### Bài 4 — Bài thực hành có kiểm chứng

Trên `lucene_postings_demo`, thực hiện lần lượt:

1. Chạy `_analyze` với `"Quick brown fox jumps"`.
2. Gọi `_termvectors/1` để tìm positions và offsets của `brown`, `fox`.
3. Chạy `match_phrase` cho `"brown fox"` rồi `"quick fox"`.
4. Đổi `slop` từ 0 sang 1 cho `"quick fox"`.
5. Giải thích kết quả bằng bảng postings đã xây, không chỉ kể tên document được trả về.

Nếu kết quả khác mong đợi, ghi lại mapping, analyzer, data, phiên bản Elasticsearch và request đầy đủ. Đây là những đầu vào cần thiết để giải thích khác biệt.

## 12. Ghi nhớ trọng tâm

- **Analyzer** quyết định token/term nào được tạo khi index và được dùng khi query.
- **Term dictionary** giúp tra một term trong field và tìm đến metadata/posting list.
- **Posting list** cho biết document chứa term; có thể đi kèm frequency, positions và offsets theo mapping.
- **Positions** cho biết thứ tự/khoảng cách token, làm cơ sở cho phrase và proximity queries.
- **Offsets** mô tả khoảng ký tự, hữu ích cho một số kiểu highlighting.
- **Segment** là đơn vị lưu trữ Lucene bất biến; shard có thể gồm nhiều segment, và merge/refresh ảnh hưởng khả năng tìm kiếm/vận hành.
- **`index_options` và `term_vector`** điều khiển những lớp dữ liệu khác nhau; không nhầm với `_source` và `doc_values`.

Từ các khái niệm này, bạn có thể chuyển từ việc “thử Query DSL đến khi chạy” sang **giải thích vì sao một document khớp hoặc không khớp**, chọn mapping/analyzer phù hợp và nhận ra khi nào tối ưu chỉ mục làm thay đổi ngữ nghĩa tìm kiếm.

## Tài liệu tham khảo

1. [Elastic — `index_options` mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/index-options): mức `docs`, `freqs`, `positions` và `offsets` trong inverted index.
2. [Elastic — `term_vector` mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/term-vector): các dạng term vectors lưu theo document.
3. [Elastic — Get term vector information API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-termvectors): positions, offsets, term statistics và giới hạn độ chính xác của thống kê.
4. [Elastic — `doc_values`](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values): phân biệt inverted index phục vụ tìm theo term và cấu trúc theo cột phục vụ sort/aggregation.
5. [Elastic — Merge settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/merge): quan hệ shard, Lucene index, segment và merge.
6. [Apache Lucene — Lucene103PostingsFormat](https://lucene.apache.org/core/10_3_1/core/org/apache/lucene/codecs/lucene103/Lucene103PostingsFormat.html): ví dụ tài liệu codec mô tả term dictionary, term index, postings và token positions. Chi tiết thay đổi theo phiên bản Lucene.
