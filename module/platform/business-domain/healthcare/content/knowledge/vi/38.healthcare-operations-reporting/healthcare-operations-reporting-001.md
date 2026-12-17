# Định nghĩa lượt đặt lịch, lượt đến và lượt khám để tránh đếm lẫn

> **Trọng tâm bài học:** Phân biệt ba loại thẻ BK, AR và EN bằng đơn vị đếm riêng trước khi đối chiếu liên kết. **Nguyên tắc cốt lõi:** Mỗi tổng phải đi cùng tên đơn vị đếm, quy tắc chọn thẻ và khung quan sát; liên kết giữa hai loại thẻ không biến chúng thành cùng một đơn vị.

## Mục tiêu học tập

- Viết ba định nghĩa đếm độc lập, chỉ rõ lúc một thẻ được ghi nhận lần đầu.
- Phân biệt số thẻ với số lần thẻ được đọc lại hoặc đổi nhãn.
- Tính riêng từng tổng trong một khung mốc đã chốt, kể cả khi thẻ liên kết nằm ngoài khung.
- Đối chiếu quan hệ giữa các thẻ mà không suy diễn thành số người hoặc kết luận về hoạt động chuyên môn.
- Kiểm chứng ranh giới khung và ghi rõ phiên bản khi sửa dữ kiện của bộ thẻ.

## 1. Phạm vi: ba loại thẻ, ba đơn vị đếm

Trong bài thuộc chương **Báo cáo vận hành**, các tên gọi “lượt đặt lịch”, “lượt đến” và “lượt khám” được dùng làm nhãn cho ba loại **thẻ hành chính giả lập trong lớp học**. Bài chỉ luyện cách định nghĩa và đối chiếu số lượng thẻ. Không dùng số liệu của cơ sở thực, không chứa dữ liệu người bệnh và không mô tả hoạt động chuyên môn.

Mã như `BK-01`, `AR-01`, `EN-01` chỉ nhận diện thẻ trong một bộ bài hư cấu. Mã không đại diện cho người, hồ sơ hay thông tin sức khỏe. Các mốc `τ1 < τ2 < τ3 < τ4 < τ5` chỉ là thứ tự tương đối của bài tập, không quy đổi sang giờ, ngày hoặc thời lượng thực.

Mô hình này cố ý không chứa hồ sơ người bệnh, thẻ chỉ định hoặc thẻ kết quả. Không lấy số lượng của một trong các nhóm đó làm đại diện cho ba đơn vị đang học. Những nội dung về chi phí, quyền lợi, quyết định chuyên môn và đánh giá cơ sở không thuộc bài này.

## 2. Từ điển đếm của bộ thẻ lớp học

### 2.1. Định nghĩa trước khi nhìn tổng

| Tên dùng trong bài | Đơn vị thực sự được đếm | Mốc chọn vào khung | Khóa phân biệt thẻ | Những thứ không tự làm tăng tổng |
|---|---|---|---|---|
| Lượt đặt lịch | Một thẻ đặt lịch BK được tạo trong bộ bài | Mốc tạo BK lần đầu | Mã BK | Đọc lại thẻ, đổi nhãn, thêm ghi chú, đổi mốc dự kiến ghi trên thẻ |
| Lượt đến | Một thẻ đến AR được tạo trong bộ bài | Mốc tạo AR lần đầu | Mã AR | Đọc lại thẻ, bổ sung liên kết BK, đổi ghi chú |
| Lượt khám | Một thẻ lượt EN được tạo trong bộ bài, mang nhãn lớp học “lượt khám” | Mốc tạo EN lần đầu | Mã EN | Đọc lại thẻ, đổi nhãn, bổ sung liên kết AR |

Định nghĩa ở hàng cuối **chỉ xác nhận sự hiện diện của thẻ EN trong bộ bài**. Nó không chứng minh một hoạt động chuyên môn đã diễn ra hoặc hoàn tất. Tương tự, thẻ AR không phải dữ liệu quan sát một người thực đã đến cơ sở.

Các quy ước trên do bài học đặt ra để phép đếm có thể kiểm tra lại. Không xem chúng là chuẩn báo cáo chung cho mọi cơ sở hay mọi bộ dữ liệu.

### 2.2. Mã thẻ và mã liên kết trả lời hai câu hỏi khác nhau

- **Mã thẻ** trả lời: “Đây có phải thẻ đã đếm trước đó không?”
- **Mã liên kết** trả lời: “Bộ bài ghi thẻ này liên quan đến thẻ nào thuộc nhóm khác?”

Ví dụ, `EN-02` và `EN-03` là hai thẻ EN khác nhau dù cùng ghi liên kết đến `AR-02`. Đếm nhóm EN cho kết quả **2 thẻ EN**; đếm số mã AR khác nhau được hai thẻ ấy nhắc đến cho kết quả **1 mã AR**. Hai câu hỏi có hai đơn vị khác nhau.

Ngược lại, ba lần đọc cùng thẻ `BK-02` vẫn chỉ nhận diện **1 thẻ BK**. Số dòng ghi chép việc đọc thẻ không phải số thẻ.

### 2.3. Quy ước liên kết không phải điều kiện được đếm

Trong bộ thẻ minh họa:

- Một AR có thể ghi một mã BK hoặc ký hiệu `∅`.
- Một EN có thể ghi một mã AR.
- Nhiều EN có thể cùng ghi một mã AR.
- Không bắt buộc mọi BK đều được một AR nhắc đến trong khung đang xét.
- Không bắt buộc mọi AR đều được một EN nhắc đến trong khung đang xét.

