# Sắp xếp dữ liệu theo khóa xử lý hoặc vị trí sử dụng

Một danh sách có thể chứa đúng những bản ghi cần thiết nhưng vẫn chạy chậm vì **những phần tử được dùng cùng nhau nằm xa nhau trong bố trí lưu trữ hoặc bị xử lý xen kẽ**. Một hệ thống sự kiện liên tục chuyển giữa nhiều loại xử lý; một trò chơi tra các entity gần nhau nhưng dữ liệu nằm rải rác; một hệ phân tích quét vài cột số trong hàng triệu bản ghi xen lẫn các trường không liên quan.

Trong **Data Oriented Programming (DOP)**, chúng ta có thể thay đổi *thứ tự bố trí dữ liệu* để khớp với *mẫu truy cập thực tế*. Hai cách tổ chức thường gặp là:

- **Theo khóa xử lý** (*processing key*): đặt gần nhau những phần tử cần cùng một thuật toán, cùng nhóm component, cùng quy tắc hoặc cùng mã loại.
- **Theo vị trí sử dụng** (*usage/access locality*): đặt gần nhau những phần tử thường được một tác vụ truy cập liền nhau, ví dụ cùng ô không gian, vùng làm việc, phân đoạn dữ liệu hay cùng thứ tự truy vấn.

Mục tiêu là tăng **tính cục bộ của dữ liệu** (*data locality*), giảm truy cập bộ nhớ không cần thiết và tạo cơ hội xử lý theo lô, SIMD hoặc xử lý dữ liệu liên tục. Nhưng **sắp xếp không miễn phí**: nó có chi phí tạo thứ tự, di chuyển dữ liệu, sửa chỉ mục, làm vô hiệu hóa cached slot và đôi khi phá thứ tự nghiệp vụ. Bài này trình bày cách quyết định và triển khai an toàn, không xem “sort mọi thứ” là một quy tắc tối ưu phổ quát.

Bài thuộc chương **Tính cục bộ** của module **DATA_ORIENTED_PROGRAMMING**. Ví dụ chính dùng Java 17, tách hợp đồng dữ liệu khỏi thuật toán xử lý và giải thích cách đo hiệu năng theo workload thay vì suy từ cú pháp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tính cục bộ **không gian**, **thời gian** và mối liên hệ với cache, truy cập liên tục và tiền nạp dữ liệu (*prefetch*).
2. Phân biệt việc **nhóm theo khóa xử lý** với việc **bố trí theo thứ tự thực sự được sử dụng**.
3. Xác định khóa nên dùng để sắp từ một workload cụ thể, kể cả khi các consumer có yêu cầu đối nghịch.
4. Viết phép sắp xếp theo permutation chung cho các mảng **Structure of Arrays (SoA)** mà không làm lệch dữ liệu giữa ID và thuộc tính.
5. So sánh sort vật lý, sort index/view, phân hoạch ổn định và lưu theo nhóm/chunk.
6. Giải thích vì sao địa chỉ, ID, dense slot và chỉ số trong cấu trúc quan hệ có vòng đời khác nhau.
7. Lựa chọn thiết kế phù hợp với ECS, truy vấn không gian, xử lý theo lô và SIMD, đồng thời nhận diện chi phí chuyển nhóm.
8. Tính điểm hòa vốn của thao tác sắp xếp và thiết kế benchmark đo **tổng pipeline**.

## 2. Tính cục bộ là gì?

CPU thường đọc dữ liệu từ bộ nhớ qua một hệ phân cấp gồm thanh ghi, bộ đệm nhiều mức và RAM. Truy cập dữ liệu đã có trong cache thường rẻ hơn việc phải lấy từ mức nhớ xa hơn. Nhiều hệ có cơ chế nạp dữ liệu theo **cache line**, tức chuyển một vùng byte kề nhau thay vì chỉ đúng một biến.

Hai tính chất quan trọng:

**Tính cục bộ không gian (spatial locality):** sau khi truy cập một địa chỉ, chương trình có xu hướng dùng những địa chỉ gần đó.

~~~text
Truy cập liên tiếp:
values[0] -> values[1] -> values[2] -> values[3] -> ...
~~~

**Tính cục bộ thời gian (temporal locality):** dữ liệu vừa được dùng có khả năng sớm được sử dụng lại.

~~~text
Đọc bảng hệ số A
Tính nhiều phép toán với A
Lại đọc A trước khi nó bị đẩy khỏi cache
~~~

Dữ liệu xếp gần nhau không **bảo đảm** cache hit cao: kích thước tập làm việc, cạnh tranh cache, số luồng, layout runtime và thói quen truy cập đều tác động tới kết quả. Ngược lại, một cách duyệt thiếu cục bộ ở cấp biểu diễn logic đôi khi vẫn chạy ổn nếu toàn bộ dữ liệu vừa cache.

### 2.1. Ví dụ với mảng số

Giả sử một cache line có 64 byte — đây là kích thước thường gặp trên nhiều CPU, **không phải cam kết cho mọi kiến trúc**. Một `double` Java chứa 8 byte giá trị, nên một vùng liên tục 64 byte có thể chứa tối đa 8 giá trị `double` nếu căn chỉnh phù hợp và không xét header của mảng.

~~~java
double total = 0.0;
for (int i = 0; i < values.length; i++) {
    total += values[i];
}
~~~

Vòng lặp quét vùng liên tiếp, dễ cho phần cứng và runtime khai thác việc nạp theo khối. So với việc nhảy ngẫu nhiên giữa những object rời nhau, mẫu truy cập này **có thể** có locality thuận lợi hơn.

Tuy nhiên, Java quản lý vị trí object trong bộ nhớ. Một `List<Record>` có thể chứa các tham chiếu đến object, không mặc nhiên chứa các trường primitive của record liên tục như một mảng struct C. Khi đánh giá layout, hãy phân biệt **mô hình logic** và **bố trí thực tế**.

### 2.2. DOP không đồng nghĩa “dùng mảng bằng mọi giá”

Nếu ứng dụng chỉ tra một hồ sơ theo ID, `Map<ID, Record>` hoặc index của database có thể phù hợp hơn một mảng SoA phức tạp. SoA và sắp xếp lại thường có ý nghĩa hơn khi một system thực hiện **nhiều thao tác giống nhau trên một tập phần tử lớn**.

Câu hỏi xuất phát phải là: **những dữ liệu nào được dùng cùng nhau, dùng bao nhiêu lần và theo thứ tự nào?**

## 3. Hai chiến lược sắp xếp cần phân biệt

| Khía cạnh | Theo khóa xử lý | Theo vị trí sử dụng |
| --- | --- | --- |
| Mục tiêu | Gom phần tử cùng cách xử lý | Gom phần tử thường được truy cập gần nhau |
| Khóa điển hình | Loại sự kiện, trạng thái, mã system, tập component | Ô lưới, vùng không gian, thứ tự truy vấn, partition |
| Consumer | Kernel/system xử lý theo loại | Tác vụ truy vấn theo vùng hoặc thứ tự truy cập |
| Lợi ích có thể có | Ít chuyển nhánh, batch đồng dạng, chọn nhóm trước | Truy cập liên tục hơn, tận dụng cache/prefetch |
| Chi phí | Chuyển nhóm khi loại xử lý thay đổi | Reorder khi vị trí hoặc workload thay đổi |
| Rủi ro | Mất thứ tự nghiệp vụ và thứ tự nhận sự kiện | Các consumer khác có thể truy cập ngẫu nhiên hơn |

Hai chiến lược có thể tương thích: trước tiên nhóm theo `processingKey`, sau đó sắp **trong từng nhóm** theo `cellY, cellX`. Nhưng nhiều trường hợp chúng xung đột vì một thứ tự tuyến tính không thể đồng thời tối ưu cho mọi mẫu truy cập.

### 3.1. Một dữ liệu, nhiều consumer

Giả sử một kho chứa entity với các trường:

~~~text
entityId | processingKey | cellX | cellY | value
---------+---------------+-------+-------+------
101      | MOVE          | 0     | 0     | ...
102      | HEAL          | 3     | 0     | ...
103      | MOVE          | 0     | 1     | ...
104      | ATTACK        | 0     | 0     | ...
105      | HEAL          | 3     | 1     | ...
~~~

