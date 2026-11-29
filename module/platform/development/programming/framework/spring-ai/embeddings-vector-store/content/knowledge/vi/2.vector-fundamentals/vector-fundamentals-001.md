# Số chiều, thành phần và không gian biểu diễn của vector

Trong một ứng dụng Spring AI sử dụng embedding và vector store, văn bản được chuyển thành một dãy số để máy tính có thể so sánh nội dung theo mức độ gần nhau về ngữ nghĩa. Dãy số đó là **vector embedding**. Muốn hiểu vì sao tìm kiếm ngữ nghĩa hoạt động, trước hết cần nắm ba khái niệm: số chiều cho biết vector có bao nhiêu giá trị, thành phần là từng giá trị nằm ở một vị trí xác định, còn không gian vector là hệ thống hình học dùng để biểu diễn và so sánh các vector.

Các khái niệm này liên kết trực tiếp với nhau. Số chiều xác định cấu trúc của vector; cấu trúc đó xác định không gian mà vector thuộc về; và hình học của không gian cho phép hệ thống tính độ tương đồng giữa câu truy vấn với các đoạn tài liệu.

## 1. Vector là gì trong bài toán embedding?

Trong toán học, vector có thể được hiểu là một đối tượng có độ lớn và hướng. Trong lập trình, ta thường biểu diễn vector bằng một dãy có thứ tự gồm các số:

\[
\mathbf{x} = (x_1, x_2, \ldots, x_d)
\]

Trong đó:

- \(d\) là số chiều của vector.
- \(x_i\) là thành phần ở vị trí thứ \(i\).
- Mỗi thành phần là một giá trị số, thường được lưu dưới dạng số thực dấu phẩy động.

Ví dụ, vector ba chiều sau có ba thành phần:

\[
\mathbf{x} = (0.25,\ -0.70,\ 1.15)
\]

Vector embedding cũng có cấu trúc như vậy, nhưng các giá trị được mô hình embedding tính toán từ nội dung đầu vào. Với văn bản, mô hình nhận một câu hoặc một đoạn tài liệu và tạo ra một vector số đại diện cho đặc trưng ngữ nghĩa đã học được:

\[
f(\text{văn bản}) = \mathbf{v}
\]

Có thể hình dung quy trình như sau:

~~~text
"Spring AI hỗ trợ tìm kiếm ngữ nghĩa"
                 |
                 v
          EmbeddingModel
                 |
                 v
       [0.12, -0.08, 0.31, ...]
                 |
                 v
           VectorStore
~~~

Vector không phải bản mã hóa có thể đảo ngược để lấy lại nguyên văn câu ban đầu. Nó là biểu diễn số phục vụ các phép tính. Khi cần trả nội dung cho người dùng, hệ thống thường lấy lại tài liệu gốc được lưu cùng vector hoặc được liên kết với vector.

Trong hệ thống RAG, mỗi đoạn tài liệu có thể được chuyển thành một vector riêng. Câu truy vấn của người dùng cũng được chuyển thành vector bằng mô hình tương thích. Vector store so sánh vector truy vấn với các vector tài liệu để tìm những đoạn nằm gần nhau theo một thước đo đã chọn.

## 2. Thành phần của vector

### 2.1. Mỗi thành phần là một vị trí trong dãy

Với vector:

\[
\mathbf{v} = (0.18,\ 0.42,\ -0.11,\ 0.73)
\]

ta có bốn thành phần:

| Vị trí | Ký hiệu | Giá trị |
|---:|---|---:|
| 1 | \(v_1\) | 0.18 |
| 2 | \(v_2\) | 0.42 |
| 3 | \(v_3\) | -0.11 |
| 4 | \(v_4\) | 0.73 |

Thứ tự là một phần của dữ liệu. Hai dãy có cùng các giá trị nhưng sắp xếp khác nhau vẫn là hai vector khác nhau:

