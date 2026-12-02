# Ước lượng số vector, dung lượng lưu trữ và chi phí tạo embeddings

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, Spring AI dùng **EmbeddingModel** để chuyển văn bản thành vector và **VectorStore** để lưu trữ, lọc và tìm kiếm các vector theo mức tương đồng ngữ nghĩa. Khi thiết kế hệ thống, cần ước lượng quy mô dữ liệu trước khi chọn cấu hình model, cách chia chunk, loại chỉ mục và hạ tầng lưu trữ. Một bộ tài liệu gồm vài chục nghìn tệp có thể tạo ra hàng triệu vector sau khi chia nhỏ; chi phí embedding cũng phụ thuộc vào tổng token thực sự gửi đến model, bao gồm phần chồng lặp giữa các chunk và những lần phải tạo lại vector.

Ước lượng tốt giúp trả lời ba câu hỏi vận hành: cần lưu bao nhiêu vector, cần cấp bao nhiêu dung lượng cho VectorStore và cần ngân sách bao nhiêu để tạo hoặc cập nhật embedding. Các con số ban đầu là mô hình dự báo; cần đo lại bằng dữ liệu đại diện trên đúng model, tokenizer, cấu hình chunking và loại index dự kiến triển khai.

## 1. Theo dấu quy mô dữ liệu từ tài liệu đến vector

Không nên lấy số lượng tệp làm số lượng vector. Một tài liệu có thể được chia thành nhiều chunk, mỗi chunk thường tạo một embedding riêng. Luồng dữ liệu điển hình là:

~~~text
Tài liệu nguồn
    |
    v
Trích xuất và chuẩn hóa văn bản
    |
    v
Chia chunk + metadata
    |
    v
EmbeddingModel
    |
    v
VectorStore / PGvector
    |
    v
Chỉ mục tìm kiếm vector
~~~

Với quy tắc một embedding cho mỗi chunk, số vector cần lưu gần bằng tổng số chunk được chấp nhận để ghi vào VectorStore. Tuy nhiên, phép tính cần tính đến các trường hợp:

- Tài liệu rỗng, không hợp lệ hoặc không thuộc phạm vi lập chỉ mục sẽ bị loại bỏ.
- Các tài liệu trùng lặp hoặc chunk có cùng nội dung có thể được hợp nhất nếu chính sách dữ liệu cho phép.
- Một chunk có thể có nhiều embedding khi ứng dụng lưu nhiều biểu diễn, chẳng hạn embedding cho các trường nội dung khác nhau.
- Một lần truy vấn thường tạo thêm embedding cho câu hỏi, nhưng vector truy vấn có thể chỉ tồn tại tạm thời và không được tính vào số vector lưu lâu dài.
- Khi đổi model hoặc pipeline, hệ thống có thể phải giữ đồng thời vector cũ và vector mới trong giai đoạn chuyển đổi.

Vì vậy, hãy tách **vector lưu trữ**, **vector truy vấn tạm thời** và **vector phát sinh trong quá trình migration** thành các nhóm riêng.

## 2. Ước lượng số chunk và số vector

Trước tiên cần biết số token của văn bản sau bước trích xuất, loại bỏ nội dung không cần thiết và chuẩn hóa. Gọi:

- \(T_i\): số token của tài liệu thứ \(i\);
- \(L\): kích thước chunk tối đa, tính theo token;
- \(O\): số token overlap giữa hai chunk liền kề;
- \(S=L-O\): bước dịch chuyển giữa hai chunk.

Nếu \(T_i\) không vượt quá \(L\), tài liệu tạo một chunk. Nếu dài hơn, số chunk ước lượng là:

\[
K_i =
\begin{cases}
0 & \text{nếu tài liệu không có nội dung được lập chỉ mục}\\
1 & \text{nếu } 0 < T_i \leq L\\
1+\left\lceil \frac{T_i-L}{L-O}\right\rceil & \text{nếu } T_i>L
\end{cases}
\]

