# Phối hợp nhiều cấu trúc và cộng chi phí cập nhật các chỉ mục

Một ứng dụng thường lưu cùng một dữ liệu theo nhiều cách để phục vụ các thao tác khác nhau. Một cấu trúc giữ bản ghi theo mã định danh, cấu trúc khác hỗ trợ tìm theo thứ tự, còn cấu trúc thứ ba gom các bản ghi theo nhãn hoặc danh mục. Mỗi cấu trúc phụ giúp một loại truy vấn nhanh hơn, nhưng khi dữ liệu thay đổi, mọi cấu trúc liên quan đều phải được cập nhật.

Vì vậy, chi phí của một thao tác logic thường là tổng chi phí của nhiều thao tác vật lý. Muốn phân tích đúng, cần xác định dữ liệu nào được thay đổi, chỉ mục nào bị ảnh hưởng, số lần cập nhật trên từng chỉ mục và chi phí của mỗi lần cập nhật.

## 1. Vì sao cần phối hợp nhiều cấu trúc?

Một cấu trúc dữ liệu thường tối ưu cho một kiểu truy cập nhất định:

- Bảng băm tra cứu bản ghi theo khóa nhanh theo kỳ vọng.
- Cây tìm kiếm cân bằng duy trì thứ tự và hỗ trợ tìm phần tử nhỏ nhất, lớn nhất hoặc theo khoảng.
- Danh sách liên kết cho phép chèn, xóa một nút đã biết vị trí trong O(1).
- Tập hợp hoặc danh sách kề gom các phần tử có quan hệ với nhau.
- Chỉ mục đảo ánh xạ một từ khóa hoặc thuộc tính sang tập bản ghi chứa thuộc tính đó.

Một hệ thống có thể phối hợp các cấu trúc này để đáp ứng nhiều loại truy vấn. Ví dụ, danh mục sản phẩm cần tìm sản phẩm theo mã, liệt kê theo giá và lọc theo nhãn. Ta có thể dùng:

1. Bảng băm **id → product** làm kho tra cứu chính.
2. Cây cân bằng chứa cặp **(price, id)** để duyệt sản phẩm theo giá.
3. Bảng ánh xạ **tag → set(id)** để tìm sản phẩm theo nhãn.

Ba cấu trúc cùng biểu diễn một tập sản phẩm nhưng phục vụ ba cách truy cập khác nhau. Chúng phải mô tả cùng một trạng thái logic. Nếu giá của một sản phẩm thay đổi mà cây theo giá chưa được cập nhật, truy vấn theo giá sẽ trả về kết quả sai dù kho chính đã chứa giá mới.

## 2. Mô hình kho chính và các chỉ mục phụ

Gọi D là kho dữ liệu chính và I₁, I₂, ..., Iᵣ là r chỉ mục phụ. Mỗi chỉ mục lưu một cách biểu diễn hoặc một quan hệ được suy ra từ D.

Một thao tác cập nhật bản ghi thường gồm các bước:

1. Tìm và đọc phiên bản cũ của bản ghi trong D.
2. Xác định các khóa hoặc quan hệ cũ cần xóa khỏi chỉ mục.
3. Xác định giá trị mới và các khóa hoặc quan hệ mới.
4. Cập nhật D.
5. Cập nhật mọi chỉ mục bị ảnh hưởng.
6. Hoàn tất thao tác khi kho chính và các chỉ mục nhất quán.

Không phải cập nhật nào cũng ảnh hưởng mọi chỉ mục. Nếu chỉ thay đổi phần mô tả không được lập chỉ mục, có thể chỉ cần sửa D. Nếu thay đổi giá, chỉ mục theo giá phải được cập nhật. Nếu thay đổi danh sách nhãn, chỉ mục đảo theo nhãn phải xóa các liên kết cũ và thêm liên kết mới.

Để phân tích, cần lập bản đồ từ trường dữ liệu đến các chỉ mục phụ thuộc vào trường đó. Bản đồ này giúp đếm chính xác số thao tác phát sinh từ một thay đổi.

## 3. Công thức cộng chi phí cập nhật

Giả sử thao tác logic U cập nhật kho chính và một số chỉ mục. Gọi:

- T_D là chi phí cập nhật kho chính.
- T_j là tổng chi phí cập nhật chỉ mục I_j.
- T_C là chi phí kiểm tra, điều phối hoặc duy trì tính nhất quán trong mô hình đang xét.

Nếu các bước được thực hiện tuần tự, tổng chi phí là:

\[
T_U = T_D + \sum_{j=1}^{r} T_j + T_C
\]

Chỉ mục không bị ảnh hưởng có T_j = 0 trong thao tác đó. Không được cộng chi phí của một chỉ mục nếu thao tác không cần sửa chỉ mục ấy.

Nếu có r chỉ mục và mỗi chỉ mục cần một số thao tác bị chặn, ta cộng chi phí của từng thao tác. Chẳng hạn, nếu kho chính cập nhật trong O(1) kỳ vọng và ba cây cân bằng đều cần xóa một khóa cũ rồi chèn một khóa mới, thì:

\[
T_U = O(1) + 3 \cdot (O(\log n) + O(\log n))
     = O(\log n)
\]

Hệ số 3 không làm thay đổi bậc tăng trưởng vì số chỉ mục cố định. Nhưng nếu số chỉ mục r là tham số đầu vào và tăng theo n, không thể bỏ r khỏi công thức. Khi mỗi chỉ mục cần O(log n), tổng có thể là O(r log n).

Cần phân biệt số chỉ mục với số mục ghi trong từng chỉ mục. Một bản ghi có thể mang d nhãn; cập nhật bản ghi có thể cần thêm hoặc xóa nhiều liên kết trong chỉ mục nhãn. Khi mỗi liên kết tốn O(log n), chi phí phần này là O(d log n), không chỉ O(log n).

## 4. Ví dụ: cập nhật sản phẩm trong ba chỉ mục

Xét kho sản phẩm có n bản ghi. Mỗi bản ghi gồm **id**, **price** và tập nhãn **tags**. Ta dùng:

- Bảng băm **byId**, ánh xạ id sang bản ghi.
- Cây cân bằng **byPrice**, lưu cặp (price, id) để xử lý giá trùng nhau và duyệt theo thứ tự.
- Bảng **byTag**, ánh xạ mỗi nhãn sang một tập id; giả sử mỗi tập id là cây cân bằng.

Giả sử cập nhật giá và tập nhãn của sản phẩm p. Gọi A = old.tags, B = newTags, s = |A| + |B| là tổng số nhãn cần so sánh và d = |A trừ B| + |B trừ A| là số liên kết thực sự cần thêm hoặc xóa. Nếu hai tập được lưu bằng bảng băm hoặc dạng đã sắp xếp, có thể xác định hai hiệu tập hợp trong O(s). Một cách triển khai là:

~~~text
updateProduct(id, newPrice, newTags):
    old = byId[id]
    removedTags = old.tags trừ newTags
    addedTags = newTags trừ old.tags

    xóa (old.price, id) khỏi byPrice
    với mỗi tag trong removedTags:
        xóa id khỏi byTag[tag]

    old.price = newPrice
    old.tags = newTags
    byId[id] = old

    chèn (newPrice, id) vào byPrice
    với mỗi tag trong addedTags:
        thêm id vào byTag[tag]
~~~

Đoạn giả mã trên chỉ xóa và thêm các nhãn khác biệt giữa hai tập, thay vì xóa rồi thêm lại tất cả nhãn không thay đổi.

Giả sử mỗi thao tác trên một tập id trong byTag dùng cây cân bằng. Chi phí các thành phần là:

| Thành phần | Số thao tác | Chi phí mỗi thao tác | Tổng |
|---|---:|---:|---:|
| Tra cứu bản ghi trong **byId** | 1 | O(1) kỳ vọng | O(1) kỳ vọng |
| Tính hiệu hai tập nhãn | 1 | O(s) kỳ vọng hoặc O(s) khi đã sắp xếp | O(s) |
| Xóa cặp giá cũ | 1 | O(log n) | O(log n) |
| Chèn cặp giá mới | 1 | O(log n) | O(log n) |
| Thêm hoặc xóa d liên kết nhãn | O(d) | O(log n) | O(d log n) |
| Ghi lại bản ghi trong **byId** | 1 | O(1) kỳ vọng | O(1) kỳ vọng |