\[
(0.18,\ 0.42,\ -0.11) \ne (-0.11,\ 0.18,\ 0.42)
\]

Vì vậy, không được tự ý sắp xếp, đảo vị trí hoặc loại bỏ một số thành phần của embedding. Những thao tác này làm thay đổi vector và có thể khiến kết quả so sánh mất ý nghĩa.

### 2.2. Giá trị âm, dương và độ lớn

Một thành phần có thể dương, âm hoặc bằng không. Dấu và độ lớn của từng thành phần tham gia vào cấu trúc số mà mô hình đã học. Tuy nhiên, trong embedding ngữ nghĩa thông thường, không nên tự diễn giải một thành phần riêng lẻ theo cách như “thành phần thứ 12 biểu thị chủ đề cơ sở dữ liệu” nếu mô hình không cung cấp một phương pháp giải thích có căn cứ.

Thông tin ngữ nghĩa thường được phân bố trên nhiều thành phần. Mối quan hệ giữa toàn bộ các giá trị mới tạo nên vị trí của vector trong không gian biểu diễn. Vì thế, việc đọc một vài con số riêng lẻ thường không giúp con người hiểu chính xác nội dung của câu.

### 2.3. Thành phần không đồng nghĩa với từ hoặc đặc trưng có tên

Một hiểu lầm phổ biến là cho rằng mỗi thành phần tương ứng với một từ, một ký tự hoặc một nhãn ngữ nghĩa cố định. Điều này không đúng với embedding dense được dùng phổ biến.

Ví dụ, nếu một mô hình tạo vector có 1.024 chiều, điều đó không có nghĩa là vector chứa 1.024 từ quan trọng nhất trong văn bản. Mô hình đã học cách ánh xạ nội dung sang một không gian số nhiều chiều; mỗi tọa độ là một phần của biểu diễn tổng thể.

Có thể phân biệt:

- **Token** là đơn vị văn bản mà mô hình xử lý trong quá trình mã hóa.
- **Thành phần vector** là một giá trị số trong kết quả embedding.
- **Số chiều** là số lượng thành phần trong vector.
- **Vector embedding** là toàn bộ dãy số có thứ tự được tạo ra từ đầu vào.

Các khái niệm này có liên quan trong quá trình mô hình xử lý dữ liệu, nhưng không thể thay thế cho nhau.

### 2.4. Vector dense và vector sparse

Vector có thể được lưu dưới dạng dense hoặc sparse:

- **Dense vector** có phần lớn hoặc toàn bộ thành phần khác không. Embedding ngữ nghĩa từ các mô hình neural thường thuộc nhóm này.
- **Sparse vector** có nhiều thành phần bằng không và chỉ một số vị trí mang giá trị khác không. Biểu diễn dựa trên tần suất từ hoặc trọng số đặc trưng thường có dạng sparse.

Hai kiểu biểu diễn có thể phục vụ các chiến lược truy xuất khác nhau. Dense embedding thường hữu ích khi muốn tìm nội dung gần nhau về ngữ nghĩa, kể cả khi cách diễn đạt khác nhau. Sparse representation có thể hữu ích khi mức độ khớp với từ khóa hoặc thuật ngữ cụ thể là yếu tố quan trọng.

## 3. Số chiều của vector

### 3.1. Định nghĩa

Số chiều, thường ký hiệu là \(d\), chính là số lượng thành phần của vector. Nếu:

\[
\mathbf{v} = (v_1, v_2, \ldots, v_{768})
\]

thì vector có 768 chiều.

Một số ví dụ minh họa:

| Vector | Số chiều |
|---|---:|
| \((2.0,\ 3.0)\) | 2 |
| \((0.1,\ -0.2,\ 0.4)\) | 3 |
| \((v_1,\ldots,v_{384})\) | 384 |
| \((v_1,\ldots,v_{1536})\) | 1.536 |