System mô phỏng cần xử lý tất cả `MOVE` cùng nhau. System truy vấn không gian cần đọc các entity gần ô lưới `(0,0)` cùng lúc. Một sort theo `processingKey` sẽ giúp system đầu, nhưng có thể chia các entity gần nhau ra nhiều vùng. Sort theo ô lưới sẽ giúp system thứ hai, nhưng trộn các processing key.

Vì vậy, một thiết kế tốt có thể gồm **một thứ tự lưu vật lý** và **một hoặc nhiều view/chỉ mục phụ** thay vì reorder toàn bộ dữ liệu sau mỗi truy vấn.

## 4. Sắp theo khóa xử lý: giảm xen kẽ công việc

Xét các loại thao tác `MOVE`, `HEAL` và `ATTACK`. Nếu dữ liệu ở thứ tự:

~~~text
MOVE, HEAL, ATTACK, MOVE, HEAL, MOVE, ATTACK, HEAL
~~~

vòng lặp có thể phải chọn đường xử lý mỗi phần tử:

~~~java
for (Event event : events) {
    switch (event.processingKey()) {
        case MOVE -> updatePosition(event);
        case HEAL -> restoreHealth(event);
        case ATTACK -> calculateDamage(event);
    }
}
~~~

Khi nhóm theo khóa:

~~~text
MOVE, MOVE, MOVE | HEAL, HEAL, HEAL | ATTACK, ATTACK
~~~

ta có thể xử lý theo **các dải đồng dạng**:

~~~text
MOVE range   -> MOVE kernel
HEAL range   -> HEAL kernel
ATTACK range -> ATTACK kernel
~~~

Lợi ích tiềm năng:

- Chọn thuật toán ở mức **nhóm** thay vì phân nhánh theo từng phần tử.
- Lặp cùng mã xử lý trên nhiều phần tử liên tục, có thể thuận lợi cho cache và SIMD.
- Có thể phân công batch cho worker khác nhau nếu dữ liệu độc lập.
- Có thể bỏ qua toàn bộ nhóm không liên quan cho một tác vụ.

Nhưng nếu các thao tác ban đầu **phụ thuộc thứ tự thời gian** (ví dụ MOVE trước ATTACK làm thay đổi kết quả), việc tự ý nhóm chúng lại sẽ **làm sai nghiệp vụ**. Chỉ reorder khi các phép xử lý tương đương dưới thứ tự mới hoặc đã có ranh giới batch/cấu trúc phụ thuộc cho phép.

### 4.1. Thứ tự xử lý và thứ tự lưu không nhất thiết giống nhau

Một hệ thống có thể giữ `events` nguyên theo thời gian và xây `indicesByType`:

~~~text
Input order: [MOVE, ATTACK, HEAL, MOVE]

Indices:
  MOVE   -> [0, 3]
  ATTACK -> [1]
  HEAL   -> [2]
~~~

Nếu consumer chỉ đọc hoặc phép toán độc lập, có thể duyệt theo chỉ mục để tận dụng xử lý theo loại. Nhưng với các lệnh có tác động phụ phụ thuộc thời gian, phải tuân thủ thứ tự gốc hoặc chứng minh rằng reorder không đổi kết quả.

**Tách ba khái niệm:** thứ tự nhận, thứ tự lưu và thứ tự thực thi. Chúng không luôn được phép hoán đổi.

## 5. Nhóm bằng sort, partition hay bucket?

Không phải bài toán nhóm nào cũng cần sort `O(n log n)`.

### 5.1. Sort so sánh theo khóa

Khi khóa có nhiều giá trị hoặc cần thứ tự giữa các nhóm:

~~~text
sortKey = (processingKey tăng dần, entityId tăng dần)
~~~

Một sort so sánh chung thường có chi phí `O(n log n)`. Khóa phụ ID giúp kết quả tái lập khi nhiều phần tử có cùng processing key; việc dùng sort ổn định đơn thuần chỉ giữ thứ tự tương đối ban đầu của các phần tử so sánh bằng nhau.

### 5.2. Partition theo nhóm

Nếu chỉ có ba loại xử lý cố định, ta có thể:

1. Đếm số phần tử từng loại.
2. Tính vị trí bắt đầu của mỗi vùng.
3. Phân phối phần tử vào vùng tương ứng.
4. Dùng từng vùng cho kernel tương ứng.

Với `K` loại được mã hóa liên tiếp từ `0` đến `K-1`, cách này có thể tốn `O(n + K)` thời gian và `O(n + K)` bộ nhớ cho bản sao/hoán vị. Nó là một dạng **counting partition** hoặc **bucketization**, không cần so sánh từng cặp phần tử.

### 5.3. Thuật toán partition ổn định theo khóa số

Ví dụ sau trả về hoán vị **new index → old index**, giữ thứ tự tương đối trong mỗi nhóm:

~~~java
static int[] stableGroupOrder(int[] keys, int kindCount) {
    if (kindCount <= 0) {
        throw new IllegalArgumentException("kindCount phải dương");
    }

    int[] counts = new int[kindCount];
    for (int key : keys) {
        if (key < 0 || key >= kindCount) {
            throw new IllegalArgumentException("Key ngoài miền");
        }
        counts[key]++;
    }

    int[] starts = new int[kindCount];
    int offset = 0;
    for (int kind = 0; kind < kindCount; kind++) {
        starts[kind] = offset;
        offset += counts[kind];
    }

    int[] cursor = starts.clone();
    int[] newToOld = new int[keys.length];
    for (int old = 0; old < keys.length; old++) {
        int key = keys[old];
        newToOld[cursor[key]++] = old;
    }
    return newToOld;
}
~~~

Ví dụ:

~~~text
keys:     [1, 0, 2, 0, 1]
newToOld: [1, 3, 0, 4, 2]

Đọc keys theo newToOld:
          [0, 0, 1, 1, 2]
~~~

Hai phần tử `key=0` vẫn theo thứ tự cũ `1` rồi `3`. Phương pháp phù hợp khi số loại không quá lớn và mỗi khóa đã được kiểm tra thuộc miền cho phép.

**Cẩn thận:** nếu `kindCount` rất lớn so với `n`, cấp mảng `counts` theo miền có thể lãng phí. Khi đó hash buckets hoặc sort so sánh có thể hợp lý hơn.

## 6. Sắp theo vị trí sử dụng: dữ liệu được truy cập gần nhau

“Vị trí sử dụng” không nhất thiết là chỉ số mảng hiện tại. Nó có thể là **vị trí không gian**, **vùng làm việc**, **thứ tự mà một thuật toán đi qua dữ liệu**, hoặc **cộng đồng đỉnh trong đồ thị**.

### 6.1. Ví dụ truy vấn không gian

Giả sử các entity nằm trong lưới:

~~~text
Entity | cellX | cellY
-------+-------+------
A      | 0     | 0
B      | 5     | 0
C      | 0     | 1
D      | 1     | 0
E      | 5     | 1
F      | 1     | 1
~~~

Nếu tác vụ thường xử lý từng **ô lưới**, có thể nhóm theo:

~~~text
sortKey = (cellY, cellX, entityId)
~~~

Kết quả ví dụ:

~~~text
A(cell 0,0), D(cell 1,0), B(cell 5,0),
C(cell 0,1), F(cell 1,1), E(cell 5,1)
~~~

Các entity **trong cùng ô** được đặt liên tiếp nếu có nhiều phần tử cùng tọa độ ô. Những ô kề nhau theo hàng cũng có thể gần nhau trong thứ tự này.

Tuy nhiên, **gần nhau trong mặt phẳng không có nghĩa luôn gần nhau trong mảng sau row-major sort**. Hai ô kề nhau qua ranh giới giữa các hàng có thể cách xa trong thứ tự; một đường đi quanh co hoặc truy vấn bán kính không đảm bảo đúng với row-major.

### 6.2. Bucket theo ô thường tránh sort toàn cục

Một chỉ mục không gian dạng grid có thể lưu:

~~~text
cell (0,0) -> danh sách entity IDs/slots
cell (1,0) -> danh sách entity IDs/slots
cell (0,1) -> danh sách entity IDs/slots
...
~~~