Tổng chi phí kỳ vọng là:

\[
T_U(n,s,d) = O(1) + O(s) + O(\log n) + O(d\log n)
           = O(s + (d+1)\log n)
\]

Nếu tập nhãn cũ và mới đều có kích thước O(1), thì s = O(1), d = O(1), và cập nhật có chi phí O(log n) kỳ vọng. Nếu một bản ghi có thể chứa O(n) nhãn, bước so sánh tập có thể tốn O(n), còn việc sửa O(n) liên kết trong cây cân bằng có thể tốn O(n log n).

Kết luận này phụ thuộc vào cách cài đặt đã nêu: bảng băm có chi phí kỳ vọng O(1), còn các tập và cây theo giá là cây cân bằng có thao tác O(log n) trong trường hợp xấu nhất. Nếu thay một cấu trúc bằng danh sách tuyến tính, cận phải được tính lại.

## 5. Chỉ cập nhật phần thực sự thay đổi

Một thao tác có thể được tối ưu bằng cách so sánh giá trị cũ và mới, sau đó chỉ cập nhật các chỉ mục phụ thuộc vào trường đã đổi.

Ví dụ:

- Nếu chỉ tên hiển thị thay đổi và tên không được lập chỉ mục, chỉ cần cập nhật bản ghi chính.
- Nếu giá thay đổi, xóa khóa (oldPrice, id) và thêm (newPrice, id) vào chỉ mục giá.
- Nếu nhãn thay đổi, xóa các liên kết thuộc oldTags trừ newTags và thêm các liên kết thuộc newTags trừ oldTags.
- Nếu id thay đổi và id là khóa chính, cần cập nhật kho chính cùng mọi chỉ mục lưu id đó.

Với hai tập nhãn A và B, số liên kết cần sửa là:

\[
d = |A \setminus B| + |B \setminus A|
\]

Các nhãn thuộc giao A ∩ B được giữ nguyên nên không phát sinh thao tác xóa và thêm. Gọi s = |A| + |B|. Khi tập nhãn lớn nhưng chỉ thay đổi ít phần tử, cách tính theo hiệu tập hợp có thể giảm đáng kể số cập nhật chỉ mục: thay vì sửa O(s) liên kết, ta chỉ sửa d liên kết.

Tuy nhiên, việc tính hiệu hai tập cũng có chi phí O(s): nếu A và B là tập băm, có thể tạo hiệu trong O(|A| + |B|) kỳ vọng; nếu chúng đã được sắp xếp, có thể duyệt đồng thời trong O(|A| + |B|). Do đó tổng chi phí phần nhãn là O(s + d log n) với tập id cân bằng. Nếu yêu cầu cập nhật nhận trực tiếp hai danh sách nhãn cần thêm và xóa, không cần so sánh toàn bộ A và B, chi phí phần này có thể chỉ còn O(d log n).

## 6. Ví dụ: LRU cache kết hợp bảng băm và danh sách liên kết

LRU cache cần tìm một khóa nhanh, đồng thời đưa phần tử vừa được truy cập lên đầu danh sách và loại bỏ phần tử ít được dùng gần đây nhất khi cache đầy.

Một cấu trúc phù hợp kết hợp:

- Bảng băm **map[key] → node** để tìm nút theo khóa.
- Danh sách liên kết đôi để duy trì thứ tự sử dụng gần đây.

Một thao tác **get(key)** gồm tra cứu bảng băm và di chuyển nút đã biết vị trí lên đầu danh sách. Tra cứu có O(1) kỳ vọng; tháo nút và nối lại nút trong danh sách có O(1). Tổng là O(1) kỳ vọng.

Khi **put(key, value)** thêm khóa mới và cache đã đầy, thuật toán lấy nút cuối danh sách, xóa khóa tương ứng khỏi bảng băm và xóa nút khỏi danh sách. Mỗi thao tác trên danh sách là O(1), còn xóa trong bảng băm là O(1) kỳ vọng. Tổng chi phí của thao tác vẫn là O(1) kỳ vọng.

