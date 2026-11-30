# Dữ liệu lệch, cập nhật động và sự suy giảm hiệu quả của chỉ mục

## 1. Vì sao chỉ mục không gian có thể chậm dần?

Chỉ mục không gian tổ chức điểm, hình chữ nhật hoặc đối tượng nhiều chiều để tránh quét toàn bộ dữ liệu khi tìm kiếm. Một truy vấn hộp có thể hỏi những điểm nằm trong vùng bản đồ; truy vấn lân cận gần nhất có thể hỏi địa điểm gần một tọa độ; truy vấn giao nhau có thể tìm các hình học cắt một vùng.

Khi dữ liệu phân bố tương đối đều và ít thay đổi, cây KD, quadtree hoặc R-tree thường loại bỏ được nhiều vùng không liên quan. Nhưng dữ liệu thực tế hiếm khi đồng đều:

- Điểm tập trung dày ở một thành phố, thưa ở vùng nông thôn.
- Một vài khu vực chứa phần lớn đối tượng.
- Nhiều điểm có cùng tọa độ hoặc nằm trên một đường.
- Dữ liệu được thêm theo thời gian và theo một hướng địa lý.
- Đối tượng di chuyển, bị xóa hoặc thay đổi kích thước.
- Truy vấn ngày càng tập trung vào một vùng khác với vùng dùng khi thiết kế chỉ mục.

Những thay đổi đó có thể làm cây mất cân bằng, các hộp bao phủ ngày càng lớn, các nhánh chồng lấn nhiều hơn hoặc số bản ghi đã xóa tích tụ. Kết quả là truy vấn phải thăm nhiều nút và kiểm tra nhiều ứng viên hơn dù số kết quả trả về không đổi.

Đây là chủ đề **dữ liệu lệch, cập nhật động và sự suy giảm hiệu quả của chỉ mục** (*skew, dynamic updates, and index degradation*). Bài học thuộc chương **Chỉ mục không gian** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ xem xét nguyên nhân suy giảm ở KD-tree, quadtree và R-tree; chọn chỉ số đo phù hợp; rồi áp dụng tái cân bằng, tái xây dựng, gom cập nhật và bảo trì metadata để giữ hiệu năng ổn định.

**Sau bài học, bạn có thể:**

1. Phân biệt lệch phân bố dữ liệu, lệch workload và suy giảm do cập nhật.
2. Giải thích vì sao KD-tree, quadtree và R-tree phản ứng khác nhau với dữ liệu lệch.
3. Nhận biết dấu hiệu cây mất cân bằng, vùng bao chồng lấn và metadata quá rộng.
4. Phân biệt suy giảm hiệu năng với lỗi tính đúng đắn.
5. Chọn chiến lược rebuild, partial rebuild, reinsertion hoặc compaction.
6. Thiết kế chỉ số theo dõi dựa trên node visits, candidate count, overlap và tombstone ratio.
7. Chọn cấu trúc hoặc chính sách cập nhật phù hợp với workload thực tế.

## 2. Ba loại lệch cần phân biệt

Từ "lệch" thường được dùng cho nhiều hiện tượng khác nhau. Trước khi sửa chỉ mục, cần xác định chính xác loại lệch.

### 2.1. Lệch phân bố không gian

Đây là trường hợp mật độ đối tượng khác nhau đáng kể giữa các vùng.

Ví dụ:

```text
Vùng A: 80.000 điểm trong một ô nhỏ
Vùng B: 15.000 điểm trải rộng trên diện tích lớn
Vùng C:  5.000 điểm nằm rải rác

Tổng: 100.000 điểm
```

Một phép chia không gian đều có thể tạo ra nhiều ô trống ở vùng thưa và một số ô rất đông ở vùng dày. Nếu cấu trúc chỉ mục chia theo số lượng điểm, hình học của các vùng và kích thước truy vấn cũng ảnh hưởng đến chất lượng phân hoạch.

### 2.2. Lệch theo thuộc tính hoặc hình dạng

Ngay cả khi số điểm gần đều, hình học dữ liệu vẫn có thể bất lợi:

- Tất cả điểm gần như nằm trên một đường thẳng.
- Dữ liệu có dạng dải rất dài và hẹp.
- Hình chữ nhật kéo dài theo một trục.
- Nhiều đối tượng có bounding box lớn và chồng lấn.
- Một chiều có rất ít giá trị phân biệt.

Với cây phân hoạch theo trục, dữ liệu tập trung trên một đường có thể khiến một số lần chia không tách được các điểm. Với R-tree, các bounding box lớn có thể chồng lên nhiều nhánh.

### 2.3. Lệch workload

Workload là tập truy vấn và cập nhật thực tế mà hệ thống nhận được. Workload cũng có thể lệch:

- 90% truy vấn tập trung ở một khu vực nhỏ.
- Truy vấn gần nhất thường bắt đầu từ trung tâm đô thị.
- Truy vấn hình chữ nhật rất rộng, gần như bao trùm toàn dữ liệu.
- Một số đối tượng được cập nhật liên tục, phần còn lại gần như bất biến.
- Truy vấn yêu cầu liệt kê nhiều kết quả thay vì chỉ đếm hoặc kiểm tra tồn tại.

Một chỉ mục có thể cân bằng theo số lượng nút nhưng vẫn không phù hợp với workload. Ví dụ, các vùng truy vấn thường xuyên có thể đi qua nhiều nhánh hoặc bị nhiều MBR chồng lấn.

### 2.4. Suy giảm do lịch sử cập nhật

Chỉ mục động có thể trở nên kém hiệu quả theo thời gian:

- Chèn điểm tuần tự làm cây lệch.
- Chèn đối tượng khiến bounding box của các nút ngày càng rộng.
- Xóa lười để lại tombstone hoặc entry không còn hoạt động.
- Di chuyển đối tượng được thực hiện như xóa và chèn nhưng thiếu bước co lại vùng bao.
- Tái phân hoạch không theo kịp phân bố mới.

Đây là sự khác biệt giữa một chỉ mục được xây tốt từ snapshot hiện tại và một chỉ mục đã trải qua hàng triệu thao tác thay đổi.

## 3. Suy giảm hiệu năng trông như thế nào?

Một chỉ mục có thể vẫn trả lời đúng nhưng phải làm nhiều công việc hơn.

Ví dụ, truy vấn hộp trả về 40 điểm:

| Chỉ số | Khi chỉ mục còn tốt | Sau thời gian cập nhật |
| --- | ---: | ---: |
| Nút được thăm | 120 | 4.800 |
| Ứng viên kiểm tra chính xác | 65 | 2.900 |
| Kết quả cuối | 40 | 40 |
| Thời gian p95 | 3 ms | 42 ms |

Số kết quả không đổi, nhưng chỉ mục phải mở rộng nhiều nhánh và kiểm tra nhiều đối tượng hơn.

### 3.1. Node visits

Node visits là số nút hoặc node page mà truy vấn phải đọc. Chỉ mục tốt thường loại được nhiều vùng không liên quan sớm.

Nếu node visits tăng mạnh trong khi số kết quả tương tự, khả năng cắt tỉa (*pruning*) đang suy giảm.

### 3.2. Candidate count

Candidate count là số đối tượng được chỉ mục đưa ra để kiểm tra hình học chính xác. Một đối tượng có MBR giao truy vấn chưa chắc hình học thật sự giao truy vấn.

Candidate count lớn nhưng kết quả thực nhỏ cho thấy bounding box quá rộng hoặc chồng lấn nhiều.

### 3.3. Selectivity

Selectivity mô tả tỷ lệ dữ liệu phù hợp với truy vấn. Có thể dùng:

\[
selectivity=\frac{\text{số kết quả}}{\text{tổng số đối tượng}}.
\]

Không nên so sánh node visits giữa hai truy vấn có selectivity rất khác nhau mà không chuẩn hóa. Một truy vấn bao phủ 50% bản đồ đương nhiên phải xử lý nhiều dữ liệu hơn truy vấn chỉ bao phủ 0,01%.

### 3.4. Latency không đủ để chẩn đoán

Thời gian truy vấn còn phụ thuộc cache, I/O, tải CPU, mạng và kích thước payload. Nên theo dõi latency cùng node visits, candidate count và số kết quả để biết vấn đề nằm ở cấu trúc chỉ mục hay môi trường thực thi.

## 4. Dữ liệu lệch ảnh hưởng đến KD-tree

KD-tree phân chia không gian theo từng trục. Mỗi nút thường chọn một tọa độ làm mặt phẳng chia, rồi đưa điểm về hai phía.

Ví dụ trong 2D:

- Tầng đầu chia theo trục x.
- Tầng tiếp theo chia theo trục y.
- Các tầng sau luân phiên trục hoặc chọn trục theo quy tắc khác.

### 4.1. Chia theo trung điểm miền có thể tạo nhánh rỗng

Giả sử miền x kéo dài từ 0 đến 1.000, nhưng 99% điểm nằm trong khoảng x từ 0 đến 10. Chia tại trung điểm 500 sẽ đưa gần như toàn bộ điểm về một phía.

Nếu tiếp tục chia theo trung điểm hình học, nhiều tầng có thể không tách được tập điểm theo số lượng. Cây vẫn có thể sâu hoặc có các vùng rất ít điểm đối lập với một vùng quá đông.

### 4.2. Chia theo median cân bằng số lượng

Một lựa chọn là chọn median theo tọa độ của các điểm trong nút. Cách này thường cân bằng số điểm giữa hai phía tốt hơn:

- Số điểm mỗi cây con gần nhau.
- Chiều cao cây xây theo median thường ở mức O(log n).
- Truy vấn có cơ hội thăm ít nút hơn so với cây bị lệch theo số lượng.

Tuy nhiên, cân bằng số lượng không bảo đảm chất lượng hình học tối ưu. Nếu nhiều điểm trùng cùng một tọa độ, median có thể cắt giữa một nhóm điểm đồng vị trí. Phải có quy tắc phá hòa hoặc lưu bucket tại lá.

Nếu chia nhóm điểm có cùng tọa độ bằng ID phụ để giữ số lượng hai phía cân bằng, cả hai phía vẫn có thể nằm trên cùng mặt phẳng hình học. Truy vấn có biên đi qua tọa độ chia phải thăm cả hai phía, trừ khi implementation lưu bucket hoặc có một quy tắc phân vùng hình học bảo đảm không bỏ sót điểm. Tie-break chỉ để xác định thứ tự lưu trữ; nó không tạo ra khoảng cách không gian giữa hai điểm đồng vị trí.

### 4.3. Cân bằng chiều cao chưa đủ

Một KD-tree có chiều cao O(log n) vẫn có thể truy vấn kém nếu:

- Các bounding region của nhiều nút giao với vùng truy vấn.
- Mặt phẳng chia tạo vùng chứa phần lớn truy vấn thường gặp.
- Dữ liệu tập trung sát ranh giới phân hoạch.
- Truy vấn rất rộng hoặc có hình dạng bất lợi.

Do đó, cần đánh giá cả chiều cao lẫn số nút thực tế phải thăm.

### 4.4. Chọn trục chia

Một số heuristic:

- Luân phiên trục x, y, z.
- Chọn trục có độ trải rộng lớn nhất trong nút.
- Chọn trục có phương sai lớn nhất.
- Chọn median trên trục đã chọn.

Chọn trục có độ trải rộng lớn thường tránh chia theo một chiều gần như không biến thiên. Tuy nhiên, phương sai và độ trải rộng nhạy với outlier; một điểm rất xa có thể làm trục đó được chọn liên tục.

## 5. Dữ liệu lệch ảnh hưởng đến quadtree

Quadtree chia mỗi ô thành bốn ô con. Với 2D, một ô được chia thành bốn phần theo hai trục.

### 5.1. Cụm dày tạo độ sâu lớn

Nếu nhiều điểm tập trung trong một vùng rất nhỏ, quadtree tiếp tục chia ô chứa cụm cho đến khi:

- Mỗi ô có không quá số điểm cho phép.
- Đạt độ sâu tối đa.
- Đạt kích thước ô tối thiểu.

Nếu không có giới hạn độ sâu và nhiều điểm trùng tọa độ, việc chia có thể tiếp tục mà không bao giờ tách được các điểm.

### 5.2. Điểm trùng tọa độ

Giả sử 10.000 bản ghi cùng tọa độ (x,y). Chia ô không thể tách chúng thành các vùng không gian khác nhau. Cấu trúc cần một chính sách:

- Lưu nhiều bản ghi trong cùng leaf bucket.
- Giới hạn độ sâu và cho phép leaf vượt capacity.
- Dùng ID để phân biệt bản ghi nhưng không giả vờ rằng tọa độ đã khác nhau.

Không nên chia vô hạn chỉ để thỏa capacity nếu dữ liệu không thể phân tách theo không gian.

### 5.3. Kích thước miền và độ phân giải

Quadtree thường bắt đầu từ một bounding square hoặc rectangle gốc. Nếu miền gốc quá rộng so với vùng dữ liệu thực, có thể có nhiều cấp chia không hữu ích. Nếu miền quá hẹp, khi có điểm mới ngoài miền, cây phải mở rộng gốc hoặc tái xây dựng.

Một miền cố định cũng cần xác định chính xác cách xử lý điểm nằm trên biên để tránh đưa một điểm vào hai ô hoặc làm mất điểm.

Một quy ước thường dùng là các ô con đóng ở cạnh trái/dưới và mở ở cạnh phải/trên; ô ngoài cùng có thể nhận cả biên phải/trên của miền gốc. Điều quan trọng là mọi điểm biên phải được gán vào đúng một ô theo cùng một quy tắc ở cả lúc chèn, truy vấn và rebuild.

## 6. Dữ liệu lệch ảnh hưởng đến R-tree

R-tree lưu các đối tượng hoặc MBR (*Minimum Bounding Rectangle*) trong các node. Mỗi node trong có MBR bao phủ các MBR con.

Truy vấn không gian kiểm tra MBR trước. Nếu MBR không giao truy vấn, có thể bỏ qua cả cây con. Nếu MBR giao truy vấn, hệ thống phải đi sâu hơn hoặc kiểm tra đối tượng.

### 6.1. MBR chồng lấn làm tăng số nhánh

Nếu MBR của nhiều node con chồng lấn, một truy vấn có thể giao với nhiều nhánh cùng lúc. Khi đó, R-tree phải thăm nhiều cây con dù số đối tượng thực sự giao truy vấn nhỏ.

Ví dụ:

```text
      +----------------------+
      |        MBR A         |
      |     +-----------+    |
      |     |   MBR B   |    |
      |  +--+-----------+--+ |
      |  |      MBR C      | |
      +--+-----------------+-+

Một truy vấn đi qua vùng chồng lấn có thể
phải mở rộng cả A, B và C.
```

### 6.2. Chèn theo thứ tự bất lợi

R-tree thường chọn node con có mức tăng diện tích MBR nhỏ nhất khi chèn đối tượng. Nếu dữ liệu đến theo một thứ tự không gian bất lợi, các MBR có thể ngày càng phình và chồng lấn.

Khi node đầy, chính sách split quyết định cách phân phối entry sang các node mới. Một split chỉ cân bằng số entry nhưng tạo MBR chồng lấn lớn có thể khiến truy vấn kém hơn.

### 6.3. Hình học kéo dài và MBR lớn

Đối tượng dài, mảnh hoặc có hình dạng phức tạp có thể có MBR lớn so với diện tích thật. Nhiều MBR lớn dễ giao với truy vấn hơn, làm tăng false positive.

Đối với hình học phức tạp, chỉ mục thường dùng MBR để lọc sơ bộ rồi kiểm tra giao nhau chính xác trên hình học thật.

### 6.4. R*-tree và các heuristic split

Các biến thể như R*-tree dùng thêm tiêu chí về margin, overlap và area để cải thiện chất lượng phân hoạch. Một số chính sách còn tái chèn một số entry khi overflow để giảm việc gom nhóm bất lợi.

Các heuristic này giảm nguy cơ suy giảm nhưng không loại bỏ hoàn toàn ảnh hưởng của dữ liệu lệch, workload thay đổi hoặc cập nhật kéo dài.

## 7. Cập nhật động làm chỉ mục suy giảm như thế nào?

Một chỉ mục được xây lại từ toàn bộ dữ liệu hiện tại có thể có cấu trúc khác đáng kể so với chỉ mục đã nhận các cập nhật theo thời gian.

### 7.1. Chèn tăng dần

Nếu cấu trúc chèn mỗi điểm vào một nhánh theo quyết định cục bộ, chuỗi điểm đến có quy luật có thể làm cây nghiêng về một phía.