`∅` có nghĩa là **đề bài đã quy định không gắn mã ở vị trí đó**. Ký hiệu `?`, nếu xuất hiện trong bài tập khác, có nghĩa là **chưa đủ thông tin để xác định liên kết**. Không đổi `?` thành `∅` để bảng trông đầy đủ.

Một thẻ có mã và mốc tạo hợp lệ vẫn được đếm trong nhóm của nó dù liên kết để `?`. Phần phân loại quan hệ phải giữ riêng mục “chưa xác định”. Không loại bỏ thẻ khỏi tổng chỉ vì chưa phân loại được quan hệ.

## 3. Chốt khung quan sát và câu hỏi báo cáo

### 3.1. Chọn mốc tạo, không chọn mốc sửa

Bài này xét khung:

```text
K = [τ2, τ5)
Lấy mốc τ2; không lấy mốc τ5.
Đếm theo mốc tạo lần đầu của từng loại thẻ.
```

Vì thế:

- Thẻ tạo tại `τ2` thuộc K.
- Thẻ tạo tại `τ4` thuộc K.
- Thẻ tạo tại `τ5` không thuộc K.
- Thẻ tạo tại `τ1` rồi được sửa nhãn tại `τ3` vẫn không phải thẻ được tạo trong K.

Dấu đóng, mở ở hai đầu khung giúp một thẻ nằm đúng ranh giới không bị đưa vào hai khung liền nhau.

### 3.2. Ba tổng tạo mới độc lập

Với cùng khung K:

```text
B(K) = số mã BK khác nhau có mốc tạo nằm trong K.
A(K) = số mã AR khác nhau có mốc tạo nằm trong K.
E(K) = số mã EN khác nhau có mốc tạo nằm trong K.
```

Không thay định nghĩa thành “số dòng có nhắc đến BK”, “số AR nối được BK trong K” hoặc “số EN chia theo AR” mà vẫn dùng tên tổng cũ. Đó là những câu hỏi khác.

Một dòng kết quả đủ nghĩa có dạng:

> Trong bộ thẻ minh họa phiên bản V1, khung [τ2, τ5), có 4 thẻ BK được tạo, 4 thẻ AR được tạo và 4 thẻ EN được tạo; mỗi nhóm loại lặp theo mã riêng.

Một dòng như “có 12 lượt” thiếu đơn vị và đã gộp ba nhóm khác bản chất. Nếu cần kiểm kê tổng số vật phẩm trong bộ bài, có thể nói “12 thẻ thuộc ba loại”, nhưng không đổi tên tổng đó thành một loại lượt duy nhất.

### 3.3. Tách tổng tạo mới khỏi trạng thái nhãn cuối khung

Giả sử một BK được tạo trong K rồi nhận nhãn “hủy” cũng trong K. Theo định nghĩa **đếm thẻ tạo mới**, nó vẫn đóng góp 1 vào B(K).

Nếu người đọc hỏi “Có bao nhiêu BK mang nhãn X tại mốc chốt?”, đó là bảng đếm theo nhãn tại mốc chốt, cần tên và quy tắc riêng. Không âm thầm trừ thẻ đổi nhãn khỏi B(K). Bài này không dùng nhãn trên thẻ để quyết định điều gì bên ngoài phép kiểm kê lớp học.

Cũng cần phân biệt:

| Trường hợp trong bộ thẻ | Cách xử lý trong phép đếm đã định nghĩa |
|---|---|
| Cùng mã BK được đọc lại | Đếm một thẻ BK |
| Cùng mã BK đổi ghi chú | Không tạo thêm thẻ BK |
| Hai mã BK khác nhau có cùng nội dung mô tả | Vẫn là hai thẻ trong bộ bài; chưa có căn cứ để tự gộp |
| Người soạn đề sửa một lỗi ghi chép về mốc tạo | Ghi nhận phiên bản bộ bài mới; tính lại theo dữ kiện đã sửa, không tạo thêm thẻ |

Chỉ từ nội dung giống nhau không thể kết luận hai mã là một thẻ. Cũng không được cố giữ hai bản sao cùng mã thành hai đơn vị để tăng tổng.

## 4. Sản phẩm mẫu / Ví dụ hoàn chỉnh: ba tổng bằng nhau nhưng tập thẻ khác nhau

### 4.1. Bộ thẻ V1

Mọi dữ kiện cần dùng đều có trong các bảng dưới đây. Khung K là `[τ2, τ5)`. Mốc dự kiến ghi trên BK, nếu có, không được dùng làm mốc đếm.

**Nhóm BK**

| Mã thẻ | Mốc tạo lần đầu | Ghi chú của bộ bài |
|---|---|---|
| BK-01 | τ1 | Đổi ghi chú tại τ2, mã thẻ giữ nguyên |
| BK-02 | τ2 | Được đọc lại hai lần tại τ3 |
| BK-03 | τ2 | Không có thay đổi |
| BK-04 | τ3 | Nhận nhãn “hủy” tại τ4 |
| BK-05 | τ4 | Không có thay đổi |
| BK-06 | τ5 | Nằm ở đầu khung kế tiếp |

**Nhóm AR**

| Mã thẻ | Mốc tạo lần đầu | Liên kết BK được bộ bài ghi rõ |
|---|---|---|
| AR-01 | τ2 | BK-01 |
| AR-02 | τ3 | BK-02 |
| AR-03 | τ4 | ∅ |
| AR-04 | τ4 | BK-05 |
| AR-05 | τ5 | BK-06 |

**Nhóm EN**