Điều kiện \(0 \leq O < L\) là bắt buộc để bước dịch chuyển lớn hơn 0. Công thức mô tả cách chia cửa sổ có kích thước tối đa \(L\) và overlap \(O\); splitter thực tế có thể điều chỉnh ranh giới theo câu, đoạn, separator hoặc giới hạn token của model. Do đó, kết quả cuối cùng phải được đo bằng chính cấu hình splitter của ứng dụng.

Tổng số chunk:

\[
K_{\text{total}}=\sum_{i=1}^{D}K_i
\]

Trong đó \(D\) là số tài liệu được xử lý. Nếu mỗi chunk có một embedding được lưu và chưa áp dụng khử trùng lặp:

\[
N_{\text{vector}} \approx K_{\text{total}}
\]

Nếu một chunk tạo \(m_i\) vector hoặc một số chunk được loại bỏ sau khi tính toán, cần điều chỉnh theo chính sách thực tế:

\[
N_{\text{vector}}=\sum_i K_i \times m_i - N_{\text{deduplicated}}
\]

### Ví dụ về ảnh hưởng của chunk size và overlap

Giả sử một tài liệu sau chuẩn hóa có 6.000 token, chunk size là 500 token và overlap là 80 token. Bước dịch chuyển là \(500-80=420\) token. Số chunk ước lượng:

\[
K=1+\left\lceil\frac{6000-500}{420}\right\rceil=15
\]

Một tài liệu tạo khoảng 15 vector thay vì một vector. Nếu bỏ overlap khỏi phép tính, số chunk có thể bị ước lượng thấp hơn và dẫn đến thiếu dung lượng cũng như ngân sách embedding.

| Chunk size | Overlap | Bước dịch chuyển | Chunk ước lượng cho 6.000 token |
| ---: | ---: | ---: | ---: |
| 1.000 | 100 | 900 | 7 |
| 500 | 80 | 420 | 15 |
| 300 | 60 | 240 | 25 |

Chunk nhỏ thường làm tăng số vector, chi phí embedding và số lần truy xuất ứng viên. Chunk lớn có thể giảm số vector nhưng làm nội dung mỗi kết quả rộng hơn, tăng token đưa vào prompt và có thể làm giảm độ chính xác khi đoạn văn chứa nhiều chủ đề. Hãy chọn chunk size dựa trên chất lượng truy xuất và chi phí toàn pipeline, không chỉ dựa trên số vector.

### Ước lượng từ phân phối tài liệu

Không nên chỉ nhân số tài liệu với một giá trị trung bình nếu kích thước tài liệu phân bố quá rộng. Một tập dữ liệu có nhiều tệp ngắn nhưng một số ít tệp rất dài có thể tạo ra sai lệch lớn. Nên lấy mẫu đại diện theo loại nguồn, ngôn ngữ và định dạng, sau đó đo:

- số token trung bình, trung vị, phân vị 90 và phân vị 99;
- tỷ lệ tài liệu rỗng hoặc không thể trích xuất;
- số chunk trung bình trên mỗi tài liệu sau khi chạy splitter;
- tỷ lệ chunk trùng lặp và tỷ lệ tài liệu bị cập nhật;
- số token thực tế được gửi cho EmbeddingModel.

Khi đã có dữ liệu mẫu, dùng phân phối số chunk thực tế để dự báo thay vì chỉ dùng công thức lý thuyết. Nếu chưa thể chạy toàn bộ tập dữ liệu, lấy mẫu theo từng nhóm nguồn rồi nhân theo quy mô của nhóm tương ứng.

## 3. Tính dung lượng lưu vector

Dung lượng vector phụ thuộc vào số chiều \(d\), kiểu lưu trữ và số vector \(N\). Với kiểu vector float32 của pgvector, phần dữ liệu vector chiếm xấp xỉ:

\[
B_{\text{vector}}=4d+8 \quad \text{byte/vector}
\]

Do đó:

\[
S_{\text{vector}}=N \times (4d+8)
\]

Ví dụ, embedding có 1.536 chiều cần khoảng \(4 \times 1536+8=6152\) byte cho mỗi vector. Với 1,5 triệu vector, riêng payload vector cần khoảng 9,228 GB theo đơn vị thập phân, tương đương khoảng 8,59 GiB.

Một số kiểu dữ liệu khác có kích thước phần vector khác nhau. Chẳng hạn halfvec dùng giá trị 16 bit nên phần dữ liệu chiều vector xấp xỉ \(2d+8\) byte. Giảm độ chính xác có thể giảm dung lượng và chi phí bộ nhớ, nhưng phải đánh giá ảnh hưởng đến chất lượng tìm kiếm, khoảng cách và khả năng hỗ trợ của model cùng chỉ mục. Không thay đổi kiểu lưu trữ chỉ dựa trên phép tính dung lượng.

### Dung lượng bảng lớn hơn payload vector

Trong ứng dụng thực tế, bảng VectorStore còn lưu ID, nội dung chunk, metadata, timestamp, thông tin nguồn và các trường phục vụ quản lý. PostgreSQL còn cần không gian cho tuple header, alignment, TOAST, chỉ mục B-tree, chỉ mục vector, WAL và các bản ghi tạm thời.

Có thể mô hình hóa dung lượng bảng và chỉ mục chính như sau:

\[
S_{\text{primary}} \approx
N \times (B_{\text{vector}}+B_{\text{content}}+B_{\text{metadata}}+B_{\text{row}})
+ S_{\text{vector-index}} + S_{\text{other-index}}
\]

Các thành phần \(B_{\text{content}}\), \(B_{\text{metadata}}\), \(B_{\text{row}}\) và dung lượng index phụ thuộc dữ liệu, schema, cách nén và cấu hình. Không có một hệ số cố định chính xác cho mọi hệ thống. Đặc biệt, chỉ mục HNSW hoặc IVFFlat có kích thước và yêu cầu bộ nhớ riêng; không thể suy ra chính xác chỉ từ số chiều vector.

Với PGvector, có thể tạo một tập dữ liệu thử đủ đại diện, xây đúng loại index dự kiến rồi đo kích thước thực tế:

~~~sql
SELECT
    pg_size_pretty(pg_relation_size('public.vector_store')) AS heap_main,
    pg_size_pretty(pg_indexes_size('public.vector_store')) AS indexes,
    pg_size_pretty(pg_total_relation_size('public.vector_store')) AS total;
~~~

Thay public.vector_store bằng tên bảng đã cấu hình trong ứng dụng. pg_total_relation_size bao gồm bảng, index và các thành phần liên quan như TOAST. Khi cần theo dõi tăng trưởng, lưu số đo cùng số vector, số chiều, kích thước nội dung trung bình, số trường metadata và cấu hình index tại thời điểm đo.

### Dùng hệ số đo từ pilot

Một cách dự báo hữu ích là tạo pilot với dữ liệu đại diện, sau đó tính hệ số khuếch đại:

\[
A=\frac{S_{\text{table+index đo được}}}{S_{\text{vector payload lý thuyết}}}
\]

Khi schema, kiểu vector và loại index không thay đổi nhiều, có thể dùng:

\[
S_{\text{primary dự báo}} \approx
N_{\text{vector tương lai}}\times B_{\text{vector}}\times A
\]

Hệ số \(A\) phải lấy từ pilot của chính hệ thống. Nó có thể thay đổi khi độ dài chunk, metadata, tỷ lệ cập nhật, loại index hoặc cách lưu nội dung thay đổi. Hãy đo lại sau các thay đổi lớn thay vì giữ nguyên hệ số cũ.