Với KD-tree động đơn giản, chèn điểm tuần tự theo một dãy tọa độ có thể tạo các nhánh sâu. Với R-tree, chèn liên tục vào một khu vực có thể làm MBR ở các node tổ tiên phình lên và tăng overlap.

### 7.2. Xóa lười và tombstone

Một số hệ thống đánh dấu entry là đã xóa thay vì loại bỏ ngay khỏi node. Đây là tombstone.

Ưu điểm:

- Xóa nhanh.
- Ít phải tái cấu trúc cây ngay tại thời điểm xóa.
- Có thể hỗ trợ snapshot hoặc đồng bộ cập nhật.

Nhược điểm:

- Truy vấn vẫn có thể đọc node chứa entry đã chết.
- Leaf bucket có thể đầy bởi dữ liệu không còn hoạt động.
- Metadata số lượng và MBR có thể phản ánh dữ liệu cũ.

Tombstone cần được tính riêng trong thống kê và được loại bỏ trong một đợt compaction/rebuild.

### 7.3. MBR quá rộng sau khi xóa

Khi xóa đối tượng có tọa độ xa nhất trong một node, MBR của node có thể vẫn giữ biên cũ nếu hệ thống không tính lại.

Một MBR rộng hơn thực tế vẫn bảo toàn tính đúng đắn của truy vấn giao nhau: nó có thể tạo false positive, nhưng không làm mất đối tượng hợp lệ. Tuy nhiên, nó làm giảm khả năng pruning.

Ngược lại, nếu MBR nhỏ hơn vùng thật đang chứa đối tượng, truy vấn có thể bỏ qua một nhánh đáng lẽ phải được thăm. Đó là lỗi tính đúng đắn, không chỉ là vấn đề hiệu năng.

### 7.4. Di chuyển đối tượng

Di chuyển một đối tượng từ vị trí cũ sang vị trí mới thường tương đương:

1. Xóa hoặc đánh dấu xóa bản ghi cũ.
2. Chèn bản ghi mới.
3. Cập nhật các MBR, split hoặc merge liên quan.

Nếu chỉ sửa tọa độ tại chỗ mà không cập nhật đường đi và MBR của tổ tiên, đối tượng có thể nằm sai vùng của chỉ mục và bị bỏ sót khi truy vấn.

## 8. Đo mức suy giảm bằng chỉ số nào?

Không có một ngưỡng duy nhất đúng cho mọi loại chỉ mục. Nên lưu baseline sau khi bulk-load và so sánh theo thời gian.

| Chỉ số | Ý nghĩa | Dấu hiệu đáng chú ý |
| --- | --- | --- |
| Tree height | Độ sâu lớn nhất | Tăng nhanh so với log số nút |
| Leaf occupancy | Số entry trong leaf | Quá nhiều leaf gần rỗng hoặc quá tải |
| Node visits/query | Số node phải đọc | Tăng trong cùng nhóm query |
| Candidate/result ratio | Ứng viên chia kết quả | Tăng mạnh, nhiều false positive |
| MBR overlap | Mức giao giữa bounding boxes | Nhiều node cùng được mở rộng |
| MBR enlargement | Mức phình vùng bao | Bounding boxes lớn dần sau cập nhật |
| Tombstone ratio | Tỷ lệ entry đã xóa | Tăng và chiếm chỗ trong leaf |
| Update cost | Chi phí chèn/xóa | Split, reinsertion hoặc tái cân bằng tăng |
| Query p95/p99 | Độ trễ đuôi | Một số truy vấn chậm bất thường |

### 8.1. Đo theo nhóm truy vấn

Gom truy vấn theo:

- Kích thước vùng truy vấn.
- Khu vực địa lý.
- Loại truy vấn: range, intersection, nearest neighbor.
- Selectivity hoặc số kết quả.
- Nhóm đối tượng và kích thước hình học.

So sánh node visits và candidate count trong cùng nhóm sẽ giúp phát hiện suy giảm cấu trúc rõ hơn so với lấy trung bình tất cả truy vấn.

### 8.2. Candidate/result ratio

Nếu truy vấn trả về k đối tượng và kiểm tra c ứng viên, có thể theo dõi:

\[
candidateRatio=\frac{c}{\max(1,k)}.
\]

Khi k bằng 0, tỷ lệ này được định nghĩa theo quy ước vận hành riêng; nên theo dõi riêng số candidate của truy vấn không có kết quả. Tỷ lệ cao có thể do MBR rộng hoặc truy vấn cắt qua nhiều vùng chồng lấn.

### 8.3. Chuẩn hóa theo kích thước dữ liệu

Node visits tuyệt đối có thể tăng chỉ vì dữ liệu tăng. Hãy theo dõi thêm:

\[
visitsPerQuery=\frac{\text{node visits}}{\text{số truy vấn}}
\]

và so sánh với số đối tượng, số kết quả, selectivity và baseline cùng workload.

## 9. Tái xây dựng toàn bộ chỉ mục

**Rebuild** là tạo một chỉ mục mới từ tập đối tượng đang hoạt động, thường bằng bulk loading hoặc thuật toán xây dựng cân bằng.

Quy trình khái quát:

```text
1. Chụp snapshot dữ liệu đang hoạt động.
2. Xây chỉ mục mới từ snapshot.
3. Ghi nhận các cập nhật phát sinh trong lúc xây.
4. Áp dụng phần cập nhật còn thiếu vào chỉ mục mới.
5. Chuyển truy vấn sang chỉ mục mới một cách nhất quán.
6. Giải phóng chỉ mục cũ khi không còn reader sử dụng.
```

Rebuild giúp:

- Loại tombstone.
- Thu gọn MBR.
- Chọn lại split theo phân bố mới.
- Khôi phục cân bằng cây.
- Sắp xếp dữ liệu theo không gian để tăng locality.

### 9.1. Chi phí rebuild

Rebuild cần đọc toàn bộ N đối tượng và cấp phát cấu trúc mới. Thời gian phụ thuộc loại chỉ mục và thuật toán bulk-load:

- KD-tree median-based thường có chi phí khoảng O(N log N) với cách xây dựng hiệu quả; cách sắp xếp lại ở từng mức có thể lên O(N log² N).
- Quadtree thường phụ thuộc độ sâu, cách phân bucket và phân bố điểm.
- R-tree bulk loading thường sắp xếp hoặc nhóm đối tượng theo không gian; chi phí phụ thuộc thuật toán đóng gói và số trang.

Ngoài thời gian CPU, cần đủ bộ nhớ tạm để giữ chỉ mục cũ và mới cùng lúc, hoặc có kế hoạch chuyển đổi theo từng phần.

### 9.2. Rebuild không phải lúc nào cũng có lợi

Nếu chỉ mục vẫn có node visits thấp và truy vấn đáp ứng SLA, rebuild có thể tốn I/O và CPU không cần thiết. Chỉ nên rebuild khi số liệu cho thấy suy giảm đủ lớn hoặc có thay đổi workload đáng kể.

## 10. Rebuild một phần cây

Thay vì xây lại toàn bộ, có thể rebuild một cây con khi vùng đó mất cân bằng hoặc có nhiều tombstone.

Quy trình:

1. Chọn cây con bị suy giảm.
2. Thu thập các entry đang hoạt động trong cây con.
3. Xây lại cây con theo dữ liệu hiện tại.
4. Nối cây con mới vào cha.
5. Tính lại metadata của các tổ tiên đi lên gốc.

### 10.1. Khi nào partial rebuild phù hợp?

- Một khu vực có mật độ cập nhật cao.
- Một nhánh KD-tree có chiều cao bất thường.
- Một nhóm leaf của quadtree bị chia quá sâu.
- Một vùng R-tree có overlap cao.

### 10.2. Giới hạn

Nếu dữ liệu lệch trên toàn miền hoặc root bounding region đã lỗi thời, rebuild một nhánh có thể chỉ chuyển vấn đề sang vùng khác. Cần đánh giá cả nhánh được chọn và các nút tổ tiên.

## 11. Tái cân bằng và chính sách riêng theo cấu trúc

### 11.1. KD-tree

Các chiến lược:

- Rebuild subtree khi chiều cao hoặc node visits vượt ngưỡng.
- Chia theo median để cân bằng số điểm.
- Chọn trục theo độ trải rộng hoặc phương sai.
- Dùng bucket leaf để giữ nhóm điểm gần nhau hoặc trùng tọa độ.
- Tái xây dựng toàn cây khi nhiều nhánh cùng suy giảm.

Với KD-tree động, có thể dùng các biến thể có tái cân bằng định kỳ hoặc cấu trúc log-structured gồm nhiều cây tĩnh nhỏ. Cần chọn implementation có bảo đảm phù hợp; không nên mặc định một KD-tree chèn đơn giản tự duy trì O(log n).

### 11.2. Quadtree

Các chiến lược:

- Đặt capacity cho leaf.
- Đặt max depth và min cell size.
- Dùng bucket cho các điểm trùng tọa độ.
- Gộp bốn ô con khi tổng số entry giảm dưới ngưỡng.
- Mở rộng root theo quy tắc nhất quán khi có điểm ngoài miền.
- Rebuild nếu miền dữ liệu thay đổi quá nhiều.

Merge leaf giúp tránh cây giữ quá nhiều tầng rỗng sau khi xóa dữ liệu.

### 11.3. R-tree

Các chiến lược:

- Chọn child dựa trên mức tăng area/overlap.
- Chọn split có cân nhắc margin, area và overlap.
- Reinsert entry khi overflow nếu biến thể hỗ trợ.
- Condense tree sau xóa: loại node quá ít entry và chèn lại entry còn lại.
- Bulk-load lại khi MBR overlap hoặc candidate count tăng rõ.

R-tree có nhiều biến thể và chính sách split khác nhau. Không nên gán một công thức split duy nhất cho mọi implementation.

## 12. Compaction và tombstone cleanup

Nếu hệ thống dùng xóa lười, cần có tiến trình dọn dẹp:

1. Đếm entry đang hoạt động và tombstone trong mỗi leaf.
2. Chọn leaf có tỷ lệ tombstone cao.
3. Tạo leaf mới chỉ chứa entry còn hoạt động.
4. Tính lại bounding box từ các entry mới.
5. Thay leaf cũ và cập nhật metadata tổ tiên.

Một chính sách có thể đặt ngưỡng:

\[
deadRatio=\frac{deletedEntries}{totalEntries}.
\]

Khi deadRatio vượt ngưỡng, leaf được đưa vào hàng đợi compaction. Ngưỡng cần điều chỉnh theo kích thước node, tốc độ cập nhật và ngân sách I/O.

Nếu xóa vật lý ngay lập tức đã rẻ và không làm gián đoạn workload, không cần thêm tombstone chỉ để rồi phải dọn chúng.

## 13. Bộ đệm cập nhật và chỉ mục nền tĩnh

Một cách khác là giữ chỉ mục nền ít thay đổi và một vùng delta nhỏ cho các cập nhật mới:

```text
                 Query
                   |
          +--------+--------+
          |                 |
     Base index         Delta index
      (static)            (small)
          |                 |
          +--------+--------+
                   |
          merge / deduplicate
                   |
             final results
```

Quy trình:

1. Chỉ mục nền chứa snapshot lớn đã bulk-load.
2. Chèn mới vào delta index.
3. Xóa hoặc cập nhật được ghi vào change log/tombstone theo ID.
4. Truy vấn cả base và delta.
5. Loại kết quả đã bị xóa hoặc bị thay thế.
6. Khi delta đủ lớn, merge dữ liệu và xây lại base.

### 13.1. Ưu điểm

- Chỉ mục nền giữ được chất lượng của bulk loading.
- Cập nhật mới không cần tái cấu trúc toàn bộ ngay.
- Có thể gom nhiều cập nhật thành một lần compaction.

### 13.2. Nhược điểm

- Mỗi truy vấn phải hợp nhất nhiều nguồn.
- Cần xử lý trùng lặp và xóa nhất quán.
- Delta quá lớn sẽ làm truy vấn chậm.
- Cần cơ chế snapshot/version để tránh kết quả trộn giữa hai thời điểm dữ liệu.

Đây là một trade-off giữa chi phí cập nhật và chi phí truy vấn.

## 14. Chọn thời điểm rebuild

Không nên rebuild chỉ dựa vào một con số cố định không xét workload. Một chính sách tốt kết hợp nhiều tín hiệu:

- Chiều cao vượt mức dự kiến.
- Node visits/query tăng so với baseline.
- Candidate/result ratio tăng.
- MBR overlap tăng.
- Tombstone ratio vượt ngưỡng.
- p95/p99 latency vượt SLA.
- Số cập nhật kể từ lần rebuild trước đủ lớn.

### 14.1. Ngưỡng theo dõi minh họa

Các giá trị dưới đây chỉ là ví dụ để thiết kế dashboard, không phải ngưỡng chuẩn cho mọi hệ thống:

| Tín hiệu | Ví dụ điều kiện cảnh báo |
| --- | --- |
| KD-tree height | Lớn hơn 2,5 lần log2(N+1) |
| Tombstone ratio | Trên 25% trong nhiều leaf |
| Node visits | Cao hơn baseline 2 lần trong cùng nhóm query |
| Candidate/result | Tăng gấp 3 lần với selectivity tương đương |
| Query p95 | Vượt SLA liên tục trong một cửa sổ quan sát |

Nên yêu cầu tín hiệu tồn tại qua nhiều cửa sổ đo hoặc kết hợp ít nhất hai chỉ số để tránh rebuild do một đợt tải bất thường ngắn.

### 14.2. Pseudocode chính sách

```python
def should_rebuild(stats, baseline, limits):
    degraded_queries = (
        stats.node_visits_per_query
        > baseline.node_visits_per_query * limits.visits_factor
    )
    poor_candidates = (
        stats.candidate_ratio
        > baseline.candidate_ratio * limits.candidate_factor
    )
    too_many_dead = stats.tombstone_ratio > limits.max_tombstone_ratio
    too_slow = stats.query_p95_ms > limits.query_p95_ms

    # Chỉ là heuristic: kết hợp tín hiệu thay vì dựa vào một số đo.
    return (
        (degraded_queries and poor_candidates)
        or (too_many_dead and too_slow)
    )
```

Trong hệ thống thực, cần thêm thời gian duy trì ngưỡng, giới hạn tần suất rebuild và kiểm tra dung lượng tài nguyên trước khi bắt đầu.

## 15. Rebuild an toàn khi truy vấn vẫn đang chạy

Với dịch vụ trực tuyến, không thể tùy tiện dừng mọi truy vấn trong lúc xây lại chỉ mục.

Một cách phổ biến:

1. Ghi nhận version hoặc snapshot tại thời điểm T.
2. Xây index mới từ snapshot T.
3. Trong lúc xây, ghi mọi cập nhật mới vào log theo thứ tự.
4. Phát lại log lên index mới.
5. Chặn ngắn hoặc đồng bộ tại một điểm chuyển version.
6. Atomically đổi con trỏ active index sang index mới.
7. Chỉ giải phóng index cũ sau khi các truy vấn đang dùng nó kết thúc.

### 15.1. Bảo đảm không mất cập nhật

Nếu bỏ qua cập nhật phát sinh sau snapshot T, index mới có thể thiếu đối tượng vừa được chèn hoặc vẫn chứa đối tượng đã xóa. Do đó, log cập nhật và version là một phần của tính đúng đắn, không chỉ là chi tiết vận hành.

### 15.2. Hai bản chỉ mục cùng tồn tại

Trong thời gian rebuild, bộ nhớ có thể cần chứa:

- Index cũ phục vụ truy vấn.
- Snapshot hoặc dữ liệu đầu vào.
- Index mới đang xây.
- Delta log.

Phải ước lượng peak memory và I/O trước khi triển khai. Nếu không đủ tài nguyên, cân nhắc partial rebuild hoặc xây theo partition.

## 16. Chọn cấu trúc theo mức độ thay đổi

| Đặc điểm dữ liệu/workload | Lựa chọn nên cân nhắc |
| --- | --- |
| Tĩnh, phân bố ổn định, truy vấn điểm/range | KD-tree hoặc packed R-tree |
| Lưới miền cố định, phân bố nhiều mật độ | Quadtree có bucket và max depth |
| Hình chữ nhật/hình học có extent | R-tree hoặc R*-tree |
| Dữ liệu lớn, cập nhật theo lô | Static base + delta index + periodic rebuild |
| Chèn/xóa liên tục | Dynamic R-tree hoặc chỉ mục động có bảo trì được kiểm chứng |
| Điểm trùng tọa độ nhiều | Bucket theo tọa độ hoặc leaf overflow có giới hạn |
| Phân bố thay đổi mạnh theo thời gian | Rebuild định kỳ hoặc adaptive partitioning |

