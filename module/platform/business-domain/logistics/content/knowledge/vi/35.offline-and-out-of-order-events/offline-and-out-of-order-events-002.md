# Sự kiện nhận tại điểm đến xuất hiện trước sự kiện xuất tại điểm đi

> **Trọng tâm bài học:** Phân tích trường hợp điểm đến xác nhận nhận kiện trước khi trung tâm có nhật ký xuất của điểm đi, để vẫn quản lý đúng hàng và trách nhiệm bàn giao. **Nguyên tắc cốt lõi:** Tách thực nhận, tính đầy đủ chứng từ và quyền xử lý tiếp; chỉ bổ sung xuất đến muộn khi đúng kiện–chặng và đủ bằng chứng, không làm lùi vị trí hoặc nhân đôi số nhận.

## Mục tiêu học tập

- Phân biệt thứ tự trung tâm nhận dữ liệu với thứ tự nghiệp vụ của chặng vận chuyển và các mốc thời gian liên quan.
- Xác định khóa ghép xuất–nhận theo kiện, chặng, điểm đi–đến và bằng chứng bàn giao, thay vì chỉ dùng mã kiện.
- Thiết kế bảng quyết định tách thực nhận, hồ sơ thiếu xuất và quyền đi tiếp của hàng tại kho đến.
- Tính hạn bổ sung bằng chứng cho từng kiện–chặng và xử lý quét trùng, nhận một phần, xuất sai chặng hoặc mâu thuẫn giờ.
- Viết tiêu chí nghiệm thu để xuất đến muộn không làm sai tồn kho, lịch sử khách hàng, bằng chứng giao cuối hoặc đối soát COD.

Trong mạng lưới logistics, thứ tự hệ thống nhận được dữ liệu không nhất thiết là thứ tự hàng hóa di chuyển. Điểm đi có thể đã quét xuất một kiện hàng nhưng chưa gửi được nhật ký vì mất mạng. Điểm đến vẫn có thể tiếp nhận kiện đó và gửi sự kiện nhận trước khi nhật ký xuất được đồng bộ.

Bài toán nghiệp vụ không phải là ép dữ liệu trông đúng thứ tự. Bài toán là giữ đúng hai điều cùng lúc: **hàng đã được điểm đến nhận phải được quản lý tại điểm đến; bằng chứng còn thiếu của điểm đi phải tiếp tục được theo dõi cho đến khi đối soát xong**.

Bài học này tập trung vào luồng trung chuyển hàng thông thường giữa hai điểm vận hành. Các mã, giờ và thời hạn trong ví dụ là dữ liệu giả định để luyện phân tích, không phải quy định chung của ngành.

## 1. Hiểu đúng hiện tượng trước khi đặt quy tắc

Xét một chặng từ kho A đến điểm trung chuyển B:

Diễn biến vật lý có thể là A xuất rồi B nhận, trong khi trung tâm biết nhận B trước rồi mới biết xuất A. Luồng ra quyết định khi nhận B về trước như sau:

```mermaid
flowchart TD
    A["Trung tâm nhận bản ghi nhận tại B"] --> B{"Đủ căn cứ nhận đúng kiện và chặng?"}
    B -->|Chưa| C["Lưu quan sát và đưa hàng vào khu chờ xác minh"]
    B -->|Có| D["Ghi nhận B quản lý kiện đúng một lần"]
    D --> E{"Đã có xuất A phù hợp?"}
    E -->|Có| F["Hoàn thiện hồ sơ chặng"]
    E -->|Chưa| G["Mở thiếu xuất với chủ xử lý và hạn bổ sung"]
    G --> H{"Kết quả bổ sung bằng chứng"}
    H -->|Khớp kiện và chặng| F
    H -->|Mâu thuẫn hoặc sai chặng| I["Giữ hồ sơ xác minh, không tự sửa dữ liệu gốc"]
    H -->|Hết hạn vẫn thiếu| J["Chuyển quá hạn, giữ dấu vết và trách nhiệm"]
    F --> K["Giữ vị trí mới nhất theo bằng chứng, không lùi về A"]
```

Sơ đồ không tự cấp quyền đi tiếp cho mọi kiện: quyết định phân loại tiếp hay giữ tại khu chờ là quy tắc vận hành riêng, không phải cách thay đổi sự thật đã nhận.

Hai thứ tự này khác nhau nhưng chưa chứng minh có sai sót trong vận chuyển. Nếu sự kiện xuất đến muộn thực sự thuộc cùng kiện, cùng chặng và có bằng chứng phù hợp, chuỗi vận hành vẫn có thể hợp lệ.

Cần phân biệt ít nhất ba loại tình huống:

| Tình huống | Điều đã biết | Điều chưa thể kết luận |
|---|---|---|
| Điểm đến đã nhận, điểm đi chưa đồng bộ | Có bằng chứng nhận tại điểm đến; chưa có sự kiện xuất trong hệ thống trung tâm | Không được kết luận chắc chắn điểm đi chưa xuất hàng |
| Hai sự kiện đều đã về nhưng giờ nghiệp vụ nhận sớm hơn giờ nghiệp vụ xuất | Có mâu thuẫn thời gian hoặc tham chiếu cần xác minh | Không được tự kết luận là do mạng chậm |
| Không tìm thấy xuất sau thời hạn bổ sung bằng chứng | Hồ sơ chặng chưa đầy đủ và cần xử lý ngoại lệ | Không được mặc nhiên kết luận hàng đã mất hoặc chưa từng qua điểm đi |

Một màn hình chỉ hiển thị “luồng không hợp lệ” sẽ không đủ để tổ vận hành biết kiện đang ở đâu, ai đang giữ và phải làm gì tiếp theo.

## 2. Chọn đúng đối tượng và cấp độ trạng thái

### 2.1. Không dùng trạng thái đơn hàng để thay cho trạng thái từng kiện

| Đối tượng | Ý nghĩa trong bài | Điều phải tránh |
|---|---|---|
| Đơn hàng | Yêu cầu kinh doanh có thể được đáp ứng bằng nhiều kiện | Một kiện đến B không có nghĩa toàn bộ đơn hàng đã đến B |
| Kiện hàng | Đơn vị vật lý được nhận diện và quét qua các điểm | Gộp nhiều kiện thành một trạng thái chỉ vì cùng người nhận |
| Vận đơn | Hồ sơ vận chuyển, liên kết hàng và dịch vụ theo mô hình của doanh nghiệp | Mặc định mọi doanh nghiệp đều có quan hệ một vận đơn với đúng một kiện |
| Chặng vận chuyển | Một lần di chuyển có điểm đi, điểm đến và tham chiếu chuyến/bàn giao cụ thể | Ghép xuất của chặng trước với nhận của chặng sau |
| Lần giao | Một lần nhân viên giao tiếp cận người nhận ở khâu giao cuối | Xem quét nhận ở kho trung chuyển là một lần giao hoặc bằng chứng giao thành công |
| Bảng kê bàn giao | Danh sách dự kiến và kết quả bàn giao có phạm vi xác định | Xem việc có tên trên bảng kê là bằng chứng kiện đã được nhận thực tế |