Khi truy vấn một vùng, ta tìm các ô giao với vùng rồi xử lý những danh sách tương ứng. Nếu chỉ cần tra theo ô, **bucket index** có thể tốt hơn việc định kỳ sắp toàn bộ entity.

Nếu dữ liệu cần quét theo thứ tự ô thường xuyên, có thể compact các bucket thành những đoạn liên tiếp trong mảng SoA và lưu `start/end` của mỗi ô. Khi entity chuyển ô, phải cập nhật bucket hoặc xây lại layout.

### 6.3. Morton/Z-order và đường đi không gian

Với dữ liệu hai hoặc ba chiều, các khóa theo thứ tự không gian như **Morton code (Z-order)** hoặc các biến thể space-filling curve có thể giúp một số vùng lân cận nằm tương đối gần nhau trong thứ tự một chiều.

Đây là **heuristic về locality**, không phải phép bảo đảm rằng hai điểm Euclid gần nhau luôn liền kề sau sort. Cần xem kích thước ô, phân bố điểm, truy vấn bán kính, điểm ở ranh giới cell và số lần thay đổi vị trí.

Một yêu cầu truy vấn “tìm mọi entity trong bán kính `r`” vẫn phải kiểm tra khoảng cách hoặc ràng buộc hình học chính xác; thứ tự dữ liệu chỉ giúp tìm ứng viên, không thay thế kiểm tra đúng đắn.

## 7. Thứ tự truy cập thực tế có thể khác thứ tự không gian

Không gian là một ví dụ hữu ích, nhưng nhiều hệ thống có mẫu sử dụng **không gắn với tọa độ**.

Ví dụ một mô hình đồ thị thường truy cập các đỉnh theo chuỗi:

~~~text
A -> C -> H -> D -> ...
~~~

Một layout chỉ sắp theo ID chữ cái có thể khiến những đỉnh thường truy cập liền nhau bị phân tán. Có thể bố trí lại đỉnh theo thứ tự duyệt, theo cộng đồng hoặc theo các nhóm lân cận để tăng locality.

Nhưng cần lưu ý:

- Một đồ thị có nhiều đường duyệt, nên tối ưu cho đường này có thể làm đường khác kém đi.
- Đổi vị trí đỉnh có thể khiến các **chỉ số đỉnh trong danh sách cạnh** bị lỗi thời.
- Nếu cạnh lưu ID ổn định, cần ánh xạ ID → vị trí mới khi tra.
- Nếu cạnh lưu trực tiếp dense index, phải **remap mọi tham chiếu** sau reorder.
- Dữ liệu thay đổi liên tục có thể làm chi phí cập nhật lớn hơn lợi ích truy vấn.

Bài học tổng quát: **sắp theo vị trí sử dụng phải bắt đầu từ access pattern đo được**, không từ một ý tưởng mỹ thuật về việc nhóm dữ liệu.

## 8. Phân biệt sort vật lý và sort thứ tự duyệt

Có hai cách rất khác nhau để tạo một thứ tự xử lý.

**Sort vật lý:** chuyển cả các giá trị trong mảng SoA sang vị trí mới, cập nhật ID-to-index và mọi tham chiếu phụ thuộc slot.

**Sort view/index:** để các cột nguyên chỗ, chỉ xây `order[]` cho consumer duyệt theo thứ tự mong muốn.

| Tiêu chí | Sort vật lý | Sort view/index |
| --- | --- | --- |
| Di chuyển cột dữ liệu | Có | Không |
| `idToIndex` của kho gốc | Phải cập nhật | Không đổi |
| Quét theo thứ tự mới | Có thể liên tiếp | Truy cập gián tiếp qua `order[]` |
| Giữ nhiều thứ tự | Tốn công reorder qua lại | Có thể giữ nhiều view |
| Khi nguồn thay đổi | Cần cập nhật hoặc sort lại | View có thể lỗi thời |
| Bộ nhớ phụ | Buffer/copy hoặc thuật toán tại chỗ | Mảng chỉ số, index phụ |
| Khi phù hợp | Một thứ tự nóng, nhiều lượt quét | Nhiều consumer, mỗi thứ tự dùng ít |

Ví dụ báo cáo cần sort học viên theo điểm nhưng pipeline ghi nhận tiến độ vẫn dùng thứ tự theo ID. Có thể chỉ sort một **danh sách vị trí** để xuất báo cáo, không thay đổi layout nóng của pipeline.

Nếu danh sách vị trí được dùng nhiều lần mà truy cập dữ liệu vẫn rải rác, sort vật lý có thể đáng đo. **Không có một lựa chọn cố định cho mọi workload.**

## 9. Bất biến SoA khi sắp xếp lại

Giả sử kho có:

~~~text
slot          0    1    2    3
ids         [101, 205, 307, 409]
kinds       [  2,   0,   1,   0]
values      [ 10,  20,  30,  40]
cellX       [  3,   0,   1,   0]
~~~

Nếu sort `kinds[]` riêng:

~~~text
ids         [101, 205, 307, 409]
kinds       [  0,   0,   1,   2]
~~~

thì `101` đã bị gán sai loại. Để sort theo khóa, phải **di chuyển cả row logic**, không chỉ một cột.

Bất biến của kho:

1. Với mỗi slot `i` trong `[0,size)`, mọi cột `ids[i], kinds[i], values[i], cellX[i], ...` cùng mô tả một entity.
2. ID không trùng trong kho nếu hợp đồng yêu cầu duy nhất.
3. Nếu có `idToIndex`, mọi cặp phải thỏa `idToIndex[ids[i]] == i` và `ids[idToIndex[id]] == id`.
4. Sort thuần túy **không làm mất, thêm hay thay đổi thuộc tính theo ID**.
5. Nếu sort theo khóa, khóa của các row ở thứ tự mới phải không giảm theo comparator đã định.
6. Với dữ liệu có quan hệ dựa trên slot, mọi tham chiếu cũ phải được cập nhật hoặc vô hiệu hóa.

### 9.1. Hoán vị chung cho mọi cột

Định nghĩa `newToOld[i]` là **vị trí cũ** của row được đặt ở vị trí mới `i`:

~~~text
newIndex       0   1   2   3
newToOld       1   3   2   0
~~~

Tất cả cột dùng cùng nguồn:

~~~text
newIds[i]    = oldIds[newToOld[i]]
newKinds[i]  = oldKinds[newToOld[i]]
newValues[i] = oldValues[newToOld[i]]
newCellX[i]  = oldCellX[newToOld[i]]
~~~

Kết quả là gather (*thu từ vị trí cũ*). Nếu chỉ một cột dùng hoán vị khác, quan hệ giữa các thuộc tính bị hỏng.

### 9.2. Ánh xạ nghịch để sửa tham chiếu theo slot

`oldToNew[j]` trả vị trí **mới** của row ở vị trí cũ `j`.

~~~text
newToOld = [1, 3, 2, 0]
oldToNew = [3, 0, 2, 1]

oldToNew[newToOld[i]] == i
~~~

Nếu một cấu trúc khác giữ cạnh từ old slot `0` tới old slot `2`, sau sort nó phải trỏ từ new slot `3` tới new slot `2`, **nếu** cấu trúc đó lưu slot thay vì ID logic.

Nếu hệ lưu ID ổn định của đầu mút cạnh, chỉ cần cập nhật ID-to-index khi thực sự tra dữ liệu; bản thân ID không phải remap.

## 10. Ví dụ Java 17 hoàn chỉnh: hai cách sắp, một hợp đồng dữ liệu

Ví dụ chính bên dưới lưu dữ liệu trong các mảng SoA:

- `ids[]`: ID của entity.
- `kinds[]`: khóa xử lý `0`, `1`, `2`.
- `cellXs[]` và `cellYs[]`: ô lưới thường được truy cập theo vùng.
- `values[]`: thuộc tính số cần cập nhật.
- `idToIndex`: ánh xạ ID → slot hiện tại.

Ta sẽ xây hai cách sort:

1. `sortByProcessingKey()`: sort theo `(kind, id)` để xử lý theo nhóm đồng dạng.
2. `sortByUsageCell()`: sort theo `(cellY, cellX, id)` để những entity cùng ô nằm liên tiếp.

Sau đó so sánh kết quả cập nhật **theo ID**, không theo slot, để chứng minh việc đổi layout không làm đổi dữ liệu nghiệp vụ.