Không có cấu trúc nào luôn thắng. Cần đo trên dữ liệu và truy vấn đại diện, gồm cả trường hợp xấu.

## 17. Tính đúng đắn phải được giữ trong mọi chiến lược bảo trì

Tối ưu hiệu năng không được làm mất kết quả hợp lệ.

Các bất biến quan trọng:

1. Mỗi đối tượng đang hoạt động xuất hiện đúng số lần theo mô hình lưu trữ.
2. Mỗi đối tượng được gán vào vùng hoặc node phù hợp với quy tắc chỉ mục.
3. MBR của node phải bao phủ mọi đối tượng hoặc MBR con còn hoạt động.
4. Bounding region của KD-tree/quadtree phải nhất quán với quy tắc phân hoạch.
5. Tombstone không được trả về như đối tượng đang hoạt động.
6. Bản ghi cập nhật và xóa phải được áp dụng đúng version.
7. Sau split, merge, reinsertion hoặc rebuild, mọi con trỏ cha/con và metadata phải nhất quán.

### 17.1. MBR rộng và MBR thiếu

- MBR rộng hơn cần thiết: thường vẫn đúng nhưng tạo false positive và tốn thời gian.
- MBR nhỏ hơn vùng thật: có thể tạo false negative vì truy vấn bỏ qua nhánh chứa đối tượng.

Đây là ranh giới quan trọng giữa suy giảm hiệu năng và lỗi dữ liệu.

### 17.2. Kiểm tra sau rebuild

Có thể xác minh bằng:

- Đếm số đối tượng hoạt động trước và sau rebuild.
- So sánh checksum hoặc tập ID.
- Chạy truy vấn mẫu trên cả index cũ và mới.
- So sánh kết quả chính xác, không chỉ latency.
- Kiểm tra MBR bao phủ tất cả entry con.

Trong môi trường kiểm thử, có thể so sánh truy vấn chỉ mục với quét brute-force trên một tập dữ liệu nhỏ để phát hiện false negative.

## 18. Ví dụ thực tế: chỉ mục địa điểm của một thành phố

Giả sử dịch vụ lưu 500.000 địa điểm:

- 420.000 địa điểm nằm trong khu vực đô thị.
- 60.000 địa điểm nằm ở vùng ngoại ô.
- 20.000 địa điểm rải rác ở khu vực xa.

Ban đầu, hệ thống bulk-load một KD-tree theo median. Sau đó, ứng dụng liên tục thêm địa điểm mới vào khu vực đô thị và xóa các địa điểm đóng cửa.

Sau vài tháng:

- Một số leaf trong khu vực trung tâm có nhiều tombstone.
- Một số nhánh nhận phần lớn điểm mới.
- Truy vấn trong vùng trung tâm phải thăm nhiều leaf hơn.
- Mảng kết quả vẫn chỉ có vài chục địa điểm.

### 18.1. Chẩn đoán

Theo dõi riêng các truy vấn trong đô thị:

- Node visits tăng 2,8 lần so với baseline.
- Candidate count tăng 3,4 lần.
- Tombstone ratio tại các leaf trung tâm đạt 31%.
- p95 latency tăng dù số kết quả trung vị gần như không đổi.

Những tín hiệu này cho thấy index đã suy giảm do cập nhật, không phải chỉ vì tổng số địa điểm tăng.

### 18.2. Biện pháp

1. Compact các leaf có tombstone ratio cao.
2. Rebuild các subtree trung tâm có node visits bất thường.
3. Nếu nhiều vùng cùng suy giảm, bulk-load lại toàn KD-tree theo median.
4. Trong thời gian rebuild, ghi cập nhật mới vào delta log.
5. Sau khi chuyển index, tiếp tục đo node visits và candidate count theo vùng.

### 18.3. Đánh giá sau bảo trì

Không chỉ kiểm tra p95. Cần xác nhận:

- Số ID địa điểm hoạt động trước/sau giống nhau.
- Kết quả các truy vấn mẫu giống nhau.
- Node visits và candidate count trở về gần baseline.
- Không có truy vấn bị bỏ sót do bounding region sai.

## 19. Lỗi thường gặp

### Lỗi 1 — Cho rằng cây có chiều cao cân bằng thì truy vấn chắc chắn nhanh

Chiều cao chỉ là một phần. MBR overlap, bounding region và hình dạng truy vấn vẫn quyết định số node visits.

### Lỗi 2 — Chọn split theo median mà không xử lý tọa độ trùng

Median có thể nằm giữa một nhóm điểm đồng vị trí. Dùng tie-break bằng ID hoặc giữ bucket để tránh phân hoạch giả.

### Lỗi 3 — Chia quadtree vô hạn

Các điểm trùng tọa độ không thể tách bằng cách chia ô. Cần max depth, min cell size hoặc bucket overflow.

### Lỗi 4 — Chỉ cân bằng số entry trong R-tree

Hai node có số entry bằng nhau vẫn có thể có MBR chồng lấn rất lớn. Cần xem cả overlap, area và margin.

### Lỗi 5 — Xóa entry nhưng không thu nhỏ MBR

MBR cũ rộng hơn vẫn có thể đúng nhưng làm truy vấn mở rộng nhánh thừa. Lên kế hoạch recompute, condense hoặc rebuild.

### Lỗi 6 — Thu nhỏ MBR sai

Nếu MBR không bao phủ đủ đối tượng còn hoạt động, truy vấn có thể bỏ sót kết quả. Tính đúng đắn phải được ưu tiên.

### Lỗi 7 — Rebuild chỉ dựa vào latency