Hai chiều và ba chiều dễ vẽ trên mặt phẳng hoặc trong không gian quen thuộc. Embedding thực tế thường có hàng trăm hoặc hàng nghìn chiều nên không thể quan sát trực tiếp bằng hình ảnh thông thường. Dù vậy, các phép toán vector vẫn áp dụng theo cùng nguyên tắc.

### 3.2. Ai quyết định số chiều?

Trong một luồng embedding thông thường, số chiều đầu ra được quyết định bởi kiến trúc và cấu hình của mô hình embedding. Khi gọi mô hình với một đầu vào, ứng dụng nhận được vector có độ dài tương ứng.

Số chiều không được quyết định bởi:

- Số ký tự trong câu.
- Số từ trong tài liệu.
- Số lượng đoạn văn bản đã chia.
- Số lượng bản ghi hiện có trong vector store.

Hai câu có độ dài rất khác nhau vẫn có thể được cùng mô hình chuyển thành các vector có cùng số chiều. Đây là đặc điểm quan trọng giúp vector của nhiều tài liệu có thể được lưu trong cùng một cấu trúc vector store.

Một số mô hình hoặc dịch vụ cho phép lựa chọn kích thước embedding trong phạm vi được hỗ trợ. Khi có cấu hình như vậy, ứng dụng phải sử dụng nhất quán kích thước đã chọn ở cả lúc lập chỉ mục tài liệu và lúc tạo vector truy vấn.

### 3.3. Số chiều ảnh hưởng đến hệ thống như thế nào?

Số chiều tác động đến dung lượng lưu trữ và chi phí tính toán. Với vector lưu bằng số thực 32-bit, phần dữ liệu thô của một vector có \(d\) chiều xấp xỉ:

\[
\text{Dung lượng} = d \times 4\ \text{byte}
\]

Ví dụ:

| Số chiều | Dung lượng dữ liệu thô cho một vector float32 |
|---:|---:|
| 384 | 1.536 byte, khoảng 1,5 KiB |
| 768 | 3.072 byte, khoảng 3 KiB |
| 1.536 | 6.144 byte, khoảng 6 KiB |
| 3.072 | 12.288 byte, khoảng 12 KiB |

Đây chỉ là dung lượng các giá trị vector. Tổng dung lượng thực tế còn phụ thuộc vào kiểu dữ liệu được lưu, metadata, nội dung tài liệu, cấu trúc chỉ mục và phần phụ trợ của vector database.

Khi số chiều tăng, một số phép tính như tích vô hướng hoặc khoảng cách Euclid phải xử lý nhiều thành phần hơn. Chỉ mục vector cũng có thể cần thêm bộ nhớ. Tuy nhiên, nhiều chiều hơn không tự động đồng nghĩa với chất lượng truy xuất tốt hơn. Kết quả còn phụ thuộc vào dữ liệu, mô hình, cách chia đoạn, metric và cấu hình tìm kiếm.

Khi lựa chọn kích thước embedding, cần cân nhắc đồng thời:

- Chất lượng truy xuất trên tập truy vấn và tài liệu đại diện cho ứng dụng.
- Dung lượng lưu trữ và kích thước chỉ mục.
- Độ trễ khi ghi vector và tìm kiếm.
- Chi phí tạo embedding và vận hành vector database.
- Khả năng tương thích với mô hình và cấu hình đang triển khai.

Nếu mô hình hỗ trợ nhiều kích thước đầu ra, nên đo lường trên dữ liệu thực tế trước khi chọn. Không nên tự cắt bớt các phần tử của vector để giảm kích thước, vì việc đó có thể phá vỡ biểu diễn mà mô hình đã tạo ra.

## 4. Không gian biểu diễn vector

### 4.1. Tập hợp các vector cùng số chiều

Tập hợp tất cả vector có \(d\) thành phần tạo thành không gian vector \(d\) chiều, thường ký hiệu là \(\mathbb{R}^d\) khi các thành phần là số thực.

Ví dụ:

- Vector hai chiều thuộc \(\mathbb{R}^2\).
- Vector ba chiều thuộc \(\mathbb{R}^3\).
- Vector 768 chiều thuộc \(\mathbb{R}^{768}\).

Mỗi vector tương ứng với một điểm trong không gian đó. Trong không gian hai chiều, một điểm được xác định bằng tọa độ \((x,y)\). Trong không gian ba chiều, điểm được xác định bằng \((x,y,z)\). Với embedding nhiều chiều, nguyên tắc vẫn tương tự nhưng có nhiều tọa độ hơn.

Có thể hình dung một mô hình embedding như một hàm ánh xạ:

\[
f: \text{Nội dung} \rightarrow \mathbb{R}^d
\]

Mỗi văn bản đầu vào được ánh xạ thành một điểm. Những văn bản có nội dung hoặc ý định gần nhau thường được mô hình huấn luyện để có vị trí gần nhau theo một thước đo hình học phù hợp.

### 4.2. Vì sao gọi là không gian ngữ nghĩa?

Mô hình embedding được huấn luyện trên dữ liệu để tạo ra biểu diễn có ích cho những quan hệ mà mô hình học được. Trong không gian đầu ra, các văn bản tương tự về chủ đề, ý định hoặc ngữ cảnh có thể nằm gần nhau hơn những văn bản ít liên quan.

Ví dụ về các nội dung đầu vào:

- “Cách cấu hình kết nối PostgreSQL”.
- “Thiết lập kết nối tới cơ sở dữ liệu PostgreSQL”.
- “Công thức làm bánh mì”.

Hai nội dung đầu có chủ đề và ý định gần nhau dù cách dùng từ khác nhau. Một embedding model tốt cho tác vụ này thường tạo vector của hai nội dung đầu gần nhau hơn vector của nội dung thứ ba.

Đây là cách hiểu ở mức trực giác. Vị trí trong không gian không phải nhãn phân loại tuyệt đối. Những câu gần nhau có thể khác nhau ở chi tiết quan trọng; những câu dùng cùng từ khóa cũng có thể mang ý nghĩa khác nhau tùy ngữ cảnh. Chất lượng của quan hệ hình học phụ thuộc vào dữ liệu huấn luyện và mức độ phù hợp của mô hình với tác vụ.

### 4.3. Tọa độ không có ý nghĩa độc lập dễ đọc

Trong ví dụ hình học quen thuộc, trục ngang có thể biểu thị thời gian và trục dọc biểu thị nhiệt độ. Với embedding ngữ nghĩa, mỗi trục thường không có tên gọi dễ hiểu như vậy. Mô hình học một hệ tọa độ phục vụ biểu diễn; ý nghĩa nằm trong mẫu quan hệ giữa nhiều thành phần.

Vì vậy, không nên kết luận rằng:

- Trục thứ nhất luôn biểu thị chủ đề.
- Giá trị dương luôn có nghĩa tích cực.
- Hai vector có một thành phần bằng nhau thì hai văn bản có cùng ý nghĩa.
- Có thể thay một số thành phần bằng giá trị tùy ý mà không ảnh hưởng đến kết quả.

Điều cần quan tâm trong truy xuất là quan hệ giữa các vector theo metric đã chọn, thay vì diễn giải riêng từng tọa độ.

### 4.4. Không gian phụ thuộc vào mô hình

Mỗi embedding model học một phép ánh xạ và hệ tọa độ riêng. Hai mô hình có thể cùng tạo vector 768 chiều nhưng các tọa độ của chúng không nhất thiết tương ứng.

Do đó, hai vector có cùng số chiều chưa đủ để kết luận chúng có thể so sánh trực tiếp. Để bảo đảm tính nhất quán, vector tài liệu và vector truy vấn cần được tạo trong cùng không gian embedding tương thích, thường là cùng mô hình và cùng cấu hình phiên bản.

