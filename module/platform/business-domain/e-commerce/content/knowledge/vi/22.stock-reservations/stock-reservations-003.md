# Phân biệt giữ chỗ tạm thời, phân bổ thực hiện và xuất kho

> **Trọng tâm bài học:** Phân biệt quyền dùng nguồn, kế hoạch thực hiện và bằng chứng xuất trên đúng phần số lượng của từng dòng đơn. **Nguyên tắc cốt lõi:** Một quyền chỉ được tính một lần; chuyển sang phân bổ hay xuất phải bảo toàn nguồn và lịch sử, không tự sinh thêm hàng hoặc làm mất cam kết đã chốt.

## Mục tiêu học tập

- Phân biệt giữ tạm, quyền theo đơn, phân bổ hiệu lực và chứng từ xuất bằng đối tượng sở hữu, bằng chứng và điều kiện kết thúc.
- Thiết kế quan hệ quyền cha–phân bổ con hoặc cơ chế chuyển quyền tương đương mà không trừ chồng cùng nguồn.
- Tính P, N, E, H, A và F trước/sau phân bổ, xuất từng phần, hủy và nhận trả theo đúng mô hình đã chọn.
- Đặc tả kết quả khi hết hạn cạnh tranh chấp nhận, hủy cạnh tranh xuất hoặc nhận lại thông báo của cùng chứng từ.
- Kiểm chứng đường đi từ lần xác nhận mua đến hàng và tiền bằng bảng tác động, hồ sơ đối chiếu và tiêu chí nghiệm thu.

## 1. Ba quyết định khác nhau đằng sau câu “hàng đã được giữ”

Một khách bắt đầu trả tiền cho chiếc bình cuối. Hệ thống tạm dành chiếc bình cho lần xác nhận đó trong một khoảng thời gian. Sau khi đơn được chấp nhận, kho chọn nơi lấy bình và ghép nó với một chiếc áo thành kiện giao. Đến lúc kiện thực sự rời kho, chứng từ xuất mới xác nhận nguồn hàng đã giảm theo quy ước của doanh nghiệp.

Ba sự việc có quan hệ nhưng không cùng ý nghĩa:

- **Giữ chỗ tạm thời:** bảo vệ một quyền dùng số lượng trong lúc một ý định mua còn đang được xử lý; có điều kiện hiệu lực và cách kết thúc rõ ràng.
- **Phân bổ thực hiện:** gắn phần nhu cầu của đơn với nguồn và công việc thực hiện cụ thể, chẳng hạn kho, lô, khu lấy hàng hoặc nhóm giao.
- **Xuất kho:** ghi nhận một biến động hàng thực tế theo điểm xuất đã định nghĩa, có chứng từ và số lượng; không chỉ là dự định sẽ lấy hàng.

Nếu dùng chung một cờ `reserved = true`, người vận hành không biết chiếc bình đang được khách cân nhắc, đã hứa cho một đơn, đã được kho chọn nguồn hay đã rời kho. Nếu giảm số khả dụng ở cả ba bước mà không hiểu các số lượng có chồng lấn hay không, một chiếc bình có thể bị trừ như ba chiếc. Ngược lại, xóa phân bổ rồi coi hàng đã tự do có thể bán lại một chiếc vẫn đang được cam kết cho khách khác.

Bài học xây dựng hợp đồng nghiệp vụ để phân biệt **quyền dùng nguồn**, **kế hoạch thực hiện** và **bằng chứng biến động**. Các mã, số tiền và chính sách trong bài là dữ kiện giả định để phân tích; tên gọi của một phần mềm không tự chứng minh nó vận hành theo đúng mô hình này.

## 2. Chốt nghĩa từng khái niệm trước khi nối thành luồng

### 2.1. Giữ chỗ tạm thời bảo vệ điều gì?

Giữ chỗ là quyền sử dụng một lượng nguồn trong một phạm vi và thời gian nhất định. Một bản giữ hợp lệ tối thiểu trả lời được:

| Câu hỏi | Dữ liệu hoặc quy tắc cần có |
| :--- | :--- |
| Giữ cho ai, cho việc gì? | Lần xác nhận mua, đơn hoặc phần dòng sở hữu quyền; không chỉ mã khách |
| Giữ cái gì? | Mã hàng, đơn vị tính, số lượng và nguồn hoặc bể nguồn được bảo vệ |
| Có làm người khác không được dùng không? | Cửa quyết định tại nguồn và cơ chế giảm nguồn còn có thể cấp |
| Hiệu lực từ khi nào đến khi nào? | Mốc bắt đầu, mốc hết hạn hoặc điều kiện kết thúc; nguồn thời gian dùng để chốt |
| Khi gửi lại thì sao? | Cùng lần giữ không tạo thêm quyền hoặc kéo dài hạn một cách ngầm định |
| Khi có kết quả mua thì sao? | Chuyển sang quyền của đơn, giải phóng, chờ đối chiếu hoặc xử lý ngoại lệ |

Một lời nhắc “còn 1 sản phẩm” hoặc nút đếm ngược trên màn hình không phải bằng chứng có quyền giữ. Bằng chứng phải là kết quả cấp quyền hợp lệ tại nguồn nghiệp vụ, được liên kết về đúng lần xác nhận mua.

**Giữ tạm không đồng nghĩa chấp nhận đơn.** Cửa hàng có thể còn phải xác nhận giá, lượt mã ưu đãi, địa chỉ, phương thức giao hoặc điều kiện tiền. Cũng không suy ngược rằng mọi đơn đã chấp nhận đều được giữ hàng sẵn: mô hình đặt trước hoặc chờ hàng cần một hợp đồng khác, ghi rõ nguồn tương lai và nghĩa vụ đang chờ.

### 2.2. Phân bổ thực hiện bảo vệ điều gì?

Phân bổ thực hiện trả lời: **Phần hàng đã hứa này sẽ được thực hiện từ đâu và trong công việc nào?**

Ví dụ, dòng `L-A` gồm hai áo có thể có:

- Một quyền giữ cấp kho bảo vệ tổng hai áo.
- Phân bổ `AL-1` cho một áo từ lô A1 vào nhóm giao F1.
- Phân bổ `AL-2` cho một áo từ lô A2 vào nhóm giao F2.

Hai phân bổ là cách thực hiện cùng quyền hai áo, không phải hai quyền mới cộng thêm vào quyền cha. Mức chi tiết cần thiết phụ thuộc sản phẩm và vận hành: có thể chốt kho trước rồi chọn lô sau, nhưng phải biết ai chịu trách nhiệm bảo đảm nguồn không bị dùng hai lần.

Phân bổ cũng không luôn là một cam kết cứng. Một phương án kho “đề xuất” chưa khóa nguồn khác với phân bổ hiệu lực đã được nguồn chấp thuận. Bài dùng từ **phân bổ hiệu lực** cho kế hoạch đã đáp ứng điều kiện bảo vệ được công bố; các phương án dự kiến phải mang nhãn riêng.

### 2.3. Xuất kho xác nhận điều gì?

Xuất kho là một sự thật biến động hàng theo quy ước nghiệp vụ. Hồ sơ cần chỉ rõ mã chứng từ, nguồn, thời điểm hiệu lực, dòng hoặc phần lượng liên quan và bằng chứng thực hiện.

Doanh nghiệp phải chốt **điểm nào được tính là xuất**. Ví dụ trong bài, xuất có hiệu lực khi bàn giao kiện ra khỏi kho được xác nhận bằng chứng từ. Việc chuyển áo từ kệ sang bàn đóng gói vẫn là di chuyển nội bộ; chưa làm giảm tổng vật lý của kho theo quy ước này.

Một doanh nghiệp có thể chọn điểm ghi nhận khác. Khi đó cần điều chỉnh bảng tác động và cách đối chiếu, không lấy bảng của bài áp thẳng vào hệ thống. Đặc biệt phải tách:

- Yêu cầu xuất đã tạo.
- Công việc lấy hàng đã nhận.
- Hàng đã được lấy hoặc đóng gói.
- Chứng từ xuất đã có hiệu lực.
- Hãng vận chuyển đã nhận, đã giao hoặc đã trả lại.

**Có mã phiếu không chứng minh hàng đã xuất.** Phiếu nháp, phiếu thất bại và phiếu đã xác nhận có ý nghĩa khác nhau.

