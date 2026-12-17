# Biểu diễn đồ thị dị thể, quan hệ có hướng và yếu tố thời gian

## 1. Khi đồ thị không chỉ có một loại nút và một loại cạnh

Trong mạng xã hội, một đồ thị đơn giản có thể biểu diễn người dùng bằng nút và quan hệ bạn bè bằng cạnh. Nhưng trong hệ thống thực tế, một nút có thể là người dùng, sản phẩm, đơn hàng hoặc cửa hàng; một cạnh có thể là xem, mua, đánh giá, thuộc danh mục hoặc giao dịch. Các quan hệ còn có hướng và thời điểm xảy ra.

**Đồ thị dị thể (heterogeneous graph)** là đồ thị có nhiều loại nút và/hoặc nhiều loại quan hệ. **Đồ thị có hướng (directed graph)** phân biệt cạnh \(u\rightarrow v\) với \(v\rightarrow u\). **Đồ thị theo thời gian (temporal graph)** lưu thời điểm hoặc khoảng thời gian của nút, cạnh hay sự kiện, cho phép mô hình hóa cách cấu trúc và thông tin thay đổi.

Một mô hình chỉ xem mọi nút và cạnh như nhau có thể làm mất ý nghĩa quan trọng. Ví dụ, “khách hàng xem sản phẩm” không đồng nghĩa “sản phẩm được khách hàng xem”; “tác giả viết bài báo” khác “bài báo trích dẫn bài báo”; và một giao dịch xảy ra hôm qua không thể được dùng như bằng chứng đã biết khi dự báo ở ngày hôm trước.

Trong chương **Mạng đồ thị** của module **AI_DEEP_LEARNING**, bài học này kết nối biểu diễn đồ thị, message passing, kiến trúc GNN và đánh giá thực nghiệm. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm. Với dữ liệu đồ thị, điều quan trọng là giữ đúng loại nút, ngữ nghĩa quan hệ, hướng cạnh và thời điểm mà mô hình được phép quan sát.

> **Nguyên tắc:** Kiểu nút trả lời “đối tượng này là gì?”, kiểu cạnh trả lời “quan hệ nào đang nối chúng?”, hướng cạnh trả lời “thông tin truyền theo chiều nào?”, còn timestamp trả lời “sự kiện đã xảy ra khi nào?”.

### 1.1. Ví dụ đồ thị thương mại điện tử

Một đồ thị có thể chứa bốn loại nút: **customer** (khách hàng), **product** (sản phẩm), **category** (danh mục) và **store** (cửa hàng). Các quan hệ có hướng gồm:

- Customer → Product: views (xem) hoặc purchases (mua).
- Product → Category: belongs_to (thuộc danh mục).
- Store → Product: offers (cung cấp).

Sự kiện customer purchases product có timestamp và có thể có thuộc tính như số lượng, giá, kênh mua. Một khách hàng xem sản phẩm trước khi mua; thứ tự sự kiện có thể giúp dự báo sản phẩm tiếp theo.

### 1.2. Mục tiêu học tập

Sau bài này, người học có thể:

- Định nghĩa đồ thị dị thể bằng node types và edge/relation types.
- Phân biệt quan hệ có hướng với quan hệ vô hướng và reverse relation.
- Giải thích metapath và ngữ nghĩa của các chuỗi quan hệ.
- Mô tả R-GCN, HAN và HGT cho đồ thị dị thể.
- Phân biệt temporal snapshots với event-based temporal graphs.
- Dùng timestamp, relative time encoding và causal neighbor sampling.
- Xây dựng dữ liệu dị thể bằng PyTorch Geometric.
- Thiết kế split theo thời gian và đánh giá node/link prediction không leakage.

## 2. Định nghĩa đồ thị dị thể

### 2.1. Đồ thị đồng thể

Đồ thị đồng thể (homogeneous graph) có thể viết:

\[
G=(V,E),
\]

trong đó \(V\) là tập nút và \(E\subseteq V\times V\) là tập cạnh. Mô hình cơ bản thường giả định mọi nút cùng một kiểu và mọi cạnh cùng một loại quan hệ.

### 2.2. Đồ thị dị thể

Đồ thị dị thể có thêm hàm loại nút và loại quan hệ:

\[
\boxed{G=(V,E,\phi,\psi),}
\]

trong đó:

- \(\phi:V\rightarrow\mathcal T_V\) gán loại nút.
- \(\psi:E\rightarrow\mathcal T_E\) gán loại cạnh/quan hệ.
- \(\mathcal T_V\) là tập node types.
- \(\mathcal T_E\) là tập relation types.

Trong thực tế, một edge type thường được biểu diễn bằng bộ ba canonical:

\[
\boxed{(\text{source type},\text{relation},\text{destination type}).}
\]

Ví dụ, (author, writes, paper) khác (paper, written_by, author), dù hai loại cạnh này có thể mô tả hai chiều thông tin liên quan.

### 2.3. Đặc trưng nút và cạnh

Mỗi nút \(v\) có thể có vector đặc trưng \(x_v\), nhưng chiều và ý nghĩa feature có thể khác giữa các node types:

\[
x_v\in\mathbb R^{d_{\phi(v)}}.
\]

Ví dụ:

- Author: số bài, embedding hồ sơ hoặc đặc trưng văn bản.
- Paper: embedding tiêu đề/tóm tắt, năm xuất bản.
- Venue: loại hội nghị/tạp chí, lĩnh vực.

Mỗi cạnh cũng có thể có edge features:

\[
e_{uv}\in\mathbb R^{d_{\psi((u,v))}}.
\]

Ví dụ cạnh mua hàng có giá trị đơn hàng và số lượng; cạnh trích dẫn có năm trích dẫn hoặc loại trích dẫn. Không nên ghép mọi feature thành một vector chung mà bỏ mất ý nghĩa kiểu dữ liệu.

### 2.4. Schema đồ thị

Schema mô tả những loại nút, quan hệ và kết nối được phép. Ví dụ:

| Source type | Relation | Destination type | Hướng ngữ nghĩa |
| --- | --- | --- | --- |
| author | writes | paper | Tác giả tạo bài báo |
| paper | cites | paper | Bài nguồn trích dẫn bài đích |
| paper | published_in | venue | Bài được xuất bản tại venue |
| customer | views | product | Khách hàng xem sản phẩm |
| customer | purchases | product | Khách hàng mua sản phẩm |
| product | belongs_to | category | Sản phẩm thuộc danh mục |

Schema là một phần của định nghĩa bài toán. Nếu thay đổi relation types hoặc hướng cạnh, mô hình có thể học một bài toán khác.

## 3. Quan hệ có hướng và message flow

### 3.1. Cạnh có hướng

Với cạnh \(u\rightarrow v\), ta phân biệt nút nguồn \(u\) và nút đích \(v\). Trong message passing, quy ước phổ biến là thông tin từ source được truyền tới destination:

\[
m_{u\rightarrow v}=f(h_u,e_{uv}).
\]

Nút \(v\) tổng hợp các message nhận được từ những nút nguồn:

\[
h_v'=\operatorname{UPDATE}
\left(h_v,\operatorname{AGG}\{m_{u\rightarrow v}\}\right).
\]

Không được mặc định cạnh \(u\rightarrow v\) đồng nghĩa tồn tại cạnh \(v\rightarrow u\). Ví dụ, author writes paper không có nghĩa paper writes author.

### 3.2. Reverse relation

Một số kiến trúc cần truyền thông tin theo cả hai chiều. Khi đó có thể tạo một relation ngược riêng:

- (author, writes, paper)
- (paper, written_by, author)

Relation ngược thường được tạo bằng cách đảo hai hàng source/destination của edge index, nhưng cần giữ tên relation và ý nghĩa riêng. Đây là một quyết định kiến trúc, không phải thao tác vô hại: thêm reverse edges làm thay đổi message flow và receptive field.

### 3.3. In-neighbors và out-neighbors

Với nút \(v\):

- In-neighbors: \(N^-(v)=\{u:(u,v)\in E\}\).
- Out-neighbors: \(N^+(v)=\{u:(v,u)\in E\}\).

Hai tập này có thể mang thông tin khác nhau. Trong đồ thị citation, in-neighbors của một bài là những bài trích dẫn nó; out-neighbors là các bài mà nó trích dẫn. Nếu mục tiêu là dự đoán bài sẽ trích dẫn nguồn nào, trộn hai hướng có thể gây leakage.

### 3.4. Quan hệ đối xứng và quan hệ có hướng

Một quan hệ như “đồng tác giả” thường được mô hình hóa vô hướng hoặc bằng hai cạnh ngược nhau. Một quan hệ như “chuyển tiền từ tài khoản A sang B” có hướng tự nhiên. Cần chọn representation phù hợp với miền dữ liệu:

- Quan hệ vô hướng: mỗi cạnh biểu thị liên kết hai phía như nhau.
- Quan hệ có hướng: source/destination có vai trò khác nhau.
- Quan hệ hai chiều: lưu hai relation types hoặc hai directed edges để mô hình học riêng hai hướng.

## 4. Metapath và ngữ nghĩa nhiều bước

### 4.1. Metapath là gì?

Metapath là một chuỗi node types và relation types mô tả một kiểu kết nối nhiều bước trong đồ thị dị thể.

Ví dụ trong đồ thị học thuật:

\[
\text{Author}\xrightarrow{\text{writes}}
\text{Paper}\xrightarrow{\text{written\_by}}
\text{Author}.
\]

Metapath Author-Paper-Author biểu diễn quan hệ đồng tác giả gián tiếp qua một bài báo. Một metapath khác:

\[
\text{Author}\rightarrow\text{Paper}
\rightarrow\text{Venue}
\rightarrow\text{Paper}
\rightarrow\text{Author}
\]

có thể biểu thị các tác giả xuất bản tại cùng venue.

### 4.2. Vì sao metapath hữu ích?

Một quan hệ nhiều bước có thể mang ngữ nghĩa khác nhau:

- Author-Paper-Author: cộng tác.
- Paper-Paper qua relation cites: quan hệ trích dẫn.
- Customer-Product-Category: sở thích danh mục.
- Customer-Product-Customer: khách hàng cùng tương tác sản phẩm.

Metapath cung cấp một góc nhìn có ý nghĩa cho attention hoặc neighborhood aggregation. Tuy nhiên, metapath được chọn thủ công có thể bỏ qua quan hệ quan trọng và tăng chi phí khi số schema path lớn.

### 4.3. Metapath không phải đường đi bất kỳ

Một path cụ thể là chuỗi nút/cạnh trong graph instance. Metapath là pattern ở mức schema, quy định kiểu nút và kiểu quan hệ theo thứ tự. Nhiều path cụ thể có thể khớp cùng một metapath.

### 4.4. Rủi ro khi dùng metapath

- Path quá dài làm tăng số node lân cận và noise.
- Một số metapath tạo kết nối gần như toàn cục, làm giảm khả năng phân biệt.
- Path có thể chứa cạnh tương lai nếu graph có timestamp.
- Số lượng path tăng nhanh theo schema.

Với temporal graph, mỗi bước trong metapath còn phải thỏa thứ tự thời gian hợp lệ nếu tác vụ yêu cầu causal reasoning.

## 5. Message passing trên đồ thị dị thể

### 5.1. Tổng quát hóa message passing

Với relation type \(r\), message từ \(u\) tới \(v\):

\[
m_{u\rightarrow v}^{(r)}
=M_r(h_u^{(l)},h_v^{(l)},e_{uv}).
\]

Tổng hợp theo relation:

\[
\bar m_{v,r}^{(l)}
=\operatorname{AGG}_{u\in N_r(v)}
m_{u\rightarrow v}^{(r)}.
\]

Sau đó cập nhật:

\[
h_v^{(l+1)}
=U_{\phi(v)}
\left(h_v^{(l)},\{\bar m_{v,r}^{(l)}\}_{r\in\mathcal R(v)}\right).
\]