| Mã thẻ | Mốc tạo lần đầu | Liên kết AR được bộ bài ghi rõ |
|---|---|---|
| EN-01 | τ2 | AR-01 |
| EN-02 | τ3 | AR-02 |
| EN-03 | τ4 | AR-02 |
| EN-04 | τ4 | AR-03 |
| EN-05 | τ5 | AR-04 |

Các quan hệ trong bảng được dùng để phân nhóm thẻ sau khi tính tổng riêng. Không dùng chúng như một chuỗi mà thẻ phải đi qua mới được tính.

```mermaid
flowchart LR
    B1["BK-01: tạo ngoài K"] --- A1["AR-01: tạo trong K"]
    B2["BK-02: tạo trong K"] --- A2["AR-02: tạo trong K"]
    B5["BK-05: tạo trong K"] --- A4["AR-04: tạo trong K"]
    A1 --- E1["EN-01: tạo trong K"]
    A2 --- E2["EN-02: tạo trong K"]
    A2 --- E3["EN-03: tạo trong K"]
    A3["AR-03: tạo trong K; BK = ∅"] --- E4["EN-04: tạo trong K"]
    A4 --- E5["EN-05: tạo ngoài K"]
```

Sơ đồ chỉ thể hiện các liên kết có trong bảng, không phải sơ đồ thứ tự xử lý. BK-03 và BK-04 không được vẽ vì không có liên kết AR trong bộ thẻ V1; việc không vẽ không loại hai thẻ khỏi B(K).

### 4.2. Tính riêng ba tổng

| Tổng | Các mã được tính | Giá trị, có đơn vị |
|---|---|---|
| B(K) | BK-02, BK-03, BK-04, BK-05 | 4 thẻ BK |
| A(K) | AR-01, AR-02, AR-03, AR-04 | 4 thẻ AR |
| E(K) | EN-01, EN-02, EN-03, EN-04 | 4 thẻ EN |

Các điểm dễ đếm sai:

1. BK-01 sửa ghi chú tại τ2 nhưng mốc tạo là τ1, nên không vào B(K).
2. BK-02 được đọc lại nhưng vẫn chỉ có một mã, nên không tăng B(K).
3. BK-04 nhận nhãn “hủy” nhưng vẫn là thẻ được tạo trong K, nên không trừ khỏi B(K).
4. AR-01 nằm trong A(K) dù BK-01 ở ngoài K.
5. AR-03 nằm trong A(K) dù không gắn BK.
6. EN-02 và EN-03 đều vào E(K); cùng liên kết AR-02 không làm chúng thành một thẻ EN.
7. EN-05 không vào E(K) vì tạo tại τ5, dù AR-04 thuộc K.

### 4.3. Đối chiếu AR theo liên kết BK

Lấy **bốn thẻ AR trong K** làm tập gốc, rồi phân nhóm:

| Nhóm quan hệ | Mã AR | Số thẻ AR |
|---|---|---:|
| Gắn BK có mốc tạo trong K | AR-02, AR-04 | 2 |
| Gắn BK có mốc tạo ngoài K | AR-01 | 1 |
| Bộ bài quy định không gắn BK | AR-03 | 1 |
| Chưa xác định liên kết | Không có | 0 |
| **Tổng của tập gốc A(K)** | **Bốn mã AR khác nhau** | **4** |

Phép kiểm tra là `2 + 1 + 1 + 0 = 4 thẻ AR`. Mỗi AR chỉ thuộc một hàng theo quy ước bảng này.

Nếu chỉ nối AR với BK được tạo trong K rồi bỏ phần không nối được, người học chỉ còn 2 AR và làm mất 2 thẻ hợp lệ khỏi A(K). Lỗi nằm ở việc dùng bộ lọc BK thay cho định nghĩa AR.

### 4.4. Đối chiếu EN theo mã AR được nhắc đến

Trong bốn EN thuộc E(K):

| Mã AR được nhắc đến | Các EN trong K | Số thẻ EN |
|---|---|---:|
| AR-01 | EN-01 | 1 |
| AR-02 | EN-02, EN-03 | 2 |
| AR-03 | EN-04 | 1 |
| **Tổng** | **Bốn mã EN khác nhau** | **4** |

Bảng này có **3 mã AR được nhắc đến**, nhưng **4 thẻ EN**. Nếu chỉ đếm mã AR trong bảng, kết quả 3 không thể thay cho E(K).

Xét từ tập gốc A(K), ba thẻ AR-01, AR-02, AR-03 được ít nhất một EN trong K nhắc đến; AR-04 chưa được EN trong K nhắc đến. EN-05 nhắc đến AR-04 nhưng nằm ngoài K. Cách diễn đạt này chỉ mô tả liên kết của bộ thẻ tại khung chốt, không gán cho AR-04 bất kỳ kết luận nào khác.

### 4.5. Vì sao không dùng phép trừ để suy ra nhãn mới?

Ở V1, `B(K) = A(K) = E(K) = 4`, nhưng:

- B(K) chứa BK-03 và BK-04, không có AR nào trong K nhắc đến chúng.
- A(K) chứa AR-01 gắn với một BK ngoài K và AR-03 không gắn BK.
- Hai EN khác nhau cùng nhắc đến AR-02.
- EN nhắc đến AR-04 xuất hiện ở ngoài K.

Vì vậy, `B(K) − A(K) = 0` chỉ là hiệu hai số lượng thuộc hai loại thẻ. Nó không cho biết có bao nhiêu BK chưa được AR trong K nhắc đến. Muốn trả lời câu hỏi đó, phải lấy tập BK trong K và đối chiếu từng mã: BK-03, BK-04, tức **2 thẻ BK**.