Ví dụ này cho thấy phối hợp nhiều cấu trúc có thể tạo ra thao tác mà một cấu trúc riêng lẻ khó hỗ trợ hiệu quả. Nhưng mỗi lần thay đổi trạng thái cache phải cập nhật cả bảng băm lẫn danh sách để duy trì quan hệ giữa khóa và nút.

## 7. Chi phí truy vấn khi có nhiều chỉ mục

Chỉ mục phụ thường được tạo để giảm chi phí truy vấn. Khi có nhiều chỉ mục, thuật toán có thể chọn một chỉ mục phù hợp hoặc kết hợp kết quả từ nhiều chỉ mục.

Giả sử cần tìm sản phẩm có nhãn "sale" và giá trong khoảng [L, R]. Ta có thể:

1. Dùng chỉ mục giá để lấy các id có giá trong khoảng.
2. Dùng chỉ mục nhãn để lấy các id có nhãn "sale".
3. Giao hai tập id để tạo kết quả.

Nếu hai danh sách id đã được sắp xếp, phép giao có thể thực hiện trong O(a+b), với a và b là độ dài hai danh sách. Nếu dùng tập băm, phép giao có thể kiểm tra các phần tử của tập nhỏ hơn trong tập lớn hơn với chi phí kỳ vọng phụ thuộc kích thước tập.

Chi phí truy vấn phải bao gồm cả việc lấy ứng viên từ chỉ mục và kết hợp kết quả. Một chỉ mục có thể giúp thu hẹp ứng viên nhưng không miễn phí; việc đọc một tập kết quả rất lớn vẫn tốn thời gian tỷ lệ với số phần tử phải duyệt hoặc trả về.

Khi nhiều chỉ mục cùng hỗ trợ một truy vấn, ta có thể lựa chọn đường truy vấn có chi phí ước lượng thấp hơn. Việc lựa chọn này là một phần của thuật toán truy vấn, còn chi phí duy trì các chỉ mục vẫn xuất hiện ở các thao tác ghi.

## 8. Chi phí bộ nhớ của cấu trúc kết hợp

Mỗi chỉ mục lưu thêm thông tin ngoài kho chính. Nếu kho chính chứa n bản ghi và mỗi chỉ mục lưu O(n) khóa hoặc tham chiếu, r chỉ mục có thể cần O(rn) bộ nhớ phụ.

Với chỉ mục đảo, một bản ghi có thể xuất hiện trong nhiều danh sách. Gọi M là tổng số liên kết giữa bản ghi và nhãn trên toàn bộ dữ liệu. Khi đó bộ nhớ chỉ mục nhãn thường là O(M), ngoài chi phí lưu các nút hoặc tập hợp.

Ví dụ, nếu mỗi bản ghi có tối đa c nhãn với c là hằng số, M = O(n), nên chỉ mục đảo cần O(n) bộ nhớ. Nếu số nhãn trung bình tăng theo n, M có thể lớn hơn n đáng kể.

Khi đánh giá thiết kế, cần cộng cả bộ nhớ kho chính, các chỉ mục, bản sao khóa, con trỏ liên kết và phần dung lượng dự phòng của cấu trúc động. Một truy vấn nhanh hơn có thể phải trả bằng bộ nhớ lớn hơn và chi phí cập nhật cao hơn.

## 9. Duy trì nhất quán khi cập nhật nhiều cấu trúc

Một thao tác cập nhật nhiều cấu trúc có thể thất bại giữa chừng. Ví dụ, kho chính đã đổi giá nhưng thao tác chèn vào cây giá gặp lỗi. Nếu tiếp tục cho phép truy vấn, hệ thống có thể trả về kết quả không nhất quán.

Một cách tiếp cận là coi cập nhật logic như một giao dịch:

- Kiểm tra dữ liệu mới và xác định mọi thay đổi trước khi ghi.
- Ghi lại thông tin cần thiết để có thể hoàn tác.
- Thực hiện các thay đổi trên kho chính và chỉ mục.
- Chỉ công bố trạng thái mới sau khi mọi thay đổi thành công.
- Nếu có bước thất bại, hoàn tác các bước đã thực hiện hoặc khôi phục từ bản ghi giao dịch.

