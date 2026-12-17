# Thực hành xác định số kiện cần kiểm lại sau khi băng tải bị kẹt và máy quét gián đoạn

> **Trọng tâm bài học:** Xác định riêng số mã kiện dự kiến, số kiện thực tế cần kiểm lại và số mã chưa ghép được với vật thể sau khi dữ liệu quét bị gián đoạn. **Nguyên tắc cốt lõi:** Chỉ thu hẹp phạm vi kiểm lại khi từng mã có đủ bằng chứng được chấp thuận; số tổng bằng nhau hoặc số dòng quét nhiều không chứng minh đã bàn giao đủ. Bài học chỉ đối soát hồ sơ và bản kiểm đếm được cung cấp từ khu vực an toàn đã phê duyệt, không hướng dẫn can thiệp thiết bị.

## Mục tiêu học tập

- Phân biệt mã kiện, vật thể kiểm đếm, dòng sự kiện, đơn hàng, vận đơn và lần giao để chọn đúng đơn vị tính.
- Xác lập các tập `P`, `C`, `R` từ bảng kê và căn cứ loại trừ, rồi tính đúng số phần tử của từng tập.
- Lập danh sách vật thể cần kiểm lại và danh sách mã chưa ghép mà không bù trừ hoặc cộng trùng hai loại đối tượng.
- Phân loại quét gửi lại, bản tin đến muộn, dữ liệu chỉ lưu ở nguồn và cập nhật sai thứ tự theo mức độ đầy đủ của bằng chứng.
- Viết quy tắc và tiêu chí nghiệm thu bảo toàn lịch sử đối soát, không phát sinh sai trạng thái giao hàng hoặc COD từ dữ liệu kho.
- Bàn giao kết luận có phạm vi, mốc chốt và căn cứ, đồng thời nhận diện trường hợp chưa đủ bằng chứng để kết luận.

## 1. Bài toán nghiệp vụ và giới hạn của bài thực hành

Khi băng tải gặp sự cố đồng thời dữ liệu quét mã bị gián đoạn, số dòng quét không còn đại diện trực tiếp cho số kiện đã đi qua hoặc đã được bàn giao. Một kiện có thể tạo nhiều dòng quét, một dòng có thể được gửi lên muộn, còn một kiện thực tế có thể chưa có dòng quét nào. Nếu chỉ lấy số quét vào trừ số quét ra, kho dễ kiểm thiếu kiện cần đối soát hoặc giữ lại cả những kiện đã có đủ bằng chứng.

Mục tiêu của bài là xác định rõ ba con số khác nhau:

- Bao nhiêu **mã kiện theo bảng kê** thuộc phạm vi cần xem xét?
- Bao nhiêu **kiện đang hiện diện trong khu đối soát an toàn** cần kiểm lại bằng chứng hoặc nhận dạng?
- Bao nhiêu **mã kiện dự kiến nhưng chưa ghép được với kiện thực tế** cần tiếp tục truy vết?

Đây là bài phân tích nghiệp vụ logistics, không phải hướng dẫn vận hành hoặc khắc phục máy. Toàn bộ dữ liệu dưới đây là **tình huống giả định phục vụ học tập**, không phải số liệu từ một kho cụ thể. Hàng hóa là hàng thông thường, không có yêu cầu xử lý nguy hiểm đặc biệt. Bản kiểm đếm do nhân sự có thẩm quyền cung cấp, tại khu vực đã được xác nhận an toàn theo quy định của đơn vị.

Không dùng bài này để quyết định tiếp cận thiết bị, lấy kiện khỏi máy, xử lý kẹt, sửa chữa, khởi động lại, thay đổi cơ cấu bảo vệ hoặc can thiệp vào máy quét. Việc đối soát dữ liệu hoàn tất **không phải** bằng chứng thiết bị đã an toàn hoặc được phép hoạt động trở lại. Nếu chưa có dữ liệu kiểm đếm từ khu vực được phép, kết quả nghiệp vụ phải là “chưa đủ bằng chứng”, không phải yêu cầu tự tiếp cận thiết bị để lấy số liệu.

Kết quả người phân tích cần bàn giao là một danh sách có thể kiểm chứng: kiện nào được loại khỏi vòng kiểm lại, kiện nào còn chờ xác minh, căn cứ của từng quyết định và phạm vi dữ liệu mà kết luận có hiệu lực.

## 2. Chốt đúng đối tượng đếm trước khi tính

### 2.1. Kiện không phải đơn hàng, vận đơn hoặc lần giao

| Đối tượng | Ý nghĩa trong bài | Có dùng làm đơn vị đếm kiện không? |
|---|---|---|
| Đơn hàng | Nhu cầu mua/bán hoặc yêu cầu thực hiện đơn; có thể phát sinh nhiều kiện | Không |
| Kiện hàng | Đơn vị vật lý được nhận dạng và theo dõi riêng trong công đoạn | Có |
| Vận đơn | Hồ sơ vận chuyển liên kết một hoặc nhiều kiện theo mô hình của đơn vị | Không thay thế mã kiện |
| Lần giao | Một lần thực hiện giao cho người nhận ở công đoạn giao nhận | Không; sự cố tại kho chưa tạo ra lần giao |
| Dòng sự kiện quét | Bản ghi một quan sát hoặc một lần truyền dữ liệu | Không; có thể trùng hoặc đến muộn |

Ví dụ, đơn DH-A có hai kiện K005 và K006 cùng thuộc vận đơn VB-A. K006 đã đủ bằng chứng nhận tại đầu nhận nội bộ, nhưng K005 chưa đủ. Không được kết luận “đơn DH-A đã bàn giao đủ hai kiện”, càng không được chuyển đơn sang “giao thành công cho người nhận”. Trạng thái của mỗi kiện và trạng thái tổng hợp của đơn phải được tách riêng.

### 2.2. Bốn loại dữ liệu cần phân biệt

1. **Bảng kê dự kiến:** các mã kiện mà nghiệp vụ yêu cầu công đoạn này chịu trách nhiệm đối soát.
2. **Nhật ký sự kiện:** máy hoặc ứng dụng đã ghi nhận điều gì, tại điểm nào, bằng nguồn nào.
3. **Bằng chứng bàn giao:** bên nhận đã xác nhận nhận kiện nào, ở đâu và theo bảng kê nào.
4. **Bản kiểm đếm thực tế:** tại mốc chốt, trong khu an toàn có những kiện nhận dạng được hoặc chưa nhận dạng được nào.

Một dòng quét đích không tự động tương đương với xác nhận bên nhận đã nhận đủ. Ngược lại, thiếu dòng quét đích cũng chưa chứng minh mất kiện. Phải ghép bằng chứng theo từng mã kiện và đúng phạm vi trách nhiệm.

### 2.3. Quy ước đếm của tình huống

- Mỗi mã kiện trong bảng kê đại diện cho đúng một kiện vật lý của lô đang xét.
- Bảng kê của lô là bản đã được chốt. Việc thêm, bỏ hoặc thay mã cần có bằng chứng điều chỉnh riêng, không sửa ngầm để làm khớp số.
- Một mã xuất hiện ở hai dòng sự kiện chưa có nghĩa có hai kiện. Nhưng nếu bản kiểm đếm thực tế ghi nhận hai vật thể cùng mang một mã, đó là ngoại lệ nhận dạng khác, không được gộp tự động.
- Mã tạm A01 chỉ nhận dạng một vật thể trong bản kiểm đếm; A01 **chưa phải** mã kiện chuẩn trong bảng kê.
- “Kiểm lại” trong bài là vòng đối soát chi tiết sau bản kiểm đếm ban đầu, không phải yêu cầu đếm lại toàn kho hoặc thao tác trên thiết bị.