Tương tự, `A(K) − E(K) = 0` không cho biết bao nhiêu AR trong K chưa được EN trong K nhắc đến. Đối chiếu từng mã cho kết quả **1 thẻ AR**, là AR-04. Đây là kết quả phân nhóm thẻ, không phải số đo về người hay chất lượng hoạt động.

### 4.6. Bản đếm hoàn chỉnh và tiêu chí chấp nhận

Trong tình huống lớp học, người lập bản đếm nhận bộ V1 ở mục 4.1, chốt khung K và giao bảng cho người kiểm lại. Sản phẩm bàn giao kết nối được dữ kiện, danh sách và số lượng như sau:

| Thành phần của bản đếm V1 | Giá trị bàn giao |
|---|---|
| Khung và mốc chọn | K = [τ2, τ5); chọn mốc tạo lần đầu của chính thẻ |
| BK tạo mới | BK-02, BK-03, BK-04, BK-05: **4 thẻ BK** |
| AR tạo mới | AR-01, AR-02, AR-03, AR-04: **4 thẻ AR** |
| EN tạo mới | EN-01, EN-02, EN-03, EN-04: **4 thẻ EN** |
| Phân nhóm AR theo BK | Trong K: 2; ngoài K: 1; không gắn: 1; chưa xác định: 0. Tất cả đều là số thẻ AR |
| EN theo AR được nhắc | AR-01: 1 EN; AR-02: 2 EN; AR-03: 1 EN |
| Đối chiếu riêng | BK trong K chưa được AR trong K nhắc: BK-03, BK-04; AR trong K chưa được EN trong K nhắc: AR-04 |
| Giới hạn | Chỉ mô tả bộ thẻ V1; không gán nhãn hoặc ý nghĩa bên ngoài bài tập |

Ba lựa chọn thiết kế giúp người khác tái lập bản đếm:

1. **Đếm từng loại trước, đối chiếu sau:** giữ được AR-01 và AR-03 trong tổng dù liên kết BK không cùng khung hoặc là `∅`. Cách này tránh biến câu hỏi về AR thành câu hỏi về một cặp BK–AR.
2. **Giao cả danh sách lẫn tổng:** người kiểm lại phát hiện được việc đọc BK-02 nhiều lần hoặc bỏ BK-04 do đổi nhãn. Hai tổng bằng nhau chưa đủ chứng minh hai danh sách có cùng quan hệ.
3. **Khóa khung và phiên bản trong tên bản đếm:** EN-05 ở đầu phải bị loại nhất quán; bản sửa V2 ở mục 5.2 phải có bảng riêng. Như vậy không trộn số của một bản với danh sách của bản khác.

| Mã | Given / Dữ kiện đã cho | When / Thao tác trên bộ thẻ | Then / Điều kiện đạt |
|---|---|---|---|
| AC1 | Bộ V1, K = [τ2, τ5) | Lập ba danh sách mã theo mốc tạo | Nhận đúng ba danh sách ở trên, mỗi danh sách 4 mã khác nhau |
| AC2 | BK-02 được đọc lại; BK-04 đổi nhãn | Kiểm lại tổng tạo mới | B(K) vẫn là 4 BK; không thêm lần đọc, không trừ thẻ đổi nhãn |
| AC3 | AR-01 gắn BK ngoài K; AR-03 gắn `∅` | Phân nhóm bốn AR trong K | Nhận 2, 1, 1, 0 AR ở bốn nhóm; cộng lại bằng 4 AR |
| AC4 | EN-05 tạo đúng τ5 | Đối chiếu EN trong K với AR-04 | Không tính EN-05; ghi AR-04 chưa được EN trong K nhắc đến |

**Nhánh ngoại lệ:** nếu bản đề phát sinh hai mốc tạo mâu thuẫn cho cùng mã, không chọn tùy ý để đạt các tổng mẫu. Đánh dấu trường cần làm rõ và giữ tổng liên quan ở trạng thái chưa chốt theo mục 5.3. Nếu chỉ thiếu liên kết, giữ thẻ có mã và mốc hợp lệ trong tổng riêng, đồng thời ghi nhóm quan hệ chưa xác định.

## 5. Giữ đúng đơn vị khi chia khung và sửa dữ kiện

### 5.1. Kiểm tra ranh giới bằng hai khung không chồng nhau

Chia K thành:

```text
K1 = [τ2, τ4)
K2 = [τ4, τ5)
K1 và K2 không chồng nhau; ghép lại đúng K.
```

| Nhóm | K1 | K2 | Cộng hai khung | Tổng K |
|---|---:|---:|---:|---:|
| Thẻ BK tạo mới | 3 | 1 | 4 | 4 |
| Thẻ AR tạo mới | 2 | 2 | 4 | 4 |
| Thẻ EN tạo mới | 2 | 2 | 4 | 4 |

Thẻ tạo tại τ4 chỉ vào K2. Phép cộng theo từng loại kiểm tra được vì mỗi thẻ có đúng một mốc tạo, các khung không giao nhau và cùng dùng phiên bản V1.

Không cộng số “thẻ đang mang nhãn X ở cuối K1” với số “thẻ đang mang nhãn X ở cuối K2” để gọi là số thẻ tạo trong K. Một thẻ có thể mang cùng nhãn ở cả hai mốc chốt và bị lặp. Đó là khác biệt giữa kiểm kê tại mốc và đếm thẻ tạo mới trong khung.

### 5.2. Sửa dữ kiện cần giữ phiên bản báo cáo