Trong ví dụ bên dưới, mỗi kiện có một vận đơn riêng. Đây là lựa chọn của ví dụ, không phải quy tắc bắt buộc cho mọi hệ thống.

### 2.2. Khóa đối soát phải bao gồm ngữ cảnh chặng

Chỉ ghép hai sự kiện vì chúng có cùng mã kiện là chưa đủ. Một kiện có thể đi qua nhiều điểm, quay lại một điểm khi chuyển hoàn hoặc được điều phối lại.

Bộ thông tin phục vụ ghép và xác minh tối thiểu gồm:

- Mã kiện và tham chiếu vận đơn có hiệu lực.
- Mã chặng hoặc bộ tham chiếu bàn giao/chuyến giúp xác định đúng lần di chuyển.
- Điểm đi, điểm đến dự kiến và điểm thực hiện sự kiện.
- Loại nghiệp vụ: xuất đi, nhận đến, hoàn về hoặc điều chỉnh đã được phê duyệt.
- Tham chiếu bảng kê, người/nhóm giao và người/nhóm nhận nếu quy trình yêu cầu.

Nếu thiếu thông tin để xác định duy nhất chặng, hồ sơ phải ở diện chờ xác minh. Không tự gắn vào chặng đang mở gần nhất chỉ để đóng cảnh báo.

## 3. Tách các mốc thời gian khỏi kết luận nghiệp vụ

Một sự kiện quét có thể có các thời điểm khác nhau:

| Mốc | Ý nghĩa | Cách dùng nghiệp vụ |
|---|---|---|
| Thời điểm nghiệp vụ được ghi nhận tại nguồn | Thời điểm thiết bị hoặc ứng dụng tại điểm vận hành ghi nhận thao tác | Tái dựng diễn biến, nhưng phải xét độ tin cậy của đồng hồ và bằng chứng liên quan |
| Thời điểm lưu cục bộ | Thời điểm bản ghi được ứng dụng lưu khi chưa có kết nối, nếu hệ thống có lưu | Phân tích khoảng chờ gửi dữ liệu, không tự thay thế thời điểm bàn giao |
| Thời điểm hệ thống trung tâm tiếp nhận | Khi trung tâm thực sự nhận được bản ghi | Xác định độ trễ đồng bộ và thời điểm hệ thống bắt đầu biết sự kiện |
| Thời điểm áp dụng vào trạng thái nghiệp vụ | Khi sự kiện đã qua kiểm tra và ảnh hưởng đến hồ sơ | Giải thích vì sao một bản ghi đã về nhưng chưa được công nhận vào chuỗi chặng |

Tất cả thời gian cần có ngày và múi giờ hoặc quy tắc múi giờ thống nhất. Không so sánh riêng chuỗi “08:10” với “09:28” nếu chưa biết chúng thuộc ngày nào và được ghi theo múi giờ nào.

**Nguyên tắc quan trọng:** thời gian là một phần bằng chứng, không phải nguồn phán quyết duy nhất. Một giờ xuất sớm hơn giờ nhận không tự chứng minh đúng kiện, đúng chặng hoặc đúng người bàn giao. Ngược lại, đồng hồ thiết bị lệch không phải lý do tự sửa dữ liệu gốc cho vừa chuỗi mong muốn.

Khi có xác minh và điều chỉnh, cần lưu kết luận, người có thẩm quyền, căn cứ và liên kết tới bản ghi gốc. Lịch sử ban đầu vẫn được giữ để giải thích điều gì đã được biết tại từng thời điểm.

## 4. Sản phẩm mẫu: xuất ở A mất mạng, nhận ở B về trước

### 4.1. Dữ kiện

Ngày 18/06, cùng múi giờ UTC+7:

- Đơn `DH-072` có hai kiện `K-01`, `K-02`.
- Hai vận đơn tương ứng là `VD-01`, `VD-02`.
- Bảng kê `BK-072` liệt kê đúng hai kiện, đi từ A đến B trên chặng `C-072`.
- Cả hai kiện đã được nhận dạng đúng mã và kiểm đếm tại A trước khi xuất.
- Thiết bị của A lưu nhật ký xuất lúc 08:10 nhưng kết nối bị gián đoạn.
- B nhận thực tế hai kiện vào các thời điểm khác nhau, kiểm tra mã kiện và xác nhận bàn giao theo quy trình.
- Trong bài này, thời hạn bổ sung bằng chứng xuất là hai giờ kể từ lúc trung tâm nhận sự kiện nhận đầu tiên của **từng kiện trên chặng đó**. Đây là ngưỡng quản lý hồ sơ của ví dụ, không phải thời hạn giao hàng cho khách.

### 4.2. Nhật ký diễn biến

| Giờ nghiệp vụ | Trung tâm nhận lúc | Mã sự kiện | Diễn biến |
|---|---|---|---|
| 08:10 | 10:05 | `X-01` | A quét xuất `K-01` trên `C-072` |
| 08:10 | 10:06 | `X-02` | A quét xuất `K-02` trên `C-072` |
| 09:28 | 09:29 | `N-01` | B quét nhận và xác nhận `K-01` trên `C-072` |
| 09:31 | 09:32 | `N-02` | B quét nhận và xác nhận `K-02` trên `C-072` |

Bảng này được sắp theo nhóm nghiệp vụ để dễ đọc. Nếu sắp theo thời điểm trung tâm nhận, thứ tự là `N-01`, `N-02`, `X-01`, `X-02`.

### 4.3. Hệ thống nên cho thấy gì ở từng thời điểm?

**Lúc 09:30:**

- `K-01`: đã xác nhận nhận tại B; chuỗi chứng từ chặng còn thiếu xuất A.
- `K-02`: chưa có xác nhận nhận tại B trong hệ thống. Chỉ được hiển thị vị trí/bằng chứng xác nhận gần nhất cùng thời điểm tương ứng, không khẳng định nó vẫn đang nằm tại A.
- Bảng kê: đã nhận 1/2 kiện; không đóng nhận đủ.
- Đơn `DH-072`: không được gộp thành “tất cả kiện đã đến B”.
- Hồ sơ thiếu xuất của `K-01` đến hạn bổ sung lúc 11:29, tính từ 09:29.

**Lúc 09:33:**

- Hai kiện đều đã được B xác nhận nhận.
- Bảng kê đạt 2/2 kiện về kiểm đếm nhận thực tế, nhưng cả hai chuỗi bằng chứng xuất–nhận còn chờ đối soát.
- Hồ sơ `K-02` đến hạn bổ sung lúc 11:32, tính từ 09:32.
- Có thể hiển thị “nhận đủ kiện, chứng từ chặng chưa hoàn tất”. Không nên chỉ có một nhãn “đã đóng” làm người dùng hiểu rằng mọi nghĩa vụ đã xong.

**Lúc 10:07:**