Latency bị ảnh hưởng bởi tải máy và I/O. Hãy kết hợp node visits, candidate count, selectivity và tombstone ratio.

### Lỗi 8 — Rebuild liên tục

Rebuild tiêu tốn tài nguyên. Dùng ngưỡng có hysteresis, thời gian duy trì và giới hạn tần suất.

### Lỗi 9 — Bỏ qua cập nhật trong lúc rebuild

Index mới có thể thiếu hoặc giữ thừa dữ liệu. Cần snapshot, change log và bước đồng bộ version.

### Lỗi 10 — Chọn cấu trúc chỉ theo benchmark dữ liệu đều

Benchmark phải có cụm dày, outlier, điểm trùng, đối tượng dài, cập nhật theo thời gian và truy vấn theo vùng thực tế.

## 20. Bài tập tự kiểm tra

**Bài 1 — Phân biệt lệch.** Nêu khác nhau giữa lệch phân bố không gian và lệch workload.

**Bài 2 — KD-tree.** Vì sao chia theo trung điểm miền có thể tạo một nhánh chứa gần như toàn bộ điểm?

**Bài 3 — Median.** Median giúp cải thiện điều gì và không bảo đảm điều gì?

**Bài 4 — Quadtree.** Điều gì xảy ra nếu nhiều điểm trùng tọa độ nhưng quadtree không có giới hạn độ sâu?

**Bài 5 — R-tree.** Vì sao MBR chồng lấn làm truy vấn phải thăm nhiều nhánh?

**Bài 6 — Xóa lười.** Tombstone làm tăng chi phí truy vấn theo những cách nào?

**Bài 7 — MBR.** Vì sao MBR rộng hơn vẫn có thể đúng, còn MBR nhỏ hơn vùng thật có thể làm sai kết quả?

**Bài 8 — Metrics.** Nêu ba chỉ số nên theo dõi ngoài latency.

**Bài 9 — Rebuild.** Vì sao cần change log khi xây index mới từ snapshot trong lúc dịch vụ vẫn nhận cập nhật?

**Bài 10 — Partial rebuild.** Khi nào rebuild một subtree có thể hiệu quả hơn rebuild toàn cây?

**Bài 11 — Base + delta.** Nêu hai lợi ích và hai chi phí của kiến trúc chỉ mục nền tĩnh kết hợp delta index.

**Bài 12 — Chọn cấu trúc.** Dữ liệu là tập hình chữ nhật có cập nhật thường xuyên. Vì sao R-tree động là ứng viên hợp lý hơn quadtree thuần?

### Gợi ý đáp án chọn lọc

- **Bài 1:** Lệch phân bố nói về mật độ/vị trí dữ liệu; lệch workload nói về nơi và loại truy vấn/cập nhật tập trung.
- **Bài 2:** Trung điểm hình học không nhất thiết chia đều số điểm; nếu dữ liệu tập trung một phía, hầu hết điểm đi cùng nhánh.
- **Bài 3:** Median cân bằng số điểm và thường kiểm soát chiều cao; nó không tự tối ưu overlap hoặc pruning cho mọi truy vấn.
- **Bài 4:** Cây có thể chia mãi mà không tách được các điểm; cần bucket hoặc giới hạn độ sâu.
- **Bài 5:** Một truy vấn giao nhiều MBR nên phải mở rộng nhiều cây con dù chỉ có ít đối tượng thực sự phù hợp.
- **Bài 6:** Truy vấn đọc entry đã chết, leaf bị chiếm chỗ và metadata có thể quá rộng.
- **Bài 7:** MBR rộng tạo false positive nhưng vẫn bao phủ đối tượng; MBR nhỏ có thể khiến nhánh chứa đối tượng bị loại nhầm.
- **Bài 8:** Node visits, candidate count, MBR overlap, tombstone ratio hoặc query p95/p99 theo nhóm.
- **Bài 9:** Để phát lại các insert/delete/update phát sinh sau snapshot, tránh mất hoặc hồi sinh dữ liệu.
- **Bài 10:** Khi suy giảm chỉ tập trung ở một vùng hoặc nhánh, các phần còn lại vẫn hoạt động tốt.
- **Bài 11:** Lợi ích: base giữ chất lượng bulk-load, cập nhật mới rẻ; chi phí: truy vấn phải hợp nhất nguồn và cần xử lý version/tombstone.
- **Bài 12:** R-tree tổ chức trực tiếp MBR của hình chữ nhật và hỗ trợ chèn/xóa/split; quadtree chia miền cố định theo ô và có thể tạo nhiều tầng ở vùng mật độ cao.

## 21. Ghi nhớ

Dữ liệu lệch, workload thay đổi và lịch sử cập nhật có thể làm chỉ mục không gian chậm dần dù vẫn trả kết quả đúng. KD-tree có thể mất cân bằng theo số điểm hoặc có pruning kém; quadtree có thể chia quá sâu ở cụm dày và không tách được điểm trùng; R-tree có thể tích lũy MBR rộng và overlap lớn. Hãy theo dõi node visits, candidate count, selectivity, overlap, tombstone ratio và latency theo nhóm truy vấn. Các biện pháp bảo trì gồm median rebuild, partial rebuild, leaf merge, tombstone compaction, reinsertion và kiến trúc base index kết hợp delta. Khi rebuild trực tuyến, phải đồng bộ mọi cập nhật phát sinh sau snapshot và giữ MBR bao phủ toàn bộ đối tượng đang hoạt động. Chọn thời điểm bảo trì từ số liệu thực tế, giữ tính đúng đắn trước khi tối ưu hiệu năng, và benchmark bằng dữ liệu lệch cùng workload đại diện.