## 3. Xác định phạm vi bị ảnh hưởng và tiêu chuẩn loại trừ

### 3.1. Không khoanh vùng chỉ bằng thời gian nhận bản tin

Máy quét có thể lưu sự kiện khi mất kết nối rồi gửi lại. Vì vậy cần phân biệt:

- `event_time`: thời điểm nguồn ghi nhận quan sát;
- `received_at`: thời điểm hệ thống trung tâm tiếp nhận bản tin;
- `event_id`: định danh sự kiện ở nguồn;
- `parcel_id`: mã kiện;
- `point_id`: điểm nghiệp vụ được quan sát;
- `batch_id`: bảng kê hoặc lô đối soát;
- nguồn thiết bị, phiên làm việc và số thứ tự nguồn nếu có.

Đây là các trường phục vụ đối soát, không phải cam kết mọi hệ thống đều có sẵn. Khi hệ thống thiếu trường, BA cần ghi rõ hạn chế và dùng bằng chứng nghiệp vụ bổ sung, không giả định tính duy nhất hay độ chính xác thời gian chưa được xác nhận.

Một bản tin đến sau khi kết nối được khôi phục có thể mô tả kiện đã được quan sát từ trước. Đổi `received_at` thành thứ tự di chuyển vật lý sẽ làm sai quá trình bàn giao. Tương tự, sự cố được báo lúc nào không chứng minh đó là lúc dữ liệu bắt đầu thiếu.

Trong bài này, phạm vi được chốt theo **bảng kê và bằng chứng bàn giao**, không cố suy ra vị trí kiện trên băng tải. Đội nghiệp vụ đã xác nhận bảng kê cần xem xét là BK-42 và không có mã ngoài danh sách được phép tự thêm vào lô.

### 3.2. Các tập dữ liệu theo mã kiện

Ký hiệu:

- `M`: tập mã kiện trên bảng kê BK-42;
- `B`: tập mã có hồ sơ đóng hoàn chỉnh trước ranh giới đối soát và được người phụ trách chấp nhận loại trừ;
- `P = M \ B`: tập mã kiện dự kiến trong phạm vi chịu ảnh hưởng;
- `C`: tập mã trong `P` đã có đủ hồ sơ để không cần vòng kiểm lại chi tiết;
- `R = P \ C`: tập mã dự kiến còn phải đối soát.

Mỗi phép đếm là đếm **mã duy nhất**, không phải tổng số dòng log. `C` chỉ là một phần của `P`; không được loại mã ngoài bảng kê rồi coi số còn lại đã khớp.

### 3.3. Tiêu chuẩn đủ bằng chứng trong riêng bài này

Một mã thuộc `C` khi có đồng thời:

1. Mã thuộc đúng BK-42 và nhận dạng thống nhất ở các nguồn.
2. Sự kiện tại điểm đích D đã được hệ thống tiếp nhận, kiểm tra hợp lệ.
3. Bên nhận có xác nhận nhận đúng mã đó, gắn với BK-42; đây là nguồn xác nhận độc lập với dòng quét D.
4. Bản kiểm đếm ban đầu tại khu đối soát xác nhận đúng một kiện mang mã đó.
5. Không còn mâu thuẫn số lượng, nhận dạng, lô hoặc trách nhiệm bàn giao.

Đây là **quy tắc đã cho của bài tập**, không phải tiêu chuẩn áp dụng tự động cho mọi kho. Trong dự án thật, bên vận hành cần chấp thuận thế nào là đủ bằng chứng, ai có quyền đóng ngoại lệ và khi nào phải kiểm lại toàn bộ phạm vi. Nếu quy định cơ sở bắt buộc kiểm lại toàn bộ `P`, không dùng quy tắc mẫu này để rút nhỏ phạm vi.

Một log trùng đã xác định chắc chắn không nhất thiết buộc kiểm lại một kiện vốn đã đủ mọi bằng chứng. Ngược lại, “không thấy log trùng” không làm một kiện thiếu xác nhận nhận trở thành hợp lệ. Quyết định nằm ở bộ bằng chứng đầy đủ, không nằm ở một loại lỗi đơn lẻ.

### 3.4. Luồng quyết định phạm vi kiểm lại

```mermaid
flowchart TD
    A["Chốt bảng kê, ranh giới và phiên đối soát"] --> B["Loại mã có hồ sơ đóng được chấp thuận để lập P"]
    B --> C["Ghép nhật ký, xác nhận nhận và kiểm đếm an toàn theo mã"]
    C --> D{"Mã trong P đủ mọi điều kiện của C?"}
    D -->|Có| E["Ghi vào C cùng căn cứ loại khỏi vòng kiểm lại"]
    D -->|Không| F["Giữ mã trong R và nêu bằng chứng còn thiếu"]
    C --> G["Tách vật thể chưa nhận dạng, ngoài bảng kê hoặc trùng mã"]
    E --> H["Lập danh sách vật thể cần kiểm lại tại mốc chốt"]
    F --> H
    G --> H
    H --> I["Báo riêng mã chưa ghép, không cộng vào số vật thể"]
    I --> J["Bàn giao kết quả có phiên, căn cứ và người phụ trách"]
```

Luồng này xử lý các hồ sơ được cung cấp, không mô tả thao tác trên băng tải. Nếu thiếu bản kiểm đếm hợp lệ từ khu an toàn, báo số vật thể cần kiểm lại là **chưa xác định**; vẫn có thể ghi nhận danh sách mã còn thiếu bằng chứng trong phạm vi dữ liệu hiện có.

## 4. Sản phẩm mẫu: dữ kiện đối soát bảng kê BK-42

### 4.1. Dữ kiện được chốt

BK-42 có 16 mã kiện, từ K001 đến K016. Trong đó:

- K001, K002, K003, K004 đã có hồ sơ đóng hoàn chỉnh trước ranh giới đối soát. Người phụ trách đã chấp nhận loại bốn mã này khỏi phạm vi ảnh hưởng.
- K005 đến K016 là phần còn lại cần đánh giá.
- Điểm S là điểm ghi nhận nguồn của công đoạn. Điểm D là điểm ghi nhận đích. Xác nhận nhận của bên nhận là một hồ sơ riêng, không được sao chép tự động từ quét D.
- Bản kiểm đếm ban đầu T0 do nhân sự được phân công lập tại khu an toàn, bao phủ đúng khu đối soát của tình huống. T0 đã được chốt để các nhóm dùng cùng một mốc dữ liệu.
- Không có bằng chứng về hư hỏng, thiếu hàng bên trong hoặc giá trị hàng. Không được suy diễn các vấn đề này từ nhật ký quét.
- Không có dữ liệu bằng chứng giao hàng cho khách hoặc bảng kê COD trong ca này. Vì vậy không đưa ra kết luận về giao thành công hoặc tiền thu hộ.