### Phân biệt dung lượng chính, replica và backup

Dung lượng bảng và index trên primary chưa phải toàn bộ dung lượng hạ tầng. Kế hoạch cấp phát cần tính riêng:

- **Primary database:** bảng, index, WAL, không gian tạm cho vacuum, index build và migration.
- **Replica:** mỗi replica lưu bản dữ liệu riêng; số bản sao ảnh hưởng trực tiếp đến dung lượng vật lý của cụm.
- **Backup:** phụ thuộc chính sách full/incremental, thời gian lưu, mức thay đổi dữ liệu và khả năng nén.
- **Kho staging hoặc generation mới:** cần thêm dung lượng nếu xây index mới song song trước khi chuyển traffic.

Không cộng backup như thể mọi bản backup đều là một bản sao đầy đủ nếu hệ thống dùng incremental backup hoặc snapshot chia sẻ block. Hãy dùng số liệu của nền tảng backup để dự báo. Cũng không tính WAL là dung lượng cố định theo số vector; WAL tăng theo lượng ghi, cập nhật và thời gian giữ WAL.

## 4. Ước lượng chi phí tạo embeddings

Với dịch vụ tính phí theo token đầu vào, chi phí embedding được tính từ số token thực sự gửi đến EmbeddingModel. Gọi:

- \(T_{\text{ingest}}\): tổng token của các chunk gửi đi khi nạp dữ liệu;
- \(T_{\text{retry}}\): token phát sinh từ các lần gọi lại;
- \(T_{\text{reembed}}\): token dùng để tạo lại embedding khi nội dung hoặc model thay đổi;
- \(T_{\text{query}}\): token của các câu truy vấn cần embedding;
- \(P\): đơn giá cho một triệu token đầu vào.

Tổng token tính phí:

\[
T_{\text{billable}}=
T_{\text{ingest}}+T_{\text{retry}}+T_{\text{reembed}}+T_{\text{query}}+\cdots
\]

Chi phí ước lượng:

\[
C_{\text{embedding}}=
\frac{T_{\text{billable}}}{1.000.000}\times P
\]

Nếu nhà cung cấp tính phí theo ký tự, request, thời gian xử lý hoặc có các mức giá khác nhau theo model, hãy thay công thức bằng đơn vị tính phí thực tế. Đơn giá phải lấy từ hợp đồng hoặc bảng giá hiện hành của nhà cung cấp tại thời điểm lập ngân sách; không cố định một mức giá vào mã nguồn.

### Tính token sau khi chia chunk

Token đầu vào không nhất thiết bằng token của văn bản nguồn. Với chunk overlap, một phần nội dung được gửi lại trong nhiều chunk. Nếu chunk đủ kích thước \(L\), overlap \(O\), số chunk là \(K\), có thể ước lượng gần đúng:

\[
T_{\text{chunks}}\approx T_{\text{source}}+(K-1)\times O
\]

Công thức chỉ gần đúng vì chunk cuối có thể ngắn, splitter có thể tách theo câu hoặc đoạn, và bước làm sạch có thể thêm hoặc loại bỏ nội dung. Số đo chính xác hơn là tổng token của từng chunk sau khi splitter chạy xong.

Không nhân số tài liệu với token trung bình của văn bản nguồn rồi coi đó là token tính phí nếu pipeline gửi các chunk có overlap. Cũng cần tính các lần tạo lại embedding do cập nhật nội dung, thay đổi model, đổi dimension hoặc sửa pipeline.

### Ví dụ tính ngân sách

Giả sử có 100.000 tài liệu, mỗi tài liệu có trung bình 6.000 token sau trích xuất. Cấu hình chunk là 500 token và overlap 80 token. Theo phép tính ở phần trước, mỗi tài liệu tạo khoảng 15 chunk. Với 14 chunk đầy đủ và chunk cuối khoảng 120 token, tổng token được gửi cho mỗi tài liệu xấp xỉ:

\[
14\times500+120=7120 \text{ token}
\]

Tổng token cho lần nạp ban đầu:

\[
T_{\text{ingest}}\approx100.000\times7120=712.000.000
\]

Giả sử dự phòng thêm 2% token cho retry và 10% token cho việc phải tạo lại embedding:

\[
T_{\text{billable}}\approx712M+14,24M+71,2M=797,44M
\]

Nếu dùng một đơn giá **giả định** là 0,10 USD cho một triệu token, chi phí embedding cho khối lượng trên là khoảng 79,74 USD. Đây chỉ là ví dụ cách tính; chưa bao gồm embedding cho truy vấn trực tuyến, thuế, chi phí nền tảng, hoặc các mức giá khác của nhà cung cấp.

Khi lập ngân sách thật, nên tạo ít nhất ba kịch bản:

| Kịch bản | Giả định | Mục đích |
| --- | --- | --- |
| Cơ sở | Dữ liệu và tỷ lệ cập nhật theo kế hoạch | Dự toán vận hành thường kỳ |
| Tăng trưởng | Số tài liệu, token trung bình hoặc truy vấn tăng nhanh hơn dự kiến | Xác định ngân sách và dung lượng mở rộng |
| Migration | Phải tạo lại phần lớn hoặc toàn bộ embedding bằng model/pipeline mới | Dự trù chi phí chuyển đổi và thời gian chạy song song |

## 5. Tính tăng trưởng và dung lượng khi đổi model

Số vector cần cấp phát tại một thời điểm không chỉ là số vector mới nạp trong tháng. Cần tính thêm cập nhật, xóa, lưu giữ phiên bản và migration:

\[
N_{t+1}=N_t+N_{\text{insert}}+N_{\text{replacement}}
-N_{\text{deleted}}
\]

Nếu hệ thống giữ cả vector cũ và vector mới trong lúc chuyển model, dung lượng tạm thời có thể gần bằng tổng của hai generation. Ví dụ, migration toàn bộ từ model A sang model B có thể yêu cầu đủ chỗ cho index hiện tại, index mới đang được xây và không gian vận hành của database. Sau khi kiểm tra chất lượng và chuyển traffic, generation cũ mới được xóa theo quy trình.

Vector tạo từ hai embedding model hoặc hai cấu hình embedding khác nhau có thể thuộc hai không gian ngữ nghĩa khác nhau. Không trộn chúng vào cùng một phép tìm kiếm chỉ vì chúng có cùng số chiều. Hãy quản lý model ID, phiên bản pipeline và dimension như metadata của generation; khi thay model, tạo generation riêng hoặc có cơ chế phân tách tương đương.

Kế hoạch tăng trưởng nên dựa trên tốc độ nạp dữ liệu theo ngày/tháng, tỷ lệ tài liệu thay đổi, chính sách lưu giữ, số tenant mới và số lần tái lập chỉ mục. Cần dự trù dung lượng trống cho vacuum, index build, backup restore và các đợt nạp dữ liệu lớn. Mức headroom cụ thể phải được xác định từ đặc tính workload và thời gian cần để mở rộng hạ tầng.

## 6. Bộ ước lượng nhỏ bằng Java