- `X-01` và `X-02` đã được đối chiếu đúng kiện, đúng chặng, đúng A–B và có căn cứ phù hợp.
- Chuỗi xuất–nhận của hai kiện được hoàn thiện trước thời hạn.
- Vị trí xác nhận mới nhất vẫn là B, không quay về A hoặc trở lại “đang trung chuyển” chỉ vì bản ghi xuất vừa được gửi lên.
- Các hồ sơ chờ xuất được đóng với lý do “bổ sung sự kiện xuất đến muộn”; vẫn giữ thời điểm mở và đóng để truy vết.

Khoảng cách giữa thời điểm nghiệp vụ và thời điểm trung tâm nhận của `X-01` là 1 giờ 55 phút; với `N-01` là 1 phút. Hai con số này phản ánh độ trễ dữ liệu khác nhau, không phải thời lượng vận chuyển. Thời lượng nghiệp vụ từ xuất đến nhận của `K-01` theo các bằng chứng đã xác minh là 1 giờ 18 phút.

### 4.4. Sản phẩm đầu ra: bộ quy tắc chặng C-072

Bộ quy tắc dưới đây là đầu ra BA dùng cho kho và đội triển khai. Trong ca hàng thông thường này, giả định quản lý vận hành đã cho phép kiện nhận đúng, bao gói bình thường và bàn giao đủ căn cứ được chuyển vào phân loại dù còn chờ nhật ký xuất; trường hợp không đủ điều kiện phải ở khu chờ xác minh.

| Mã | Điều kiện | Kết quả nghiệp vụ và dấu vết bắt buộc |
|---|---|---|
| QT-01 | Nhận B đúng kiện–chặng, đủ căn cứ, chưa có xuất A | Tăng số thực nhận của đúng kiện một lần; hiển thị B quản lý; mở một hồ sơ thiếu xuất có chủ xử lý là đầu mối đối soát chặng, phối hợp A và B |
| QT-02 | Mở thiếu xuất cho kiện–chặng lần đầu | Hạn bằng thời điểm trung tâm nhận sự kiện nhận hợp lệ đầu tiên cộng hai giờ liên tục; không đặt lại hạn khi gửi lại bản ghi |
| QT-03 | Đúng mã, đủ căn cứ nhận, bao gói bình thường theo giả định ca | Được chuyển vào phân loại tại B; cờ thiếu xuất vẫn còn, B chịu trách nhiệm hàng thực nhận và chủ hồ sơ tiếp tục đôn đốc A |
| QT-04 | Xuất đến muộn, cùng kiện, C-072, A–B, trình tự và bằng chứng đã xác minh | Bổ sung lịch sử; đóng hồ sơ với tham chiếu xuất, căn cứ ghép, người/hệ thống áp dụng và giờ đóng; không đổi nhận B hoặc tăng tồn |
| QT-05 | Xuất khác chặng hoặc có mâu thuẫn nghiệp vụ | Không tự ghép; giữ nhận B nếu vẫn hợp lệ; giao xác minh, lưu căn cứ và kết luận, không sửa nhật ký gốc |
| QT-06 | Đến hạn mà chưa đủ xuất phù hợp | Chuyển quá hạn và đưa vào hàng đợi của chủ hồ sơ; B tiếp tục quản lý hàng, quyền đi tiếp/giữ theo quyết định đã có; không xóa lịch sử quá hạn nếu đóng sau đó |
| QT-07 | Tính hoàn tất bảng kê và thông tin bên ngoài | Tách số thực nhận khỏi số hồ sơ chặng hoàn chỉnh; không công nhận giao cuối hoặc thu/nộp COD từ sự kiện trung chuyển |

**Đầu ra cuối ca tại 10:07:** bảng kê BK-072 nhận đủ 2/2 kiện, có 2/2 chuỗi xuất–nhận đã hoàn thiện; K-01 và K-02 vẫn do B quản lý, cả hai được phân loại theo QT-03. Hai hồ sơ thiếu xuất đã đóng trước hạn 11:29 và 11:32; nhật ký X-01, X-02, N-01, N-02 được giữ nguyên. Không tạo lần giao cuối hay bút toán thu COD.

Ba lựa chọn thiết kế quan trọng:

1. **Đếm theo kiện–chặng:** mỗi kiện có giờ nhận và hạn riêng, nên K-02 không bị áp hạn 11:29 của K-01. Cũng không lấy 2/2 thực nhận làm bằng chứng 2/2 hồ sơ đầy đủ trước 10:07.
2. **Tách quyền đi tiếp khỏi hồ sơ:** B vẫn có thể phân loại hàng đúng theo quyền đã duyệt, trong khi thiếu xuất còn người xử lý. Điều này tránh để hàng không có nơi chịu trách nhiệm hoặc ngừng luồng kho chỉ vì chậm dữ liệu.
3. **Bổ sung lịch sử, không thay thế hiện tại:** X-01 về muộn chỉ hoàn thiện C-072; không phát thông báo khách rằng kiện vừa rời A và không ghi giảm tồn B.

**Nhánh ngoại lệ độc lập:** nếu X-02 về lúc 11:40 thay vì 10:06, hồ sơ K-02 đã quá hạn từ 11:32. Sau khi ghép khớp, có thể đóng lúc xác minh xong nhưng phải giữ dấu vết quá hạn; số nhận vẫn 2/2 và không suy ra giao khách bị trễ. Nếu X-02 thuộc chặng khác, QT-05 áp dụng và hồ sơ C-072 chưa được đóng. Không cộng nhánh này vào kết quả cuối ca 10:07 ở trên.

## 5. Thiết kế quy tắc xử lý: nhận hàng không đồng nghĩa bỏ qua chứng từ

### 5.1. Tách ba chiều cần quản lý

Thay vì bắt mọi thứ đi qua một cột trạng thái duy nhất, yêu cầu nghiệp vụ nên phân biệt:

1. **Thực tế tiếp nhận:** kiện đã được ai xác nhận nhận, ở đâu, khi nào, có đủ căn cứ hay không.
2. **Tính đầy đủ của chuỗi chặng:** đã có xuất và nhận phù hợp chưa; còn thiếu hoặc mâu thuẫn điều gì.
3. **Quyền xử lý tiếp:** được nhập khu phân loại, chờ xác minh, chờ bổ sung hồ sơ hay bị giữ theo một lý do cụ thể.

Một kiện có thể đồng thời là “đã nhận tại B”, “thiếu bằng chứng xuất A” và “được chuyển vào phân loại theo quy trình ngoại lệ”. Nếu doanh nghiệp yêu cầu dừng xử lý cho loại ngoại lệ này thì chiều thứ ba phải thể hiện lệnh giữ, người chịu trách nhiệm và điều kiện giải tỏa. Không đổi sự thật đã tiếp nhận thành “chưa nhận” để biểu diễn lệnh giữ.

### 5.2. Bảng quyết định theo tình trạng bằng chứng