### 4.2. Tóm tắt nhật ký và bằng chứng nhận

Bảng sau đã tổng hợp các dòng cần thiết của K005 đến K016; không có xác nhận nhận bổ sung nào bị giấu ngoài đề.

| Mã kiện | Dữ liệu sự kiện của công đoạn | Xác nhận nhận độc lập của bên nhận | Kết quả kiểm đếm T0 theo mã đọc được |
|---|---|---|---|
| K005 | Có S; D xuất hiện hai dòng cùng `event_id = D-105` do gửi lại | Chưa có | 1 kiện |
| K006 | Có S và D hợp lệ, đã được tiếp nhận | Có, đúng BK-42 | 1 kiện |
| K007 | Có S; D được nguồn ghi nhận trước lúc trung tâm nhận bản tin, sau đó đã được tiếp nhận hợp lệ | Chưa có | 1 kiện |
| K008 | Chỉ có S | Chưa có | 1 kiện |
| K009 | Chưa có S hoặc D trong dữ liệu đã chốt | Chưa có | 1 kiện |
| K010 | Có S; có bản ghi D lưu ở nguồn, chưa có xác nhận hệ thống trung tâm đã tiếp nhận hợp lệ | Chưa có | 1 kiện |
| K011 | Có S và D; thứ tự đến trung tâm là D rồi S, thứ tự quan sát vật lý chưa được xác minh | Chưa có | 1 kiện |
| K012 | Có S và D hợp lệ, đã được tiếp nhận | Có, đúng BK-42 | 1 kiện |
| K013 | Chỉ có S | Chưa có | Không có kiện nào đọc được mã K013 |
| K014 | Chỉ có S | Chưa có | Không có kiện nào đọc được mã K014 |
| K015 | Có S và D hợp lệ, đã được tiếp nhận | Có, đúng BK-42 | 1 kiện |
| K016 | Có S và D hợp lệ, đã được tiếp nhận | Có, đúng BK-42 | 1 kiện |

Một số dòng log chi tiết để tránh nhầm cách đếm:

| Dòng | `parcel_id` | Điểm | `event_id` | Quan hệ nguồn và tiếp nhận | Ý nghĩa được phép kết luận |
|---|---|---|---|---|---|
| L01 | K005 | D | D-105 | Bản gốc đã được nhận | Có một sự kiện quan sát tại D |
| L02 | K005 | D | D-105 | Bản gửi lại của L01, cùng nguồn và nội dung | Không tăng số kiện, không tăng số bàn giao |
| L03 | K007 | D | D-107 | `received_at` muộn hơn `event_time`; sự kiện đã hợp lệ | Bản tin đến muộn, không chứng minh kiện đi qua muộn |
| L04 | K010 | D | D-110 | Chỉ có bản lưu nguồn, chưa có tiếp nhận hợp lệ ở trung tâm | Chưa đủ điều kiện coi là sự kiện D đã xác nhận trong quy tắc bài |
| L05 | K011 | D | D-111 | Trung tâm nhận trước dòng S-111 | Chỉ xác nhận thứ tự nhận bản tin |
| L06 | K011 | S | S-111 | Trung tâm nhận sau dòng D-111 | Chưa đủ kết luận kiện di chuyển ngược hoặc đúng trình tự |

Việc nhận diện L02 là bản gửi lại dựa trên bộ nhận dạng nguồn và nội dung đã được xác nhận trong đề. Trong hệ thống thật, nếu cùng mã sự kiện nhưng khác mã kiện hoặc khác nội dung, đó là xung đột dữ liệu cần xử lý, không phải dòng trùng để bỏ qua.

### 4.3. Bản kiểm đếm ban đầu T0

Trong khu đối soát có:

- Mỗi mã sau đúng một kiện: K005, K006, K007, K008, K009, K010, K011, K012, K015, K016.
- Một kiện chưa đọc được mã chuẩn, được cấp tham chiếu kiểm đếm tạm A01. Chưa có bằng chứng liên kết A01 với mã trên BK-42.
- Một kiện đọc được mã K900. Mã này không thuộc BK-42 và hồ sơ liên quan chưa được xác minh.

Tổng số vật thể trong bản kiểm đếm T0 là **12 kiện**: 10 kiện nhận dạng được thuộc BK-42, một kiện A01 và một kiện K900. Không có hai vật thể cùng mang một mã trong dữ liệu T0.

### 4.4. Đặc tả đầu ra của sản phẩm mẫu

Hồ sơ bàn giao hoàn chỉnh của ca BK-42 phải gồm các đầu ra dưới đây. Các mục 5–7 trình bày kết quả, quy tắc hệ thống và thông báo tương ứng để có thể lần theo từ dữ kiện đến quyết định:

1. Tập `P`, tập `C`, tập `R` và số phần tử của từng tập.
2. Danh sách kiện thực tế tại T0 cần vòng kiểm lại chi tiết, bao gồm cả kiện chưa nhận dạng và kiện ngoài bảng kê.
3. Danh sách mã dự kiến nhưng chưa ghép được với kiện thực tế.
4. Lý do không dùng kết quả “16 trừ 4 bằng 12, thực tế cũng có 12, vậy không thiếu và không thừa”.
5. Quyết định nghiệp vụ cho K005, K007, K010 và K011; nêu rõ điều gì đã biết và điều gì chưa biết.
6. Mẫu thông báo ngắn cho trưởng ca, không tuyên bố mất hàng khi chưa đủ bằng chứng và không đưa ra chỉ dẫn đối với thiết bị.
7. Ít nhất năm tiêu chí nghiệm thu cho màn hình hoặc báo cáo đối soát của hệ thống.

## 5. Kết quả sản phẩm mẫu và căn cứ

### 5.1. Số mã dự kiến trong phạm vi

```text
M = {K001–K016, gồm đủ 16 mã liên tiếp}              |M| = 16
B = {K001, K002, K003, K004}                       |B| = 4
P = {K005, K006, K007, K008, K009, K010,
     K011, K012, K013, K014, K015, K016}           |P| = 12
```

Mười hai là số **mã kiện dự kiến thuộc phạm vi**, chưa phải đáp án về số vật thể phải kiểm lại. Bốn mã trong `B` được loại nhờ hồ sơ hợp lệ đã cho, không phải vì chúng có số thứ tự nhỏ hoặc được quét sớm hơn.

### 5.2. Những mã đủ điều kiện không kiểm lại chi tiết

Theo tiêu chuẩn của bài:

```text
C = {K006, K012, K015, K016}                       |C| = 4
R = {K005, K007, K008, K009, K010, K011, K013, K014} |R| = 8
```

Bốn mã thuộc `C` có đầy đủ chuỗi bằng chứng cần thiết và không có mâu thuẫn ở T0. Việc loại chúng khỏi vòng kiểm lại chi tiết không xóa chúng khỏi BK-42 hoặc khỏi số kiện thực tế của khu đối soát.

Tám mã thuộc `R` là tám **hồ sơ mã kiện dự kiến chưa đủ điều kiện đóng**. Trong đó chỉ sáu mã đã ghép được với kiện thực tế trong T0. K013 và K014 còn là hai mã chưa ghép được với vật thể cụ thể.

### 5.3. Số kiện thực tế cần kiểm lại ở T0