Lưu đoạn sau thành `LocalityOrderingDemo.java` và chạy bằng Java 17 trở lên:

~~~java
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class LocalityOrderingDemo {
    private LocalityOrderingDemo() {}

    public record Entity(
            long id, int kind,
            int cellX, int cellY, double value
    ) {
        public Entity {
            if (id <= 0) {
                throw new IllegalArgumentException("ID phải dương");
            }
            if (kind < 0 || kind > 2) {
                throw new IllegalArgumentException("Kind phải từ 0 đến 2");
            }
            if (cellX < 0 || cellY < 0) {
                throw new IllegalArgumentException("Tọa độ ô phải >= 0");
            }
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException("Value phải hữu hạn");
            }
        }
    }

    public static final class SoaStore {
        private long[] ids;
        private int[] kinds;
        private int[] cellXs;
        private int[] cellYs;
        private double[] values;

        private Map<Long, Integer> idToIndex;
        private final int size;
        private boolean groupedByKind;

        public SoaStore(List<Entity> entities) {
            Objects.requireNonNull(entities, "entities");
            size = entities.size();

            ids = new long[size];
            kinds = new int[size];
            cellXs = new int[size];
            cellYs = new int[size];
            values = new double[size];
            idToIndex = new HashMap<>();

            for (int i = 0; i < size; i++) {
                Entity e = Objects.requireNonNull(
                        entities.get(i), "entity"
                );

                if (idToIndex.putIfAbsent(e.id(), i) != null) {
                    throw new IllegalArgumentException(
                            "ID trùng: " + e.id()
                    );
                }

                ids[i] = e.id();
                kinds[i] = e.kind();
                cellXs[i] = e.cellX();
                cellYs[i] = e.cellY();
                values[i] = e.value();
            }
        }

        public int indexOf(long id) {
            Integer index = idToIndex.get(id);
            if (index == null) {
                throw new IllegalArgumentException(
                        "Không tồn tại ID: " + id
                );
            }
            return index;
        }

        public Map<Long, Double> valuesById() {
            Map<Long, Double> result = new HashMap<>();
            for (int i = 0; i < size; i++) {
                result.put(ids[i], values[i]);
            }
            return Map.copyOf(result);
        }

        public long[] currentIds() {
            return ids.clone();
        }

        private Integer[] makeOrder() {
            Integer[] order = new Integer[size];
            for (int i = 0; i < size; i++) {
                order[i] = i;
            }
            return order;
        }

        private void applyOrder(Integer[] newToOld) {
            long[] newIds = new long[size];
            int[] newKinds = new int[size];
            int[] newCellXs = new int[size];
            int[] newCellYs = new int[size];
            double[] newValues = new double[size];
            Map<Long, Integer> newIndex = new HashMap<>();

            // newToOld[i] cho biết row cũ của row mới i.
            for (int i = 0; i < size; i++) {
                int old = newToOld[i];

                newIds[i] = ids[old];
                newKinds[i] = kinds[old];
                newCellXs[i] = cellXs[old];
                newCellYs[i] = cellYs[old];
                newValues[i] = values[old];

                newIndex.put(newIds[i], i);
            }

            // Chỉ dùng trong mô hình một owner / một luồng.
            ids = newIds;
            kinds = newKinds;
            cellXs = newCellXs;
            cellYs = newCellYs;
            values = newValues;
            idToIndex = newIndex;
        }

        // Nhóm các entity có cùng kernel.
        public void sortByProcessingKey() {
            Integer[] order = makeOrder();
            Arrays.sort(order, (a, b) -> {
                int c = Integer.compare(kinds[a], kinds[b]);
                return c != 0 ? c : Long.compare(ids[a], ids[b]);
            });

            applyOrder(order);
            groupedByKind = true;
        }

        // Gom các entity theo cellY rồi cellX.
        public void sortByUsageCell() {
            Integer[] order = makeOrder();
            Arrays.sort(order, (a, b) -> {
                int c = Integer.compare(cellYs[a], cellYs[b]);
                if (c != 0) return c;

                c = Integer.compare(cellXs[a], cellXs[b]);
                return c != 0 ? c : Long.compare(ids[a], ids[b]);
            });

            applyOrder(order);
            groupedByKind = false;
        }

        // Baseline: chọn phép tính cho từng entity.
        public void updatePerEntity(double dt) {
            if (!Double.isFinite(dt)) {
                throw new IllegalArgumentException("dt không hữu hạn");
            }

            for (int i = 0; i < size; i++) {
                switch (kinds[i]) {
                    case 0 -> values[i] += dt;
                    case 1 -> values[i] *= 1.25;
                    case 2 -> values[i] -= dt;
                    default -> throw new IllegalStateException(
                            "Kind không hợp lệ"
                    );
                }
            }
        }

        // Sau sort theo kind, xử lý từng dải đồng dạng.
        public void updateByGroup(double dt) {
            if (!Double.isFinite(dt)) {
                throw new IllegalArgumentException("dt không hữu hạn");
            }
            if (!groupedByKind) {
                throw new IllegalStateException(
                        "Phải nhóm theo kind trước khi chạy"
                );
            }

            int start = 0;
            while (start < size) {
                int kind = kinds[start];
                int end = start + 1;

                while (end < size && kinds[end] == kind) {
                    end++;
                }

                switch (kind) {
                    case 0 -> {
                        for (int i = start; i < end; i++) {
                            values[i] += dt;
                        }
                    }
                    case 1 -> {
                        for (int i = start; i < end; i++) {
                            values[i] *= 1.25;
                        }
                    }
                    case 2 -> {
                        for (int i = start; i < end; i++) {
                            values[i] -= dt;
                        }
                    }
                    default -> throw new IllegalStateException(
                            "Kind không hợp lệ"
                    );
                }

                start = end;
            }
        }

        public int countCellRuns() {
            if (size == 0) return 0;

            int runs = 1;
            for (int i = 1; i < size; i++) {
                if (cellXs[i] != cellXs[i - 1]
                        || cellYs[i] != cellYs[i - 1]) {
                    runs++;
                }
            }
            return runs;
        }

        public void assertIndexConsistent() {
            if (idToIndex.size() != size) {
                throw new IllegalStateException("Sai số ID");
            }

            for (int i = 0; i < size; i++) {
                Integer mapped = idToIndex.get(ids[i]);
                if (mapped == null || mapped != i) {
                    throw new IllegalStateException(
                            "Sai ánh xạ ID tại slot " + i
                    );
                }
            }
        }
    }

    public static void main(String[] args) {
        List<Entity> input = List.of(
                new Entity(101, 0, 0, 0, 10),
                new Entity(102, 1, 3, 0, 20),
                new Entity(103, 2, 0, 1, 30),
                new Entity(104, 0, 0, 0, 40),
                new Entity(105, 1, 3, 1, 50),
                new Entity(106, 0, 1, 0, 60),
                new Entity(107, 2, 0, 1, 70),
                new Entity(108, 1, 3, 1, 80)
        );

        SoaStore baseline = new SoaStore(input);
        SoaStore byKind = new SoaStore(input);
        SoaStore byCell = new SoaStore(input);

        int beforeSlot = byKind.indexOf(104);

        baseline.updatePerEntity(2.0);

        byKind.sortByProcessingKey();
        byKind.assertIndexConsistent();
        byKind.updateByGroup(2.0);

        if (!baseline.valuesById().equals(
                byKind.valuesById()
        )) {
            throw new AssertionError(
                    "Đổi thứ tự không được đổi kết quả theo ID"
            );
        }

        byCell.sortByUsageCell();
        byCell.assertIndexConsistent();

        System.out.println(
                "IDs theo kind: "
                        + Arrays.toString(byKind.currentIds())
        );
        System.out.println(
                "IDs theo cell: "
                        + Arrays.toString(byCell.currentIds())
        );
        System.out.println(
                "Số dải cell liên tiếp: " + byCell.countCellRuns()
        );
        System.out.println(
                "Slot 104 trước/sau sort kind: "
                        + beforeSlot + "/" + byKind.indexOf(104)
        );
        System.out.println("Kết quả theo ID đã khớp");
    }
}
~~~

### 10.1. Đầu ra minh họa

Với tập dữ liệu trên, sắp theo processing key rồi ID sinh thứ tự:

~~~text
IDs theo kind: [101, 104, 106, 102, 105, 108, 103, 107]
~~~

Sắp theo `(cellY, cellX, id)`:

~~~text
IDs theo cell: [101, 104, 106, 102, 103, 107, 105, 108]
Số dải cell liên tiếp: 5
~~~

Entity `104` ban đầu ở slot `3`; sau sort kind, nó chuyển sang slot `1`. **ID vẫn là 104** và giá trị của entity đó không bị ghép với dữ liệu của entity khác.

### 10.2. Vì sao hai phép cập nhật phải ra cùng kết quả?

`updatePerEntity` thực hiện phép toán phụ thuộc `kind` cho từng entity. `updateByGroup` thực hiện **chính cùng phép toán** trong các dải cùng kind, chỉ đổi thứ tự thực thi giữa các entity.

Trong ví dụ, mỗi entity chỉ cập nhật **giá trị của riêng nó**, không đọc/ghi entity khác và không có phụ thuộc thứ tự. Vì vậy sau một lượt cập nhật, phép so sánh `valuesById()` phải bằng nhau.

Trong ứng dụng có tương tác giữa entity, truy cập tài nguyên dùng chung hoặc yêu cầu thứ tự nghiệp vụ, không thể suy kết quả vẫn tương đương chỉ từ việc “cùng số bản ghi”. Khi đó phải xác định phụ thuộc và ranh giới an toàn cho reorder.

### 10.3. Những giới hạn chủ ý của ví dụ

- `SoaStore` ở đây là **một owner đơn luồng**, không hỗ trợ concurrent read/write.
- Các mảng có kích thước cố định theo snapshot đầu vào; chưa có thêm/xóa giữa các lần sort.
- `Integer[] order` đơn giản, dễ hiểu nhưng cấp phát/boxing chỉ số; dữ liệu lớn có thể cần permutation primitive hoặc partition theo bucket.
- Việc sort theo cell không khẳng định mọi entity gần nhau trong không gian đều kề nhau trong mảng.
- `double` có quy tắc làm tròn và khả năng tràn sang vô cực nếu giá trị cực lớn; ví dụ chỉ dùng đầu vào nhỏ, mỗi entity độc lập. Nếu phép tính yêu cầu số hữu hạn sau mọi bước, cần xác thực kết quả trước khi công bố.
- `assertIndexConsistent` kiểm tra cấu trúc map; tính đồng bộ giữa **giá trị và ID** còn cần test tham chiếu theo ID như trong `main`.
- `groupedByKind` chỉ được đặt đúng sau sort theo kind. Nếu sau đó thêm/xóa/chỉnh kind, một triển khai hoàn chỉnh phải vô hiệu hóa cờ này hoặc giữ invariant nhóm bằng cách cập nhật thích hợp.

## 11. Sắp đúng chưa chắc chạy nhanh hơn

Đổi layout chỉ có lợi nếu tiết kiệm thời gian xử lý đủ bù chi phí:

- Tạo permutation hoặc đếm bucket.
- Cấp phát/copy các cột dữ liệu.
- Dựng lại `idToIndex` và các index phụ.
- Vô hiệu hóa cached slot, cập nhật quan hệ theo slot.
- Mất locality đối với những consumer thích thứ tự cũ.
- Các lần chuyển nhóm khi `kind` hoặc vị trí sử dụng thay đổi.

### 11.1. Công thức điểm hòa vốn

Đặt:

- `Tprepare`: thời gian tạo nhóm/sort/copy/update index.
- `Told`: thời gian một lượt xử lý trên bố trí cũ.
- `Tnew`: thời gian một lượt xử lý trên bố trí mới.
- `k`: số lượt xử lý cùng một layout trước khi layout cần dựng lại.

Sắp xếp có lợi về tổng thời gian khi:

~~~text
Tprepare + k * Tnew < k * Told
~~~

Nếu `Told > Tnew` thì:

~~~text
k > Tprepare / (Told - Tnew)
~~~

Ví dụ giả định, không phải số đo thực tế:

~~~text
Chuẩn bị layout:          12 ms
Xử lý mỗi lượt trước:      5 ms
Xử lý mỗi lượt sau:        3 ms
Lợi ích mỗi lượt:          2 ms
Điểm hòa vốn:              k > 6 lượt
~~~

Với 2 lượt, sort chưa bù chi phí; với 100 lượt, có thể đáng giá **nếu** layout không cần làm lại liên tục và các consumer khác không bị chậm thêm đáng kể.

### 11.2. Nhiều consumer phải tính tổng

Nếu có system A được lợi từ sort theo kind nhưng system B chậm hơn khi truy vấn theo cell:

~~~text
TotalOld = Aold + Bold + các chi phí khác

TotalNew = Tprepare + kA * Anew + kB * Bnew
           + các chi phí khác
~~~

Không nên chỉ benchmark system A rồi kết luận thay đổi layout tốt cho cả ứng dụng. Một phương án có thể là **layout chính theo consumer nóng nhất**, còn consumer kia dùng index/view thứ cấp.

### 11.3. Chi phí chiếm bộ nhớ cũng là ràng buộc

Sort vật lý bằng gather có thể cần **hai bản sao** dữ liệu trong lúc chuẩn bị. Với nhiều cột và hàng triệu row, đỉnh bộ nhớ sống có thể đáng kể, làm tăng áp lực GC hoặc gây lỗi cấp phát.

Partition theo bucket cũng có thể cần mảng kết quả và bộ đếm, trong khi sort view chỉ cần index nhưng truy cập gián tiếp hơn. Cân nhắc ngân sách RAM cùng với độ trễ CPU.

## 12. Sort theo khóa xử lý có thể giảm nhánh, nhưng không bảo đảm

Một vòng `switch(kind)` với kind ngẫu nhiên có thể khiến luồng điều khiển thay đổi liên tục. Sau khi nhóm, các dải kind đồng nhất có thể giúp:

- Đưa `switch` ra ngoài vòng lặp nội bộ, chọn kernel một lần cho mỗi nhóm.
- Cho phép JIT nhìn thấy những loop đồng dạng riêng.
- Có cơ hội cải thiện instruction cache và tính cục bộ dữ liệu.
- Dễ áp dụng xử lý batch hoặc SIMD khi phép toán phù hợp.

Tuy nhiên, **một câu `switch` Java không bảo đảm một nhánh CPU dự đoán sai**. JIT có thể tối ưu, inline hoặc chuyển đổi mã theo profile. Và một cách nhóm có thể chậm hơn nếu:

- Mỗi nhóm quá nhỏ.
- Phép xử lý rất nhẹ và sort quá đắt.
- Bộ nhớ, không phải nhánh, là bottleneck chính.
- Quá nhiều loại khiến nhiều dải/calls nhỏ.
- Phải thường xuyên chuyển entity giữa các nhóm.

Đo thời gian cùng các bộ đếm nhánh/cache nếu môi trường hỗ trợ; không suy ra mức tăng tốc chỉ từ việc thấy ít `if` hơn trong mã nguồn.

## 13. SoA, AoS và chọn những cột được dùng

**Array of Structures (AoS)** thường thuận tiện nếu consumer cần toàn bộ bản ghi một entity:

~~~text
Entity(101, kind=0, x=0, y=0, value=10)
Entity(102, kind=1, x=3, y=0, value=20)
...
~~~

**Structure of Arrays (SoA)** tách trường:

~~~text
ids     [101, 102, 103, ...]
kinds   [  0,   1,   2, ...]
cellXs  [  0,   3,   0, ...]
cellYs  [  0,   0,   1, ...]
values  [ 10,  20,  30, ...]
~~~

Nếu system chỉ đọc `kinds[]` và `values[]`, SoA có thể tránh kéo nhiều trường không liên quan vào vùng làm việc. Sort vật lý toàn bộ cột lại yêu cầu **di chuyển cả những trường không nằm trên hot path**.

Một phương án khác là chỉ sort một **bảng tham chiếu/index** để consumer duyệt, hoặc tạo **hot/cold split**:

~~~text
Hot columns:  id, kind, value, vị trí cần xử lý
Cold columns: tên hiển thị, mô tả, metadata ít dùng
~~~