Ở đây \(M_r\) có thể khác nhau theo relation type và \(U_{\phi(v)}\) có thể khác nhau theo node type. Đây là điểm khác biệt quan trọng so với một GNN đồng thể dùng chung một phép biến đổi.

### 5.2. Khác chiều feature giữa các loại nút

Nếu author feature có 32 chiều còn paper feature có 768 chiều, không thể cộng trực tiếp hai vector. Cần projection theo node type:

\[
z_v=W_{\phi(v)}x_v+b_{\phi(v)}
\in\mathbb R^d.
\]

Sau projection, các loại nút có thể được đưa vào không gian ẩn chung. Không gian chung không có nghĩa feature gốc giống nhau; mỗi type projection học cách ánh xạ phù hợp.

### 5.3. Aggregation theo relation

Có thể:

- Sum/mean aggregation: đơn giản và hiệu quả.
- Attention: học trọng số neighbor.
- Relation attention: học mức quan trọng giữa các relation types.
- Type-specific transform: dùng ma trận riêng theo relation/node type.

Sum dễ bị ảnh hưởng bởi degree; mean giảm ảnh hưởng số lượng neighbors nhưng có thể làm mất thông tin về mức độ hoạt động. Attention linh hoạt hơn nhưng cần dữ liệu và regularization phù hợp.

## 6. Một số kiến trúc GNN dị thể

### 6.1. R-GCN

Relational Graph Convolutional Network (R-GCN) dùng phép biến đổi riêng cho mỗi relation type. Một dạng cập nhật:

\[
\boxed{
h_v^{(l+1)}
=\sigma\left(
\sum_{r\in\mathcal R}
\sum_{u\in N_r(v)}
\frac{1}{c_{v,r}}W_r^{(l)}h_u^{(l)}
+W_0^{(l)}h_v^{(l)}
\right).
}
\]

Trong đó \(c_{v,r}\) là hệ số chuẩn hóa, \(W_r\) là ma trận theo relation và \(W_0\) là self-loop transform.

Ưu điểm: mô hình hóa quan hệ rõ ràng và dễ áp dụng cho knowledge graphs. Hạn chế: số tham số tăng theo số relation types nếu mỗi quan hệ có một ma trận riêng.

### 6.2. Basis decomposition

Để giảm số tham số, R-GCN có thể biểu diễn ma trận quan hệ qua một số basis:

\[
\boxed{W_r=\sum_{b=1}^{B}a_{rb}V_b,}
\]

với \(V_b\) là basis matrices dùng chung và \(a_{rb}\) là hệ số theo relation. Khi số relation lớn, basis decomposition giảm số tham số và có thể chia sẻ thông tin giữa quan hệ.

### 6.3. HAN

Heterogeneous Graph Attention Network (HAN) dùng attention ở hai mức:

1. Node-level attention: đánh giá tầm quan trọng của các neighbor theo một metapath.
2. Semantic-level attention: kết hợp biểu diễn từ nhiều metapaths.

Nếu \(\mathbf z_v^{\Phi}\) là embedding theo metapath \(\Phi\), semantic attention tạo:

\[
\mathbf z_v=\sum_{\Phi\in\mathcal P}
\beta_{\Phi}\mathbf z_v^{\Phi},
\qquad
\sum_{\Phi}\beta_\Phi=1.
\]

HAN hữu ích khi các metapaths có ngữ nghĩa khác nhau. Điểm cần cân nhắc là phải chọn/khai báo metapaths và xử lý chi phí tạo các neighbor sets tương ứng.

### 6.4. HGT

Heterogeneous Graph Transformer (HGT) mở rộng attention cho node types và edge types khác nhau. Các phép chiếu query/key/value có thể phụ thuộc node type; attention/message transform còn phụ thuộc relation type. Nhờ vậy, mô hình có thể học tương tác khác nhau giữa author-paper và paper-venue.

HGT phù hợp với schema nhiều loại nút/quan hệ và attention linh hoạt. Đổi lại, số tham số, chi phí attention và yêu cầu dữ liệu có thể lớn hơn các baseline đơn giản.

### 6.5. So sánh kiến trúc

| Kiến trúc | Cơ chế chính | Điểm mạnh | Hạn chế |
| --- | --- | --- | --- |
| R-GCN | Relation-specific message transforms | Đơn giản, rõ relation semantics | Nhiều relation có thể tăng tham số |
| HAN | Node attention + semantic/metapath attention | Tận dụng nhiều kiểu path | Cần chọn metapath, preprocessing có thể nặng |
| HGT | Type- và relation-aware Transformer attention | Linh hoạt với schema phức tạp | Tốn compute/parameters, cần tuning |
| Hetero GraphSAGE/MessagePassing | Aggregator theo canonical edge type | Baseline gọn, dễ mở rộng | Ít biểu diễn tương tác phức tạp hơn |

Không có kiến trúc tốt nhất cho mọi graph. Cần so sánh với baseline theo cùng split, features, sampling và ngân sách tuning.

## 7. Học biểu diễn có hướng

### 7.1. Direction-aware aggregation

Một cách đơn giản là tách message từ in-neighbors và out-neighbors:

\[
h_v'=\sigma\left(
W_{\mathrm{in}}\operatorname{AGG}_{u\in N^-(v)}h_u
+W_{\mathrm{out}}\operatorname{AGG}_{u\in N^+(v)}h_u
+W_{\mathrm{self}}h_v
\right).
\]

Mô hình có thể học riêng vai trò của cạnh đi vào và đi ra. Với đồ thị dị thể, có thể mở rộng thành \(W_{r,\mathrm{in}}\) và \(W_{r,\mathrm{out}}\), nhưng cần tránh tạo quá nhiều tham số khi relation types đã nhiều.

### 7.2. Vì sao không nên luôn đối xứng hóa?

Đối xứng hóa cạnh làm mất phân biệt source và destination. Ví dụ:

- “Tài khoản A chuyển tiền cho B” không tương đương “B chuyển tiền cho A”.
- “Bài A trích dẫn bài B” không tương đương “B trích dẫn A”.
- “Khách hàng mua sản phẩm” không tương đương “sản phẩm mua khách hàng”.