| Nhóm vật thể tại T0 | Thành phần | Số kiện | Lý do |
|---|---|---:|---|
| Đã nhận dạng, thuộc BK-42, còn thiếu bằng chứng | K005, K007, K008, K009, K010, K011 | 6 | Chưa đủ điều kiện đưa vào `C` |
| Chưa nhận dạng theo bảng kê | A01 | 1 | Cần xác minh danh tính; chưa được gán cho K013 hoặc K014 |
| Có mã nhưng ngoài bảng kê | K900 | 1 | Cần xác minh lô và trách nhiệm; không được tính bù vào mã thiếu |
| Đủ bằng chứng, không cần kiểm lại chi tiết theo quy tắc bài | K006, K012, K015, K016 | 4 | Đã đáp ứng đủ tiêu chuẩn loại khỏi vòng kiểm lại |
| **Tổng tại T0** | | **12** | Bao phủ toàn bộ bản kiểm đếm ban đầu |

**Đáp án chính: có 8 kiện thực tế tại T0 cần kiểm lại chi tiết**, gồm sáu kiện có mã trong BK-42, A01 và K900. Đồng thời có **8 mã kiện dự kiến chưa đủ bằng chứng đóng**, trong đó **2 mã K013, K014 chưa ghép được với kiện thực tế**.

Hai con số 8 bằng nhau trong bộ dữ liệu này chỉ là trùng hợp về số học. Chúng có đơn vị khác nhau và không được dùng thay thế nhau.

Không cộng `8 kiện thực tế cần kiểm lại + 2 mã chưa ghép = 10 kiện cần kiểm lại`. A01 có thể chính là một trong hai mã chưa ghép sau khi có bằng chứng. Tại T0 chưa biết điều đó, nên phép cộng trên có nguy cơ đếm một vật thể hai lần.

### 5.4. Vì sao số tổng bằng nhau vẫn chưa khớp?

```text
Dự kiến trong phạm vi: 12 mã của BK-42
Thực tế T0:           10 mã nhận dạng được thuộc BK-42
                       1 vật thể A01 chưa ghép mã
                       1 kiện K900 ngoài BK-42
Tổng vật thể T0:       12
```

Đối chiếu số tổng chỉ cho thấy hai tổng bằng nhau. Đối chiếu theo danh tính cho thấy:

- K013 và K014 chưa xuất hiện dưới dạng mã đọc được trong T0.
- A01 chưa biết thuộc bảng kê nào.
- K900 không có trên BK-42.

Không thể tự gọi K900 là “kiện thừa bù cho kiện thiếu”, cũng không thể tự đổi A01 thành K013. Kết luận đúng tại mốc này là **còn chênh lệch nhận dạng và bằng chứng**, chưa đủ căn cứ kết luận có bao nhiêu kiện bị mất.

### 5.5. Diễn giải từng ngoại lệ mà không suy diễn quá mức

| Đối tượng | Đã biết | Chưa được kết luận | Hướng hoàn thiện hồ sơ nghiệp vụ |
|---|---|---|---|
| K005 | Một kiện ở T0; D-105 có hai dòng gồm bản gốc và một bản gửi lại | Không phải hai kiện, cũng chưa phải hai lần bàn giao | Giữ liên kết hai dòng với cùng sự kiện; bổ sung xác nhận nhận hợp lệ hoặc ghi rõ chưa bàn giao |
| K007 | Một kiện ở T0; có D hợp lệ đến muộn | Không được dùng thời điểm nhận bản tin để dựng một lần di chuyển mới | Đối chiếu nguồn và thời điểm quan sát; vẫn chờ bằng chứng nhận còn thiếu |
| K008 | Một kiện ở T0; chỉ có S | Không mặc định đã đến D hoặc mất giữa S và D | Đối chiếu hồ sơ nhận, giữ trạng thái chờ xác minh của công đoạn |
| K009 | Một kiện ở T0; thiếu log S và D | Không vì thiếu log mà loại kiện khỏi thực tế | Ghi nhận sự lệch giữa thực tế và dữ liệu; xác minh chuỗi trách nhiệm từ hồ sơ hợp lệ |
| K010 | Một kiện ở T0; có D ở nguồn chưa được trung tâm xác nhận | Không đồng nhất bản lưu nguồn với trạng thái đã bàn giao | Ghi nguồn bằng chứng và tình trạng chưa đồng bộ; chỉ cập nhật theo quy tắc tiếp nhận được chấp thuận |
| K011 | Một kiện ở T0; D đến trung tâm trước S | Không tự kết luận kiện đã đi ngược; không cho sự kiện cũ làm lùi trạng thái đã xác minh | Giữ cả thời điểm nguồn, thời điểm nhận và thứ tự nguồn nếu có; chờ xác minh quan hệ sự kiện và nhận hàng |
| K013, K014 | Có trong bảng kê; chưa thấy mã tương ứng ở T0 | Chưa đủ căn cứ đánh dấu mất; chưa gán cho A01 | Mở hồ sơ truy vết theo từng mã và giữ liên kết với phạm vi T0 |
| A01 | Có một vật thể tại khu đối soát | Chưa biết mã chuẩn, đơn hoặc vận đơn | Lưu tham chiếu tạm và bằng chứng nhận dạng hợp lệ khi được cung cấp |
| K900 | Có một kiện với mã ngoài BK-42 | Chưa biết có được lập sai bảng kê hay thuộc lô khác | Tra soát hồ sơ liên quan trong phạm vi được cấp quyền; không sửa bảng kê để khớp tổng |

“Hướng hoàn thiện hồ sơ” ở đây chỉ nói về dữ liệu và trách nhiệm. Không có dòng nào yêu cầu người học can thiệp máy, di chuyển kiện hoặc tự thu thập bằng chứng ở nơi chưa được phép.

## 6. Chuyển lời giải thành quy tắc hệ thống và tiêu chí nghiệm thu

### 6.1. Không ghi đè lịch sử để làm báo cáo đẹp

Hệ thống nên lưu kết quả đối soát gắn với phiên, ví dụ DS-BK42-T0, thay vì sửa log nguồn hoặc xóa dòng bất thường. Một hồ sơ ngoại lệ cần tối thiểu:

| Trường nghiệp vụ | Ví dụ hoặc ý nghĩa |
|---|---|
| Phiên đối soát và mốc chốt | DS-BK42-T0, mốc dữ liệu T0 |
| Bảng kê và phạm vi | BK-42, K005–K016, căn cứ loại K001–K004 |
| Mã kiện chuẩn hoặc tham chiếu tạm | K005 hoặc A01 |
| Loại đối tượng | Mã dự kiến, vật thể chưa nhận dạng, mã ngoài bảng kê |
| Hiện diện thực tế | Có tại T0, không thấy mã tại T0, hoặc chưa có dữ liệu |
| Căn cứ | Dòng log, xác nhận nhận, dòng kiểm đếm và phiên bản nguồn |
| Ngoại lệ còn mở | Thiếu nhận, chưa đồng bộ, chưa ghép mã, sai phạm vi |
| Trạng thái đối soát | Chờ xác minh, đủ bằng chứng, đóng có căn cứ |
| Người chịu trách nhiệm | Vai trò/người được giao xử lý hồ sơ, không mặc định quy lỗi |
| Quyết định và lịch sử | Ai chấp thuận, căn cứ gì, cập nhật tại phiên nào |