Giả sử người soạn đề thông báo bản V1 ghi nhầm mốc tạo AR-04. Trong **bản V2 độc lập**, mốc đúng của AR-04 là τ5, không phải τ4. Các dữ kiện khác giữ nguyên.

| Phiên bản | B(K) | A(K) | E(K) | Căn cứ thay đổi |
|---|---:|---:|---:|---|
| V1 | 4 BK | 4 AR | 4 EN | Dữ kiện ban đầu |
| V2 | 4 BK | 3 AR | 4 EN | AR-04 chuyển ra ngoài K do sửa mốc tạo |

Bản sửa không tạo thêm AR mới. Nó thay đổi việc AR-04 có thuộc khung hay không. E(K) không tự giảm theo A(K), vì mốc tạo từng EN không đổi và EN-05 vốn đã nằm ngoài K.

Không cộng V1 với V2. Khi giao bài đối chiếu, luôn ghi đang dùng bản nào; không lấy tổng V2 nhưng giữ danh sách mã của V1. Phần ví dụ ở mục 4 và bảng chia khung ở mục 5.1 đều dùng V1.

### 5.3. Khi dữ kiện chưa đủ để chốt

Nếu cùng một mã AR có hai mốc tạo mâu thuẫn, một trong K và một ngoài K, người học chưa có căn cứ chọn. Ghi riêng:

- Các mã đã xác định chắc chắn thuộc K.
- Mã có dữ kiện mâu thuẫn và trường cần làm rõ.
- Tổng chưa thể chốt theo quy ước đã công bố.

Không chọn mốc thuận tiện, không tạo hai AR từ một mã và không xóa mâu thuẫn khỏi bảng. Trường hợp này khác với thiếu liên kết BK: thiếu mốc tạo có thể ngăn việc xác định thẻ thuộc khung; thiếu liên kết chỉ ngăn phân loại quan hệ, nếu mã và mốc tạo của thẻ đã rõ.

## 6. Giao bản đếm sao cho người khác kiểm tra lại được

Đây là mẫu bàn giao bài tập, không phải mẫu vận hành của một tổ chức thực:

| Nội dung cần ghi | Ví dụ cho bộ thẻ V1 |
|---|---|
| Tên bộ thẻ và phiên bản | Bộ thẻ minh họa, V1 |
| Khung | [τ2, τ5), lấy đầu trái, không lấy đầu phải |
| Ba đơn vị | Mã BK, mã AR, mã EN khác nhau; không đếm người |
| Mốc chọn | Mốc tạo lần đầu của chính loại thẻ |
| Xử lý đọc lại và đổi nhãn | Không tạo thêm đơn vị; không đổi tổng tạo mới |
| Tổng và danh sách căn cứ | 4 BK, 4 AR, 4 EN; danh sách ở mục 4.2 |
| Quy ước liên kết | `∅` là không gắn theo đề; `?` là chưa xác định |
| Phần chưa xác định | Không có trong V1 |
| Giới hạn sử dụng | Chỉ kiểm chứng phép đếm của bộ thẻ lớp học |

Trong lớp, có thể tách ba vai trò bài tập: người lập bảng đếm, người kiểm lại danh sách mã và người nhận bảng tổng. Người nhận bảng tổng chỉ cần các số kèm định nghĩa; người kiểm lại cần đúng bộ thẻ giả lập đang xét. Đây là cách giới hạn tài liệu trao đổi trong bài tập, không mô tả quyền truy cập hồ sơ hay hệ thống thực.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân | Hệ quả trong bản đếm | Cách sửa cụ thể |
|---|---|---|---|
| Báo “4 lượt” không có tên loại | Bỏ đơn vị khi trình bày | Người nhận không biết đang kiểm lại BK, AR hay EN | Thay bằng “4 thẻ BK tạo trong K, bản V1”, hoặc tên nhóm đúng câu hỏi |
| Đếm một lần cho mỗi lần đọc BK-02 | Lẫn lần quan sát với thẻ | Tổng tăng dù không có mã BK mới | Liệt kê mã BK khác nhau trước khi cộng; mọi lần đọc BK-02 chỉ đóng góp 1 BK |
| Loại AR-01 vì BK-01 nằm ngoài K | Dùng mốc của loại thẻ khác | A(K) mất một AR hợp lệ | Chọn AR theo mốc tạo AR trước; giữ AR-01 và phân vào nhóm gắn BK ngoài K |
| Loại AR-03 vì liên kết là `∅` | Thêm điều kiện ngoài định nghĩa A(K) | Tổng AR bị giảm, phần phân nhóm không còn đúng tập gốc | Giữ AR-03 trong A(K), ghi “không gắn theo đề”; liên kết `?` phải có nhóm khác |
| Đếm EN qua số mã AR được nhắc | Đổi đơn vị EN thành AR | V1 bị báo 3 EN thay vì 4 EN | Đếm mã EN để có 4 EN; nếu cần, báo riêng 3 mã AR được nhắc đến |
| Trừ BK-04 vì nhãn cuối là “hủy” | Lẫn đếm tạo mới với đếm theo nhãn | B(K) bị giảm sai từ 4 xuống 3 BK | Giữ B(K) = 4 BK; đặt tên và dữ kiện riêng cho câu hỏi về nhãn tại mốc chốt |
| Gọi mọi BK chưa được AR nhắc đến là một trạng thái ngoài bộ thẻ | Gán ý nghĩa không có trong dữ kiện | Bản đếm bị diễn giải thành kết luận không thể kiểm chứng | Chỉ nói “chưa có AR trong khung nhắc đến mã BK này”; gặp liên kết `?` phải nêu phần chưa rõ |
| Ghép tổng V2 với danh sách V1 | Không chốt phiên bản chung | Danh sách 4 AR không khớp tổng 3 AR | Chốt V2, bỏ AR-04 khỏi danh sách thuộc K rồi tính lại các bảng liên quan của riêng V2 |