| Dữ liệu đang có | Xử lý thực tế tiếp nhận | Xử lý hồ sơ chặng | Việc không được làm |
|---|---|---|---|
| Nhận B hợp lệ, chưa có xuất A | Ghi nhận B tiếp nhận đúng kiện | Mở hồ sơ thiếu bằng chứng xuất, chờ đồng bộ/đối soát | Chặn toàn bộ việc ghi nhận nhận chỉ vì thiếu sự kiện trước |
| Xuất A đến muộn, ghép khớp và trình tự nghiệp vụ hợp lý | Giữ vị trí B | Bổ sung mắt xích xuất; đóng ngoại lệ tương ứng | Đưa kiện từ B lùi về trạng thái xuất A |
| Xuất A đến muộn nhưng không cùng chặng | Giữ nhận B nếu bằng chứng nhận vẫn hợp lệ | Không ghép; tìm đúng tham chiếu và giữ ngoại lệ | Dùng bất kỳ xuất nào cùng mã kiện để lấp chỗ trống |
| Xuất cùng chặng nhưng giờ nghiệp vụ sau nhận | Không phủ nhận nhận chỉ do so giờ | Chuyển sang đối soát mâu thuẫn thời gian và bằng chứng | Tự sửa giờ gốc hoặc tự đổi thứ tự để làm đẹp hồ sơ |
| Quét tại B nhưng không xác định được mã kiện/chặng hoặc bên giao | Lưu lần quan sát; tiếp nhận vào khu chờ xác minh theo quy trình | Chưa tự công nhận là nhận hợp lệ của chặng dự kiến | Biến mọi lần quét thành một lần bàn giao đã xác nhận |
| Hết hạn vẫn chưa có xuất phù hợp | Giữ thông tin nơi đang giữ hàng theo bằng chứng | Quá hạn bổ sung; giao chủ hồ sơ xử lý tiếp | Xóa nhận B, tạo xuất giả định như thể đó là sự kiện quan sát được |

Việc “không chặn ghi nhận nhận” không có nghĩa mọi kiện đều được phép đi tiếp vô điều kiện. Hàng thực nhận cần có nơi quản lý và người chịu trách nhiệm ngay cả khi hồ sơ chưa hoàn chỉnh. Với sai lệch mã, thiếu kiện, dấu hiệu bao gói bất thường hoặc bàn giao chưa xác nhận, quy trình có thể yêu cầu khu chờ riêng và quyết định của quản lý ca.

### 5.3. Không dùng một thứ hạng trạng thái đơn giản cho toàn hành trình

Quy tắc “chỉ cho tăng trạng thái, không cho giảm” có vẻ giải quyết được bản ghi đến muộn, nhưng dễ sai khi kiện quay đầu hoặc bắt đầu chặng mới. “Nhận tại B” của chặng A–B không có nghĩa mọi sự kiện xuất sau đó đều cũ: xuất B–C có thể là bước tiếp theo hoàn toàn hợp lệ.

Cần đánh giá sự kiện trong phạm vi chặng và bằng chứng của nó. Với sự kiện xuất A–B đến muộn, hệ thống bổ sung lịch sử A–B mà không thay thế vị trí mới hơn đã xác nhận. Nếu kiện đã xuất B–C, việc bổ sung xuất A–B cũng không được đưa kiện quay về B.

## 6. Đối soát, trách nhiệm và xử lý tiếp tại kho

### 6.1. Bằng chứng cần đối chiếu

Người phân tích cần chỉ rõ nguồn bằng chứng nào được quy trình doanh nghiệp chấp nhận:

- Nhật ký quét tại A và B, gắn với thiết bị, điểm thao tác và người thực hiện.
- Bảng kê `BK-072`, số kiện dự kiến, số thực nhận và phần chênh lệch.
- Biên bản hoặc xác nhận bàn giao giữa bên vận chuyển và B, nếu quy trình yêu cầu.
- Dấu vết lưu cục bộ/đồng bộ để giải thích khoảng thời gian dữ liệu chưa về.
- Ghi nhận thực tế tại khu nhận của B đối với mã không khớp, thiếu kiện hoặc bao gói có bất thường.

Nhật ký cho thấy một thao tác đã được ghi nhận; nó không tự thay thế toàn bộ điều kiện xác nhận chuyển trách nhiệm. Nếu doanh nghiệp yêu cầu cả hai bên cùng xác nhận, một lần quét đơn lẻ chưa đủ để công nhận bàn giao hoàn tất.

Bằng chứng giao hàng cho người nhận cuối và bảng kê COD không dùng để thay cho bằng chứng xuất–nhận trung chuyển. Chúng thuộc những nghĩa vụ khác của hành trình.

### 6.2. Phân công xử lý hồ sơ thiếu xuất

| Vai trò | Trách nhiệm trong ngoại lệ này | Kết quả cần lưu |
|---|---|---|
| Tổ nhận B | Kiểm đếm, nhận diện, ghi nhận thực nhận và chênh lệch | Ai nhận, kiện nào, ở đâu, lúc nào; thiếu điều kiện gì |
| Đầu mối xuất A | Kiểm tra nhật ký đang chờ gửi và chứng từ xuất | Có hay không có bằng chứng xuất phù hợp; nguyên nhân thiếu dữ liệu |
| Điều phối chặng | Xác minh chuyến, bảng kê và bên đang giữ hàng | Tham chiếu chặng đúng, hướng xử lý nếu đi sai điểm |
| Quản lý ca/chủ hồ sơ ngoại lệ | Quyết định cho đi tiếp hoặc giữ theo thẩm quyền | Quyết định, căn cứ, người phê duyệt, điều kiện đóng |

Mỗi hồ sơ nên có một chủ xử lý chính. Việc chuyển cho A bổ sung bằng chứng không được khiến B mất trách nhiệm quản lý số hàng B đã thực nhận. Nếu quyền sở hữu hồ sơ được chuyển cho ca sau, phải còn hạn xử lý và lịch sử bàn giao công việc.

### 6.3. Hạn bổ sung bằng chứng không thay đổi cam kết giao hàng

Trong ví dụ, `K-01` có hạn bổ sung xuất lúc 11:29. Thời hạn đó chỉ điều khiển hàng đợi ngoại lệ.

Không vì hồ sơ đang chờ xuất mà:

- Đặt lại giờ nhận B thành lúc 10:05 khi bản ghi xuất về.
- Dời hạn giao khách sang muộn hơn một cách tự động.
- Dừng tính thời gian lưu kho mà không có quy tắc nghiệp vụ được phê duyệt.
- Quy trách nhiệm chậm vận chuyển cho A chỉ từ độ trễ gửi dữ liệu.

Nếu `X-01` về sau 11:29, hồ sơ có thể được đóng sau xác minh, nhưng vẫn phải giữ dấu vết đã quá hạn bổ sung. Không xóa lịch sử quá hạn chỉ vì cuối cùng đã đủ giấy tờ.

## 7. Quét trùng, lệch chặng và nhận một phần

### Quét trùng không được nhân đôi số hàng

Một thiết bị có thể gửi lại bản ghi vì chưa nhận được phản hồi. Nếu cùng một sự kiện nhận được gửi lại, không tạo thêm một kiện nhập kho, không tăng số nhận bảng kê và không mở thêm hồ sơ thiếu xuất cho cùng kiện–chặng.