## 3. So sánh trên cùng một phần số lượng

| Trục so sánh | Giữ tạm | Phân bổ thực hiện | Xuất kho có hiệu lực |
| :--- | :--- | :--- | :--- |
| Câu hỏi chính | Nguồn này đang được bảo vệ cho lần xử lý nào? | Nhu cầu sẽ được thực hiện từ nguồn và nhóm nào? | Lượng hàng nào đã biến động ra khỏi nguồn? |
| Chủ thể điển hình | Lần xác nhận mua; đôi khi là phiên đặt hàng | Đơn, phần dòng, nhóm giao, công việc kho | Chứng từ xuất và dòng biến động |
| Mức nguồn | Có thể giữ theo bể mã hàng/kho | Thường cụ thể hơn: kho, lô, vị trí hoặc nhóm | Nguồn thực tế đã xuất, đủ để đối chiếu |
| Có phải sự thật hàng đã rời kho? | Không | Không | Có, theo điểm xuất đã chốt |
| Có thể tự hết hạn? | Có nếu chính sách quy định | Không mặc định; phụ thuộc trạng thái và hợp đồng | Không; chứng từ đã có hiệu lực không tự biến mất khi hết giờ |
| Gửi lại cùng thao tác | Trả đúng quyền đã cấp hoặc kết quả cuối | Không tạo thêm phân bổ cùng tác động | Không ghi thêm một biến động cho cùng chứng từ |
| Khi hủy | Chỉ giải phóng lượng còn hiệu lực | Gỡ hoặc chuyển kế hoạch có kiểm soát | Không xóa lịch sử; xử lý thu hồi, hoàn nhập hoặc điều chỉnh theo bằng chứng |
| Quan hệ với tiền | Không tự chứng minh đã thu | Không tự chứng minh đủ điều kiện thu | Không tự chứng minh khách đã trả, nhất là COD |

Một dòng số lượng lớn có thể đồng thời ở nhiều giai đoạn. Với bốn áo, hai đã xuất, một đã phân bổ và một còn giữ chưa phân bổ, cả ba phát biểu đều đúng nếu mỗi phát biểu nói về phần lượng tương ứng. Không được buộc cả dòng chỉ chọn một nhãn để rồi mất dấu một phần.

Mặt khác, **cùng một chiếc** có thể vừa thuộc quyền giữ đang hiệu lực vừa có phân bổ. Đây là hai quan hệ chồng lấn có chủ ý. Không được cộng các nhãn để tính tổng hàng bị chiếm.

## 4. Chọn mô hình bảo vệ nguồn, không đoán từ tên trường

### 4.1. Mô hình tham chiếu: phân bổ nằm trong quyền giữ

Bài dùng mô hình sau cho hàng sẵn:

1. Lần xác nhận mua được cấp quyền giữ tạm.
2. Khi đủ điều kiện chấp nhận, quyền được chuyển về đơn mà không tạo khoảng trống cho người khác lấy nguồn.
3. Kho phân bổ một phần hoặc toàn bộ quyền đang còn hiệu lực vào các nhóm thực hiện.
4. Khi xuất từng phần, lượng quyền chưa xuất giảm đúng bằng lượng đã xuất; vật lý đủ điều kiện cũng giảm theo chứng từ.
5. Phần bị hủy trước xuất chỉ được giải phóng khi xác nhận chưa có tác động xuất mâu thuẫn.

Trong mô hình này, phân bổ là **con của cùng quyền nguồn**. Không giảm khả dụng thêm một lần chỉ vì đã biết lô lấy hàng.

Một số nơi gọi quyền sau chấp nhận là “giữ chắc”, “cam kết theo đơn” hoặc “dành hàng”. Tên nào cũng được nếu phân biệt được với quyền tạm đã hết hạn và chứng minh được sự chuyển tiếp.

### 4.2. Mô hình thay thế: phân bổ tiếp nhận trách nhiệm giữ nguồn

Có hệ thống kết thúc quyền tạm và chuyển toàn bộ trách nhiệm bảo vệ sang phân bổ. Mô hình này không sai, nhưng phải chứng minh:

- Trong lúc chuyển không có một khoảng trống khiến cả người mua khác cũng được cấp nguồn.
- Không có giai đoạn cả quyền tạm và phân bổ cùng bị trừ như hai khoản độc lập.
- Phần chưa phân bổ hết vẫn có nguồn bảo vệ hoặc được công bố là đang thiếu; không âm thầm mất quyền.
- Thông báo hết hạn của quyền tạm cũ không được giải phóng phần đã chuyển thành phân bổ hiệu lực.

Đây là khác biệt về **chủ thể nắm quyền nguồn**, không phải lý do để bỏ phương trình bảo toàn.

### 4.3. Nếu đơn không có bước giữ tạm

Đơn từ nhân viên hoặc kênh đối tác có thể được chấp nhận và phân bổ trực tiếp. Không cần tạo một bước giữ tạm giả chỉ để giống sơ đồ. Tuy nhiên vẫn cần xác định thao tác nào thực sự chiếm nguồn và cách chống cấp trùng khi nhiều kênh cùng nhận đơn.

Đặc tả nên ghi rõ các đường vào hợp lệ. Không dùng sự vắng mặt của bản giữ tạm làm bằng chứng rằng phân bổ không chiếm hàng, hoặc rằng đơn được phép lấy nguồn đã thuộc người khác.

## 5. Bất biến số lượng: một quyền chỉ được tính một lần

### 5.1. Công thức theo mô hình tham chiếu

Trong một phạm vi mã hàng–kho và cùng mốc hiệu lực, đặt:

- `P`: lượng vật lý đang ở kho.
- `N`: phần vật lý không được bán, gồm hỏng, cách ly hoặc chờ kiểm tra theo chính sách; các loại này phải không trùng nhau khi cộng.
- `E = P - N`: lượng vật lý đủ điều kiện trong giả định đơn giản của bài.
- `H`: quyền nguồn đang hiệu lực, chưa xuất, được bảo vệ cho các lần mua hoặc đơn.
- `A`: phần của H đã có phân bổ thực hiện hiệu lực.
- `F`: lượng còn có thể cấp cho nhu cầu mới.

Với giả định không có dự phòng, nguồn tương lai hay quyền ngoại lệ:

```text
0 <= A <= H <= E
F = E - H
H = phần chưa phân bổ + phần đã phân bổ nhưng chưa xuất
```

Không dùng `F = E - H - A`, vì A đã nằm trong H. Nếu chọn mô hình phân bổ thay quyền giữ, phải lập các tập lượng không chồng lấn rồi trừ đúng hợp của chúng.

Các bất biến trên không che giấu một sai lệch thực tế. Nếu kiểm kê phát hiện E thấp hơn H, hệ thống đang có thiếu nguồn đã cam kết. Cần cảnh báo và xử lý phần thiếu, không tự đổi số vật lý hoặc xóa quyền của khách để buộc công thức đẹp.

### 5.2. Tại thời điểm xuất

Xuất hợp lệ một áo đang được bảo vệ làm hai phần thay đổi cùng ý nghĩa nghiệp vụ:

```text
E sau xuất = E trước xuất - 1
H sau xuất = H trước xuất - 1
F sau xuất = (E trước xuất - 1) - (H trước xuất - 1)
           = F trước xuất
```

Khả dụng cho người mua mới không tăng chỉ vì đơn cũ đã rời kho. Chiếc áo đã không còn trên kệ. Cũng không giảm thêm lần nữa nếu nó đã bị loại khỏi nguồn tự do từ lúc cấp quyền.

Nếu cập nhật hai phía đến các màn hình khác nhau ở các thời điểm khác nhau, cần biểu diễn trạng thái đang đối chiếu và căn cứ mốc dữ liệu. Không được lấy một số E mới với H cũ rồi coi đó là kết luận đủ để cấp thêm nguồn. Phân tích nghiệp vụ phải chốt cửa cấp quyền chịu trách nhiệm kiểm soát, không chỉ yêu cầu “đồng bộ nhanh”.

### 5.3. Theo dòng đơn và lịch sử thực hiện