Trạng thái đối soát là một lớp riêng. “Đủ bằng chứng đối soát tại điểm D” không đồng nghĩa “giao thành công”, “đã thu COD” hoặc “được phép vận hành lại”.

### 6.2. Một bộ tiêu chí nghiệm thu có thể kiểm thử bằng dữ liệu

| Mã | Dữ kiện kiểm thử | Kết quả chấp nhận |
|---|---|---|
| AC01 | Nạp BK-42 có 16 mã và danh sách loại trừ hợp lệ gồm K001–K004 | Báo cáo có 12 mã trong `P`, giữ được căn cứ loại trừ cho 4 mã |
| AC02 | L01 và L02 cùng định danh nguồn, cùng `event_id`, cùng nội dung | Hiển thị được hai lần tiếp nhận nếu cần kiểm toán, nhưng chỉ tính một sự kiện nghiệp vụ D và một mã kiện K005 |
| AC03 | D của K007 đến muộn nhưng đã được tiếp nhận hợp lệ | Không tạo kiện hoặc lần bàn giao mới chỉ vì đến muộn; K007 vẫn chờ xác nhận nhận còn thiếu |
| AC04 | K010 chỉ có D lưu nguồn, chưa có tiếp nhận hợp lệ | Không tự đưa K010 vào `C`; hiển thị rõ tình trạng bằng chứng chưa đồng bộ |
| AC05 | D của K011 đến trung tâm trước S, quan hệ quan sát chưa được xác minh | Không tự kết luận di chuyển ngược; không dùng thứ tự nhận bản tin làm bằng chứng duy nhất để chốt trạng thái |
| AC06 | Chỉ K006, K012, K015, K016 đủ toàn bộ điều kiện của `C` | `C` có 4 mã, `R` có 8 mã đúng danh sách lời giải |
| AC07 | T0 có 10 mã thuộc BK-42, A01 và K900 | Tổng thực tế là 12; số vật thể kiểm lại là 8; vẫn hiển thị K013, K014 chưa ghép |
| AC08 | Chưa có bằng chứng liên kết A01 với mã chuẩn | Không tự gán A01 cho K013 hoặc K014 dù tổng số có thể khớp |
| AC09 | Người dùng chạy lại cùng bộ dữ liệu và cùng phiên bản quy tắc | Kết quả không đổi, không sinh thêm kiện, ngoại lệ hoặc số lần bàn giao trùng |
| AC10 | Một kiện của đơn nhiều kiện đủ bằng chứng, kiện khác chưa đủ | Không tổng hợp đơn thành “đã bàn giao đủ”; hiển thị trạng thái theo kiện và phần còn thiếu |
| AC11 | Người dùng chỉ có dữ liệu bàn giao nội bộ, không có bằng chứng giao hàng cho khách hoặc bảng kê COD | Không phát sinh “giao thành công”, khoản thu hộ hoặc xác nhận tiền đã nộp từ kết quả đếm kiện |
| AC12 | Có bằng chứng bổ sung sau T0 | Lưu phiên cập nhật, nguồn và người chấp thuận; xem lại được số liệu T0, không âm thầm viết lại lịch sử |

Nếu dữ liệu trùng mã vật lý xuất hiện trong một phiên khác, AC02 không cho phép gộp hai vật thể thành một. Cơ chế chống ghi nhận trùng sự kiện và cơ chế phát hiện trùng nhận dạng vật lý giải quyết hai vấn đề khác nhau.

### 6.3. Minh họa cập nhật sau T0, không thay đổi đề gốc

Giả sử sau T0 có các bằng chứng mới đã được người phụ trách chấp thuận:

- Hồ sơ nhận dạng liên kết duy nhất A01 với K013, không xung đột mã hoặc vật thể khác.
- Hồ sơ của K900 chứng minh kiện thuộc bảng kê BK-43, không thuộc BK-42.
- Một biên bản kiểm đếm tại khu an toàn khác xác nhận đúng một kiện K014 ở đó. Biên bản không xác nhận K014 đã được bàn giao tại D của BK-42.

Kết quả phải trình bày theo phiên mới, không sửa lời giải T0:

1. A01 và K013 được liên kết thành một đối tượng nhận dạng, không tính hai kiện. K013 đã được ghép với vật thể, nhưng chưa tự động đủ bằng chứng nhận tại D.
2. K900 vẫn là một kiện thực tế ở T0, nhưng hồ sơ BK-42 ghi nhận đây là kiện ngoài lô đã xác minh. Việc giải quyết hồ sơ của BK-43 không được coi là BK-42 đã có thêm một kiện của mình.
3. K014 không còn ở trạng thái “chưa biết vật thể tương ứng ở đâu” trong phiên mới; vẫn phải thể hiện chưa có xác nhận nhận tại D nếu bằng chứng đó còn thiếu.
4. Số vật thể kiểm lại của **ảnh chụp T0 vẫn là 8**. Số hồ sơ còn mở ở phiên mới phải tính lại theo bằng chứng đã giải quyết thực sự, không trừ một đơn vị cho mỗi tài liệu mới nhận.

Ví dụ này cho thấy “đã xác định danh tính/vị trí theo hồ sơ” và “đã bàn giao đủ bằng chứng” là hai mốc khác nhau. Một giấy tờ bổ sung có thể đóng một loại ngoại lệ nhưng không đóng toàn bộ hồ sơ.

### 6.4. Các lựa chọn thiết kế và lý do

1. **Tách mã dự kiến khỏi vật thể thực tế:** `R` là tập hồ sơ, còn danh sách kiểm lại T0 chứa vật thể. Nhờ vậy A01 không bị đếm thêm lần nữa chỉ vì có thể liên quan K013 hoặc K014.
2. **Dùng xác nhận nhận độc lập với quét D:** hai tín hiệu có mục đích khác nhau. K005 có D hợp lệ nhưng chưa có xác nhận nhận, nên chưa đủ điều kiện đóng; tự tạo xác nhận từ quét sẽ làm mất phép kiểm tra này.
3. **Đóng theo từng loại ngoại lệ, không theo số giấy tờ bổ sung:** việc ghép A01 với K013 chỉ giải quyết nhận dạng. Thiết kế này ngăn đóng nhầm cả ngoại lệ thiếu xác nhận bàn giao khi mới xác minh được mã.
4. **Lưu ảnh chụp phiên và phiên bản quy tắc:** báo cáo T0 phải tái lập được dù sau đó có dữ liệu đến muộn. Người duyệt so sánh được điều gì thực sự thay đổi, thay vì thấy số cũ bị viết lại không có căn cứ.

## 7. Bàn giao kết quả cho vận hành và các công đoạn sau

### 7.1. Mẫu thông báo cho trưởng ca

> Đối soát BK-42 tại mốc T0: phạm vi gồm 12 mã kiện sau khi loại 4 mã có hồ sơ đóng hợp lệ. Có 4 mã đủ bằng chứng không cần kiểm lại chi tiết. Trong khu đối soát an toàn, 8 kiện cần kiểm lại: K005, K007, K008, K009, K010, K011, A01 và K900. K013, K014 chưa ghép được với kiện thực tế. Tổng thực tế 12 không chứng minh khớp bảng kê vì có A01 chưa nhận dạng và K900 ngoài lô. Chưa có kết luận mất hàng. Các hồ sơ còn mở được giữ ở trạng thái chờ xác minh, kèm căn cứ theo từng kiện.