Không phải mọi cột phải được copy khi nhóm hot data nếu cấu trúc cho phép các trường lạnh tiếp tục được tra qua ID. Đổi lại, phải bảo đảm các quan hệ ID và version vẫn chính xác.

### 13.1. Không được đồng nhất vị trí mảng Java với địa chỉ vật lý

Mảng primitive Java có các phần tử kiểu đồng nhất, được JVM tổ chức theo quy tắc mảng. Nhưng `List<Record>` có thể lưu tham chiếu object, và vị trí của từng object do JVM quyết định. Một sort về mặt logic trên `List<Record>` không chắc chuyển toàn bộ byte của các object lại gần nhau trong RAM.

Vì vậy cần xác định **thứ đang sort**: tham chiếu, bản ghi giá trị trong một container, hay các cột primitive thực sự được copy. Kết quả locality có thể rất khác.

## 14. ECS: grouping theo component và layout archetype

Trong **Entity–Component–System (ECS)**, các system có thể chỉ quan tâm entity mang những component nhất định.

Ví dụ:

~~~text
Archetype A: Position + Velocity
Archetype B: Position + Health
Archetype C: Position + Velocity + Health
~~~

System vật lý cần `Position + Velocity` có thể xử lý A và C, bỏ qua B. Nếu các entity của cùng archetype nằm trong những chunk liên tiếp, system không phải kiểm tra lại sự hiện diện component ở mỗi entity.

Đây là một dạng **sắp xếp theo khóa xử lý**: khóa là tập component/archetype, không chỉ một số nguyên.

**Lợi ích tiềm năng:** giảm phân nhánh, giảm lookup giữa component store và xử lý hàng loạt các cột liên quan.

**Chi phí:** khi entity thêm/xóa component, entity có thể phải chuyển archetype, copy dữ liệu và sửa ánh xạ `entityId → archetype/chunk/slot`. Trong một ECS khác dùng sparse set, các component có thể ở slot riêng; hệ thống phải join theo entity ID.

### 14.1. Đừng dùng slot của một component để đọc component khác

~~~text
Position store: ids [101, 205, 307]
Velocity store: ids [205, 307]
~~~

Entity `307` nằm ở Position slot `2` nhưng Velocity slot `1`. Sort Position store không tự sort Velocity store. Nếu system đọc Velocity bằng Position index, sẽ lấy dữ liệu sai.

**Phạm vi bất biến:** các cột trong **một SoA store** dùng slot chung; hai store ECS độc lập không mặc nhiên dùng slot chung. Quan hệ giữa chúng phải dựa trên ID hoặc layout archetype được thiết kế nhất quán.

## 15. Quan hệ và tham chiếu có thể bị hỏng sau reorder

Một mối nguy hiểm của sort vật lý là **index cũ không còn trỏ đúng entity**.

Giả sử đồ thị lưu cạnh theo dense index:

~~~text
ids ban đầu: [A, B, C]
edge: 0 -> 2     // A -> C
~~~

Sau reorder:

~~~text
newToOld = [2, 0, 1]
ids mới  = [C, A, B]
oldToNew = [1, 2, 0]
~~~

Cạnh `0 → 2` cũ **phải trở thành `1 → 0`** nếu vẫn lưu bằng slot. Nếu giữ `0 → 2`, nó biến thành `C → B` — hoàn toàn sai.

Nếu thay vào đó cạnh lưu `A → C` bằng ID logic, cạnh không phải đổi khi sort; chỉ index `ID → slot` cần được cập nhật để đọc dữ liệu ở vị trí mới.

Đối với những hệ có nhiều quan hệ và thay đổi layout thường xuyên, cách tổ chức **ID ổn định + chỉ mục dẫn tới dense position** có thể đơn giản hơn việc sửa mọi liên kết bằng số slot.

### 15.1. Cached index và layout version

Nếu consumer lưu `cachedIndex(id=307, slot=4)` rồi store sort, cached slot có thể lỗi thời. Có thể:

- Chỉ giữ ID qua các thao tác thay đổi layout.
- Tra lại `idToIndex[id]` sau sort/compact.
- Gắn cache với `layoutVersion` và vô hiệu hóa khi version đổi.
- Dùng stable handle/generation nếu cần vòng đời tham chiếu dài.

**Version check không thay thế đồng bộ nhiều luồng**: writer vẫn có thể đổi layout giữa việc reader kiểm tra version và đọc dữ liệu nếu không có lock, snapshot hoặc giao thức phù hợp.

## 16. Sắp xếp dữ liệu đang thay đổi theo thời gian

Nếu khóa xử lý hoặc vị trí sử dụng thay đổi liên tục, thứ tự mới nhanh chóng trở nên lỗi thời.

Ví dụ một entity di chuyển từ cell `(0,0)` sang `(10,10)`. Layout sort theo cell đã không còn phản ánh chính xác nhóm ô nếu không cập nhật vị trí của entity trong index hoặc sort lại.

Các chiến lược:

| Kiểu thay đổi | Cách tổ chức đáng cân nhắc |
| --- | --- |
| Dữ liệu hầu như tĩnh, xử lý rất nhiều lượt | Sort/compact một lần, tái sử dụng |
| Thay đổi theo batch định kỳ | Rebuild nhóm/index ở ranh giới batch |
| Ít entity đổi nhóm mỗi lượt | Cập nhật bucket hoặc di chuyển các entity bị đổi |
| Nhiều entity đổi nhóm liên tục | Có thể chấp nhận scan kèm điều kiện hoặc index động |
| Nhiều consumer cần thứ tự khác nhau | Giữ layout ổn định + view/index riêng |
| Đầu ra yêu cầu thứ tự gốc | Lưu `originalIndex` để dựng lại kết quả |

Khi di chuyển giữa nhóm, cần xác định **thứ tự đầu ra có ý nghĩa không**. Một `swap-remove` trong bucket rất nhanh nhưng không giữ thứ tự tương đối. Nếu thứ tự nghiệp vụ cần ổn định, chọn phương án khác hoặc giữ một khóa thứ tự độc lập.

## 17. Phân vùng, batch và xử lý song song

Grouping theo khóa thường tạo những **dải hoặc bucket độc lập** có thể phân cho worker:

~~~text
Kinds:
  MOVE   [0 .. 29999]
  HEAL   [30000 .. 54999]
  ATTACK [55000 .. 74999]
~~~

Nếu mỗi entity có thể xử lý độc lập và không ghi vào trạng thái chia sẻ không kiểm soát, hệ thống có thể dùng batch theo dải. Dữ liệu cùng loại giúp worker chạy một kernel đồng dạng.

Nhưng có ba điều kiện quan trọng:

1. **Phụ thuộc dữ liệu:** nếu hai entity cùng sửa một giá trị chung, không thể tự do chạy song song chỉ vì ở hai nhóm khác nhau.
2. **Cân bằng tải:** một nhóm 70.000 phần tử có thể nặng hơn các nhóm 2.000; chia đơn thuần mỗi loại cho một worker có thể tạo worker rảnh và worker quá tải.
3. **Chi phí chia/gộp:** với batch nhỏ, scheduling, đồng bộ và combine có thể lớn hơn phần tính toán.

Có thể chia tiếp một nhóm lớn thành nhiều chunk; nhưng các chunk phải giữ hợp đồng tương đương nếu cần combine kết quả hoặc bảo đảm thứ tự.

### 17.1. SIMD là cơ hội, không phải kết quả mặc định

Một nhóm dữ liệu có cùng kiểu và phép toán tuyến tính trên mảng primitive có thể tạo điều kiện cho vectorization:

~~~java
for (int i = start; i < end; i++) {
    values[i] += delta;
}
~~~

Tuy nhiên, không phải mọi JVM, CPU hoặc loop đều tự sử dụng SIMD; điều kiện nhánh, phụ thuộc dữ liệu và ngữ nghĩa floating-point có thể hạn chế tối ưu. **Grouping theo key** có thể làm một số loop dễ tối ưu hơn, nhưng phải xem mã thực thi và đo hiệu năng thay vì mặc định đã được vector hóa.

### 17.2. Sort theo cell có giúp truy vấn hàng xóm?

Đặt các entity cùng cell thành một đoạn liên tiếp có thể giúp tìm ứng viên trong một vùng, nhưng:

- Phải xác định tập cell cần đọc.
- Khi tìm lân cận, có thể phải xem các cell kề nhau.
- Phải kiểm tra vị trí thật để quyết định điều kiện hình học.
- Entity chuyển cell đòi cập nhật bucket/layout.
- Một cell quá đông có thể gây mất cân bằng hoặc số cặp ứng viên lớn.

Một cấu trúc spatial index đúng hợp đồng đôi khi có lợi hơn sort một lần theo tọa độ rồi giả định truy vấn vùng luôn nhanh.

## 18. Chọn khóa nhóm từ access trace và workload thực

Trước khi đổi layout, hãy mô tả:

1. **Ai là consumer?** Kernel theo kind, API theo ID, truy vấn theo cell, hay bộ xuất báo cáo?
2. **Mỗi consumer đọc những trường nào?** Chỉ `value`, hay cả ID/metadata?
3. **Thứ tự truy cập là gì?** Theo ID, theo cell, theo thời gian, theo tập component?
4. **Bao nhiêu lần mỗi giây?** Có nhiều lượt quét cùng dữ liệu không?
5. **Dữ liệu thay đổi bao nhiêu?** Giá trị đổi, kind đổi, cell đổi, thêm/xóa hàng?
6. **Đầu ra có phụ thuộc thứ tự không?** Reorder có an toàn về ngữ nghĩa?
7. **Một consumer được lợi thì consumer khác có bị thiệt?**
8. **Ngân sách RAM và GC** cho việc tạo permutation, copy cột và index phụ?
9. **Tập làm việc có vừa cache không?** Tối ưu locality của dữ liệu rất nhỏ có thể không thay đổi gì đáng kể.
10. **Tính đồng thời**: reader có thể quan sát một layout đang được rebuild không?

Bảng lựa chọn:

| Workload | Phương án đáng thử | Cảnh báo |
| --- | --- | --- |
| Ba loại tác vụ, quét lại nhiều lượt | Stable partition/buckets theo loại | Chi phí đổi loại; thứ tự nghiệp vụ |
| Nhiều loại, cần thứ tự xác định | Sort `(kind, id)` | `O(n log n)`; copy hoặc index |
| Truy vấn chủ yếu từng ID | ID-to-index/hash map | Reorder có thể không giúp |
| Truy vấn vùng không gian | Cell buckets/spatial ordering | Cập nhật khi di chuyển; kiểm tra lân cận |
| Một báo cáo ít chạy cần sort khác | Sorted view `order[]` | Truy cập gián tiếp |
| ECS system cần tập component | Archetype/chunk hoặc component query | Chuyển archetype |
| Dữ liệu lớn đọc vài cột | SoA/columnar layout | Chi phí chuyển đổi từ nguồn |
| Thứ tự sự kiện có ý nghĩa | Giữ thứ tự nguồn, dùng index phụ | Không được đảo luồng nghiệp vụ |

**Chọn bằng bằng chứng:** cách tổ chức tốt là cách giảm tổng chi phí mà vẫn giữ đúng ngữ nghĩa dữ liệu.

## 19. Benchmark hiệu năng một cách đáng tin

Để so sánh, nên tách **tính đúng đắn** khỏi **tốc độ**.

### 19.1. Kiểm tra kết quả trước

Với cùng đầu vào, so sánh:

- Baseline xử lý theo thứ tự gốc.
- Sort theo kind rồi xử lý từng nhóm.
- Sort theo cell rồi xử lý tác vụ liên quan tới cell.
- View theo index mà không di chuyển dữ liệu.

Nếu mọi phép tính độc lập theo entity, kết quả `Map<ID, Value>` phải trùng nhau sau các phép cập nhật tương đương. Nếu có tổng floating-point với thứ tự cộng thay đổi, cần có chính sách sai số/độ chính xác; không khẳng định kết quả bitwise giống nhau trong mọi cách gom nhóm.

### 19.2. Đo chi phí chuẩn bị riêng

Đo `Tprepare`:

- Thời gian tính khóa.
- Thời gian sort/bucket.
- Thời gian gather/copy.
- Thời gian xây lại map/index phụ.
- Số byte cấp phát và ảnh hưởng GC.

Rồi đo thời gian **xử lý mỗi lượt** trên bố trí mới và cũ. Cuối cùng tính thời gian cả chu kỳ sử dụng thật, bao gồm những lần dữ liệu thay đổi và phải rebuild.

### 19.3. Kiểm soát benchmark Java

Nên dùng một công cụ như **JMH** khi đo các kernel Java nhỏ. Đảm bảo:

- Warmup cho JIT và các profile cần thiết.
- Nhiều iteration/fork, không suy từ một lần `System.nanoTime()`.
- Giá trị kết quả được sử dụng để tránh dead-code elimination.
- Dữ liệu được chuẩn bị ngoài vùng đo nếu chỉ muốn đo hot loop.
- Cùng multiset và cùng phân bố kind/cell giữa các phương án.
- Thử nhiều kích thước, từ vừa cache đến lớn hơn cache.
- Dùng cùng phiên bản JVM, cấu hình CPU và điều kiện hệ thống khi so sánh.

Bộ đếm CPU, nếu hệ thống hỗ trợ, có thể giúp kiểm tra giả thuyết: cache misses, instruction count, branch misses, cycles, băng thông bộ nhớ. Nhưng các bộ đếm khác nhau theo kiến trúc và không tự chứng minh quan hệ nhân quả nếu nhiều biến cùng thay đổi.

### 19.4. Độ lệch phân bố khóa

Một dữ liệu có 90% entity thuộc kind `0` khác hẳn dữ liệu có ba kind phân bố đều. Nếu chỉ có một nhóm quá lớn, các nhóm khác gần như không có ích; nếu có nhiều nhóm rất nhỏ, chi phí khởi tạo kernel và phân vùng có thể cao.

Tương tự, một số cell đông đặc trong không gian khiến truy vấn vùng có lượng ứng viên lớn dù layout rất tốt. Benchmark nên phản ánh **phân bố khóa thực tế**, không chỉ số phần tử.

## 20. Những lỗi thường gặp

**Lỗi 1 — Sort vì nghĩ “đặt gần nhau chắc chắn nhanh hơn”.** Không xem workload, chi phí sort và số lượt tái sử dụng.

**Lỗi 2 — Group theo kind khi thứ tự thao tác có ý nghĩa.** Reorder có thể làm sai trạng thái nghiệp vụ.

**Lỗi 3 — Sort riêng một cột SoA.** ID và thuộc tính bị lệch. Phải dùng một hoán vị chung.

**Lỗi 4 — Quên rebuild `idToIndex` sau sort vật lý.** Tra ID trả slot cũ, có thể đọc sai entity.

**Lỗi 5 — Giữ tham chiếu dạng dense slot qua reorder.** Cần remap bằng `oldToNew`, tra lại ID hoặc vô hiệu hóa cache.

**Lỗi 6 — Gọi row-major sort là sắp theo khoảng cách Euclid.** Thứ tự một chiều chỉ là một heuristic về cục bộ không gian.

**Lỗi 7 — Duy trì layout không theo kịp việc đổi kind/cell.** Các giả định về nhóm đã lỗi thời.

**Lỗi 8 — Cho rằng sort view giống sort vật lý về locality.** View vẫn có truy cập gián tiếp, có thể rải rác.

**Lỗi 9 — Đo loop sau sort nhưng bỏ chi phí tạo sort.** Phương án toàn pipeline có thể chậm hơn.

**Lỗi 10 — Kết luận SoA/JIT luôn dùng SIMD.** Phải xác minh trên compiler/phần cứng cụ thể.

**Lỗi 11 — Tối ưu một consumer làm mọi consumer khác chậm đi.** Cần đo cả pipeline với các access pattern khác nhau.

**Lỗi 12 — Dùng `ConcurrentHashMap` rồi coi nhiều cột SoA an toàn khi reorder.** Map thread-safe không bảo đảm một snapshot gồm nhiều mảng đồng bộ.

**Lỗi 13 — Không kiểm tra ID trùng và permutation hợp lệ.** Có thể mất hoặc nhân row trong lúc gather.

**Lỗi 14 — Dùng `Map<ID, Value>` để so kết quả nhưng bỏ qua việc thứ tự đầu ra là một phần hợp đồng.** Test phải bao gồm thứ tự nếu consumer thực sự cần nó.