Với phạm vi nghĩa vụ giao gốc của một dòng, đặt Q là số lượng được chấp nhận ban đầu, C là lượng hủy hợp lệ trước xuất, X là lượng đã xuất cho nghĩa vụ gốc theo chứng từ hợp lệ, U là lượng còn phải thực hiện:

```text
Q = C + X + U
```

Phương trình trên giữ lịch sử xuất cho nghĩa vụ gốc, không giảm X chỉ vì có trả hàng sau đó. Nếu phát sinh nghĩa vụ giao bù hoặc đổi hàng, phải nhận diện nghĩa vụ và phân bổ thực hiện riêng, không cộng mọi lần xuất vào X rồi so với Q ban đầu. Hàng trả có hồ sơ riêng để phân biệt đã xuất, đã giao, đã nhận trả và đã nhập bán lại. Một chiếc đã xuất rồi bị thu hồi không tự trở thành “chưa từng xuất”.

Trong mô hình hàng sẵn của bài, U được bảo vệ bằng quyền chưa xuất. Nếu thiếu hoặc mất nguồn, phải tách phần đang thiếu khỏi phần có quyền bảo vệ; không thể vừa nói toàn bộ U đã được bảo vệ vừa không có đủ nguồn tương ứng.

## 6. Vòng đời cần thể hiện ở từng đối tượng

### 6.1. Giữ tạm và quyền của đơn

Các trạng thái nên mô tả được ít nhất:

| Đối tượng | Trạng thái hoặc kết quả cần phân biệt | Điều không được suy diễn |
| :--- | :--- | :--- |
| Yêu cầu giữ | Đã nhận, đang xử lý, bị từ chối, đã cấp | Đã nhận không phải đã giữ |
| Quyền tạm | Còn hiệu lực, hết hạn, giải phóng, chuyển về đơn | Chuyển về đơn không phải nguồn tự do |
| Quyền theo đơn | Chưa phân bổ, phân bổ một phần/toàn phần, đã dùng một phần, đã kết thúc | Có đơn không chứng minh mọi phần đều còn được bảo vệ |
| Giải phóng | Đề nghị, đang chờ xác minh, đã giải phóng, xung đột | Nhấn hủy không chứng minh nguồn đã được trả |

Không nhất thiết dùng đúng các nhãn này. Yêu cầu cốt lõi là đọc được lượng còn hiệu lực và lý do quyền kết thúc. Một trường `expired = true` không đủ nếu không biết quyền đã chuyển về đơn trước lúc hết hạn hay chưa.

### 6.2. Phân bổ và công việc kho

Phân bổ cần liên kết đơn, dòng, lượng, nguồn và nhóm giao. Các kết quả hữu ích gồm đề xuất, hiệu lực, đang lấy, đã lấy, gỡ, chuyển nguồn và đã xuất từng phần. Không nên dùng “đã phân bổ” để mặc định kho có quyền xuất bất chấp yêu cầu khóa, hủy hoặc thiếu điều kiện tiền.

Khi đổi nguồn, phân bổ mới chỉ trở thành hiệu lực sau khi đáp ứng điều kiện nguồn và quyền thay đổi. Lịch sử cần giữ quan hệ thay thế, không để cả bản cũ và mới được cộng vào tổng lượng cần lấy.

### 6.3. Chứng từ xuất

Chứng từ cần có trạng thái nháp, đã xác nhận hoặc kết quả lỗi phù hợp. Sau khi đã có hiệu lực, thông báo gửi lại chỉ tham chiếu cùng tác động. Nếu phát hiện ghi sai, xử lý bằng chứng từ hoặc quyết định điều chỉnh có thẩm quyền, không xóa dòng lịch sử rồi dựng lại như chưa từng xảy ra.

Một phiếu có nhiều dòng hoặc kiện có thể xuất từng phần. Phải xác định đơn vị hoàn thành để không chuyển cả phiếu sang “đã xuất đủ” khi chỉ một dòng thành công.

### 6.4. Sơ đồ quyền và bằng chứng theo mô hình tham chiếu

Sơ đồ dưới đây áp dụng cho cùng phần lượng ở nguồn hàng sẵn; mỗi nhánh phải được kiểm tra bằng quyết định có hiệu lực, không chọn theo thứ tự thông báo vừa đến.

```mermaid
flowchart TD
    R["Lần xác nhận mua và nguồn yêu cầu"] --> V{"Nguồn cấp được quyền hợp lệ?"}
    V -- "Không" --> N["Từ chối hoặc đề xuất phương án khác"]
    V -- "Có" --> T["Quyền tạm còn hiệu lực"]
    T --> C{"Kết quả tại cửa chấp nhận và hết hạn?"}
    C -- "Chưa rõ" --> U["Đối chiếu và chặn cấp trùng phần đang tranh chấp"]
    C -- "Hết hạn trước" --> E["Giải phóng phần chưa chuyển hoặc chưa dùng"]
    C -- "Chấp nhận trước" --> O["Chuyển quyền về đơn không đổi tổng H"]
    O --> A["Phân bổ con trong H và không trừ F thêm"]
    A --> D{"Quyết định cho phần lượng chưa xuất?"}
    D -- "Hủy hợp lệ" --> F["Nhả đúng quyền còn ở nguồn và gỡ phân bổ"]
    D -- "Xuất hợp lệ" --> I["Chứng từ xuất giảm P và dùng H cùng lượng"]
    I --> L["Giữ lịch sử xuất và nhận diện chứng từ lặp"]
    L --> B["Nhận trả vào nhóm chờ kiểm tra nếu có"]
    B --> Q["Chất lượng quyết định bán lại và tiền theo hồ sơ riêng"]
```

Gỡ riêng phân bổ để chọn lô lại quay về quyền chưa phân bổ, không đi vào nhánh nhả quyền cho người mua mới. Bản tin cũ hoặc gửi lại phải tra kết quả của đúng quyền/chứng từ trước khi áp dụng sơ đồ, không khởi tạo lại toàn bộ luồng. Với nguồn bị chặn, bước đối chiếu cần khoanh phần thiếu và nguồn thay thế; trạng thái “chưa rõ” không có nghĩa được giữ vô hạn hoặc tự xóa quyền, mà phải có người chịu trách nhiệm và hạn xử lý.

## 7. Bảng tác động giúp các bên nhìn cùng một sổ

Bảng dưới đây dùng mô hình A nằm trong H và điểm xuất là bàn giao khỏi kho. Các hàng mô tả một tác động hợp lệ đã được chốt, không phải lúc mới bấm nút.

| Sự kiện hiệu lực | P | N | H chưa xuất | A hiệu lực chưa xuất | Khả dụng F | Ghi chú |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Cấp quyền tạm 1 | Giữ | Giữ | Tăng 1 | Giữ | Giảm 1 | Kiểm tra nguồn cấp quyền |
| Chuyển quyền tạm 1 về đơn | Giữ | Giữ | Không đổi tổng | Giữ | Giữ | Đổi chủ thể/phân loại, không nhả rồi xin lại tùy tiện |
| Phân bổ 1 trong quyền đang giữ | Giữ | Giữ | Giữ | Tăng 1 | Giữ | Chọn nguồn của quyền có sẵn |
| Gỡ phân bổ 1 nhưng vẫn giữ cam kết | Giữ | Giữ | Giữ | Giảm 1 | Giữ | Chưa tạo quyền bán thêm |
| Xuất 1 đã phân bổ và bảo vệ | Giảm 1 | Giữ | Giảm 1 | Giảm 1 | Giữ | Giảm vật lý và dùng quyền cùng phạm vi |
| Giải phóng 1 chưa xuất hợp lệ | Giữ | Giữ | Giảm 1 | Giảm nếu có | Tăng 1 | Chỉ khi phần đó thật sự còn ở nguồn đủ điều kiện |
| Nhận trả 1, còn chờ kiểm tra | Tăng 1 | Tăng 1 | Giữ | Giữ | Giữ | Chưa được bán lại |
| Kiểm tra đạt, mở bán lại 1 | Giữ | Giảm 1 | Giữ | Giữ | Tăng 1 | Không hồi sinh quyền cũ đã dùng |
| Nhận kết quả hoàn tiền | Giữ | Giữ | Giữ | Giữ | Giữ | Tiền không chứng minh hàng đã về |