## Bài thực hành

### Bài 1. Kiểm kê mã và ranh giới

Bộ **Y** độc lập có `η1 < η2 < η3 < η4`, khung `J = [η2, η4)`. Chỉ có các thẻ dưới đây; mốc sửa hoặc đọc lại không phải mốc tạo.

| Loại | Mã | Mốc tạo | Liên kết / ghi chú |
|---|---|---|---|
| BK | Y-B1 | η1 | Đổi ghi chú tại η2 |
| BK | Y-B2 | η2 | Đọc lại tại η3 |
| BK | Y-B3 | η4 | Không có thay đổi |
| AR | Y-A1 | η2 | ∅ |
| AR | Y-A2 | η3 | Y-B1 |
| EN | Y-E1 | η3 | Y-A1 |
| EN | Y-E2 | η4 | Y-A2 |

**Đầu ra:** liệt kê mã và tính ba tổng trong J. Chia J thành `[η2, η3)` và `[η3, η4)`, ghi bảng đếm theo từng loại để kiểm tra ranh giới; giải thích cách xử lý Y-B1, Y-B2 và Y-E2.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

B(J) = **1 BK**: Y-B2; A(J) = **2 AR**: Y-A1, Y-A2; E(J) = **1 EN**: Y-E1. Y-B1 chỉ sửa trong J nên không được tính vào tổng tạo mới. Y-B2 đọc lại vẫn chỉ là một mã; Y-E2 ở đầu phải η4 nên bị loại.

| Loại thẻ | [η2, η3) | [η3, η4) | Tổng J |
|---|---:|---:|---:|
| BK | 1 | 0 | 1 |
| AR | 1 | 1 | 2 |
| EN | 0 | 1 | 1 |

Mỗi phép cộng chỉ cộng trong cùng một loại thẻ. Thẻ ở η3 chỉ vào khung thứ hai, nên không bị tính lặp.

</details>

### Bài 2. Đối chiếu liên kết chưa xác định

Bài tập này dùng bộ thẻ **X**, không cộng với bộ V1 hoặc V2. Khung `H = [σ2, σ4)`, với `σ1 < σ2 < σ3 < σ4` là các mốc tương đối khác của bộ X.

| Loại | Mã | Mốc tạo lần đầu | Liên kết | Ghi chú |
|---|---|---|---|---|
| BK | X-B1 | σ1 | Không áp dụng | Đổi ghi chú tại σ2 |
| BK | X-B2 | σ2 | Không áp dụng | Được đọc lại tại σ3 |
| BK | X-B3 | σ3 | Không áp dụng | Nhận nhãn “hủy” tại σ3 |
| BK | X-B4 | σ4 | Không áp dụng | Không có |
| AR | X-A1 | σ2 | X-B1 | Không có |
| AR | X-A2 | σ3 | X-B2 | Không có |
| AR | X-A3 | σ3 | ? | Đề chưa xác định mã BK liên kết |
| EN | X-E1 | σ2 | X-A1 | Không có |
| EN | X-E2 | σ3 | X-A2 | Không có |
| EN | X-E3 | σ3 | X-A2 | Mã EN riêng biệt |
| EN | X-E4 | σ4 | X-A3 | Không có |

**Yêu cầu**

1. Liệt kê mã và tính riêng B(H), A(H), E(H).
2. Phân nhóm các AR trong H theo BK trong H, BK ngoài H, không gắn theo đề và chưa xác định. Đảm bảo các nhóm cộng lại đúng A(H).
3. Có bao nhiêu mã AR trong H được ít nhất một EN trong H nhắc đến? Có bao nhiêu AR trong H chưa được EN trong H nhắc đến?
4. Vì sao không được dùng `B(H) − A(H)` để đếm BK chưa được AR trong H nhắc đến?
5. Nếu đổi nhãn X-B3 thêm một lần nhưng không đổi mã hoặc mốc tạo, B(H) có thay đổi không?

<details>
<summary>Đáp án gợi ý Bài 2: đối chiếu bộ X</summary>

1. B(H) = **2 thẻ BK**, gồm X-B2, X-B3. A(H) = **3 thẻ AR**, gồm X-A1, X-A2, X-A3. E(H) = **3 thẻ EN**, gồm X-E1, X-E2, X-E3. X-B1 ở ngoài H; X-B4 và X-E4 tại σ4 không thuộc H. Đọc lại X-B2 không tạo thẻ mới; đổi nhãn X-B3 không xóa sự kiện tạo thẻ.
2. AR gắn BK trong H: **1**, là X-A2. AR gắn BK ngoài H: **1**, là X-A1. AR không gắn theo đề: **0**. AR chưa xác định liên kết: **1**, là X-A3. Tổng `1 + 1 + 0 + 1 = 3 AR`. Không chuyển X-A3 sang nhóm không gắn.
3. Có **2 mã AR**, X-A1 và X-A2, được EN trong H nhắc đến; có **1 AR**, X-A3, chưa được EN trong H nhắc đến. X-E4 nằm ngoài H. Ba EN trong H không có nghĩa là ba mã AR được nhắc đến.
4. Hiệu `2 − 3 = −1` không phải số thẻ BK chưa được nhắc đến. Phải đối chiếu tập BK trong H: X-B2 được X-A2 nhắc đến; X-B3 chưa có liên kết AR xác định nào trong bộ X nhắc đến. X-A3 có liên kết `?`, nên chỉ chốt được **X-B3 chưa có liên kết AR đã biết**; chưa đủ dữ kiện để khẳng định X-B3 không được bất kỳ AR trong H nào liên kết. Cần làm rõ mã BK của X-A3 nếu muốn chốt câu hỏi đó. Sự chưa rõ này không làm thay đổi B(H) hoặc A(H).
5. **Không.** B(H) vẫn là 2 thẻ BK vì mã và mốc tạo không đổi. Nếu hỏi số thẻ mang một nhãn tại mốc chốt, phải đặt một câu hỏi khác và cung cấp dữ kiện nhãn đầy đủ.