## 21. Bài tập thực hành

### 21.1. Bài tập 1 — Chọn khóa theo consumer

Cho dữ liệu:

~~~text
ID   kind   cellX   cellY
11   MOVE      0       0
22   HEAL      5       0
33   MOVE      0       1
44   ATTACK    0       0
55   HEAL      5       1
66   MOVE      1       0
~~~

Hãy thiết kế thứ tự phù hợp cho:

1. System chỉ xử lý MOVE hàng trăm lượt.
2. System truy vấn các entity theo từng cell.
3. API truy vấn một ID bất kỳ.
4. Báo cáo cần thứ tự ID tăng.
5. Tình huống phải phục vụ cả bốn consumer.

**Gợi ý:** system MOVE có thể dùng bucket theo kind; truy vấn vùng dùng spatial buckets; API dùng map ID-to-index; báo cáo dùng sorted view. Với nhiều consumer, một layout vật lý cộng các index phụ có thể tốt hơn đổi layout liên tục.

### 21.2. Bài tập 2 — Tính stable partition bằng tay

~~~text
keys = [2, 0, 1, 0, 2, 1, 0]
~~~

Hãy tính `counts`, `starts`, `newToOld` bằng stable counting partition cho ba loại `0,1,2`.

**Gợi ý:**

~~~text
counts = [3, 2, 2]
starts = [0, 3, 5]

newToOld = [1, 3, 6, 2, 5, 0, 4]
keys sau gather = [0, 0, 0, 1, 1, 2, 2]
~~~

### 21.3. Bài tập 3 — Đồng bộ các cột khi sort

Ban đầu:

~~~text
ids     = [A, B, C, D]
kinds   = [2, 0, 1, 0]
values  = [9, 5, 7, 2]
~~~

Sort theo `(kind, id)`. Hãy viết `newToOld`, `oldToNew`, các cột sau sort và `idToIndex` mới.

**Gợi ý:**

~~~text
newToOld = [1, 3, 2, 0]
oldToNew = [3, 0, 2, 1]

ids     = [B, D, C, A]
kinds   = [0, 0, 1, 2]
values  = [5, 2, 7, 9]

idToIndex = {B:0, D:1, C:2, A:3}
~~~

### 21.4. Bài tập 4 — Tính điểm hòa vốn

Giả sử một ứng dụng có:

~~~text
Tprepare = 20 ms
Told     = 8 ms mỗi lượt
Tnew     = 5 ms mỗi lượt
~~~

Hãy xác định số lượt tối thiểu để tổng thời gian sau sort **nhỏ hơn** trước sort. Sau đó thêm chi phí 2 ms/lượt của một consumer khác bị giảm locality và tính lại.

**Gợi ý:** chỉ xét consumer chính, cần `20 + 5k < 8k`, nên `k > 20/3` và số lượt nguyên tối thiểu là `7`. Nếu có thêm consumer tốn 2 ms/lượt thì thời gian sau là `20 + 7k`, cần `k > 20`, tức ít nhất `21` lượt.

### 21.5. Bài tập 5 — Không gian và chỉ mục

Entity có vị trí:

~~~text
E1 = (0.1, 0.1)
E2 = (1.9, 0.1)
E3 = (0.2, 1.8)
E4 = (9.0, 9.0)
~~~

Chia lưới thành ô kích thước 1 theo hai chiều; tính `cellX=floor(x)`, `cellY=floor(y)`, xây danh sách entity theo cell.

Sau đó trả lời:

- Nếu truy vấn quanh E1 bán kính 2, cần kiểm tra những cell nào?
- Việc sort theo `(cellY,cellX)` có thay thế kiểm tra khoảng cách thật không?
- Khi E1 di chuyển sang `(2.1,0.1)`, những index nào cần cập nhật?
- Một bucket theo cell có ưu điểm gì so với sort lại toàn bộ entity mỗi lần di chuyển?

**Gợi ý:** spatial bucket chỉ giúp chọn ứng viên; cần kiểm tra khoảng cách thật, nhất là quanh ranh giới cell. Di chuyển entity làm thay đổi membership trong bucket hoặc vị trí trong layout đã sort.

### 21.6. Bài tập 6 — Chứng minh kết quả độc lập thứ tự

Dùng `LocalityOrderingDemo` ở mục 10, thêm nhiều entity có kind và cell phân bố khác nhau. So sánh baseline với phiên bản sort kind bằng `Map<Long, Double>`.

Tiếp theo thay kernel thành một phép tính có **phụ thuộc thứ tự**, ví dụ một phép cập nhật giá trị chung không có tính kết hợp. Quan sát tại sao việc sort có thể làm đổi kết quả và nêu điều kiện để phép reorder hợp lệ.

**Gợi ý:** không phải mọi xử lý trong một batch đều giao hoán. Nếu mỗi phần tử cập nhật một trạng thái chung với quy tắc phụ thuộc thứ tự, không thể đảo thứ tự mà không định nghĩa cách combine hoặc ranh giới đồng bộ.

## 22. Câu hỏi tự kiểm tra

1. Spatial locality và temporal locality khác nhau thế nào?
2. Vì sao CPU cache làm vị trí và thứ tự truy cập dữ liệu trở nên quan trọng?
3. Khóa xử lý khác vị trí sử dụng ở mục tiêu tối ưu nào?
4. Khi nào grouping theo kind làm sai ngữ nghĩa nghiệp vụ?
5. Stable partition theo một miền khóa nhỏ có thể có độ phức tạp nào?
6. Vì sao sort riêng `kinds[]` trong SoA là sai?
7. `newToOld` và `oldToNew` khác nhau ra sao?
8. Sort view khác sort vật lý về chi phí di chuyển và locality?
9. Vì sao row-major spatial sorting không bảo đảm mọi điểm gần nhau đều kề nhau trong mảng?
10. Khi nào sắp data một lần có thể đáng giá cho hàng trăm lượt quét?
11. Thêm/xóa component ảnh hưởng layout archetype ECS như thế nào?
12. Vì sao cùng entity có thể ở các slot khác nhau giữa component store?
13. Nếu quan hệ lưu dense index, cần xử lý gì sau reorder?
14. Vì sao việc đổi `kind` hoặc `cell` làm một grouping trước đó có thể lỗi thời?
15. Những chỉ số nào cần đo ngoài thời gian của hot loop?
16. Tại sao chỉ giảm số lệnh `switch` chưa chứng minh branch predictor là bottleneck?
17. Trong hệ có nhiều consumer, phương án layout nào giúp tránh reorder vật lý liên tục?
18. Cách kiểm thử nào chứng minh sort không làm thay đổi dữ liệu theo ID?

## 23. Tổng kết

**Sắp xếp theo khóa xử lý** giúp đặt cạnh nhau những entity dùng chung một kernel hoặc quy tắc, có thể giảm phân nhánh trong vòng lặp nóng và hỗ trợ xử lý theo lô. **Sắp xếp theo vị trí sử dụng** đặt gần nhau những bản ghi thường được truy cập cùng nhau, chẳng hạn các entity trong cùng vùng không gian hoặc những đỉnh thường được duyệt cùng nhau trong đồ thị. Hai chiến lược đều nhằm nâng cao tính cục bộ, nhưng có thể tối ưu cho các consumer khác nhau.

Muốn đổi thứ tự an toàn, phải giữ **hợp đồng dữ liệu theo ID**, dùng **một hoán vị chung** cho mọi cột SoA, cập nhật `ID → slot` và mọi tham chiếu dựa trên slot hoặc chọn một sorted view không di chuyển dữ liệu. Khi khóa nhóm hoặc vị trí sử dụng thay đổi, phải cập nhật index, rebuild layout hoặc chấp nhận một chiến lược ít tái tổ chức hơn.

Trong **Data Oriented Programming**, hãy xác định access pattern, quyền sở hữu, tần suất sử dụng và yêu cầu thứ tự **trước khi sort**. AoS, SoA, ECS, batch, SIMD và spatial ordering là những công cụ để cân nhắc giữa dễ hiểu, tính đúng đắn, bộ nhớ và hiệu năng. Chỉ giữ một tối ưu khi **tổng lợi ích đo được** vượt chi phí chuẩn bị, duy trì và tác động tới các consumer khác.