“Giữ” trong bảng nghĩa là không đổi, không phải tạo thêm bản giữ chỗ. Khi có dự phòng hoặc hàng nguồn tương lai, mở rộng bảng bằng các nhóm lượng cụ thể. Không thêm một cột rồi trừ nó vào mọi công thức mà không kiểm tra quan hệ chồng lấn.

## 8. Ví dụ hoàn chỉnh: một quyền, hai lần giao và một lần trả

### 8.1. Dữ kiện và chính sách

Cửa hàng có kho K1. Tại mốc đầu:

| Mã hàng | P vật lý | N không được bán | E đủ điều kiện | H đang hiệu lực | F còn cấp được |
| :--- | ---: | ---: | ---: | ---: | ---: |
| AO-M | 10 | 1 | 9 | 0 | 9 |
| BINH-500 | 1 | 0 | 1 | 0 | 1 |

Chiếc áo thuộc N bị cách ly từ trước, không phải hàng của đơn đang phân tích. Không có dự phòng khác, nguồn đang về hoặc đơn nhận chờ.

Lần xác nhận `PI-2203` gồm hai áo AO-M giá 300.000 đồng/áo và một bình giá 200.000 đồng. Giảm cấp đơn 80.000 đồng được phân bổ theo tỷ lệ giá hàng: 60.000 cho dòng áo, 20.000 cho bình. Tiền thực trả của mỗi áo là 270.000, bình là 180.000. Phí giao một lần cho toàn đơn là 30.000. Các giá trị đã là số tiền dùng để chốt trong ca, không cộng thêm thuế hay phụ phí khác.

```text
Tiền hàng trước giảm = 2 × 300.000 + 200.000 = 800.000
Tiền hàng sau giảm   = 800.000 - 80.000 = 720.000
Tổng khách trả       = 720.000 + 30.000 = 750.000
```

Chính sách ca: đủ hàng và lượt ưu đãi được bảo vệ, tiền thu thành công theo mô hình trả trước thì mới chấp nhận đơn. Quyền tạm sau chấp nhận chuyển về đơn, không tự hết hạn theo đồng hồ giỏ. Cho phép chia giao, không thu thêm phí vì chia kiện. Trả một áo đủ điều kiện hoàn 270.000 theo phân bổ gốc, không hoàn phí giao và không xét lại ưu đãi phần khách giữ. Hàng nhận trả chỉ mở bán lại sau kiểm tra đạt.

### 8.2. Giữ tạm rồi chuyển quyền mà không tạo thêm hàng bị chiếm

Nguồn cấp hồ sơ `H-2203` gồm thành phần H-2203-A cho hai áo và H-2203-B cho một bình. Các số H và F luôn được tính riêng theo mã hàng–kho, không cộng áo với bình thành một nguồn thay thế được cho nhau. Trước khi có kết quả chấp nhận, quyền tạm còn hiệu lực làm F của áo còn 7, bình còn 0. Một khách khác yêu cầu giữ cùng chiếc bình bị từ chối theo chính sách không nhận chờ của ca.

Sau khi các điều kiện đạt, tạo kết quả chấp nhận `O-2203` liên kết `PI-2203` và chuyển `H-2203` thành quyền của đơn. Tổng H vẫn là hai áo, một bình. Không thực hiện chuỗi “xóa H, cộng lại F, rồi tạo một H mới khi có thể”. Chuỗi đó sẽ mở cửa cấp nhầm chiếc bình cho khách khác nếu các bước bị tách rời mà không bảo vệ việc chuyển.

Gửi lại cùng lần xác nhận, cùng nội dung trả về O-2203 và quyền đã có. Cả sổ đơn, sổ quyền hàng, lượt ưu đãi và khoản thu đều không tăng lần nữa. Một đơn không bị tạo trùng chưa đủ chứng minh ba sổ còn lại cũng đúng.

### 8.3. Phân bổ vào hai nhóm giao

Kho chốt:

| Phân bổ | Nhóm giao | Phần đơn | Số lượng | Nguồn thực hiện | Quyền nguồn gốc |
| :--- | :--- | :--- | ---: | :--- | :--- |
| AL-1 | F1 | L-A áo | 1 | K1, lô A1 | H-2203-A |
| AL-2 | F1 | L-B bình | 1 | K1, lô B1 | H-2203-B |
| AL-3 | F2 | L-A áo | 1 | K1, lô A2 | H-2203-A |

Lô A1 và A2 là nguồn đủ điều kiện đã kiểm tra. Phân bổ áo cộng lại bằng hai, nằm trong H-2203-A có lượng hai. Bản giữ cha không bị trừ thêm hai lần. Sau phân bổ, P, N, H và F ở cấp mã hàng–kho đều không đổi.

Nếu kho gỡ AL-3 để chọn lô khác nhưng chưa có lần xuất nào, H-2203-A vẫn bảo vệ cả hai áo, trong đó một áo trở về trạng thái chưa phân bổ lô. Màn hình không được đổi F từ 7 thành 8 chỉ vì tạm thời không còn phân bổ lô cho phần này.

### 8.4. Xuất hai lần

Khi F1 bàn giao, chứng từ `ISS-1` ghi một áo và một bình. Kho giảm vật lý đúng phần đã xuất, đồng thời dùng quyền tương ứng; AL-1 và AL-2 không còn lượng chưa xuất. AL-3 cho F2 vẫn còn.

Khi F2 bàn giao, `ISS-2` ghi áo còn lại. Hai chứng từ khác nhau cùng tham chiếu L-A nhưng không xuất trùng, vì mỗi chứng từ dùng một phần số lượng khác nhau. Việc nhận lại thông báo `ISS-1` không được ghi thêm một áo và một bình.

| Mốc | P áo | N áo | H áo chưa xuất | A áo chưa xuất | F áo | P bình | H bình chưa xuất | F bình |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Đầu ca | 10 | 1 | 0 | 0 | 9 | 1 | 0 | 1 |
| H-2203 được cấp | 10 | 1 | 2 | 0 | 7 | 1 | 1 | 0 |
| Chuyển về O-2203 | 10 | 1 | 2 | 0 | 7 | 1 | 1 | 0 |
| Phân bổ F1/F2 | 10 | 1 | 2 | 2 | 7 | 1 | 1 | 0 |
| ISS-1 hiệu lực | 9 | 1 | 1 | 1 | 7 | 0 | 0 | 0 |
| ISS-2 hiệu lực | 8 | 1 | 0 | 0 | 7 | 0 | 0 | 0 |

Lịch sử đã xuất là hai áo và một bình. Sau khi có bằng chứng giao thành công, lịch sử đã giao cũng là hai áo và một bình. Hai số này được giữ riêng vì ở một ca giao thất bại, xuất không tự chứng minh khách đã nhận.

### 8.5. Nhận trả và hoàn tiền không quay ngược các sự thật cũ

Khách trả chiếc áo đã giao ở F2. Hồ sơ `R-1` nối về L-A và phần giao từ ISS-2/F2; nhận trả `REC-1` ghi một áo. Lúc vừa nhận:

- P áo tăng từ 8 lên 9.
- N áo tăng từ 1 lên 2, gồm áo cách ly cũ và áo trả đang chờ kiểm tra.
- E vẫn bằng 7, H bằng 0 và F vẫn bằng 7.
- Lịch sử đã xuất hai áo không bị sửa thành một; lịch sử đã giao hai áo cũng không bị xóa.

Kiểm tra đạt cho áo trả, N giảm về 1 và F tăng lên 8. Nếu không đạt, áo tiếp tục nằm ở nhóm không được bán hoặc đi theo luồng xử lý hỏng; không tăng F.

Quyết định hoàn `AP-R1` là 270.000. Khi giao dịch `RF-1` thành công, thu ròng là 480.000, bằng áo khách giữ 270.000 + bình 180.000 + phí giao 30.000. Quyết định hoàn, giao dịch hoàn, chứng từ nhận trả và kết quả chất lượng là bốn bằng chứng khác nhau. Dù ca chính yêu cầu kiểm tra trước khi hoàn, không được lập trình một tác động tiền tự cộng tồn mà bỏ qua chứng từ hàng.

### 8.6. Nhánh độc lập: hủy chiếc áo F2 trước xuất