Nếu thay embedding model hoặc thay cấu hình làm thay đổi cách biểu diễn, cần đánh giá và thường phải tạo lại embedding cho dữ liệu đã lập chỉ mục. Nếu trộn vector từ các mô hình khác nhau trong cùng một chỉ mục mà không có phương pháp căn chỉnh phù hợp, điểm tương đồng thu được có thể không còn ý nghĩa.

## 5. Các phép đo hình học cơ bản

Vector store cần một cách định lượng để xác định hai vector gần nhau đến mức nào. Các metric phổ biến dựa trên độ dài, góc hoặc khoảng cách giữa vector.

### 5.1. Độ dài vector (norm)

Với vector:

\[
\mathbf{x} = (x_1, x_2, \ldots, x_d)
\]

độ dài Euclid, hay chuẩn \(L_2\), được tính bằng:

\[
\|\mathbf{x}\|_2 =
\sqrt{x_1^2 + x_2^2 + \cdots + x_d^2}
\]

Độ dài cho biết vector cách gốc tọa độ bao xa. Hai vector có hướng giống nhau vẫn có thể có độ dài khác nhau.

### 5.2. Tích vô hướng (dot product)

Với hai vector cùng số chiều:

\[
\mathbf{x}\cdot\mathbf{y} =
\sum_{i=1}^{d} x_i y_i
\]

Tích vô hướng kết hợp giá trị của các thành phần ở cùng vị trí. Nó liên quan đến cả độ dài và góc giữa hai vector:

\[
\mathbf{x}\cdot\mathbf{y}
= \|\mathbf{x}\|_2\|\mathbf{y}\|_2\cos(\theta)
\]

Trong đó \(\theta\) là góc giữa hai vector.

### 5.3. Cosine similarity

Độ tương đồng cosine đo cosine của góc giữa hai vector:

\[
\operatorname{cosine}(\mathbf{x},\mathbf{y}) =
\frac{\mathbf{x}\cdot\mathbf{y}}
{\|\mathbf{x}\|_2\|\mathbf{y}\|_2}
\]

Khi cả hai vector khác vector không:

- Giá trị gần 1 biểu thị hai vector có hướng gần nhau.
- Giá trị gần 0 biểu thị hai vector gần vuông góc.
- Giá trị gần -1 biểu thị hai vector có hướng đối nhau.

Cosine similarity tập trung vào hướng và loại bỏ ảnh hưởng trực tiếp của độ lớn vector thông qua phép chuẩn hóa ở mẫu số. Không thể tính công thức này nếu một trong hai vector là vector không vì khi đó mẫu số bằng không.

### 5.4. Khoảng cách Euclid

Khoảng cách Euclid giữa hai vector là:

\[
d(\mathbf{x},\mathbf{y}) =
\sqrt{\sum_{i=1}^{d}(x_i-y_i)^2}
\]

Khoảng cách càng nhỏ thì hai điểm càng gần nhau trong hình học Euclid. Khác với cosine similarity, khoảng cách Euclid bị ảnh hưởng bởi độ lớn của vector.

### 5.5. Ví dụ trực quan trong hai chiều

Giả sử có ba vector minh họa:

\[
\mathbf{a}=(1,0),\quad
\mathbf{b}=(0.9,0.1),\quad
\mathbf{c}=(-1,0)
\]

Vector \(\mathbf{a}\) và \(\mathbf{b}\) có hướng gần nhau nên cosine similarity của chúng gần 1. Vector \(\mathbf{a}\) và \(\mathbf{c}\) có hướng đối nhau nên cosine similarity bằng -1.

Các vector trong ví dụ này chỉ dùng để minh họa phép toán. Không nên gán ý nghĩa ngôn ngữ cụ thể cho hai trục hoặc xem chúng là embedding thực của một mô hình.

### 5.6. Chuẩn hóa vector

Chuẩn hóa \(L_2\) biến vector khác vector không thành vector có độ dài bằng 1:

\[
\hat{\mathbf{x}} =
\frac{\mathbf{x}}{\|\mathbf{x}\|_2}
\]

Với các vector đã được chuẩn hóa, tích vô hướng bằng cosine similarity:

\[
\hat{\mathbf{x}}\cdot\hat{\mathbf{y}}
= \operatorname{cosine}(\mathbf{x},\mathbf{y})
\]

Điều này giải thích vì sao dot product có thể được dùng như một cách tính độ tương đồng cosine trong một số cấu hình.

Việc chuẩn hóa có thể được thực hiện bởi mô hình, ứng dụng hoặc hệ thống lưu trữ tùy cấu hình. Cần biết rõ hành vi của thành phần đang sử dụng và chọn metric tương thích. Không nên giả định mọi embedding đều đã chuẩn hóa.

## 6. Vector được tạo và sử dụng trong Spring AI

Trong Spring AI, **EmbeddingModel** là thành phần chuyển nội dung thành biểu diễn vector. **VectorStore** là abstraction để lưu trữ và truy xuất dữ liệu dựa trên vector, thường đi kèm nội dung tài liệu và metadata.

Một cách kiểm tra vector trực tiếp là gọi mô hình embedding và xem số phần tử trả về:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;

public class EmbeddingInspection {

    private final EmbeddingModel embeddingModel;

    public EmbeddingInspection(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public void inspect(String text) {
        float[] vector = embeddingModel.embed(text);

        System.out.println("Số chiều: " + vector.length);

        int valuesToPrint = Math.min(vector.length, 5);
        for (int i = 0; i < valuesToPrint; i++) {
            System.out.printf("v[%d] = %.6f%n", i, vector[i]);
        }
    }
}
~~~

Trong ví dụ này:

- **embeddingModel.embed(text)** tạo vector từ nội dung đầu vào.
- **vector.length** cho biết số chiều của vector.
- **vector[i]** truy cập thành phần tại vị trí **i**; chỉ số mảng Java bắt đầu từ 0.
- Việc in một vài thành phần giúp quan sát cấu trúc dữ liệu, nhưng không đủ để diễn giải ý nghĩa ngữ nghĩa của embedding.

Trong luồng sử dụng VectorStore, ứng dụng thường tạo các đối tượng tài liệu chứa nội dung và metadata rồi thêm chúng vào vector store. Vector store được cấu hình với embedding model phù hợp để tạo vector cho tài liệu. Khi tìm kiếm, ứng dụng gửi câu truy vấn; vector store hoặc lớp tích hợp tạo embedding truy vấn và thực hiện tìm kiếm tương đồng theo cấu hình của backend.

Có thể mô tả luồng tổng quát:

~~~text
                    Ghi dữ liệu
Tài liệu -> Chia đoạn -> Document + metadata
                              |
                              v
                       EmbeddingModel
                              |
                              v
                       Vector tài liệu
                              |
                              v
                         VectorStore
                              ^
                              |
                       Chỉ mục vector