</details>

### Bài 3. Phân biệt thiếu liên kết với mâu thuẫn mốc tạo

Bộ **Z1** độc lập có `ζ1 < ζ2 < ζ3 < ζ4`, khung `L = [ζ2, ζ4)`. Z-B1 tạo tại ζ2. Z-A1 tạo tại ζ3, liên kết BK là `?`. Cùng mã Z-A2 có hai ghi chép mâu thuẫn: tạo tại ζ3 và tạo tại ζ4; cả hai cùng ghi liên kết Z-B1. Z-E1 tạo tại ζ3, liên kết Z-A1. Không có thẻ khác.

**Đầu ra:** ghi ba tổng có thể chốt hoặc chưa thể chốt, kèm danh sách chắc chắn và trường cần làm rõ. Sau đó lập bản **Z2 riêng**, trong đó người soạn xác nhận mốc đúng của Z-A2 là ζ4, các dữ kiện khác giữ nguyên. Ghi lại ba tổng và phân nhóm AR theo liên kết BK của Z2; không tự đổi `?` thành `∅`.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

- **Z1:** B(L) chốt được **1 BK**: Z-B1; E(L) chốt được **1 EN**: Z-E1. A(L) **chưa chốt**: chắc chắn có Z-A1, còn Z-A2 chưa xác định thuộc L hay không. Cần làm rõ mốc tạo Z-A2, không đếm hai ghi chép thành hai AR. Liên kết `?` của Z-A1 không ngăn việc xác định Z-A1 thuộc L.
- **Z2:** B(L) = **1 BK**: Z-B1; A(L) = **1 AR**: Z-A1; E(L) = **1 EN**: Z-E1. Z-A2 tại ζ4 nằm ngoài L. Phân nhóm tập AR của Z2: BK trong L = 0 AR; BK ngoài L = 0 AR; không gắn = 0 AR; chưa xác định = 1 AR. Tổng bốn nhóm bằng **1 AR**. Không có dữ kiện để gán Z-A1 vào nhóm không gắn hoặc gắn Z-B1.

Z2 giải quyết mâu thuẫn mốc của Z-A2, không giải quyết liên kết của Z-A1. Không cộng số của Z1 với Z2.

</details>

### Bài 4. Thiết kế bản đếm có thể kiểm lại

Bộ **W1** độc lập có `ω1 < ω2 < ω3 < ω4 < ω5`, khung `Q = [ω2, ω5)`. Chỉ có: W-B1 tạo tại ω2; W-B2 tại ω4; W-A1 tại ω3 liên kết W-B1; W-A2 tại ω4 liên kết `∅`; W-E1 tại ω3 liên kết W-A1; W-E2 tại ω4 cũng liên kết W-A1. Bộ **W2 riêng** chỉ sửa mốc tạo W-E2 thành ω5.

**Đầu ra:** soạn bản đếm ghi phiên bản, khung, mốc chọn, ba tổng và danh sách mã cho W1 và W2. Với mỗi bản, ghi AR trong Q chưa được EN trong Q nhắc đến; viết ba tiêu chí Given–When–Then để bắt lỗi đếm qua mã liên kết, lấy đầu phải và suy ra số AR chưa được nhắc bằng phép trừ. Mọi kết luận chỉ áp dụng cho bộ thẻ.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

Hai bản đều chọn mốc tạo lần đầu, khung Q = [ω2, ω5). Bản đếm hoàn chỉnh cần các dòng sau:

| Phiên bản | B(Q) và mã | A(Q) và mã | E(Q) và mã | AR trong Q chưa được EN trong Q nhắc |
|---|---|---|---|---|
| W1 | 2 BK: W-B1, W-B2 | 2 AR: W-A1, W-A2 | 2 EN: W-E1, W-E2 | 1 AR: W-A2 |
| W2 | 2 BK: W-B1, W-B2 | 2 AR: W-A1, W-A2 | 1 EN: W-E1 | 1 AR: W-A2 |

Ba tiêu chí chấp nhận có thể viết:

1. **Given** W1 có hai mã EN cùng liên kết W-A1; **When** đếm EN; **Then** nhận 2 EN và chỉ 1 mã AR được nhắc. Hai EN riêng không bị gộp theo liên kết.
2. **Given** W2 có W-E2 tạo tại ω5; **When** chọn EN thuộc Q; **Then** chỉ nhận W-E1. Đầu phải mở loại W-E2, không làm đổi tổng BK hoặc AR.
3. **Given** W1 có A(Q) = 2 AR và E(Q) = 2 EN; **When** tìm AR chưa được EN trong Q nhắc; **Then** đối chiếu mã cho ra W-A2, tức 1 AR, không dùng hiệu bằng 0. Ở W2 hiệu có giá trị 1 chỉ là trùng số với kết quả đối chiếu, không chứng minh phép trừ là quy tắc đúng.