Đoạn mã sau minh họa cách tính số chunk, payload vector và chi phí token. tokenCount phải được lấy từ tokenizer phù hợp với model hoặc từ kết quả đo trên pipeline; không dùng số ký tự làm số token.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class EmbeddingCapacityEstimate {

    public static long estimateChunks(
            long tokenCount,
            int chunkSize,
            int overlap) {
        if (tokenCount <= 0) {
            return 0;
        }
        if (chunkSize <= 0 || overlap < 0 || overlap >= chunkSize) {
            throw new IllegalArgumentException("Invalid chunk configuration");
        }
        if (tokenCount <= chunkSize) {
            return 1;
        }

        long stride = chunkSize - overlap;
        long remaining = tokenCount - chunkSize;
        return 1 + (remaining + stride - 1) / stride;
    }

    public static long estimateVectorPayloadBytes(
            long vectorCount,
            int dimensions) {
        if (vectorCount < 0 || dimensions <= 0) {
            throw new IllegalArgumentException("Invalid vector parameters");
        }
        long bytesPerVector = 4L * dimensions + 8L; // pgvector vector
        return Math.multiplyExact(vectorCount, bytesPerVector);
    }

    public static BigDecimal estimateEmbeddingCost(
            long billableTokens,
            BigDecimal pricePerMillionTokens) {
        if (billableTokens < 0 || pricePerMillionTokens.signum() < 0) {
            throw new IllegalArgumentException("Invalid cost parameters");
        }
        return BigDecimal.valueOf(billableTokens)
                .multiply(pricePerMillionTokens)
                .divide(BigDecimal.valueOf(1_000_000), 6, RoundingMode.HALF_UP);
    }
}
~~~

Ví dụ gọi hàm:

~~~java
long chunks = EmbeddingCapacityEstimate.estimateChunks(6_000, 500, 80);
long vectors = 100_000L * chunks;
long vectorBytes =
        EmbeddingCapacityEstimate.estimateVectorPayloadBytes(vectors, 1_536);

BigDecimal estimatedCost =
        EmbeddingCapacityEstimate.estimateEmbeddingCost(
                797_440_000L,
                new BigDecimal("0.10"));
~~~

Kết quả vectorBytes chỉ là payload vector. Muốn dự báo dung lượng database, cần nhân với hệ số đo từ pilot hoặc cộng các thành phần nội dung, metadata và index. Giá truyền vào hàm chi phí phải cùng đơn vị tiền tệ với ngân sách và phải là giá cho một triệu token theo đúng model đang sử dụng.

## 7. Quy trình lập dự toán cho hệ thống Spring AI

Một quy trình thực tế có thể triển khai theo các bước sau:

1. **Lập danh mục nguồn dữ liệu:** đếm tài liệu theo loại nguồn, định dạng, tenant và trạng thái; loại trừ dữ liệu không được lập chỉ mục.
2. **Lấy mẫu và đo token:** chạy parser và bước chuẩn hóa trên mẫu đại diện; lưu phân phối token thay vì chỉ lưu trung bình.
3. **Chạy thử chunking:** dùng đúng splitter, chunk size, overlap và quy tắc metadata của pipeline; ghi lại số chunk và token sau chia.
4. **Xác định model:** ghi nhận model ID, dimension, kiểu dữ liệu vector, đơn vị tính phí và giới hạn request của nhà cung cấp.
5. **Tính vector và payload:** nhân số chunk được lưu với kích thước vector tương ứng; tách vector truy vấn tạm thời khỏi vector lưu lâu dài.
6. **Đo pilot trên VectorStore:** nạp dữ liệu đại diện, tạo đúng index, đo dung lượng bảng và index, tốc độ ghi và thời gian xây index.
7. **Tính chi phí:** cộng token ingest, overlap, retry, re-embedding, query và evaluation; áp dụng đơn giá đúng model.
8. **Lập kịch bản tăng trưởng:** tính dữ liệu mới, cập nhật, xóa, migration và số generation tồn tại đồng thời.
9. **Đối chiếu sau triển khai:** so sánh dự báo với số liệu thực tế theo ngày hoặc theo batch; cập nhật hệ số và ngân sách khi workload thay đổi.

Nên duy trì một bảng đầu vào có thể kiểm tra lại:

| Thông số | Đơn vị | Nguồn lấy |
| --- | --- | --- |
| Số tài liệu hợp lệ | tài liệu | Kho nguồn sau lọc |
| Token mỗi tài liệu | token | Tokenizer hoặc phép đo pipeline |
| Chunk size / overlap | token | Cấu hình splitter |
| Số chunk thực tế | chunk | Kết quả chạy thử |
| Dimension và kiểu vector | chiều / kiểu | EmbeddingModel và schema VectorStore |
| Dung lượng bảng và index | byte | Số đo pilot trên database |
| Token tính phí | token | Thống kê request tới provider |
| Đơn giá | tiền / triệu token hoặc đơn vị khác | Bảng giá/hợp đồng hiện hành |
| Tỷ lệ cập nhật và migration | % hoặc số đợt | Lịch sử dữ liệu và kế hoạch sản phẩm |

## 8. Những yếu tố thường làm dự toán sai lệch

- **Dùng số tài liệu thay số chunk:** bỏ qua việc một tài liệu tạo nhiều embedding.
- **Bỏ qua overlap:** đánh giá thấp số chunk, token và chi phí gửi tới model.
- **Dùng số chiều không đúng:** model có thể đổi dimension hoặc ứng dụng có thể dùng kiểu lưu trữ khác.
- **Chỉ tính payload vector:** quên nội dung chunk, metadata, row overhead, index và không gian vận hành.
- **Dùng hệ số index chung:** HNSW, IVFFlat và các cấu hình index khác nhau có đặc tính dung lượng, RAM và thời gian xây khác nhau.
- **Bỏ qua retry và cập nhật:** chi phí thực tế còn phát sinh sau lần ingest đầu tiên.
- **Không dự trù migration:** có thể cần lưu hai generation trong cùng một giai đoạn.
- **Dùng đơn giá cũ:** giá model, chính sách tính phí và hạn mức nhà cung cấp có thể thay đổi.
- **Chỉ dựa vào trung bình:** phân phối tài liệu dài/ngắn và mức tăng trưởng theo tenant có thể làm sai số đáng kể.

Để kiểm soát sai lệch, hãy so sánh dự báo và thực tế ở cùng một cấp độ: số tài liệu hợp lệ, số chunk, số vector, tổng token request, dung lượng bảng, dung lượng index và chi phí provider. Khi một chỉ số lệch, truy ngược về đầu vào gây ra sai lệch thay vì chỉ tăng hệ số dự phòng.

## 9. Checklist trước khi triển khai

- [ ] Đã đo token sau trích xuất và chuẩn hóa trên mẫu dữ liệu đại diện.
- [ ] Đã chạy thử chunk size và overlap để có số chunk thực tế.
- [ ] Đã phân biệt vector lưu lâu dài, vector truy vấn tạm thời và vector migration.
- [ ] Đã xác nhận dimension, model ID và kiểu dữ liệu vector trong schema.
- [ ] Đã tính payload vector bằng số chiều và kiểu lưu trữ chính xác.
- [ ] Đã đo dung lượng bảng cùng index trên pilot có dữ liệu đại diện.
- [ ] Đã tính phần nội dung, metadata, WAL, replica, backup và không gian cho index build.
- [ ] Đã tính token overlap, retry, re-embedding và query trong ngân sách.
- [ ] Đã dùng đơn giá hiện hành của đúng model và đơn vị tính phí.
- [ ] Đã lập kịch bản tăng trưởng và migration có generation song song.
- [ ] Đã có chỉ số theo dõi số chunk, số vector, token đã dùng, dung lượng database và chi phí thực tế.

## Kết luận

Ước lượng số vector bắt đầu từ số tài liệu hợp lệ, token sau chuẩn hóa và cấu hình chunking. Dung lượng cần tính cả payload vector, nội dung, metadata và index; chi phí embedding phải dựa trên token thực sự gửi đến model, bao gồm overlap, retry và tạo lại embedding. Với Spring AI và PGvector, cách đáng tin cậy là kết hợp công thức ban đầu với một pilot có cấu hình giống production, sau đó cập nhật dự báo bằng số liệu vận hành thực tế.