Nếu tác vụ cần hướng, giữ edge direction hoặc thêm reverse relation có nhãn riêng.

### 7.3. Hướng cạnh và leakage

Khi dự báo cạnh \(u\rightarrow v\), không dùng chính cạnh mục tiêu làm message trong encoder. Nếu đã thêm reverse relation \(v\rightarrow u\), cũng phải loại reverse edge tương ứng khỏi graph input cho ví dụ đó. Nếu không, mô hình có thể đọc đáp án từ cạnh ngược.

Trong link prediction, thường cần edge split và message-passing graph được xây từ train edges. Tùy benchmark, phải loại cả reverse edges và các cạnh trùng/near-duplicate để không rò rỉ nhãn.

## 8. Đồ thị theo thời gian

### 8.1. Temporal graph representation

Một temporal graph có thể biểu diễn:

\[
\boxed{G_T=(V,E,\phi,\psi,\mathbf t,\mathbf x),}
\]

trong đó \(\mathbf t\) chứa thời điểm của node/edge/event và \(\mathbf x\) là các đặc trưng có thể thay đổi theo thời gian.

Một event có dạng:

\[
e_i=(u_i,r_i,v_i,t_i,\mathbf a_i),
\]

với source \(u_i\), relation \(r_i\), destination \(v_i\), timestamp \(t_i\) và edge attributes \(\mathbf a_i\).

Ví dụ: khách hàng \(u\) xem sản phẩm \(v\) tại thời điểm \(t\), từ thiết bị và kênh truy cập nhất định.

### 8.2. Snapshot graph và event stream

Hai cách biểu diễn phổ biến:

**Temporal snapshots:** tạo một graph cho từng thời điểm/cửa sổ:

\[
G^{(1)},G^{(2)},\ldots,G^{(T)}.
\]

Phù hợp khi cấu trúc thay đổi theo ngày/tuần/tháng hoặc dữ liệu được tổng hợp theo chu kỳ. Cần xác định cạnh tồn tại trong snapshot theo cửa sổ nào.

**Continuous-time/event-based graph:** lưu từng event cùng timestamp, thường xử lý theo thứ tự thời gian. Phù hợp với giao dịch, tương tác hoặc sự kiện có thời điểm chính xác.

Snapshot đơn giản hóa batching nhưng có thể làm mất thứ tự bên trong cửa sổ. Event stream giữ thứ tự chi tiết nhưng phức tạp hơn khi lấy temporal neighbors và cập nhật trạng thái.

### 8.3. Temporal node features và temporal edge features

Có thể timestamp hóa:

- Node creation time hoặc thời điểm profile thay đổi.
- Edge/event time.
- Thời điểm cập nhật thuộc tính.
- Validity interval \([t_{\mathrm{start}},t_{\mathrm{end}})\).

Một feature chỉ được dùng tại thời điểm dự báo nếu nó đã có sẵn khi đó. Ví dụ, trạng thái đơn hàng hiện tại không thể dùng để dự báo quyết định mua hàng trong quá khứ.

### 8.4. Relative time và periodic time

Thời gian tương đối giữa query time \(t_q\) và event time \(t_e\):

\[
\Delta t=t_q-t_e.
\]

Có thể mã hóa:

\[
\eta(\Delta t)=
\left[\log(1+\Delta t),\,
\sin(\omega_1\Delta t),\cos(\omega_1\Delta t),\ldots\right].
\]

Relative time biểu diễn độ mới/cũ của tương tác. Với chu kỳ như giờ trong ngày hoặc ngày trong tuần, có thể dùng:

\[
\operatorname{hour}(t)\mapsto
\left[
\sin\left(\frac{2\pi h}{24}\right),
\cos\left(\frac{2\pi h}{24}\right)
\right].
\]

Chu kỳ cần chọn theo domain; không nên áp dụng chu kỳ 24 giờ cho mọi loại timestamp. Đơn vị thời gian phải nhất quán và ghi rõ (giây, giờ, ngày).

## 9. Temporal GNN và cách đưa thời gian vào message passing

### 9.1. Time-aware message

Với event \(u\xrightarrow{r,t_e}v\), message có thể phụ thuộc node state, relation, edge attributes và độ trễ:

\[
m_{u\rightarrow v}
=M(h_u,h_v,e_{uv},\eta(t_q-t_e)).
\]

Sau đó attention/aggregation kết hợp các message lịch sử hợp lệ. Mô hình cần biết query time \(t_q\) để xác định sự kiện nào có thể được quan sát.

### 9.2. TGAT

Temporal Graph Attention Network (TGAT) dùng temporal neighborhood và time encoding để attention trên các tương tác trước thời điểm query. Nó có thể tạo node embeddings phụ thuộc thời điểm, phù hợp với dự báo liên kết/sự kiện trong continuous-time graph.

### 9.3. TGN

Temporal Graph Networks (TGN) sử dụng memory/state cho nút và cập nhật state khi event đến:

1. Lấy memory của các nút tham gia event.
2. Tạo message từ tương tác và timestamp.
3. Tổng hợp message theo node.
4. Cập nhật memory.
5. Dùng memory mới cho các dự báo sau thời điểm event.

TGN phù hợp với event stream có thứ tự; việc xử lý đồng thời nhiều event cùng timestamp cần quy tắc rõ ràng để tránh phụ thuộc thứ tự giả tạo.

### 9.4. Snapshot-based dynamic GNN

Với snapshots, có thể dùng GNN trên từng snapshot rồi cập nhật temporal state bằng GRU/RNN hoặc temporal attention:

\[
z_v^{(t)}=\operatorname{GNN}(G^{(t)},X^{(t)}),
\]

\[
h_v^{(t)}=\operatorname{GRU}(z_v^{(t)},h_v^{(t-1)}).
\]

Cách này kết hợp cấu trúc hiện tại với lịch sử biểu diễn. Phải xác định node mới, node biến mất và feature thiếu ở snapshot.

### 9.5. Chọn temporal model