Nhánh này thay thế đoạn ISS-2 và trả hàng, không cộng chung với ca chính. Sau ISS-1, khách đề nghị hủy áo ở F2. Nếu tại điểm chốt xác minh F2 chưa xuất và quyền hủy hợp lệ:

- Hủy phần một áo, gỡ AL-3 và giải phóng đúng một quyền chưa xuất.
- P áo giữ 9, N giữ 1, H giảm từ 1 về 0 nên F tăng từ 7 lên 8.
- Lượng áo của đơn: Q bằng 2, C bằng 1, X bằng 1, U bằng 0.
- Hoàn 270.000 từ khoản thu gốc; không tạo chứng từ nhận trả vì chiếc áo này chưa ra khỏi kho.

Nếu ISS-2 đã có hiệu lực trước khi chốt hủy, không được xử lý như nhánh trên. Cần trả kết quả không còn đáp ứng hủy trước xuất hoặc mở luồng thu hồi/đổi trả theo chính sách. Không giải phóng một chiếc đã rời kho như hàng còn nằm sẵn để bán.

### 8.7. Bản bàn giao cuối và lý do chọn thiết kế

Với **ca chính** đã giao đủ, nhận trả một áo, kiểm tra đạt và hoàn thành công, hồ sơ sau là đầu ra để đội sản phẩm, kho và tài chính cùng nghiệm thu. Nhánh hủy F2 ở mục 8.6 không được cộng vào hồ sơ này.

| Phạm vi bàn giao | Kết quả cuối của ca chính | Căn cứ và phép kiểm chứng |
| :--- | :--- | :--- |
| Lần mua và quyền nguồn | PI-2203 → O-2203; một H-2203 với hai thành phần theo mã hàng | Gửi lại cùng nội dung vẫn trả đơn và quyền cũ; không phát sinh thêm lượt ưu đãi hoặc khoản thu |
| L-A áo | Q = 2, C = 0, X = 2, U = 0; đã nhận trả 1 | ISS-1 và ISS-2 dùng hai phần lượng khác nhau; REC-1 trỏ ISS-2/F2, không sửa X thành 1 |
| L-B bình | Q = 1, C = 0, X = 1, U = 0 | ISS-1 dùng H-2203-B một lần; không có nguồn cho người mua cạnh tranh |
| Quyền và kế hoạch còn mở | H và A chưa xuất đều 0 cho cả hai mã | Không còn quyền treo của hàng đã xuất; AL-1/AL-2/AL-3 vẫn được giữ trong lịch sử |
| Nguồn áo sau kiểm tra | P = 9, N = 1, E = 8, H = 0, F = 8 | Áo cách ly cũ vẫn thuộc N; áo trả chỉ tăng F sau kết quả đạt |
| Nguồn bình | P = 0, N = 0, H = 0, F = 0 | Xuất có hiệu lực giảm đúng vật lý và dùng quyền; gửi lại ISS-1 không đổi số |
| Tiền | Thu 750.000, hoàn thành công 270.000, thu ròng 480.000 | RF-1 dựa trên AP-R1 và giá gốc của áo; 480.000 = 270.000 + 180.000 + 30.000 |

Bốn lựa chọn thiết kế cần giải thích khi bàn giao:

1. **Giữ H làm mẫu số nguồn liên tục:** quyền tạm chuyển về đơn thay vì nhả rồi giữ lại, vì bình cuối có thể bị khách khác lấy trong khoảng trống. Thông báo hết hạn cũ phải nhận ra phần đã chuyển.
2. **Cho A nằm trong H:** phân bổ xác định lô và nhóm giao của cùng nhu cầu; không tạo thêm nguồn bị chiếm. Nhờ đó gỡ AL-3 không tự mở bán một áo vẫn đang được hứa.
3. **Nối xuất với đúng phần quyền và chứng từ:** ISS-1 và ISS-2 làm giảm vật lý, H và A ở từng phần; danh tính tác động ngăn ba thông báo tạo ba lần xuất, nhưng vẫn cho phép hai lần xuất thật trên L-A.
4. **Tách hậu mãi khỏi việc dùng quyền gốc:** nhận trả, kiểm tra để bán lại và hoàn tiền giải quyết ba câu hỏi khác nhau. Giữ lịch sử xuất giúp truy nguồn trả; kiểm tra chất lượng quyết định F, còn giá đã chốt quyết định 270.000 được hoàn.

Nhánh biên để thử ngay trên bộ bàn giao: nếu REC-1 đã nhận nhưng áo trả **không đạt**, P áo vẫn 9, N áo bằng 2, E và F bằng 7; không có quyền cũ nào hồi sinh. Việc có hoàn 270.000 hay không phải theo quyết định hậu mãi và chính sách đã công bố, không suy từ khả năng bán lại. Theo chính sách ca chính, bước duyệt hoàn cần căn cứ kiểm tra; chưa có quyết định đủ điều kiện thì chưa được tự kết luận RF-1 thành công. Một báo cáo vừa ghi F bằng 8 vừa không có kết quả mở bán lại là chưa đạt dù tổng tiền cân.

## 9. Những cạnh tranh và sự kiện muộn phải đặc tả

### 9.1. Hết hạn quyền tạm cạnh tranh với chấp nhận đơn

Tại ranh giới hết hạn phải có đúng một kết quả hiệu lực cho cùng phần nguồn:

| Kết quả thắng | Hệ quả hàng | Hệ quả đơn và tiền |
| :--- | :--- | :--- |
| Chấp nhận và chuyển quyền hợp lệ trước cửa hết hạn | Giữ nguồn liên tục cho đơn | Trả kết quả đơn đã chấp nhận; thông báo hết hạn cũ không nhả quyền |
| Hết hạn được chốt trước và nguồn đã được cấp cho người khác | Không phục hồi quyền cũ | Không hứa giao cùng chiếc hàng; đối chiếu khoản thu muộn và giải quyết theo chính sách |
| Chưa xác định được kết quả | Không cấp thêm quyền dựa trên phỏng đoán | Hiển thị đang xác minh, có người/luồng chịu trách nhiệm và thời hạn xử lý |

Màn hình khách còn vài giây không phải quyền phủ định kết quả tại nguồn. Tương tự, bản tin thanh toán thành công đến muộn không tự phục hồi quyền đã hết và đã thuộc đơn khác.

### 9.2. Hủy cạnh tranh với lấy hàng hoặc xuất

Phải chốt điểm khóa hủy: trước phân bổ, trước lấy, trước đóng gói hay trước bàn giao. Đây là quyết định nghiệp vụ, không mặc định giống nhau ở mọi kho. Nếu cho phép hủy khi đang lấy, cần xác nhận dừng tác vụ và kiểm chứng lượng còn tại nguồn, không chỉ đổi nhãn trên đơn.

Cùng một đơn vị không vừa được công nhận hủy trước xuất vừa được công nhận xuất hợp lệ theo hai quyết định độc lập. Nếu thực tế kho đã xuất trái quyết định hủy, giữ bằng chứng cả hai và mở ngoại lệ. Không xóa cam kết hủy, không tự tái thu tiền và không tự cộng lại hàng.

### 9.3. Phân bổ lại khi lô cũ bị chặn

Chặn lô có thể làm nguồn đủ điều kiện thấp hơn lượng đã cam kết. Cần biết:

1. Phần quyền và phân bổ nào bị ảnh hưởng.
2. Có nguồn thay thế đủ điều kiện không, và có cần sự chấp nhận của khách không.
3. Bản phân bổ cũ đã được kho lấy hoặc xuất chưa.
4. Khi nào quyền nguồn mới có hiệu lực, khi nào quyền cũ kết thúc.
5. Nếu không có nguồn, nghĩa vụ và thông tin cho khách được xử lý ra sao.

Không nhân bản AL-3 sang lô mới rồi để cả hai cùng hiệu lực. Không giải phóng quyền gốc trước khi biết kết quả nếu thao tác được định nghĩa là chuyển nguồn có bảo vệ liên tục.

### 9.4. Thông báo xuất lặp hoặc đến sai thứ tự

Dùng danh tính tác động xuất và phần lượng liên quan, không chỉ danh tính từng thông báo. Hai thông báo có mã gửi khác nhau vẫn có thể cùng mô tả ISS-1. Ngược lại, ISS-1 và ISS-2 cùng một dòng là hai tác động thật khác nhau.