Nếu có hai mã sự kiện khác nhau nhưng cùng mô tả một lần nhận, cần quy tắc nhận diện trùng nghiệp vụ. Không xóa tùy tiện một bản ghi: một lần quét lại có thể là thao tác kiểm đếm hoặc một sự kiện thực tế khác. Kết quả đối soát phải cho biết bản nào là căn cứ nhận, bản nào là quan sát bổ sung hoặc trùng đã xác minh.

### Nhận một phần phải giữ chênh lệch theo từng kiện

Giả sử một nhánh độc lập của ví dụ: đến 09:33 B chỉ xác nhận `K-01`, chưa có `N-02`.

- Bảng kê vẫn là 1/2 kiện nhận, còn `K-02` chưa có xác nhận tại B.
- Ngoại lệ “thiếu xuất” của `K-01` không đồng nghĩa “thiếu hàng” của `K-01`.
- Việc chưa nhận `K-02` phải được xem theo giờ dự kiến và quy trình kiểm đếm riêng. Không dùng xuất A đến muộn của `K-01` để kết luận về `K-02`.
- Khi xuất A của cả hai kiện được bổ sung, bảng kê vẫn chưa đạt nhận đủ nếu thiếu bằng chứng nhận `K-02`.

Điểm này giúp tránh gộp hai vấn đề khác bản chất: **hàng đã đến nhưng hồ sơ thiếu** và **chưa có xác nhận hàng đã đến**.

### Lệch chặng không phải lỗi thứ tự dữ liệu

Nếu sự kiện xuất nhận được là xuất A–C nhưng sự kiện nhận là nhận tại B, cần xác minh điều phối lại, đi sai điểm hoặc sai tham chiếu. Không tự chuyển A–C thành A–B. Quyết định điều chỉnh tuyến phải theo thẩm quyền và để lại lịch sử; nhật ký gốc vẫn được giữ nguyên.

## 8. Tác động đến tồn kho, theo dõi khách hàng và COD

### 8.1. Tồn kho và bảng kê

Tồn hiện diện tại B phải phản ánh những kiện B đã xác nhận thực nhận đúng một lần. Nếu ứng dụng của A còn giữ số liệu cũ vì chưa đồng bộ, không cộng cơ học hai số liệu cục bộ để coi là có hai kiện vật lý.

Báo cáo nên tách:

- Số kiện xác nhận đang do B quản lý.
- Số kiện nhận B nhưng thiếu bằng chứng xuất của chặng.
- Số kiện dự kiến nhưng chưa xác nhận nhận.
- Số kiện chưa xác định đủ danh tính hoặc tham chiếu để nhập vào luồng thông thường.

Không lấy “số xuất đã đồng bộ trừ số nhận đã đồng bộ” làm bằng chứng duy nhất về tồn đang trung chuyển. Khi nhận về trước, phép trừ đó có thể âm do dữ liệu chưa đầy đủ, không phải số kiện vật lý âm. Báo cáo phải thể hiện chênh lệch đối soát thay vì che bằng cách ép về 0.

### 8.2. Theo dõi bên ngoài

Trạng thái công khai có thể là “Đã đến điểm trung chuyển B” khi bằng chứng nhận đạt yêu cầu. Chi tiết “thiếu nhật ký xuất A” thường thuộc màn hình xử lý nội bộ, trừ khi doanh nghiệp có nhu cầu thông báo cụ thể.

Khi xuất A đến muộn, lịch sử có thể được bổ sung ở vị trí nghiệp vụ phù hợp. Không gửi thông báo mới kiểu “Đơn vừa rời A” làm khách hiểu rằng kiện đã rời B quay lại A. Nếu trước đó đã công bố thông tin sai, quy trình sửa thông tin phải được xác định riêng thay vì dùng thông báo tự động mâu thuẫn.

### 8.3. Không suy diễn giao thành công hoặc thu hộ

Quét nhận tại B không chứng minh người nhận cuối đã nhận hàng. Nó cũng không tạo nghĩa vụ ghi nhận “đã thu COD”, “đã nộp COD” hoặc “đã đối soát đủ tiền”.

Muốn công nhận giao thành công cần bằng chứng của lần giao cuối theo quy trình. Muốn đối soát COD cần số phải thu, số thực thu, người thu, lần giao liên quan và chứng từ/bảng kê bàn giao tiền. Sự kiện xuất đến muộn chỉ bổ sung chuỗi hàng hóa của chặng, không tự điều chỉnh số tiền thu hộ hay bù chênh lệch tiền.

## 9. Tiêu chí nghiệm thu theo hành vi vận hành

Các tiêu chí sau giả định B có đủ điều kiện xác nhận nhận theo quy trình. Trường hợp chỉ quét quan sát nhưng chưa đủ điều kiện phải được kiểm tra riêng.

| Ca kiểm tra | Đầu vào/điều kiện | Kết quả mong đợi |
|---|---|---|
| Nhận trước xuất trong dữ liệu trung tâm | `N-01` về lúc 09:29, chưa có `X-01` | `K-01` được ghi nhận nhận B đúng một lần; mở thiếu xuất trên `C-072`, hạn 11:29 |
| Xuất đến muộn nhưng hợp lệ | `X-01` về 10:05, thời điểm nghiệp vụ 08:10, khớp kiện/chặng/bằng chứng | Bổ sung lịch sử xuất; đóng thiếu xuất; vị trí vẫn B |
| Gửi lại cùng sự kiện nhận | `N-01` được gửi lại sau khi đã áp dụng | Không tăng tồn, không tăng số nhận và không tạo thêm hồ sơ ngoại lệ |
| Xuất khác chặng | Có xuất cùng mã kiện nhưng thuộc chặng khác | Không dùng để đóng thiếu xuất của `C-072`; giữ quan hệ đúng của bản ghi |
| Mâu thuẫn giờ nghiệp vụ | Xuất cùng chặng có giờ nghiệp vụ 10:00, nhận B lúc 09:28 | Mở/chuyển hồ sơ xác minh mâu thuẫn; không tự sửa giờ và không tự lùi vị trí |
| Chưa nhận đủ bảng kê | Chỉ có nhận `K-01`, chưa có nhận `K-02` | Hiển thị 1/2 kiện nhận; không coi đơn và bảng kê đã nhận đủ |
| Hết hạn bổ sung | Đến 11:30 vẫn không có xuất hợp lệ cho `K-01` | Hồ sơ quá hạn, có chủ xử lý và thông báo nội bộ theo quy tắc; B vẫn quản lý hàng đã nhận |
| Bản ghi xuất đến khi kiện đã sang chặng sau | `K-01` đã xuất B–C rồi mới nhận được xuất A–B | Chỉ hoàn thiện chặng A–B; không thay thế trạng thái/vị trí xác nhận của chặng sau |
| Không có bằng chứng giao cuối và thu tiền | Chỉ có xuất A và nhận B, dù đầy đủ | Không đánh dấu giao thành công, không ghi đã thu hoặc đã nộp COD |