| Dữ liệu | Hướng tiếp cận phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Snapshot theo tháng | GNN mỗi snapshot + GRU/temporal attention | Drift, node xuất hiện/biến mất |
| Event stream có timestamp | TGAT/TGN hoặc temporal message passing | Causal neighbor sampling, event order |
| Link prediction tại thời điểm tương lai | Temporal encoder + decoder cho cặp nút | Không dùng cạnh tương lai |
| Node state thay đổi theo sự kiện | Memory-based temporal GNN | Quy tắc cập nhật memory |
| Quan hệ có chu kỳ | Time encoding/seasonal features | Chu kỳ có đúng với domain không |

## 10. Causal neighborhood và temporal leakage

### 10.1. Chỉ dùng sự kiện đã xảy ra

Nếu dự báo event tại thời điểm \(t_q\), thông thường chỉ được dùng event có:

\[
t_e<t_q.
\]

Nếu task dự báo sau khi một event cùng timestamp đã được ghi nhận, có thể dùng quy tắc \(t_e\le t_q\), nhưng phải xác định thứ tự quan sát và cập nhật. Không được tùy tiện dùng dấu \(\le\) nếu nhiều event cùng timestamp và một event là target chưa quan sát.

### 10.2. Temporal neighbor sampling

Khi lấy neighbors cho nút \(v\) tại query time \(t_q\), chỉ lấy các cạnh có timestamp trước cutoff:

\[
N(v,t_q)=\{u:(u,v,t_e)\in E,\ t_e<t_q\}.
\]

Có thể chọn các neighbor gần đây nhất hoặc sample theo trọng số thời gian. Nếu sample recent neighbors, cần tránh để tần suất hoạt động cao của một nguồn lấn át toàn bộ.

### 10.3. Các dạng leakage phổ biến

- Dùng cạnh xảy ra sau thời điểm dự báo.
- Tạo node features bằng thống kê toàn bộ lịch sử, bao gồm tương lai.
- Tính degree/centrality trên graph đã chứa test edges.
- Tạo reverse edges từ cạnh test rồi chỉ loại cạnh gốc.
- Random split events làm event sau lọt vào train trong khi event trước nằm ở test.
- Fit scaler/encoder hoặc chọn threshold bằng dữ liệu test.
- Dùng nhãn cập nhật sau thời điểm dự báo.

### 10.4. Temporal split

Một protocol cơ bản:

- Train: event đến thời điểm \(T_1\).
- Validation: event trong \((T_1,T_2]\).
- Test: event trong \((T_2,T_3]\).

Khi dự báo tại thời điểm \(t\), graph input chỉ chứa dữ liệu quan sát trước \(t\). Có thể cập nhật graph/memory sau mỗi event đã quan sát trong validation/test nếu deployment cũng làm như vậy; cần mô tả rõ online evaluation protocol.

### 10.5. Inductive và transductive setting

- **Transductive:** node test có thể đã xuất hiện trong graph train, nhưng cạnh/nhãn test bị giữ lại.
- **Inductive:** test có node mới hoặc graph structure mới mà mô hình cần tổng quát hóa.

Hai setting trả lời câu hỏi khác nhau. Cần báo node overlap, edge overlap và cách xử lý node mới.

## 11. Tác vụ học trên đồ thị dị thể và temporal graph

### 11.1. Node classification

Dự đoán nhãn cho một node, ví dụ phân loại paper theo lĩnh vực hoặc khách hàng theo nhóm hành vi. Với temporal node classification, dự đoán nhãn tại thời điểm \(t\) chỉ dùng features/edges có sẵn trước thời điểm đó.

### 11.2. Link prediction

Dự đoán quan hệ giữa hai nút:

\[
s(u,r,v,t)=g(h_u(t),h_v(t),e_r,\eta(t)).
\]

Decoder có thể dùng dot product, bilinear scoring hoặc MLP. Với heterogeneous link prediction, relation type là một phần của mục tiêu; cùng cặp node có thể có nhiều relation types khác nhau.

### 11.3. Temporal link/event prediction

Dự đoán liên kết/sự kiện sẽ xảy ra trong tương lai hoặc xác suất một event xảy ra trong horizon. Cần xác định:

- Event nào được xem là positive?
- Horizon dự báo là bao lâu?
- Candidate nodes nào tồn tại tại query time?
- Một cặp đã tương tác trước đó có được phép tương tác lại không?
- Event lặp lại được tính là positive mới hay duplicate?

### 11.4. Edge classification và graph classification

Edge classification dự đoán loại quan hệ/thuộc tính của cạnh. Graph classification dự đoán nhãn của toàn graph hoặc subgraph, ví dụ phân loại phân tử hoặc một phiên giao dịch. Với graph dị thể, pooling phải giữ thông tin type hoặc dùng readout theo node types.

## 12. Xây dựng heterogeneous graph bằng PyTorch Geometric

### 12.1. HeteroData và canonical edge types

Ví dụ đồ thị học thuật gồm author, paper và venue. Edge index có shape \([2,E]\): hàng đầu là source indices, hàng thứ hai là destination indices.

```python
import torch
from torch_geometric.data import HeteroData


data = HeteroData()

# Feature dimensions khác nhau theo node type.
data["author"].x = torch.randn(3, 32)
data["paper"].x = torch.randn(3, 64)
data["venue"].x = torch.randn(2, 16)

# author -> paper: author 0 writes paper 0, ...
writes = torch.tensor([
    [0, 1, 2],  # source author indices
    [0, 1, 2],  # destination paper indices
], dtype=torch.long)
data["author", "writes", "paper"].edge_index = writes

# paper -> venue
published_in = torch.tensor([
    [0, 1, 2],
    [0, 0, 1],
], dtype=torch.long)
data["paper", "published_in", "venue"].edge_index = published_in

# paper i cites paper j: hướng cạnh là paper i -> paper j.
cites = torch.tensor([
    [1, 2],
    [0, 1],
], dtype=torch.long)
data["paper", "cites", "paper"].edge_index = cites

# Thêm reverse relation riêng nếu kiến trúc cần truyền message ngược.
data["paper", "written_by", "author"].edge_index = writes.flip(0)
data["venue", "publishes", "paper"].edge_index = published_in.flip(0)

print(data.metadata())
print(data["author", "writes", "paper"].edge_index.shape)
```