                    Truy vấn dữ liệu
Câu hỏi -> EmbeddingModel -> Vector truy vấn
                              |
                              v
                         VectorStore
                              |
                              v
                   Các đoạn gần nhất
                              |
                              v
                   Nội dung + metadata
~~~

Điểm cần giữ nhất quán là vector truy vấn phải thuộc cùng không gian biểu diễn với vector tài liệu. Cùng dùng một vector store không tự động bảo đảm điều đó; cấu hình embedding model gắn với quá trình ghi và truy vấn mới là yếu tố quyết định.

## 7. Những lỗi thường gặp khi làm việc với số chiều và thành phần

### 7.1. Vector tài liệu và vector truy vấn khác số chiều

Vector database thường yêu cầu mọi vector trong một cột hoặc collection phải có số chiều phù hợp với schema. Nếu embedding model tạo vector 768 chiều nhưng nơi lưu trữ được cấu hình cho 1.536 chiều, thao tác ghi hoặc truy vấn có thể thất bại.

Cách xử lý là kiểm tra số chiều thực tế do model tạo ra và cấu hình vector store tương ứng. Khi thay model hoặc kích thước embedding, cần kiểm tra lại schema và kế hoạch lập chỉ mục.

### 7.2. Cùng số chiều nhưng khác mô hình

Hai vector cùng có 768 thành phần vẫn có thể thuộc hai không gian khác nhau. Nếu một bên được tạo bởi mô hình A và bên còn lại bởi mô hình B, phép so sánh trực tiếp thường không có cơ sở ngữ nghĩa đáng tin cậy.

Cần quản lý rõ model, phiên bản và cấu hình embedding được dùng khi tạo dữ liệu. Khi chuyển đổi, hãy tạo lại vector tài liệu bằng mô hình mới và kiểm tra lại chất lượng truy xuất.

### 7.3. Thay đổi thứ tự hoặc cắt vector

Đảo thứ tự thành phần, xóa một số phần tử hoặc nối thêm giá trị tùy ý đều làm thay đổi biểu diễn. Không nên thao tác như vậy để khắc phục lỗi kích thước. Hãy điều chỉnh cấu hình model và vector store theo kích thước được hỗ trợ.

### 7.4. Giả định mọi vector đã chuẩn hóa

Nếu backend dùng dot product nhưng ứng dụng hiểu kết quả như cosine similarity trong khi vector chưa được chuẩn hóa, thứ hạng có thể khác mong đợi. Hãy xác định metric của chỉ mục và cách chuẩn hóa ở từng bước.

### 7.5. So sánh vector bằng phép bằng nhau tuyệt đối

Hai embedding của hai câu tương tự không cần có các thành phần giống hệt nhau. Tìm kiếm ngữ nghĩa dựa trên metric và ngưỡng phù hợp, không dựa trên việc hai mảng số bằng nhau tuyệt đối.

Ngoài ra, số thực dấu phẩy động có sai số biểu diễn. Khi kiểm tra dữ liệu số, cần dùng cách so sánh có dung sai phù hợp thay vì dựa vào phép bằng tuyệt đối trong các tình huống tính toán.

### 7.6. Nhầm metadata với thành phần vector

Metadata như mã tài liệu, loại nội dung, quyền truy cập hoặc ngày tạo thường được lưu cùng tài liệu để lọc kết quả. Metadata không tự động trở thành thành phần của embedding.

Ví dụ, một tài liệu có thể có:

~~~text
Nội dung: "Hướng dẫn cấu hình PostgreSQL"
Vector:   [0.12, -0.08, 0.31, ...]
Metadata:
  category = "database"
  language = "vi"
  access   = "internal"
~~~

Vector hỗ trợ so sánh ngữ nghĩa; metadata hỗ trợ lọc theo thuộc tính có cấu trúc. Trong truy xuất thực tế, hai cơ chế này có thể được kết hợp: tìm các vector gần câu hỏi, đồng thời chỉ xét tài liệu có category hoặc quyền truy cập phù hợp.

## 8. Ví dụ tổng hợp: từ văn bản đến vị trí trong không gian vector

Giả sử một hệ thống hỗ trợ tìm kiếm tài liệu kỹ thuật có ba đoạn:

1. “Cách cấu hình kết nối PostgreSQL trong Spring Boot”.
2. “Thiết lập datasource PostgreSQL cho ứng dụng Java”.
3. “Hướng dẫn tạo giao diện bằng CSS”.

EmbeddingModel chuyển từng đoạn thành vector có cùng số chiều, chẳng hạn \(d\). Để minh họa, giả sử mô hình tạo ra các vector ba chiều sau:

\[
\mathbf{v}_1=(0.80,\ 0.15,\ 0.10)
\]

\[
\mathbf{v}_2=(0.77,\ 0.18,\ 0.12)
\]

\[
\mathbf{v}_3=(-0.10,\ 0.75,\ 0.60)
\]

Các giá trị trên là dữ liệu giả định để minh họa, không phải embedding thực từ một mô hình Spring AI.

Khi người dùng hỏi “Làm thế nào để cấu hình datasource PostgreSQL?”, câu hỏi cũng được chuyển thành vector \(\mathbf{q}\) có ba chiều trong ví dụ. Vector store tính độ tương đồng giữa \(\mathbf{q}\) với từng vector tài liệu. Nếu \(\mathbf{q}\) gần \(\mathbf{v}_1\) và \(\mathbf{v}_2\) hơn \(\mathbf{v}_3\), hai đoạn đầu có khả năng được xếp hạng cao hơn.

Qua ví dụ này có thể thấy:

- Số chiều của mọi vector phải tương thích để phép so sánh được thực hiện.
- Mỗi thành phần là một tọa độ trong biểu diễn tổng thể.
- Mỗi văn bản trở thành một điểm trong cùng không gian embedding.
- Metric xác định cách đo độ gần giữa các điểm.
- Vector gần nhau có thể gợi ý nội dung liên quan, nhưng ứng dụng vẫn cần đánh giá kết quả theo chất lượng truy xuất thực tế.

## 9. Cách kiểm tra khi tích hợp embedding với vector store

Khi xây dựng hoặc vận hành ứng dụng Spring AI, có thể kiểm tra lần lượt các điểm sau:

1. Gọi EmbeddingModel với một đầu vào đại diện và xác nhận vector trả về không rỗng.
2. Ghi nhận **vector.length** để biết số chiều thực tế.
3. Xác nhận schema hoặc cấu hình của vector store chấp nhận đúng số chiều đó.
4. Bảo đảm tài liệu và câu truy vấn được embedding bằng cùng model cùng cấu hình tương thích.
5. Xác định metric tìm kiếm đang dùng là cosine, dot product, Euclid hay metric khác.
6. Kiểm tra yêu cầu chuẩn hóa vector của backend và cấu hình model.
7. Khi thay model hoặc kích thước embedding, lập kế hoạch tạo lại vector tài liệu và đánh giá lại kết quả tìm kiếm.
8. Theo dõi dung lượng chỉ mục, thời gian ghi, độ trễ truy vấn và chất lượng các đoạn được truy xuất.

Nên sử dụng một tập truy vấn kiểm thử đại diện cho nhu cầu thực tế. Với mỗi truy vấn, kiểm tra xem các tài liệu liên quan có xuất hiện trong nhóm kết quả đầu hay không. Số chiều và metric là các yếu tố kỹ thuật quan trọng, nhưng chỉ kết quả trên dữ liệu thực mới cho biết cấu hình có phù hợp với ứng dụng hay không.

## 10. Ghi nhớ

- Vector embedding là một dãy số có thứ tự được mô hình tạo ra từ nội dung.
- Số chiều là số lượng thành phần của vector; số chiều thường do embedding model và cấu hình của nó quyết định.
- Mỗi thành phần là một tọa độ trong biểu diễn tổng thể, không mặc nhiên tương ứng với một từ hoặc một khái niệm có tên.
- Các vector cùng số chiều thuộc cùng một dạng không gian toán học, nhưng chỉ có thể so sánh ngữ nghĩa đáng tin cậy khi chúng được tạo trong không gian embedding tương thích.
- Cosine similarity, dot product và khoảng cách Euclid là những cách đo quan hệ hình học phổ biến; cần chọn metric phù hợp với cách vector được tạo và chuẩn hóa.
- Trong Spring AI, EmbeddingModel tạo biểu diễn vector và VectorStore hỗ trợ lưu trữ, lọc, tìm kiếm các tài liệu dựa trên biểu diễn đó.
- Khi thay đổi mô hình hoặc cấu hình số chiều, cần kiểm tra tính tương thích của vector store và xem xét tạo lại embedding cho dữ liệu đã lưu.