Ngoài kết quả trên màn hình, nghiệm thu cần xem nhật ký: sự kiện gốc còn nguyên, bằng chứng ghép chặng có thể truy ra, người quyết định ngoại lệ được ghi nhận, số liệu tồn/bảng kê không bị cộng lặp.

## 10. Câu hỏi BA cần chốt với vận hành

Không nên để đội triển khai tự suy đoán những điểm sau:

1. Khi nào một lần quét ở khu nhận trở thành xác nhận nhận? Có cần đối chiếu bên giao hoặc biên bản không?
2. Mã nào nhận diện duy nhất chặng, đặc biệt khi kiện quay lại điểm cũ hoặc có thay đổi tuyến?
3. Khi thiếu xuất nhưng đã nhận đúng hàng, loại kiện nào được đi tiếp và ai có quyền yêu cầu giữ?
4. Thời hạn bổ sung bắt đầu từ mốc nào, tính theo giờ liên tục hay lịch ca, ai nhận việc khi quá hạn?
5. Ai xác minh đồng hồ lệch, bằng chứng nào được dùng và ai được phê duyệt kết luận?
6. Khi một kiện nhận còn kiện khác chưa nhận, bảng kê và đơn hàng hiển thị ra sao?
7. Báo cáo nào dùng dữ liệu đã xác minh, báo cáo nào hiển thị tạm thời kèm cờ thiếu bằng chứng?
8. Khi sự kiện cũ được bổ sung, lịch sử cho khách và thông báo có cần thay đổi không?

Đầu ra của các câu hỏi này là quy tắc có chủ sở hữu, điều kiện áp dụng và bằng chứng nghiệm thu, không chỉ một sơ đồ trạng thái chung.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chặn nhận B cho đến khi thấy xuất A | Đồng nhất thứ tự dữ liệu với bàn giao vật lý, làm kiện đã ở B không có hồ sơ quản lý | Sai: “chưa xuất thì chưa nhận”. Đúng: xác nhận thực nhận khi đủ căn cứ, mở thiếu xuất và tách quyền đi tiếp |
| X-01 về sau N-01 nên đổi vị trí về A | Dùng bản ghi về cuối cùng làm trạng thái hiện tại, khiến tồn và theo dõi khách bị lùi | Đối chiếu kiện–chặng và diễn biến đã xác minh; chỉ bổ sung lịch sử C-072, giữ vị trí mới nhất |
| Dùng xuất C-090 để đóng thiếu xuất C-091 | Ghép chỉ theo mã kiện; mất dấu trách nhiệm đúng chuyến | Yêu cầu đúng chặng, điểm đi–đến và căn cứ bàn giao; tham chiếu mơ hồ phải đưa vào xác minh |
| Gửi lại nhận làm tăng số nhận hoặc dời hạn hai giờ | Không nhận diện cùng sự kiện, khiến tồn ảo và hồ sơ mãi chưa quá hạn | Áp dụng cùng sự kiện một lần; giữ hạn từ nhận hợp lệ đầu tiên; quét khác mã phải phân biệt trùng nghiệp vụ với quan sát mới |
| Thấy giờ nhận sớm hơn xuất thì tự sửa giờ nguồn | Coi mâu thuẫn bằng chứng là lỗi hiển thị, làm mất căn cứ giải trình | Giữ giờ gốc và múi giờ; xác minh đồng hồ, chứng từ, tham chiếu; lưu kết luận điều chỉnh theo thẩm quyền thay vì sửa cho vừa chuỗi |
| Đóng bảng kê vì đủ số xuất hoặc đánh dấu giao/COD vì nhận B | Trộn kiểm đếm nhận, đầy đủ hồ sơ và nghĩa vụ giao tiền, gây báo cáo sai | Công bố riêng thực nhận 1/2 hay 2/2, số chuỗi hoàn chỉnh và ngoại lệ; chỉ dùng bằng chứng lần giao cuối/bảng kê tiền cho kết quả giao/COD |

## Bài thực hành

Các bài là những ca độc lập; không cộng dữ kiện hoặc kết quả giữa các bài. Các hạn nêu dưới đây dùng giờ liên tục và múi giờ UTC+7.

### Bài 1. Đối soát cơ bản theo từng kiện


Một ca độc lập xảy ra ngày 19/06, UTC+7:

- Bảng kê `BK-091` có ba kiện `P-1`, `P-2`, `P-3` trên chặng `C-091`, A đến B.
- Trung tâm nhận sự kiện nhận hợp lệ của `P-1` lúc 14:01; giờ nghiệp vụ nhận là 14:00.
- `P-2` có sự kiện nhận hợp lệ về lúc 14:06; giờ nghiệp vụ nhận là 14:05.
- Chưa có bằng chứng nhận `P-3` tại B.
- Lúc 14:20, trung tâm nhận xuất của `P-1`, giờ nghiệp vụ 12:40, đúng `C-091`; đối soát xác nhận bằng chứng phù hợp.
- Lúc 14:21, trung tâm nhận một sự kiện xuất của `P-2`, giờ nghiệp vụ 12:45, nhưng tham chiếu chặng là `C-090`, không phải `C-091`; chưa có xác minh thêm.
- Lúc 14:22, bản ghi nhận ban đầu của `P-1` được gửi lại, cùng mã sự kiện.
- Hạn bổ sung bằng chứng xuất là hai giờ liên tục từ khi trung tâm nhận sự kiện nhận hợp lệ đầu tiên của từng kiện–chặng.

Hãy xác định:

1. Đến 14:23, bảng kê đã nhận bao nhiêu kiện và có bao nhiêu chuỗi xuất–nhận hoàn chỉnh?
2. Kiện nào còn thiếu xuất trên `C-091`? Hạn bổ sung là khi nào?
3. Có được dùng xuất `C-090` để đóng hồ sơ của `P-2` không?
4. Lần gửi lại lúc 14:22 có làm thay đổi số nhận không?
5. Có thể kết luận điều gì về `P-3` và giao thành công của đơn liên quan?

### Bài 2. Hạn bổ sung tại ranh giới quá hạn

Ngày 20/06, bảng kê BK-112 chỉ có kiện Q-1 trên chặng C-112 A–B. Nhận hợp lệ có giờ nghiệp vụ 09:00, trung tâm nhận lúc 09:03; chưa có xuất A. Cùng bản ghi nhận được gửi lại lúc 10:55. Hạn bổ sung là hai giờ từ nhận hợp lệ đầu tiên. Đến 11:04 chưa có xuất; xuất đúng chặng về lúc 11:10 và hoàn tất xác minh lúc 11:12. Q-1 vẫn ở B, được phép phân loại theo quy trình ngoại lệ.

Yêu cầu: tính hạn; ghi trạng thái thực nhận, hồ sơ và quyền xử lý tại 10:56, 11:04, 11:12; nêu dấu vết không được xóa khi đóng hồ sơ. Phân biệt độ trễ dữ liệu nhận với thời gian vận chuyển có thể kết luận.

### Bài 3. Mâu thuẫn giờ và hai lần quét