Trong ví dụ, relation cites có hướng từ bài trích dẫn sang bài được trích dẫn. Relation written_by và publishes là reverse relations được thêm rõ ràng để message có thể truyền ngược. Không thêm reverse relation nếu nó không phù hợp mục tiêu hoặc nếu protocol yêu cầu giữ một hướng.

### 12.2. Project feature theo node type và HGTConv

HGT cần các node types có hidden dimension tương thích. Có thể chiếu feature đầu vào riêng theo type rồi đưa vào HGT:

```python
import torch
import torch.nn as nn
from torch_geometric.nn import HGTConv


hidden_dim = 64
type_projection = nn.ModuleDict({
    "author": nn.Linear(32, hidden_dim),
    "paper": nn.Linear(64, hidden_dim),
    "venue": nn.Linear(16, hidden_dim),
})

x_dict = {
    node_type: type_projection[node_type](data[node_type].x)
    for node_type in data.node_types
}

hgt = HGTConv(
    in_channels=hidden_dim,
    out_channels=hidden_dim,
    metadata=data.metadata(),
    heads=4,
)

out_dict = hgt(x_dict, data.edge_index_dict)
for node_type, embedding in out_dict.items():
    print(node_type, embedding.shape)
```

Đây là một tầng HGT minh họa. Mô hình hoàn chỉnh thường cần nhiều tầng, residual/normalization, decoder theo tác vụ và xử lý node types không nhận được message trong một batch. Kiểm tra API PyG theo phiên bản đang cài vì một số chi tiết layer/argument có thể thay đổi.

### 12.3. Lưu timestamp trên edge type

Với temporal interactions, có thể lưu timestamp song song với edge index:

```python
import torch
from torch_geometric.data import HeteroData


temporal_data = HeteroData()
temporal_data["customer"].x = torch.randn(3, 16)
temporal_data["product"].x = torch.randn(4, 24)

# customer -> product, mỗi cột là một event.
edge_index = torch.tensor([
    [0, 1, 0, 2],
    [1, 2, 3, 1],
], dtype=torch.long)
edge_time = torch.tensor(
    [10.0, 12.0, 15.0, 18.0],
    dtype=torch.float,
)

edge_type = ("customer", "interacts", "product")
temporal_data[edge_type].edge_index = edge_index
temporal_data[edge_type].edge_time = edge_time

print(temporal_data[edge_type].edge_time)
```

HGTConv cơ bản nhận node features và edge indices; nó không tự động sử dụng edge_time trong ví dụ này. Muốn time-aware message passing, phải lọc temporal neighbors và đưa time encoding vào message/attention, hoặc dùng một temporal GNN được thiết kế cho event stream.

## 13. Message aggregation có ràng buộc thời gian

### 13.1. Causal temporal aggregator tối giản

Ví dụ dưới đây truyền message từ source nodes tới destination nodes, chỉ sử dụng event có timestamp nhỏ hơn query time của destination. Nó mã hóa độ trễ bằng \(\log(1+\Delta t)\), sau đó mean aggregate. Đây là ví dụ để hiểu causal filtering, không phải triển khai đầy đủ TGAT/TGN.

```python
import torch
import torch.nn as nn


class CausalTemporalAggregator(nn.Module):
    def __init__(self, source_dim, hidden_dim):
        super().__init__()
        self.message_mlp = nn.Sequential(
            nn.Linear(source_dim + 1, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
        )

    def forward(
        self,
        source_x,
        edge_index,
        edge_time,
        query_time,
        num_destinations,
    ):
        # edge_index[0] = source index, edge_index[1] = destination index.
        src, dst = edge_index
        # Dự báo tại query_time: chỉ dùng event đã xảy ra trước đó.
        valid = edge_time < query_time[dst]
        src = src[valid]
        dst = dst[valid]
        event_time = edge_time[valid]

        delta = (query_time[dst] - event_time).to(source_x.dtype)
        time_feature = torch.log1p(delta.clamp_min(0)).unsqueeze(-1)
        messages = self.message_mlp(
            torch.cat([source_x[src], time_feature], dim=-1)
        )

        output = source_x.new_zeros(
            num_destinations, messages.shape[-1]
        )
        counts = source_x.new_zeros(num_destinations, 1)
        output.index_add_(0, dst, messages)
        counts.index_add_(
            0, dst, source_x.new_ones(dst.shape[0], 1)
        )
        return output / counts.clamp_min(1.0)


source_x = torch.randn(3, 16)
edge_index = torch.tensor([
    [0, 1, 2, 0],
    [0, 0, 1, 1],
])
edge_time = torch.tensor([2.0, 4.0, 5.0, 8.0])
query_time = torch.tensor([6.0, 7.0])

aggregator = CausalTemporalAggregator(16, 32)
messages = aggregator(
    source_x, edge_index, edge_time, query_time, num_destinations=2
)
print(messages.shape)  # [2, 32]
```

Ví dụ giả định mỗi destination có một query time trong batch. Với event prediction theo từng cặp node/query riêng, cần mang query time theo từng query sample hoặc tạo temporal neighborhood tương ứng, không dùng một cutoff chung nếu các query xảy ra ở thời điểm khác nhau.

### 13.2. Quy tắc cùng timestamp

Code dùng điều kiện edge_time < query_time vì đang dự báo event tại query time trước khi event đó được quan sát. Nếu hệ thống xử lý theo micro-batch và mọi event ở timestamp \(t\) được xem là đồng thời, phải định nghĩa rõ event nào được cập nhật trước; dùng <= có thể vô tình cho một event nhìn thấy event khác cùng timestamp dù thứ tự đó không tồn tại trong dữ liệu.

### 13.3. Hạn chế của mean aggregation

Mean aggregation bỏ qua thứ tự giữa các event cùng destination và không tự mô hình hóa tương tác giữa nhiều event. Temporal attention có thể học trọng số phụ thuộc query time và relation; memory-based model có thể cập nhật trạng thái theo event stream. Cần chọn độ phức tạp dựa trên dữ liệu và latency.