Thông báo này đủ để người nhận biết khối lượng việc và lý do, không biến kết quả đối soát thành chỉ dẫn xử lý thiết bị. Báo cáo chi tiết đính kèm trong hệ thống phải cho phép truy về từng nguồn bằng chứng, không chỉ có một số tổng.

### 7.2. Ảnh hưởng đến chuyển trạng thái, giao một phần và COD

Bài tập dừng ở đối soát công đoạn kho nhưng thiết kế trạng thái sẽ ảnh hưởng tới giao nhận:

- **Bàn giao một phần trong kho:** ví dụ DH-A có K005 và K006. K006 đủ bằng chứng không làm K005 hợp lệ theo. Có thể biểu diễn “1/2 kiện đủ bằng chứng tại công đoạn”, không gộp thành “đã hoàn tất đơn”.
- **Quét trùng:** không tăng số kiện, số lần giao hoặc số tiền thu hộ. Nếu có hai vật thể cùng mã thì mở ngoại lệ nhận dạng, không áp dụng quy tắc bỏ dòng trùng một cách máy móc.
- **Bản tin muộn hoặc sai thứ tự tiếp nhận:** bảo toàn lịch sử; phân biệt quan sát gốc và lúc đồng bộ. Không tạo thêm lần giao hoặc làm lùi một trạng thái đã có bằng chứng hợp lệ chỉ vì log cũ đến sau.
- **Mất kết nối:** phân biệt “có bản ghi tại nguồn”, “đã được hệ thống tiếp nhận hợp lệ” và “đã bàn giao được xác nhận”. Không dùng một nhãn “đã quét” cho cả ba.
- **Giao một phần cho người nhận ở công đoạn sau:** cần bằng chứng giao hàng nêu đúng kiện nào được giao, kiện nào chưa giao, gắn đúng vận đơn và lần giao. Hồ sơ nhận nội bộ trong bài không thay thế được bằng chứng này.
- **Lệch COD ở công đoạn sau:** đối soát theo số tiền phải thu được nghiệp vụ chấp thuận, bằng chứng đã thu và bảng kê bàn giao/nộp tiền. Không suy ra số tiền từ số kiện đủ bằng chứng. Thiếu hoặc thừa kiện không tự động xác định mức thiếu hoặc thừa COD.

Các quy tắc này giúp ngăn sự cố dữ liệu ở một điểm kho lan thành xác nhận sai ở công đoạn trung chuyển, giao nhận, thu hộ hoặc hoàn hàng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Lấy 12 mã dự kiến bằng 12 vật thể để đóng BK-42 | Chỉ so sánh tổng, bỏ qua danh tính; che khuất K013, K014 chưa ghép và K900 ngoài lô | Đối chiếu từng mã với từng dòng kiểm đếm; giữ A01 chưa nhận dạng, K900 ngoài lô và hai mã chưa ghép thành các ngoại lệ riêng |
| Tính hai dòng D-105 thành hai kiện hoặc hai lần bàn giao | Nhầm lần truyền với sự kiện nghiệp vụ; làm tăng khống sản lượng và trạng thái hoàn tất | Gắn hai lần tiếp nhận vào một sự kiện đã xác minh cùng nguồn, định danh và nội dung; vẫn giữ lịch sử tiếp nhận để kiểm toán |
| Dùng `received_at` để kết luận K011 đi ngược hoặc tự làm lùi trạng thái | Bỏ qua mất kết nối và bản tin sai thứ tự; dựng sai chuỗi trách nhiệm | Tách thời điểm nguồn và thời điểm nhận, giữ trạng thái đã có căn cứ; mở xác minh quan hệ sự kiện nếu chưa đủ thông tin |
| Xem bản D lưu nguồn của K010 là xác nhận bàn giao hoàn chỉnh | Gộp bằng chứng cục bộ, tiếp nhận trung tâm và xác nhận nhận thành một nhãn | Hiển thị riêng ba mức bằng chứng; chỉ đưa vào `C` khi đủ toàn bộ điều kiện đã được chấp thuận |
| Gán A01 cho K013 vì đang thiếu hai mã, rồi lấy K900 bù K014 | Ép dữ liệu khớp tổng mà không có chứng cứ nhận dạng hoặc điều chỉnh bảng kê | Giữ tham chiếu A01 và K900 nguyên trạng; chỉ liên kết mã hoặc đổi phạm vi khi có hồ sơ hợp lệ và người chấp thuận |
| Cộng 8 vật thể cần kiểm lại với 2 mã chưa ghép thành 10 kiện | Hai danh sách có đơn vị khác nhau và có thể cùng nói về một vật thể | Báo hai chỉ số riêng kèm danh sách; không cộng cho đến khi biết quan hệ nhận dạng và mục đích phép tính |
| Xóa log gửi lại, sửa ngầm T0 hoặc đóng toàn bộ hồ sơ khi có một tài liệu mới | Muốn làm báo cáo gọn nhưng mất dấu nguồn và nhầm đóng một ngoại lệ với hoàn tất đối soát | Lưu bản gốc, quan hệ trùng và phiên cập nhật; ghi chính xác loại ngoại lệ được giải quyết, căn cứ và người duyệt |
| Từ “đủ bằng chứng tại D” suy ra giao khách thành công, đã thu COD hoặc được vận hành lại | Dùng kết quả ngoài phạm vi có hiệu lực; ảnh hưởng sai trách nhiệm giao nhận, tiền thu hộ và an toàn | Giới hạn kết luận ở phiên đối soát nội bộ; chỉ xét POD/COD khi có hồ sơ riêng, không dùng báo cáo này làm quyết định về thiết bị |

## Bài thực hành

Bốn bài dưới đây là **bốn ca độc lập**, không cộng số liệu giữa các bài hoặc với BK-42. Trong mỗi ca, hàng là hàng thông thường; bản kiểm đếm đã do nhân sự có thẩm quyền lập trong khu an toàn được phê duyệt. Chỉ phân tích dữ liệu đã cho. Một mã thuộc `C` khi có D đã được trung tâm tiếp nhận hợp lệ, xác nhận nhận độc lập đúng bảng kê, đúng một vật thể mang mã tại mốc chốt và không có mâu thuẫn. Dòng gửi lại chỉ được gộp về mặt nghiệp vụ nếu cùng nguồn, định danh và nội dung đã được xác minh.

### Bài 1. Đếm theo hai đơn vị

**Đầu vào:** BK-A có `M = {A1, A2, A3, A4, A5, A6}`. A1 có hồ sơ đóng trước ranh giới và được chấp thuận loại trừ. T0 có đúng một kiện cho mỗi mã A2, A3, A4 và một vật thể X-A chưa nhận dạng. A2, A3 đủ mọi điều kiện của `C`; A4 chỉ có S, chưa có D và chưa có xác nhận nhận. Không có bằng chứng ghép X-A với mã chuẩn; không có vật thể nào khác trong T0.

**Đầu ra:** Liệt kê và đếm `P`, `C`, `R`; liệt kê vật thể cần kiểm lại và mã chưa ghép. Viết một câu giải thích vì sao không cộng hai danh sách cuối thành số kiện.