Ngày 21/06, kiện R-1, vận đơn VD-R1, chặng C-221 A–B, được B xác nhận nhận đủ căn cứ lúc 15:00 và trung tâm biết lúc 15:01 qua sự kiện NR-1. Lúc 15:02 có NR-2 do tổ kiểm đếm quét lại cùng kiện tại khu nhận; tổ nhận xác nhận đây là quan sát kiểm đếm, không phải bàn giao lần hai. Lúc 15:10 xuất XR-1 đúng C-221 về trung tâm nhưng giờ nghiệp vụ là 15:05. Chưa xác minh được vì sao đồng hồ hoặc bằng chứng mâu thuẫn; không có nhận nào ở điểm khác.

Yêu cầu: lập bảng cho NR-1, NR-2, XR-1 gồm vai trò bằng chứng, ảnh hưởng số nhận và việc cần xác minh. Kết luận có thể đóng chuỗi xuất–nhận chưa; đề xuất ba nguồn/căn cứ cần đối chiếu và người đưa ra kết luận. Không tự thay đổi bất kỳ giờ gốc nào.

### Bài 4. Thiết kế nghiệm thu khi đã có chặng sau

Ngày 22/06, đơn DH-330 có kiện S-1 và S-2 trên bảng kê BK-330, chặng C-330 A–B. S-1 được B xác nhận nhận, trung tâm biết lúc 08:01; S-2 chưa có nhận B. Chưa có xuất A của cả hai. S-1 được cho đi tiếp theo quy trình và có xuất B–C hợp lệ trên C-331 lúc 08:40. Trung tâm nhận xuất cũ A–B của S-1 lúc 09:00, giờ nghiệp vụ 07:00; xác minh khớp lúc 09:05. Lúc 09:06 cùng sự kiện nhận B của S-1 được gửi lại. Chưa có nhận C, bằng chứng giao cuối hoặc thu tiền. Ngưỡng thiếu xuất vẫn hai giờ từ nhận hợp lệ đầu tiên của từng kiện–chặng.

Yêu cầu: viết bốn tiêu chí Given–When–Then cho xuất cũ, nhận gửi lại, thiếu nhận S-2 và giao cuối/COD. Lập ảnh chụp nghiệp vụ lúc 09:07 gồm số nhận BK-330, số chuỗi C-330 hoàn chỉnh, trạng thái/vị trí xác nhận có thể nói về S-1 và các việc còn mở. Chỉ rõ vì sao không lấy hạn của S-1 áp cho S-2.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1. Đối soát cơ bản theo từng kiện**

1. Đã xác nhận nhận **2/3 kiện**. Có **một** chuỗi xuất–nhận hoàn chỉnh trên `C-091`, thuộc `P-1`. Hai con số đo hai điều khác nhau.
2. `P-2` còn thiếu xuất phù hợp trên `C-091`, hạn bổ sung là **16:06**. `P-1` đã hoàn thiện trước hạn 16:01. Chưa có nhận `P-3`, nên không tạo hạn thiếu xuất theo quy tắc bắt đầu từ nhận cho kiện đó; việc chưa nhận là luồng theo dõi riêng.
3. Không. Phải xác minh tham chiếu chặng hoặc diễn biến thực tế, không tự ghép vì cùng mã kiện và giờ có vẻ hợp lý.
4. Không. Đó là cùng sự kiện đã áp dụng, nên số nhận vẫn là 2, không thành 3.
5. Chỉ kết luận `P-3` chưa có xác nhận nhận tại B trong dữ kiện hiện có, không tự kết luận mất hàng hoặc khẳng định nó vẫn ở A. Các sự kiện trung chuyển cũng chưa chứng minh giao thành công cho người nhận cuối, càng không chứng minh đã thu COD.

**Bài 2. Hạn bổ sung tại ranh giới quá hạn**

Hạn là 11:03, không phải 12:55; bản gửi lại lúc 10:55 không khởi động lại thời hạn. Tại 10:56: đã nhận B, đang chờ xuất, được phân loại. Tại 11:04: vẫn nhận B và được phân loại theo quyền đã có, nhưng hồ sơ thiếu xuất đã quá hạn, cần chủ xử lý tiếp nhận việc. Tại 11:12: đóng thiếu xuất sau xác minh, giữ B quản lý và giữ lịch sử đã quá hạn, giờ mở/đến hạn/đóng, tham chiếu xuất và căn cứ đóng. Độ trễ của bản ghi nhận là ba phút; không tính được thời gian vận chuyển vì đề không cho giờ xuất nghiệp vụ đã xác minh. Hai loại thời gian phục vụ hai câu hỏi khác nhau.

**Bài 3. Mâu thuẫn giờ và hai lần quét**

| Bản ghi | Vai trò bằng chứng | Ảnh hưởng số nhận | Xử lý |
|---|---|---|---|
| NR-1 | Xác nhận bàn giao nhận B hợp lệ | Một kiện nhận | Giữ B quản lý và hồ sơ chặng còn cần xuất phù hợp |
| NR-2 | Quan sát kiểm đếm đã xác minh, không phải nhận mới | Không tăng thêm | Liên kết quan sát với R-1 và lần nhận; giữ bản ghi gốc |
| XR-1 | Bằng chứng xuất cần đối chiếu vì giờ sau nhận | Không tăng/giảm số nhận B | Chuyển hồ sơ sang xác minh mâu thuẫn, chưa công nhận chuỗi hoàn chỉnh |

Chưa đóng chuỗi chỉ vì đã có hai loại sự kiện. Cần đối chiếu (1) nhật ký thiết bị và căn cứ về độ tin cậy đồng hồ tại A/B, (2) bảng kê/chứng từ C-221 và xác nhận bên giao–nhận, (3) nhật ký lưu cục bộ/đồng bộ để phân biệt giờ thao tác với giờ trung tâm biết. Đầu mối A và B cung cấp bằng chứng; chủ hồ sơ hoặc quản lý ca có thẩm quyền kết luận theo quy trình. Nhận B vẫn được giữ nếu bằng chứng nhận còn hợp lệ; kết luận sau xác minh liên kết bản gốc chứ không tự viết lại giờ.

**Bài 4. Thiết kế nghiệm thu khi đã có chặng sau**

1. **Given** S-1 đã xuất C-331 và thiếu xuất C-330; **When** xuất cũ C-330 được ghép khớp lúc 09:05; **Then** chỉ hoàn thiện C-330 và đóng thiếu xuất của S-1 trước hạn 10:01, không lùi hiện trạng về A hoặc nhận B.
2. **Given** nhận B của S-1 đã áp dụng; **When** cùng sự kiện được gửi lại lúc 09:06; **Then** số nhận BK-330 vẫn 1/2, không tăng tồn B và không mở lại thiếu xuất.
3. **Given** chưa có xác nhận nhận B của S-2; **When** đối soát BK-330 lúc 09:07; **Then** giữ thiếu xác nhận nhận S-2, chưa nhận đủ bảng kê và chưa tạo hạn thiếu xuất từ nhận cho S-2. Không suy ra S-2 bị mất hay còn ở A.
4. **Given** chỉ có bằng chứng trung chuyển; **When** tổng hợp đơn và COD; **Then** không ghi giao thành công, đã thu hoặc đã nộp COD, vì thiếu bằng chứng lần giao cuối và bảng kê tiền.