## 14. Huấn luyện và đánh giá

### 14.1. Link prediction decoder

Với embeddings \(h_u,h_v\), một decoder đơn giản cho relation \(r\):

\[
s(u,r,v)=h_u^\top W_r h_v.
\]

Có thể huấn luyện bằng binary cross-entropy giữa positive edges và negative samples. Với heterogeneous graph, negative sampling phải giữ type compatibility: nếu relation là author-writes-paper, negative destination phải là paper, không phải venue.

### 14.2. Negative sampling theo thời gian

Trong temporal link prediction:

- Candidate node phải tồn tại và đủ điều kiện tại query time.
- Không dùng edge tương lai trong message-passing context.
- Xác định rõ negative là “không có event trong horizon” hay “không bao giờ có event”.
- Nếu task dự báo event trong 7 ngày tới, một cặp tương tác sau 30 ngày có thể là negative cho horizon 7 ngày; nhưng không phải negative nếu nhãn là “có từng tương tác hay không”.
- Tránh lấy cạnh đã quan sát trước query time làm negative nếu task dự báo lần tương tác đầu tiên; nếu dự báo tương tác lặp lại, cạnh cũ có thể vẫn là candidate.

### 14.3. Node classification metrics

Tùy nhãn và mất cân bằng:

- Accuracy: tỷ lệ dự đoán đúng tổng thể.
- Macro-F1: trung bình F1 giữa các lớp, hữu ích khi lớp hiếm quan trọng.
- Micro-F1: tổng hợp TP/FP/FN trước khi tính F1.
- ROC-AUC/PR-AUC: thường dùng cho binary/multilabel; PR-AUC hữu ích khi positive rất hiếm.

Với temporal node classification, báo kết quả theo các thời kỳ và nhóm node mới/cũ.

### 14.4. Link prediction ranking metrics

Với mỗi positive edge, xếp hạng destination đúng giữa candidate set:

- MRR (Mean Reciprocal Rank): trung bình nghịch đảo rank của positive.
- Hits@K: tỷ lệ positive nằm trong top K.
- Recall@K: tỷ lệ relevant candidates được tìm thấy trong top K khi mỗi query có nhiều positives.
- ROC-AUC/PR-AUC: phân biệt positive/negative pairs ở các threshold.

Phải mô tả candidate set, số negatives, filtered/unfiltered ranking và cách xử lý ties. Hits@K có thể thay đổi đáng kể khi số negatives thay đổi.

### 14.5. Temporal event metrics

Nếu dự báo thời điểm xảy ra event, có thể đánh giá:

- MAE/RMSE cho time-to-event nếu có target point.
- Negative log-likelihood cho phân phối thời gian/survival.
- Concordance index cho xếp hạng thời gian xảy ra.
- Calibration của xác suất event trong horizon.

Metric phải phù hợp với censoring và cách định nghĩa event window; không dùng RMSE thời điểm nếu dữ liệu có censoring mà không xử lý.

## 15. Thiết kế thực nghiệm và triển khai

### 15.1. Baselines cần có

Một thí nghiệm đồ thị dị thể nên cân nhắc:

1. Feature-only MLP không dùng graph.
2. Homogeneous GNN sau khi bỏ loại relation (để đo giá trị của heterogeneity).
3. R-GCN hoặc Hetero GraphSAGE.
4. HAN nếu metapaths có ý nghĩa.
5. HGT nếu schema nhiều loại và có đủ dữ liệu.
6. Temporal GNN nếu timestamp thực sự mang thông tin dự báo.

Nếu mô hình phức tạp không vượt baseline đơn giản, có thể do dữ liệu ít, schema/labels nhiễu, split khó hoặc temporal signal yếu.

### 15.2. Ablation

| Thay đổi | Câu hỏi |
| --- | --- |
| Bỏ node types | Giá trị của typed node features là gì? |
| Gộp relation types | Relation semantics có giúp không? |
| Bỏ reverse relations | Message flow hai chiều ảnh hưởng thế nào? |
| Bỏ metapath/semantic attention | Các path nào thực sự đóng góp? |
| Bỏ timestamp | Temporal information có cải thiện dự báo? |
| Bỏ time encoding | Relative time có hữu ích? |
| Neighbor sampling khác nhau | Recent neighbors hay uniform neighbors tốt hơn? |
| Inductive vs transductive | Mô hình có tổng quát hóa node mới? |

Mỗi ablation nên thay đổi một yếu tố chính và giữ các yếu tố còn lại càng nhất quán càng tốt.

### 15.3. Theo dõi độ phức tạp

Đồ thị dị thể có thể tăng chi phí do:

- Nhiều relation-specific transforms.
- Neighbor explosion qua nhiều metapaths.
- Attention trên nhiều node types.
- Temporal neighbor lookup và sorting theo timestamp.
- Memory cho node states hoặc event history.

Đo peak memory, throughput theo edges/s, latency theo query, thời gian preprocessing và index/cache size. Với temporal graph, cần đo cả thời gian truy xuất neighborhood lịch sử.

### 15.4. Version hóa graph schema

Khi thêm relation type hoặc đổi hướng cạnh, model input schema thay đổi. Cần version hóa:

- Danh sách node types và feature schema.
- Canonical edge types và hướng.
- Quy tắc tạo reverse edges.
- Metapaths.
- Timestamp unit, timezone và event ordering.
- Train/validation/test cutoffs.
- Negative sampling protocol.
- Model checkpoint và embedding dimension.

Nếu schema thay đổi, không nên dùng lại checkpoint/index cũ mà không kiểm tra tương thích.

## 16. Bài tập tự kiểm tra

### Bài 1 — Canonical edge type

Trong đồ thị học thuật, author writes paper và paper written_by author có phải cùng một canonical edge type không? Nếu muốn truyền message theo hai hướng, nên biểu diễn thế nào?

### Bài 2 — Đọc hướng cạnh

Cho edge_index = [[1, 2], [0, 1]] của relation paper cites paper. Hãy diễn giải hai cạnh theo quy ước hàng đầu là source và hàng thứ hai là destination.

### Bài 3 — Metapath