</details>

## Câu hỏi tự kiểm tra

1. Hai EN khác mã cùng ghi một mã AR: có những đơn vị đếm nào cần tách riêng?
2. Vì sao ba tổng bằng nhau chưa đủ chứng minh mỗi BK gắn đúng một AR và mỗi AR gắn đúng một EN?
3. `∅` khác `?` thế nào? Khi nào phần thiếu dữ kiện làm tổng tạo mới chưa thể chốt?
4. Vì sao đổi nhãn một BK trong khung không làm giảm tổng BK tạo mới trong khung đó?
5. Muốn cộng hai khung nhỏ để nhận tổng khung lớn, cần kiểm tra những điều kiện nào?
6. Khi sửa một mốc tạo trong bộ đề, cần bàn giao thêm điều gì để người kiểm lại không nhầm bản cũ với bản mới?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Tách **số mã EN khác nhau** với **số mã AR khác nhau được nhắc đến**: ví dụ 2 EN nhưng 1 mã AR. Liên kết chung không làm hai EN thành một thẻ.
2. Tổng chỉ mô tả số lượng từng tập, chưa mô tả quan hệ từng mã. Một AR có thể không gắn BK, gắn BK ngoài khung hoặc được nhiều EN nhắc đến, như bộ V1 đã chỉ ra.
3. `∅` là không gắn theo đề; `?` là chưa biết liên kết. Chỉ thiếu liên kết không loại thẻ có mã và mốc tạo hợp lệ khỏi tổng. Thiếu hoặc mâu thuẫn mốc tạo có thể khiến việc xác định thẻ thuộc khung chưa chốt được; không tự đoán để có tổng.
4. Tổng này ghi nhận thẻ được tạo lần đầu, không kiểm kê nhãn ở mốc cuối. Đổi nhãn không đổi mã hoặc mốc tạo nên không đổi đóng góp 1 BK của thẻ đó.
5. Hai khung phải không chồng nhau, ghép đúng khung lớn; cùng phiên bản, cùng loại thẻ, cùng quy tắc mã khác nhau và cùng mốc tạo. Khi đó mỗi thẻ thuộc đúng một khung nhỏ, tránh lặp và bỏ sót tại ranh giới.
6. Ghi phiên bản mới, trường đã sửa, căn cứ dữ kiện mới của đề và tính lại tổng cùng danh sách liên quan. Giữ bản cũ phân biệt được, không ghép tổng mới với danh sách cũ hay cộng hai bản của cùng bộ thẻ.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi riêng đơn vị BK, AR và EN cho từng tổng; không thay bằng số lần đọc hoặc số mã liên kết.
- [ ] Kiểm tra mốc chọn là mốc tạo lần đầu của chính loại thẻ đang đếm.
- [ ] Viết rõ khung lấy đầu trái, bỏ đầu phải; thử ít nhất một mã tại mỗi đầu.
- [ ] Đối chiếu phép chia khung: không chồng, không hở và không đếm hai lần mã ở ranh giới.
- [ ] Kiểm tra thẻ đọc lại hoặc đổi nhãn không bị tính thêm hay tự trừ khỏi tổng tạo mới.
- [ ] Gắn cùng một phiên bản cho tổng và danh sách mã; tính lại phần liên quan khi sửa dữ kiện.
- [ ] Giữ `∅` và `?` ở hai nhóm khác nhau; tổng các nhóm quan hệ phải khớp tổng của tập gốc.
- [ ] Đánh dấu mã có mốc tạo thiếu hoặc mâu thuẫn; không ghi tổng đã chốt khi chưa đủ dữ kiện.
- [ ] Đối chiếu từng mã khi hỏi thẻ chưa được liên kết; không suy ra bằng hiệu hai tổng khác đơn vị.
- [ ] Rà phần mô tả để chỉ còn phép đếm và quan hệ của thẻ giả lập, không số đo thực hay kết luận ngoài bộ thẻ.

## Ghi nhớ

Chốt lại: hãy tính **ba tổng độc lập** trước, rồi mới trả lời câu hỏi về **liên kết giữa các tập thẻ**. Một con số chỉ có nghĩa khi tên đơn vị, mốc chọn, khung quan sát và phiên bản dữ kiện được giữ nhất quán.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ tra cứu ranh giới khái niệm và cách mô tả số lượng. BK, AR, EN, khung mốc và toàn bộ số đếm trong bài là quy ước riêng của bộ thẻ lớp học, không phải phép ánh xạ tài nguyên hay định nghĩa báo cáo do các nguồn quy định.

1. [HL7 FHIR R4 – Appointment, mục 12.10.2.2 Appointment Statuses and Encounters](https://hl7.org/fhir/R4/appointment.html): tra cứu việc phân biệt đối tượng lịch với đối tượng được liên kết; không dùng nguồn này để coi ba loại thẻ là một đơn vị hoặc suy ra tỷ lệ một-một.
2. [HL7 FHIR R4 – Encounter, mục 8.11.2 Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html): tra cứu ranh giới giữa Encounter và Appointment. Thẻ EN trong bài chỉ là mã thẻ hư cấu, không mang nội dung hay xác nhận chuyên môn của tài nguyên cùng tên.
3. [W3C – The RDF Data Cube Vocabulary, mục 5.2 và 6.1](https://www.w3.org/TR/vocab-data-cube/): tra cứu phân biệt chiều phân loại, thuộc tính và giá trị đo khi mô tả số liệu; dùng làm nền để đọc rõ tên đơn vị và khung của bản đếm, không triển khai mô hình kỹ thuật trong bài này.