Việc hoàn tác cũng có chi phí. Nếu một cập nhật đã thay đổi k chỉ mục và phải đảo ngược, có thể cần thực hiện lại k thao tác xóa hoặc chèn. Vì vậy, phân tích trường hợp thành công và trường hợp lỗi có thể cho hai cận khác nhau.

Trong mô hình thuật toán tuần tự cơ bản, có thể xem các bước cập nhật được thực hiện lần lượt và cộng chi phí. Hệ thống đồng thời còn có chi phí khóa, chờ, phiên bản và đồng bộ; những chi phí này cần được mô hình hóa riêng nếu bài toán yêu cầu phân tích chúng.

## 10. Cập nhật từng phần tử hay xây dựng lại chỉ mục theo lô?

Khi có nhiều thay đổi, có hai cách xử lý:

- Cập nhật từng bản ghi và sửa các chỉ mục bị ảnh hưởng.
- Tạo lại một chỉ mục từ tập dữ liệu sau khi đã cập nhật.

Giả sử cây chỉ mục chứa n khóa và có b bản ghi cần thay đổi. Nếu mỗi bản ghi yêu cầu xóa và chèn một khóa trong cây cân bằng, cập nhật từng phần tử có chi phí O(b log n).

Nếu xây dựng lại chỉ mục bằng cách sắp xếp n khóa, chi phí thường là O(n log n). Nếu dữ liệu đầu vào đã được sắp xếp hoặc có cấu trúc hỗ trợ xây dựng tuyến tính, cận có thể khác.

Với b nhỏ so với n, cập nhật từng phần tử thường có tổng chi phí thấp hơn. Khi b gần n, xây dựng lại có thể cạnh tranh hoặc thuận lợi hơn tùy cách tạo chỉ mục, bộ nhớ tạm và yêu cầu thời gian ngừng phục vụ truy vấn. Đây là bài toán so sánh hai biểu thức chi phí theo kích thước thực tế, không có một lựa chọn tối ưu cho mọi trường hợp.

## 11. Phân biệt trường hợp xấu nhất, kỳ vọng và khấu hao

Khi cộng chi phí nhiều cấu trúc, phải giữ nguyên cơ sở của từng cận:

- Cây cân bằng thường có cận O(log n) cho tìm, chèn và xóa trong trường hợp xấu nhất.
- Bảng băm thường có O(1) kỳ vọng cho thao tác cơ bản dưới mô hình băm phù hợp; trường hợp xấu nhất có thể là O(n).
- Mảng động có thể cần O(n) khi tăng dung lượng, nhưng chi phí thêm phần tử có thể là O(1) khấu hao trên một chuỗi thao tác.
- Danh sách liên kết có thao tác O(1) khi đã có tham chiếu đến nút; tìm nút theo khóa trong danh sách vẫn có thể tốn O(n).

Nếu một cập nhật thực hiện nhiều thao tác kỳ vọng, có thể cộng các kỳ vọng để thu được cận kỳ vọng cho tổng chi phí. Không được trình bày kết quả đó như cận trường hợp xấu nhất. Tương tự, một thao tác khấu hao O(1) không bảo đảm rằng mọi lần cập nhật riêng lẻ đều tốn O(1).

## 12. Quy trình phân tích một cấu trúc dữ liệu kết hợp

Khi đánh giá một thiết kế có kho chính và nhiều chỉ mục, hãy lần lượt thực hiện:

1. **Liệt kê cấu trúc:** kho chính, chỉ mục phụ và loại dữ liệu mỗi cấu trúc lưu.
2. **Nêu bất biến liên kết:** mỗi bản ghi phải xuất hiện ở đâu, khóa phụ được suy ra từ trường nào và quan hệ giữa các cấu trúc là gì.
3. **Xác định phạm vi thay đổi:** thao tác sửa trường nào, thêm hoặc xóa bản ghi nào.
4. **Lập danh sách cập nhật:** với từng chỉ mục, đếm số lần tìm, xóa, chèn hoặc cập nhật.
5. **Gắn chi phí:** dùng cận đúng của thao tác trên từng cấu trúc, gồm cả kỳ vọng hoặc khấu hao nếu có.
6. **Cộng chi phí:** cộng các bước tuần tự; giữ lại tham số như r chỉ mục, s nhãn cần so sánh hoặc d liên kết thay đổi khi chúng không phải hằng số.
7. **Tính bộ nhớ:** cộng dữ liệu chính, bản sao khóa, nút chỉ mục và số liên kết phụ.
8. **Xét trường hợp lỗi:** nếu cần bảo đảm nhất quán, tính thêm chi phí ghi nhận, hoàn tác hoặc khôi phục.
9. **Đánh giá truy vấn:** tính chi phí lấy ứng viên, kết hợp kết quả và xuất kết quả.
10. **Nêu giả định:** kích thước n, số chỉ mục r, số thuộc tính thay đổi d, loại cấu trúc và mô hình phân tích phải rõ ràng.

Có thể dùng bảng sau để tránh bỏ sót một thành phần:

| Thành phần | Số thao tác | Chi phí mỗi thao tác | Chi phí tổng |
|---|---:|---:|---:|
| Kho chính | 1 | O(1) kỳ vọng | O(1) kỳ vọng |
| Chỉ mục thứ tự | 2 | O(log n) | O(log n) |
| So sánh tập nhãn | 1 | O(s) | O(s) |
| Chỉ mục đảo | d | O(log n) | O(d log n) |
| **Cập nhật logic** |  |  | **O(s + (d+1) log n)** |

Bảng là một mô hình ví dụ; khi thay cấu trúc dữ liệu hoặc cách biểu diễn chỉ mục, phải thay chi phí từng hàng tương ứng.

## 13. Những lỗi phân tích thường gặp

- **Chỉ tính kho chính:** cập nhật bản ghi xong chưa có nghĩa thao tác hoàn tất nếu các chỉ mục phụ vẫn còn khóa cũ.
- **Lấy chi phí lớn nhất thay cho tổng:** khi các chỉ mục được cập nhật tuần tự, phải cộng chi phí từng chỉ mục.
- **Bỏ qua số liên kết thay đổi:** một bản ghi có thể có nhiều nhãn hoặc quan hệ; số cập nhật có thể phụ thuộc d.
- **Coi số chỉ mục luôn là hằng số:** nếu r tăng theo kích thước đầu vào, cần giữ r trong biểu thức.
- **Dùng sai bảo đảm của cấu trúc:** O(1) kỳ vọng của bảng băm không phải O(1) trường hợp xấu nhất.
- **Quên chi phí tìm vị trí:** thao tác xóa nút trong danh sách là O(1) khi đã có nút, nhưng tìm nút trước đó có thể tốn O(n).
- **Bỏ qua việc xác định phần thay đổi:** so sánh hai tập nhãn hoặc hai danh sách thuộc tính cũng có chi phí.
- **Không tính bộ nhớ phụ:** mỗi chỉ mục tăng dung lượng lưu trữ và có thể giữ nhiều tham chiếu đến cùng bản ghi.
- **Không xét cập nhật dở dang:** nếu một bước thất bại, cần xác định trạng thái và chi phí hoàn tác để giữ các cấu trúc nhất quán.

## 14. Ghi nhớ

Khi một thao tác logic cập nhật nhiều cấu trúc dữ liệu, tổng chi phí được hình thành từ kho chính, từng chỉ mục bị ảnh hưởng và phần việc điều phối cần thiết. Hãy đếm số thao tác thực tế trên mỗi cấu trúc, nhân với chi phí của thao tác tương ứng rồi cộng các bước tuần tự.

Giữ lại các tham số như số chỉ mục r, số nhãn s cần so sánh và số liên kết d thay đổi nếu chúng có thể tăng theo đầu vào. Đồng thời kiểm tra bất biến giữa các cấu trúc, bộ nhớ phụ và cơ sở của từng bảo đảm. Cách phân tích này cho biết một chỉ mục giúp truy vấn nhanh hơn phải trả bao nhiêu chi phí khi dữ liệu thay đổi.