Metapath Author-Paper-Author có thể biểu thị loại quan hệ nào? Nêu một trường hợp path này gây nhiễu nếu dùng cho dự đoán cộng tác.

### Bài 4 — R-GCN

R-GCN dùng ma trận \(W_r\) theo từng relation. Khi có hàng nghìn relation types, basis decomposition giúp gì? Viết công thức biểu diễn \(W_r\) bằng basis.

### Bài 5 — Temporal causality

Bạn dự báo một giao dịch xảy ra lúc 10:00. Một event khác có timestamp 10:00 nhưng không có thứ tự quan sát. Có nên dùng event đó làm neighborhood history không? Giải thích.

### Bài 6 — Temporal split

Một bộ dữ liệu có event từ tháng 1 đến tháng 12. Đề xuất train/validation/test split theo thời gian và giải thích vì sao random split từng event có thể gây leakage.

### Bài 7 — Negative sampling

Relation customer purchases product cần negative samples. Vì sao không thể lấy một node bất kỳ làm negative destination? Nêu hai ràng buộc cần giữ.

### Bài 8 — Chọn metric

Bạn đánh giá temporal link prediction với một positive destination cho mỗi query và nhiều candidates. Nên báo cáo metric ranking nào? Cần mô tả thêm điều gì để kết quả có thể so sánh?

### Đáp án và hướng tự đối chiếu

**Bài 1.** Không. (author, writes, paper) và (paper, written_by, author) là hai canonical edge types khác nhau. Nếu cần truyền message hai chiều, lưu cả hai relation types với edge index đảo chiều và giữ ngữ nghĩa rõ ràng.

**Bài 2.** Cột thứ nhất là cạnh paper 1 → paper 0: bài 1 trích dẫn bài 0. Cột thứ hai là paper 2 → paper 1: bài 2 trích dẫn bài 1.

**Bài 3.** Path biểu thị hai tác giả cùng viết một bài báo (co-authorship). Nó có thể gây nhiễu nếu task dự đoán cộng tác mới nhưng graph input đã chứa chính bài báo tương lai hoặc các cạnh tương lai tạo path.

**Bài 4.** Basis decomposition chia sẻ một tập basis matrices và học hệ số theo relation:

\[
W_r=\sum_{b=1}^{B}a_{rb}V_b.
\]

Nhờ vậy giảm số tham số so với một ma trận độc lập cho mỗi relation.

**Bài 5.** Không nên dùng nếu event 10:00 chưa được quan sát trước khi dự báo và không có thứ tự trong cùng timestamp. Dùng điều kiện thời gian nhỏ hơn 10:00 hoặc định nghĩa event processing order rõ ràng; chỉ dùng timestamp bằng 10:00 khi protocol đảm bảo event đã được ghi nhận trước query.

**Bài 6.** Ví dụ train tháng 1–8, validation tháng 9–10, test tháng 11–12. Random split có thể đặt event tương lai trong train và event quá khứ trong test, khiến mô hình dùng thông tin không có ở thời điểm dự báo.

**Bài 7.** Relation yêu cầu destination thuộc type product, vì vậy venue/author không phải candidate hợp lệ. Cần giữ type compatibility và đảm bảo candidate tồn tại/được phép tương tác tại query time; đồng thời xác định negative theo horizon và lịch sử tương tác.

**Bài 8.** Có thể báo MRR và Hits@K (ví dụ Hits@1/10), bổ sung ROC-AUC/PR-AUC nếu đánh giá pair classification. Phải mô tả số lượng và cách lấy negatives, candidate set, temporal cutoff, filtered ranking, node availability và cách xử lý ties.

## 17. Checklist trước khi huấn luyện heterogeneous temporal GNN

### Schema và ngữ nghĩa

- [ ] Đã khai báo node types và feature dimensions.
- [ ] Canonical edge types phản ánh đúng source, relation và destination.
- [ ] Hướng cạnh và reverse relations được định nghĩa rõ.
- [ ] Metapaths có ý nghĩa với mục tiêu và không chứa cạnh tương lai.
- [ ] Edge/node attributes có đơn vị và quy tắc cập nhật rõ ràng.

### Thời gian và causal constraints

- [ ] Timestamp có timezone và unit nhất quán.
- [ ] Snapshot/event-stream semantics được xác định.
- [ ] Query chỉ dùng temporal neighbors đã quan sát.
- [ ] Quy tắc xử lý event cùng timestamp được ghi rõ.
- [ ] Node/edge features không chứa thông tin tương lai.
- [ ] Reverse edges và graph statistics không rò rỉ test labels.

### Huấn luyện và đánh giá

- [ ] Có feature-only và homogeneous baselines.
- [ ] Negative sampling giữ type compatibility và temporal eligibility.
- [ ] Temporal split/rolling evaluation phù hợp deployment.
- [ ] Node/link/event metrics phù hợp mục tiêu.
- [ ] Candidate set, số negatives và filtered protocol được báo cáo.
- [ ] Có phân tích inductive/transductive và theo thời kỳ.

### Triển khai

- [ ] Graph schema và model checkpoint được version hóa.
- [ ] Neighbor sampling và temporal lookup đáp ứng latency.
- [ ] Đã đo memory, throughput và preprocessing cost.
- [ ] Có quy tắc cập nhật node state/event memory.
- [ ] Khi schema thay đổi, embeddings/index được đánh giá lại.

**Ghi nhớ:** Đồ thị dị thể cần giữ ngữ nghĩa node types và canonical edge types; đồ thị có hướng cần bảo toàn source/destination và chỉ thêm reverse relation khi có chủ đích; temporal graph cần ràng buộc mọi message theo thời điểm query. R-GCN, HAN và HGT cung cấp những cách khác nhau để xử lý relation types và metapaths; TGAT/TGN cùng các temporal GNN đưa thời gian vào neighborhood, attention hoặc memory. Một thí nghiệm đáng tin cậy phải chia dữ liệu theo thời gian, lấy negative samples hợp lệ, loại bỏ reverse-edge leakage và đánh giá đúng tác vụ bằng ranking/classification metrics cùng chi phí vận hành.