Ảnh chụp 09:07: BK-330 nhận 1/2 kiện; C-330 hoàn chỉnh 1/2 chuỗi dự kiến, thuộc S-1. S-1 đã xuất B đi C theo C-331; chưa thể khẳng định đã đến C và không còn mô tả “đang ở khu nhận B”. Hồ sơ thiếu xuất C-330 của S-1 đã đóng; thiếu xác nhận nhận S-2 còn phải điều phối/kiểm đếm theo quy trình riêng, C-331 chưa có bằng chứng nhận C trong dữ kiện. S-2 không dùng hạn 10:01 của S-1 vì chưa có mốc nhận hợp lệ đầu tiên cho chính S-2 trên C-330.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thứ tự trung tâm nhận bản ghi không đủ để kết luận thứ tự hàng hóa di chuyển?
2. Một kiện “đã nhận B” nhưng “thiếu xuất A” có phải là hai kết luận mâu thuẫn không? Vì sao?
3. Điều gì có thể sai nếu chỉ ghép xuất–nhận theo mã kiện, kể cả khi giờ xuất có vẻ hợp lý?
4. Khi một sự kiện nhận gửi lại, hạn thiếu xuất có nên đổi theo lần nhận dữ liệu mới không? Vì sao?
5. Một lần quét hợp lệ có luôn đủ để kết luận đã chuyển trách nhiệm bàn giao không?
6. Vì sao sự kiện xuất trung chuyển đến muộn không tự chứng minh đã giao khách hoặc giải quyết chênh lệch COD?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. Điểm đi có thể lưu cục bộ khi mất kết nối trong lúc điểm đến đã gửi được nhận. Cần phân biệt giờ nghiệp vụ, giờ trung tâm biết và bằng chứng, không lấy thứ tự truyền dữ liệu làm thứ tự vận hành.
2. Không. Kết luận thứ nhất nói về hàng B đã nhận và đang phải quản lý; kết luận thứ hai nói hồ sơ chặng chưa đủ. Quyền cho đi tiếp hay giữ còn là quyết định thứ ba theo quy trình.
3. Một kiện có thể qua nhiều chặng hoặc quay lại cùng điểm. Ghép nhầm xuất cũ sẽ đóng sai hồ sơ và che trách nhiệm; phải xét chặng, A–B và căn cứ bàn giao.
4. Không. Hạn bám nhận hợp lệ đầu tiên của kiện–chặng để phản ánh thời gian thiếu bằng chứng thực tế. Dời hạn theo gửi lại sẽ che hồ sơ quá hạn mà không bổ sung được chứng từ nào.
5. Không luôn luôn. Một lần quét có thể chỉ là quan sát/kiểm đếm; nếu quy trình cần cả bên giao và nhận xác nhận thì phải đủ những căn cứ đó mới công nhận bàn giao. Dù vậy hàng thực tế vẫn cần khu quản lý và người chịu trách nhiệm.
6. Xuất trung chuyển chỉ là mắt xích luồng hàng giữa các điểm. Giao cuối cần bằng chứng của lần giao, còn COD cần số phải thu/thực thu và chứng từ giao tiền; không thể lấy sự kiện kho để bù hay xóa chênh lệch tiền.

</details>

## Checklist nghiệm thu

- [ ] Nhận B hợp lệ được ghi đúng một lần cho từng kiện–chặng dù xuất A chưa về.
- [ ] Quy tắc đủ căn cứ nhận chỉ rõ cần mã kiện, chặng và xác nhận bàn giao nào; quét quan sát chưa đủ được quản lý riêng.
- [ ] Thực nhận, độ đầy đủ hồ sơ và quyền đi tiếp/giữ hiển thị riêng, có người chịu trách nhiệm tương ứng.
- [ ] Hạn thiếu xuất tính từ nhận hợp lệ đầu tiên của từng kiện–chặng, không thay đổi khi cùng sự kiện gửi lại.
- [ ] Xuất đến muộn đúng chặng bổ sung lịch sử mà không làm lùi vị trí đã xác nhận ở chặng hiện tại hoặc chặng sau.
- [ ] Xuất sai chặng, thiếu định danh và mâu thuẫn giờ đều có nhánh xác minh, không tự ghép hoặc sửa dữ liệu gốc.
- [ ] Quét trùng hoặc quan sát kiểm đếm không tăng số kiện nhận, không tăng tồn và không nhân đôi hồ sơ thiếu xuất.
- [ ] Bảng kê nhận một phần vẫn giữ chênh lệch từng kiện; số thực nhận không bị đánh đồng với số chuỗi đầy đủ.
- [ ] Hồ sơ quá hạn có chủ xử lý, căn cứ đóng và lịch sử quá hạn còn truy ra sau khi bổ sung chứng từ.
- [ ] Theo dõi khách không phát thông báo “vừa rời A” từ xuất cũ; giao cuối và thu/nộp COD chỉ đổi khi có bằng chứng đúng nghĩa vụ.

## Kết luận

Khi nhận tại điểm đến xuất hiện trước xuất tại điểm đi, hãy tách **thứ tự dữ liệu về**, **diễn biến hàng hóa** và **tính đầy đủ của bằng chứng**. Ghi nhận đúng hàng đã nhận, mở ngoại lệ cho mắt xích còn thiếu và chỉ ghép khi đúng kiện, đúng chặng, đủ căn cứ. Sự kiện xuất đến muộn có thể hoàn thiện lịch sử, nhưng không được làm lùi vị trí hiện tại, nhân đôi tồn kho hoặc tự tạo kết quả giao hàng và thu hộ.

## Tài liệu tham khảo

- [GS1 EPCIS — tiêu chuẩn chia sẻ sự kiện chuỗi cung ứng](https://www.gs1.org/standards/epcis): Tra mô hình sự kiện, phân biệt thời điểm sự kiện với thời điểm ghi nhận trong kho dữ liệu và các ngữ cảnh nhận diện, địa điểm, bước nghiệp vụ; dùng để đặt câu hỏi dữ liệu xuất–nhận, không thay thế quy trình bàn giao của doanh nghiệp.
- [GS1 Core Business Vocabulary (CBV)](https://ref.gs1.org/standards/cbv/2.0.0/): Tra định nghĩa bước nghiệp vụ shipping, receiving và ý nghĩa từ vựng sự kiện để tránh gộp xuất, nhận tại trung chuyển và giao cuối thành một kết quả.
- [Microsoft Azure Architecture Center — Event Sourcing pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing): Tra nguyên tắc lưu lịch sử sự kiện, suy ra trạng thái và xử lý ảnh hưởng của thứ tự sự kiện; chỉ tham khảo tác động đến truy vết và màn hình vận hành, không mặc định yêu cầu áp dụng kiến trúc này.