Nếu sự kiện hoàn tất giao đến trước thông tin xuất, không bịa thêm chứng từ hoặc trừ kho lần hai để lấp màn hình. Xác định nguồn sự thật, đánh dấu thiếu liên kết và khôi phục bằng chứng theo hợp đồng tích hợp. Khi nhận bổ sung, nhận diện phần đã phản ánh để không lặp tác động.

## 10. Hồ sơ dữ liệu tối thiểu cho phân tích và đối chiếu

Không cần bắt đầu bằng một mô hình kỹ thuật phức tạp. Cần đủ danh tính và quan hệ để trả lời đường đi của một phần hàng.

| Nhóm hồ sơ | Thông tin cần có | Quan hệ bắt buộc |
| :--- | :--- | :--- |
| Lần xác nhận mua | Mã, chủ thể/phạm vi kênh, bản nội dung đã xác nhận, kết quả | Đúng một kết quả có hiệu lực cho cùng ý định theo quy tắc chống trùng |
| Quyền giữ | Mã, mã hàng, lượng, nguồn, loại tạm/theo đơn, hạn và lượng còn hiệu lực | Chủ thể sở hữu; quyền gốc và phần đã chuyển, dùng, nhả |
| Phân bổ | Mã, phần dòng, lượng, kho/lô, nhóm thực hiện, trạng thái hiệu lực | Quyền nguồn hoặc cơ chế bảo vệ tương đương; bản thay thế nếu có |
| Công việc kho | Mã tác vụ, lượng lấy/đóng gói, vị trí, kết quả dừng | Phân bổ và phần thực hiện, không tự thay chứng từ xuất |
| Chứng từ xuất | Mã, dòng, mã hàng, nguồn thực, lượng, hiệu lực, bằng chứng | Phân bổ/đơn và phần quyền đã dùng; danh tính chống ghi lặp |
| Nhận trả và chất lượng | Mã nhận, nguồn giao, lượng nhận, lượng đạt/không đạt | Phần đã giao còn quyền trả; quyết định mở bán lại |
| Hủy và điều chỉnh | Phạm vi lượng, căn cứ, người có quyền, kết quả | Phiên quyết định, trạng thái nguồn tại điểm chốt, tác động tiền riêng |

Màn hình hỗ trợ nên cho phép truy hai chiều:

- Từ một dòng đơn: đã được giữ bao nhiêu → phân bổ ở đâu → đã xuất theo chứng từ nào → còn nghĩa vụ gì.
- Từ một biến động kho: tác động thuộc đơn/phần lượng nào → dùng quyền nào → có phải lần ghi lặp hay điều chỉnh không.

Dữ liệu chứng cứ chỉ hiện cho người có nhiệm vụ. Nhân viên chọn lô không cần thấy thông tin thẻ; nhân viên đối chiếu tiền không mặc nhiên cần toàn bộ địa chỉ hoặc ghi chú kho. Phân quyền không thay bất biến, nhưng ngăn một vai trò tự vượt quy trình để “sửa số cho khớp”.

## 11. Bộ tiêu chí nghiệm thu theo hành vi quan sát được

Các tiêu chí sau cần được cụ thể hóa bằng chính sách điểm xuất và điểm khóa của doanh nghiệp.

| Ca | Cho trước | Khi | Kết quả cần kiểm chứng |
| :--- | :--- | :--- | :--- |
| 1 | Bình còn một và chưa có quyền | Hai lần xác nhận khác nhau cùng xin giữ | Tổng lượng quyền hiệu lực không vượt một; bên không được cấp không có cam kết giả |
| 2 | H-2203 đã được cấp | Cùng yêu cầu giữ gửi lại | Chỉ một quyền; hạn không tự kéo dài ngoài chính sách |
| 3 | Quyền tạm đã chuyển về đơn | Bản tin hết hạn cũ đến | Quyền theo đơn không bị giải phóng |
| 4 | Có H áo bằng hai | Phân bổ hai áo vào hai nhóm | H vẫn hai, F không bị giảm thêm hai |
| 5 | Một áo đã phân bổ nhưng đơn vẫn còn hiệu lực | Gỡ phân bổ để đổi lô | H không mất; F không tăng do riêng thao tác gỡ |
| 6 | H áo hai, A áo hai | Xuất một áo hợp lệ | P giảm một, H và A chưa xuất cùng giảm một; F không đổi |
| 7 | ISS-1 đã được phản ánh | Thông báo khác mã gửi mô tả cùng ISS-1 | Không giảm kho hoặc dùng quyền lần hai |
| 8 | Hai phần khác nhau của một dòng được xuất bằng ISS-1 và ISS-2 | Nhận đủ hai chứng từ | Ghi đúng hai tác động, không gộp mất chứng từ chỉ vì cùng dòng |
| 9 | Phần F2 chưa xuất và hủy hợp lệ | Quyết định hủy có hiệu lực | Nhả đúng lượng, giữ vật lý, gỡ phân bổ và cập nhật nghĩa vụ tiền riêng |
| 10 | Xuất đã thắng tại cửa quyết định | Yêu cầu hủy trước xuất đến muộn | Không nhả hàng như còn trong kho; trả kết quả đúng hoặc mở hậu mãi |
| 11 | Mới lấy hàng ra bàn đóng gói trong cùng kho | Hoàn tất lấy nhưng chưa tới điểm xuất | Không tự giảm P cấp kho theo quy ước ca |
| 12 | Một áo đã nhận trả nhưng chưa kiểm tra | Tiền hoàn thành công | F chưa tăng chỉ vì tiền đã hoàn |
| 13 | Áo trả kiểm tra đạt | Quyết định mở bán lại hiệu lực | N giảm, F tăng đúng một; không phục hồi H cũ |
| 14 | Lô đang cấp phát bị chặn | Đánh giá lại nguồn | Nêu phần cam kết bị thiếu và luồng thay thế; không xóa lịch sử để che thiếu |
| 15 | Nguồn chưa xác định kết quả xuất/hủy | Người dùng gửi lại | Giữ kết quả đang xác minh; không tạo quyền và biến động độc lập mới |
| 16 | Một phần đã xuất, một phần còn giữ | Tổng hợp dòng/đơn | Hiện đủ số đã xuất và còn phải thực hiện, không chuyển cả dòng sang xong |

Nghiệm thu phải đối chiếu số trước và sau ở từng sổ. Một ảnh chụp trạng thái cuối đúng có thể vẫn che việc từng cấp thừa nguồn rồi thu hồi; cần kiểm tra cả quyết định và lịch sử tác động.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Hướng sửa |
| :--- | :--- | :--- |
| Gọi mọi thứ là “đã giữ” | Khách, đơn và kho hiểu khác nhau về cùng nhãn | Tách quyền tạm, quyền theo đơn, phân bổ và xuất; ghi rõ phạm vi lượng |
| Trừ cả H và A dù A nằm trong H | Khả dụng giảm giả, mất cơ hội bán | Lập quan hệ tập lượng; trừ một lần cùng quyền nguồn |
| Xuất giảm P nhưng quên dùng H | Còn quyền treo cho hàng đã rời kho, có thể âm khả dụng giả | Nối chứng từ với quyền và đối chiếu lượng chưa xuất |
| Xuất chỉ xóa H, không giảm nguồn vật lý | Hàng đã đi vẫn bị bán lại | Ghi nhận biến động có hiệu lực cùng căn cứ nguồn |
| Gỡ phân bổ là trả hàng ra bán | Cùng cam kết bị cấp cho khách khác | Phân biệt gỡ kế hoạch và giải phóng quyền |
| Mã phiếu xuất xuất hiện là xem như đã xuất | Phiếu nháp hoặc lỗi làm sai tồn | Kiểm tra trạng thái có hiệu lực và bằng chứng theo điểm xuất |
| Hết giờ giỏ xóa quyền của đơn đã chấp nhận | Mất nguồn đã hứa hoặc giải phóng trùng | Giữ quan hệ chuyển quyền và xử lý bản tin hết hạn cũ |
| Hủy cả dòng khi chỉ một phần còn chưa xuất | Xóa phần lịch sử đã thực hiện hoặc nhả quá lượng | Hủy theo phần lượng còn đủ điều kiện tại điểm chốt |
| Hoàn tiền tự tăng tồn | Hàng chưa về hoặc hỏng vẫn được bán | Tách giao dịch tiền, nhận trả và phân loại chất lượng |
| Nhận mỗi thông báo xuất là thêm một biến động | Lặp thông báo làm mất tồn hai lần | Dùng danh tính tác động chứng từ cùng phạm vi nguồn |
| Đổi lô bằng cách thêm bản phân bổ mới mà quên kết thúc bản cũ | Kho lấy hai lần cho cùng nhu cầu | Có quan hệ thay thế, cửa hiệu lực và lượng đang thực hiện |
| Lấy trạng thái giao hàng để sửa lại chứng từ xuất cũ | Không giải thích được hàng từng ở đâu | Giữ lịch sử, bổ sung chứng từ đính chính hoặc hậu mãi có căn cứ |