### Bài 2. Quét gửi lại và chứng cứ chưa hoàn chỉnh

**Đầu vào:** BK-B có `P = {B1, B2, B3}`, không có loại trừ. T0 có đúng một vật thể cho mỗi mã, không có ngoại lệ nhận dạng. Trung tâm nhận hai dòng D của B1 cùng nguồn, cùng `event_id = DB1`, cùng nội dung; đã xác minh dòng thứ hai là bản gửi lại. B1 có xác nhận nhận độc lập hợp lệ. B2 có một D hợp lệ đến muộn nhưng chưa có xác nhận nhận. B3 có D chỉ lưu tại nguồn, chưa được trung tâm tiếp nhận hợp lệ; B3 đã có xác nhận nhận độc lập. Không có mâu thuẫn khác.

**Đầu ra:** Tính số sự kiện D duy nhất đã được trung tâm tiếp nhận hợp lệ; xác định `C`, `R` và số vật thể cần kiểm lại. Nêu bằng chứng còn thiếu của B2, B3 và vì sao “đã có quét” chưa đủ để đóng cả hai.

### Bài 3. Hai vật thể cùng một mã

**Đầu vào:** BK-C có `P = {C31, C32, C33}`. T0 có bốn vật thể: V1 và V2 đều mang mã C31, V3 mang mã C32, V4 mang tham chiếu tạm U-C chưa ghép được với mã chuẩn. C31 có D hợp lệ và xác nhận nhận độc lập nhưng đang có mâu thuẫn hai vật thể cùng mã. C32 đủ mọi điều kiện của `C`. C33 chỉ có S, chưa thấy vật thể mang mã tương ứng; U-C chưa có bằng chứng liên kết. Không có mã ngoài bảng kê.

**Đầu ra:** Tính số mã trong `R`, số vật thể thực tế cần kiểm lại và số mã hoàn toàn chưa ghép với vật thể tại T0. Giải thích vì sao không áp dụng quy tắc bỏ dòng quét trùng để gộp V1 và V2, và vì sao chưa được kết luận mất C33.

### Bài 4. Thiết kế báo cáo có phiên và tiêu chí nghiệm thu

**Đầu vào:** BK-D có `P = {D1, D2, D3, D4}`. T0 có một vật thể cho mỗi mã D1, D2, D3 và một vật thể X-D mang mã ngoài BK-D; không có D4. D1, D2 đủ mọi điều kiện của `C`. D3 chỉ có D lưu nguồn, chưa được trung tâm tiếp nhận hợp lệ và chưa có xác nhận nhận. D4 chỉ có S. X-D chưa rõ lô, không có căn cứ thêm vào BK-D.

Ở T1, D của D3 đã được trung tâm tiếp nhận hợp lệ, bên nhận đã bổ sung xác nhận độc lập đúng BK-D; không còn mâu thuẫn của D3. Biên bản từ khu an toàn khác được chấp thuận xác nhận đúng một vật thể D4 tại đó nhưng **chưa xác nhận nhận tại D**, cũng chưa có D hợp lệ. X-D chưa có bằng chứng mới. Không có kiểm đếm T1 mới của khu T0. Quy tắc cho phép dùng bản kiểm đếm T0 khi bổ sung hồ sơ cho D3.

**Đầu ra:** Lập bảng chỉ số T0 và trạng thái hồ sơ mới tại T1; chỉ rõ chỉ số vật thể nào chưa thể tính mới. Viết ít nhất năm tiêu chí Given–When–Then để kiểm thử số đếm, dữ liệu bổ sung, lịch sử và giới hạn kết luận. Không đưa ra hướng dẫn di chuyển kiện hoặc xử lý thiết bị.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1:** `P = {A2, A3, A4, A5, A6}`, có 5 mã; `C = {A2, A3}`, có 2 mã; `R = {A4, A5, A6}`, có 3 mã. T0 có 4 vật thể, trong đó 2 vật thể cần kiểm lại là A4 và X-A. Hai mã A5, A6 chưa ghép được với vật thể. Không cộng 2 vật thể và 2 mã thành 4 kiện cần kiểm lại, vì X-A có thể tương ứng một mã chưa ghép khi có bằng chứng; các con số khác đơn vị và chưa biết quan hệ đầy đủ.

**Bài 2:** Có **2 sự kiện D duy nhất hợp lệ ở trung tâm**, của B1 và B2; ba dòng trung tâm gồm hai lần tiếp nhận của DB1 và một dòng B2, không phải ba sự kiện nghiệp vụ. D chỉ lưu nguồn của B3 không nằm trong số này. `C = {B1}`, `R = {B2, B3}`; có 2 vật thể cần kiểm lại, không có mã chưa ghép. B2 thiếu xác nhận nhận; B3 thiếu bằng chứng D được trung tâm tiếp nhận hợp lệ. Các chứng cứ bổ sung nhau chứ không thay thế nhau, nên cả hai vẫn còn mở.

**Bài 3:** `C = {C32}`, `R = {C31, C33}`, có 2 mã. Có **3 vật thể cần kiểm lại** là V1, V2, V4; chỉ V3 được loại khỏi vòng kiểm lại. C33 là 1 mã hoàn toàn chưa ghép; C31 đã có liên hệ nhưng không duy nhất nên vẫn có ngoại lệ nhận dạng. Hai vật thể cùng mã không phải hai lần truyền của một sự kiện, vì vậy phải giữ riêng V1, V2 trong kiểm đếm. U-C chưa được ghép, nên thiếu mã C33 trong T0 chưa chứng minh kiện đó đã mất.

**Bài 4:**

| Chỉ số hoặc trạng thái | T0 | Hồ sơ cập nhật tại T1 |
|---|---|---|
| Số mã trong `P` | 4 | 4, chưa có điều chỉnh phạm vi |
| `C` | D1, D2: 2 mã | D1, D2, D3: 3 mã |
| `R` | D3, D4: 2 mã | D4: 1 mã |
| Mã chưa ghép được với vật thể trong toàn bộ bằng chứng đang xét | D4: 1 mã | 0; đã xác định D4 ở khu an toàn khác |
| Vật thể cần kiểm lại của ảnh chụp T0 | D3 và X-D: 2 vật thể | Ảnh T0 vẫn là 2; không viết lại lịch sử |
| Số vật thể cần kiểm lại theo một kiểm đếm khu vực mới tại T1 | Chưa áp dụng | Chưa xác định vì chưa có kiểm đếm T1 của khu T0 |

D3 được đóng theo quy tắc dữ liệu đã cho. D4 đã giải quyết ngoại lệ chưa biết vật thể tương ứng nhưng còn thiếu D hợp lệ và xác nhận nhận, nên vẫn thuộc `R`. X-D vẫn là hồ sơ ngoài lô chưa giải quyết, không thuộc `R` của BK-D. Năm tiêu chí mẫu:

1. **Given** dữ liệu T0 đầy đủ như đề, **When** lập báo cáo BK-D, **Then** hiển thị `P = 4`, `C = 2`, `R = 2`, hai vật thể cần kiểm lại và D4 chưa ghép, kèm danh sách để kiểm chứng số tổng.
2. **Given** hồ sơ D3 còn mở, **When** tiếp nhận và duyệt đủ hai chứng cứ bổ sung ở T1, **Then** chuyển D3 vào `C`, lưu nguồn và người duyệt, không sinh kiện hoặc lần bàn giao mới do cập nhật hồ sơ.
3. **Given** D4 được xác nhận ở khu an toàn khác nhưng thiếu chứng cứ tại D, **When** cập nhật phiên T1, **Then** bỏ ngoại lệ chưa ghép của D4 nhưng giữ D4 trong `R` với lý do còn thiếu bằng chứng tại D.
4. **Given** phiên T1 đã có dữ liệu bổ sung, **When** mở lại báo cáo T0, **Then** số liệu và căn cứ T0 vẫn như cũ; không công bố số vật thể hiện tại của khu T0 khi chưa có kiểm đếm mới.
5. **Given** X-D chưa có hồ sơ và chỉ có bằng chứng nội bộ, **When** tổng hợp kết quả, **Then** giữ X-D ngoài BK-D, không tự chuyển giao khách thành công, thu COD hoặc kết luận về thiết bị.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một đơn có hai kiện không thể dùng một trạng thái của một kiện để kết luận đã bàn giao đủ đơn?
2. `event_time` và `received_at` trả lời hai câu hỏi khác nhau nào, và vì sao cần giữ cả hai khi bản tin đến muộn?
3. Thiếu một dòng quét chứng minh được điều gì và chưa chứng minh được điều gì về kiện thực tế?
4. Sau khi ghép được một tham chiếu tạm với mã chuẩn, vì sao hồ sơ vẫn có thể chưa được đóng?
5. Một hồ sơ nhận nội bộ có thể thay thế bằng chứng giao hàng cho khách và bảng kê thu hộ không? Vì sao?
6. Nếu chỉ có log và bảng kê nhưng chưa có bản kiểm đếm hợp lệ từ khu an toàn, người phân tích phải báo giới hạn nào?
7. Vì sao cần lưu phiên bản quy tắc và căn cứ loại trừ, thay vì chỉ lưu số cuối cùng của báo cáo?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–7</summary>

1. Đơn hàng và kiện là hai cấp đối tượng khác nhau. Chỉ khi các kiện trong phạm vi đều đủ điều kiện theo quy tắc tổng hợp mới kết luận đủ đơn; một kiện hợp lệ chỉ chứng minh phần của kiện đó.
2. `event_time` là lúc nguồn ghi nhận quan sát; `received_at` là lúc trung tâm nhận bản tin. Giữ cả hai giúp phân biệt độ trễ truyền với diễn biến nghiệp vụ, không dựng thêm chuyển động hoặc đảo trạng thái từ thứ tự tiếp nhận.
3. Nó chứng minh dữ liệu đã chốt đang thiếu quan sát đó, không tự chứng minh kiện không tồn tại, chưa được nhận hoặc bị mất. Cần đối chiếu nhận dạng, kiểm đếm và hồ sơ trách nhiệm để kết luận tiếp.
4. Ghép mã chỉ giải quyết danh tính. Các điều kiện khác như D hợp lệ, xác nhận nhận độc lập, lô và mâu thuẫn số lượng vẫn phải được kiểm tra trước khi đóng.
5. Không. Nhận nội bộ, giao cho khách và thu/nộp COD có phạm vi, bên xác nhận và chứng cứ khác nhau; xác nhận công đoạn kho không tạo bằng chứng cho các công đoạn sau.
6. Chưa xác định được số vật thể thực tế cần kiểm lại hoặc quan hệ ghép với thực tế. Có thể báo các mã còn thiếu bằng chứng trong phạm vi dữ liệu hiện có, nhưng không tự coi thiếu dữ liệu là số 0 hay yêu cầu tiếp cận thiết bị.
7. Số cuối cùng không giải thích được vì sao mã bị loại hoặc trạng thái được đóng. Phiên quy tắc và căn cứ cho phép tái lập kết quả, xác định điều gì thay đổi khi có chứng cứ mới và truy được người chấp thuận.

</details>

## Checklist nghiệm thu

Trước khi bàn giao báo cáo hoặc nghiệm thu chức năng đối soát, kiểm tra từng điều kiện sau:

- [ ] Ghi đúng bảng kê, ranh giới, mốc chốt và căn cứ chấp thuận từng mã loại trừ.
- [ ] Gắn nhãn riêng số mã dự kiến, số vật thể thực tế và số hồ sơ còn mở; không cộng các chỉ số khác đơn vị.
- [ ] Kèm danh sách đủ phần tử cho từng số tổng và đối chiếu được từng quyết định về nguồn bằng chứng.
- [ ] Không loại mã chỉ vì thiếu log; không dùng vật thể ngoài bảng kê để bù mã chưa thấy.
- [ ] Gộp đúng bản gửi lại đã xác minh, nhưng giữ các vật thể trùng mã là ngoại lệ riêng và giữ được lịch sử log.
- [ ] Tách thời điểm quan sát với thời điểm nhận bản tin; không tự đảo trạng thái từ thứ tự nhận log.
- [ ] Giữ A01 là tham chiếu tạm đến khi có bằng chứng ghép mã; ghi K013, K014 là chưa ghép tại T0, không tự kết luận mất.
- [ ] Mỗi mã trong `C` đáp ứng đủ điều kiện; mỗi ngoại lệ đóng có loại ngoại lệ, căn cứ, người chấp thuận và phiên dữ liệu.
- [ ] Xem lại được số liệu T0 sau khi có bằng chứng mới; chạy lại cùng dữ liệu và quy tắc không nhân đôi kết quả.
- [ ] Không thay bằng chứng giao hàng hoặc bảng kê COD bằng xác nhận nhận nội bộ; không tự tạo giao thành công hoặc khoản thu hộ.
- [ ] Chỉ dùng kiểm đếm được cung cấp từ khu an toàn đã phê duyệt; nếu thiếu thì báo chưa xác định, không đưa chỉ dẫn can thiệp thiết bị.

## Ghi nhớ

Điểm cốt lõi: **đếm đúng tập đối tượng trước, kiểm tra danh tính và chuỗi bằng chứng sau, rồi mới quyết định trạng thái**. Trong tình huống BK-42, câu trả lời có ích không chỉ là “8”, mà là “8 kiện thực tế tại T0 cần kiểm lại, kèm 2 mã dự kiến chưa ghép được; chưa đủ căn cứ kết luận mất hàng”.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra mô hình sự kiện phục vụ chia sẻ thông tin hiện diện và diễn biến của đối tượng trong chuỗi cung ứng; dùng để rà các trường sự kiện và quan hệ thời gian khi phân tích nhật ký. EPCIS không tự quy định điều kiện đóng đối soát BK-42.
- [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/): Tra từ vựng chuẩn cho bối cảnh nghiệp vụ của sự kiện EPCIS; dùng để thống nhất cách gọi bước nghiệp vụ, tránh diễn giải “đã quét” thành “đã bàn giao” mà không có quy tắc.
- [GS1 — General Specifications, cổng tiêu chuẩn chính thức](https://www.gs1.org/standards): Tra tài liệu General Specifications về khóa định danh và mã vạch, đặc biệt SSCC cho đơn vị logistics; dùng khi xác định mã đại diện đối tượng nào. Các mã K001–K016 trong bài là mã giả định, không được khẳng định là mã GS1 hợp lệ.