## Bài thực hành

### Bài 1. Chọn công thức đúng khi đã có phân bổ

Kho có 15 áo vật lý, ba áo chờ kiểm tra. Có bốn quyền áo chưa xuất; trong đó ba áo đã được phân bổ hiệu lực vào nhóm giao. Không có dự phòng hoặc nguồn tương lai. Phân bổ nằm trong quyền giữ theo mô hình tham chiếu.

**Yêu cầu:** Tính E và F. Giải thích vì sao một báo cáo ghi `F = 15 - 3 - 4 - 3 = 5` sai. Nếu gỡ một phân bổ nhưng vẫn giữ nguyên cam kết, các số nào đổi?

<details>
<summary>Tự đối chiếu bài 1</summary>

E bằng 15 − 3 = 12. H bằng 4, A bằng 3 nên F bằng 12 − 4 = 8. Báo cáo ra 5 đã trừ ba áo phân bổ lần thứ hai, dù chúng nằm trong bốn quyền đang bảo vệ.

Gỡ một phân bổ làm A từ 3 về 2. P vẫn 15, N vẫn 3, H vẫn 4 và F vẫn 8, vì một áo đó chưa được giải phóng khỏi cam kết. Cần phân bổ lại hoặc xử lý thiếu kế hoạch, không được coi nó là nguồn bán mới.

</details>

### Bài 2. Xuất một phần rồi hủy phần chưa xuất

Một dòng được chấp nhận gồm ba túi. Kho có P bằng 8, N bằng 1 và không có cam kết khác. Quyền theo đơn bảo vệ cả ba; hai túi đã phân bổ, một túi chưa chọn lô. Kho xuất hợp lệ một túi đã phân bổ. Sau đó khách hủy hai túi còn lại; chính sách cho phép hủy phần chưa xuất và kho xác minh chưa có biến động khác.

**Yêu cầu:** Lập số P, E, H, A và F ở ba mốc: trước xuất, sau xuất và sau hủy. Đối chiếu Q = C + X + U. Nêu chứng từ nào không nên tạo cho phần hủy.

<details>
<summary>Tự đối chiếu bài 2</summary>

| Mốc | P | E | H | A | F |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Trước xuất | 8 | 7 | 3 | 2 | 4 |
| Sau xuất một | 7 | 6 | 2 | 1 | 4 |
| Sau hủy hai | 7 | 6 | 0 | 0 | 6 |

Xuất dùng một quyền cùng lúc giảm một lượng vật lý đủ điều kiện nên F không đổi. Hủy hai phần chưa xuất giải phóng hai quyền; một phần đang phân bổ được gỡ, phần chưa phân bổ cũng kết thúc quyền.

Q bằng 3, C bằng 2, X bằng 1, U bằng 0 nên 3 = 2 + 1 + 0. Không tạo chứng từ nhận trả cho hai túi hủy vì chúng chưa rời kho. Nếu đã thu tiền, tính nghĩa vụ hoàn theo phân bổ giá và chính sách riêng; không suy số tiền chỉ từ hai quyền hàng.

</details>

### Bài 3. Hết hạn cũ đến sau chuyển quyền

Quyền tạm H-T giữ một chiếc bình cho PI-T. Trước cửa hết hạn, nguồn xác nhận chấp nhận O-T và chuyển toàn bộ quyền về O-T. Kho đã phân bổ bình nhưng chưa xuất. Một thông báo hết hạn H-T cũ đến muộn, rồi khách gửi lại PI-T cùng nội dung. Một người khác đang chờ mua bình; cửa hàng không nhận chờ vượt tồn trong ca này. Chưa có yêu cầu hủy đơn.

**Yêu cầu:** Xác định có được cộng một vào khả dụng không; cần trả kết quả gì cho PI-T; người chờ có được cấp cùng bình không; cần giữ quan hệ dữ liệu nào để giải thích quyết định?

<details>
<summary>Tự đối chiếu bài 3</summary>

Không cộng khả dụng: quyền tạm đã chuyển sang quyền đơn trước cửa hết hạn. Thông báo cũ không được kết thúc quyền của O-T. Gửi lại PI-T trả kết quả chấp nhận O-T và quyền đang có, không tạo đơn hoặc giữ thêm.

Người chờ không được cấp cùng chiếc bình trong chính sách không nhận chờ của ca. Cần quan hệ từ PI-T tới kết quả O-T, từ H-T tới phần quyền đã chuyển và chủ thể hiện tại, cùng căn cứ hiệu lực của quyết định chuyển. Phân bổ vẫn là kế hoạch thực hiện trong quyền đó; không phải quyền mới tách rời để thông báo hết hạn có thể giải phóng tùy ý.

Nếu không chứng minh được quyết định chuyển đã có hiệu lực, đưa hồ sơ vào đối chiếu. Không chọn kết quả chỉ theo thứ tự các thông báo vừa đến màn hình.

</details>

### Bài 4. Cùng số dư cuối nhưng sai đường đi

Một đơn có hai hộp thực trả 180.000 đồng/hộp và phí giao 20.000; cửa hàng đã thu 380.000. Ban đầu kho có sáu hộp vật lý đều bán được, giữ và phân bổ hai hộp cho đơn. ISS-A xuất hai hộp; đối tác gửi ba thông báo khác mã cho cùng ISS-A. Khách trả một hộp; đã nhận nhưng đang chờ kiểm tra khả năng bán lại. Chính sách cho hoàn hộp đủ điều kiện 180.000, không hoàn phí; quyết định đủ điều kiện hoàn đã được duyệt độc lập với kiểm tra để bán lại, và khoản hoàn đang chờ. Một bảng báo cáo đề xuất: H bằng 0, P bằng 5, F bằng 5, tổng đã xuất bằng 1 và đã hoàn 180.000.

**Yêu cầu:** Sửa bản báo cáo ngay lúc hàng chờ kiểm tra và tiền chưa có kết quả. Nêu số cuối nếu hộp trả đạt và khoản hoàn thành công. Viết ba tiêu chí kiểm chứng rằng không chỉ số dư mà cả đường đi đúng.

<details>
<summary>Tự đối chiếu bài 4</summary>

Sau xuất hai, P bằng 4, H và A bằng 0, F bằng 4. Ba thông báo chỉ phản ánh một ISS-A, không tạo sáu hộp xuất. Sau nhận trả một, P bằng 5, N bằng 1 nên E và F bằng 4. Lịch sử xuất giữ bằng 2; nhận trả bằng 1 và khách giữ bằng 1. Không sửa tổng đã xuất về 1.

Về tiền: thu thành công 380.000, nghĩa vụ hoàn 180.000 đang xử lý, hoàn thành công hiện bằng 0. Thu ròng thực tế hiện vẫn 380.000; cần trình bày thêm khoản đang chờ để không khiến người đọc tưởng nghĩa vụ đã giải quyết.

Nếu hộp đạt, N về 0 và F lên 5. Nếu hoàn thành công, đã hoàn bằng 180.000 và thu ròng bằng 200.000, khớp hộp giữ 180.000 + phí 20.000. Hai thay đổi dựa trên hai bằng chứng độc lập.

Ba tiêu chí có thể dùng:

1. Cho trước ISS-A đã phản ánh hai hộp, khi nhận hai thông báo mới cùng chứng từ, thì P không giảm thêm, H không bị dùng lại và lịch sử xuất vẫn hai.
2. Cho trước đã nhận trả nhưng chưa kiểm tra, khi ghi quyết định hoặc kết quả tiền hoàn, thì F vẫn bốn cho đến khi quyết định mở bán lại có hiệu lực.
3. Cho trước khoản hoàn đang chờ, khi nhận yêu cầu gửi lại, thì không tạo một nghĩa vụ hoàn độc lập mới; khi kết quả thành công tới, chỉ cập nhật đúng giao dịch và giữ lịch sử xuất/nhận trả nguyên vẹn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một phân bổ hiệu lực có thể tồn tại đồng thời với quyền giữ mà không phải trừ nguồn hai lần?
2. Kho đã lấy hàng khỏi kệ có đủ căn cứ giảm P cấp kho theo quy ước của bài không? Còn thiếu bằng chứng gì?
3. Vì sao xuất hợp lệ phần đã được bảo vệ có thể làm P giảm mà F không đổi?
4. Khi quyền tạm đã chuyển về đơn, bản tin hết hạn cũ phải kiểm tra quan hệ nào trước khi nhả nguồn?
5. Một phiếu xuất đã được phản ánh, rồi nhận thêm bản tin có mã gửi mới cho cùng phiếu: vì sao không chỉ dùng mã gửi để chống lặp?
6. Vì sao nhận trả hoặc hoàn tiền không cho phép sửa lượng đã xuất của nghĩa vụ gốc về số khách đang giữ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Phân bổ chỉ rõ cách thực hiện một phần của quyền nguồn đã có. Trong mô hình A nằm trong H, cùng lượng đó được biểu diễn ở hai quan hệ, nên trừ H là đủ; nếu dùng mô hình chuyển quyền khác phải chứng minh các tập lượng không chồng lấn.
2. Chưa đủ. Ca quy định xuất tại bàn giao ra khỏi kho được xác nhận; lấy từ kệ sang bàn đóng gói vẫn trong P cấp kho. Cần chứng từ hiệu lực, lượng và nguồn thực tế tại đúng điểm xuất đã chọn, không chỉ mã tác vụ lấy hàng.
3. Vì xuất vừa giảm E vừa dùng H cùng lượng: F = E − H không đổi. Chỉ giảm một phía tạo nguồn bán giả hoặc quyền treo; vì vậy phải đối chiếu cùng phạm vi và mốc bằng chứng.
4. Phải kiểm tra phần H tạm đã chuyển, chủ thể quyền hiện tại và kết quả hiệu lực tại cửa chấp nhận–hết hạn. Phần đã chuyển không còn thuộc nhánh tự hết hạn của giỏ; nhả nó sẽ phá cam kết và có thể bán cùng bình cho hai người.
5. Mã gửi chỉ phân biệt lần truyền, không luôn phân biệt tác động hàng. Cần nhận diện chứng từ, nguồn và phần lượng đã áp dụng; đồng thời không gộp hai chứng từ thật chỉ vì chúng cùng dòng hoặc cùng số lượng.
6. Đã xuất là lịch sử biến động của nghĩa vụ gốc, còn khách giữ là số sau giao và nhận trả. Sửa X sẽ làm mất mẫu số truy nguồn và có thể sinh nhu cầu giao lại giả. Nhận trả, chất lượng và hoàn tiền phải có hồ sơ riêng, liên kết nhưng không thay nhau làm bằng chứng.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ chủ thể, phần lượng, nguồn và điều kiện hiệu lực của quyền tạm, quyền theo đơn, phân bổ và xuất.
- [ ] Công bố phân bổ nằm trong H hay tiếp nhận quyền từ H; chứng minh cùng lượng không bị trừ hai lần.
- [ ] Chuyển quyền từ lần xác nhận sang đơn không tạo khoảng trống cấp nguồn hoặc hai quyền hiệu lực độc lập.
- [ ] Đối chiếu 0 ≤ A ≤ H ≤ E trong ca đủ nguồn; thiếu nguồn thực tế được khoanh thành ngoại lệ, không sửa số để che.
- [ ] Gỡ phân bổ khi cam kết còn hiệu lực không tăng F; thay lô có quan hệ thay thế và cửa hiệu lực rõ.
- [ ] Xuất tại điểm đã chốt giảm đúng P, dùng H và giảm A chưa xuất của cùng phần lượng.
- [ ] Hai chứng từ xuất thật được giữ riêng; nhiều thông báo cùng chứng từ không làm lặp biến động hoặc dùng quyền.
- [ ] Hủy chỉ nhả phần chưa xuất đủ điều kiện; cạnh tranh hủy–xuất có một quyết định hiệu lực và luồng xử lý bằng chứng mâu thuẫn.
- [ ] Thông báo hết hạn cũ không nhả quyền đã chuyển về đơn; kết quả chưa rõ không bị đổi thành thất bại để giữ mới.
- [ ] Q = C + X + U vẫn kiểm được theo dòng; hàng trả không xóa X của nghĩa vụ giao gốc.
- [ ] Nhận trả chờ kiểm tra chưa tăng F; quyết định mở bán lại, quyết định hoàn và kết quả tiền có bằng chứng độc lập.
- [ ] Ca O-2203 truy được từ PI-2203 đến H, AL, ISS, REC và RF; đối chiếu 750.000 − 270.000 = 480.000 mà không lộ dữ liệu vượt quyền.

## 12. Bản bàn giao để dùng trong một yêu cầu thực tế

Trước khi chốt yêu cầu “giữ hàng đến khi giao”, BA cần bàn giao được:

1. **Từ điển nghĩa:** giữ tạm, quyền theo đơn, phân bổ đề xuất/hiệu lực, lấy hàng và xuất theo điểm nào.
2. **Mô hình nguồn:** phân bổ nằm trong quyền hay thay quyền; các nhóm lượng nào chồng lấn, nhóm nào được cộng.
3. **Cửa hiệu lực:** thời điểm cấp, chuyển, hết hạn, hủy, xuất và điều chỉnh; nguồn bằng chứng có thẩm quyền.
4. **Bảng tác động:** từng sự kiện làm đổi vật lý, không được bán, quyền chưa xuất, phân bổ và khả dụng ra sao.
5. **Bằng chứng liên kết:** từ lần xác nhận tới đơn, quyền, phân bổ, chứng từ xuất, giao và hậu mãi.
6. **Ngoại lệ có kết quả:** cạnh tranh hủy–xuất, hết hạn–chấp nhận, nguồn bị chặn, thông báo lặp, thiếu tiền đề và kết quả chưa rõ.
7. **Đối chiếu tiền riêng:** giữ hoặc phân bổ hàng không tự chứng minh đã thu; xuất không tự xác nhận COD; hoàn tiền không tự chứng minh hàng được bán lại.

Câu hỏi quyết định không phải “hệ thống đã trừ tồn chưa?” mà là: **Đã trừ loại nguồn nào, vì quyền hoặc chứng từ nào, cho đúng phần lượng nào, và liệu cùng phần đó có đang bị tính thêm ở bước khác không?** Trả lời được câu hỏi này mới có cơ sở thiết kế trạng thái, màn hình và tiêu chí nghiệm thu không bán trùng hàng hoặc giải phóng sai cam kết.

## Tài liệu tham khảo

1. [Adobe Commerce — Source algorithms and reservations](https://experienceleague.adobe.com/en/docs/commerce-admin/inventory/basics/selection-reservations): Tra quan hệ giữa quyền giữ trên lượng có thể bán và lựa chọn nguồn thực hiện; đối chiếu cách một nền tảng nối đặt hàng với giao hàng, không coi tên trường của nền tảng là quy tắc chung.
2. [Adobe Commerce — Order status and reservations](https://experienceleague.adobe.com/en/docs/commerce-admin/inventory/basics/order-status): Tra tác động của xử lý đơn, giao, hủy và hoàn lên reservation/lượng có thể bán để xây bảng sự kiện và kiểm tra không trừ chồng.
3. [Microsoft Learn — Inventory Visibility reservations](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-visibility-reservations): Tra soft reservation và offset với các mốc xử lý khác nhau, phục vụ hỏi rõ bước nào còn giữ nguồn và bước nào tiếp nhận trách nhiệm bảo vệ.
4. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra phân biệt lượng tại kho, có thể bán, đã cam kết và không được bán; dùng để rà từ điển lượng và phạm vi số liệu, không áp công thức của bài cho mọi cấu hình.
