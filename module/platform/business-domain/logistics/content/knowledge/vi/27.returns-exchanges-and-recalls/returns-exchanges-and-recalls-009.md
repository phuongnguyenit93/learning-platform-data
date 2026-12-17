# Tổ chức thu hồi một lô sản phẩm đang ở kho, trên đường và tại người nhận

> **Trọng tâm bài học:** Tổ chức thu hồi theo lượng sản phẩm thuộc lô, vị trí vật lý và trách nhiệm qua từng bàn giao, không chạy theo trạng thái chung của đơn hàng. **Nguyên tắc cốt lõi:** Chỉ ghi nhận kiểm soát vật lý khi có kiểm đếm tại vị trí cách ly hợp lệ; quét mã, bằng chứng giao nhận và bảng kê COD phải đối chiếu được mà không đếm trùng hoặc xóa lịch sử.

## Mục tiêu học tập

- Xác định phạm vi lô và nối lượng sản phẩm với dòng đơn, kiện, vận đơn, chặng và lần giao.
- Thiết kế điểm chặn phù hợp cho hàng ở kho, trong mạng vận chuyển và tại người nhận, kèm bên chịu trách nhiệm và bằng chứng hoàn tất.
- Tính sổ lượng loại trừ nhau và phân biệt tỷ lệ kiểm soát vật lý với tỷ lệ nhận lại từ người nhận.
- Kiểm chứng quy tắc chuyển trạng thái khi quét trùng, sự kiện đến muộn, mất kết nối và nhận/giao một phần.
- Đặc tả nghiệm thu liên kết hàng thu hồi với COD, khoản nộp và hoàn tiền mà không trộn các nghĩa vụ này.

Thu hồi một lô sản phẩm không phải là tạo hàng loạt đơn hoàn. Doanh nghiệp phải đồng thời chặn hàng chưa rời kho, thay đổi hướng xử lý hàng đã bàn giao, liên hệ người đang giữ hàng và chứng minh từng lượng hàng đã được kiểm soát. Cùng một sản phẩm có thể đi qua nhiều kho, nhiều kiện và nhiều lần giao; nếu chỉ lọc trạng thái đơn hàng, phạm vi thu hồi thường bị thiếu hoặc đếm trùng.

Bài học tập trung vào phân tích nghiệp vụ logistics cho hàng tiêu dùng thông thường, không nguy hiểm, không có yếu tố sinh học. Các quy tắc và con số trong ví dụ là giả định học tập của một doanh nghiệp đã phê duyệt việc thu hồi, không phải thời hạn pháp lý hay chính sách áp dụng chung. Quyết định thu hồi, thông điệp cho khách và phương án xử lý sản phẩm thuộc người có thẩm quyền; người phân tích nghiệp vụ làm rõ cách triển khai, bàn giao, đo lường và nghiệm thu quyết định đó.

## 1. Bài toán cần giải: xác định phạm vi và khống chế dòng hàng

Một đợt thu hồi đạt yêu cầu vận hành khi doanh nghiệp trả lời được năm câu hỏi:

1. Lô nào bị ảnh hưởng, bao nhiêu sản phẩm và bằng chứng nhận diện là gì?
2. Mỗi lượng hàng đang ở đâu, ai chịu trách nhiệm giữ và dữ liệu được xác nhận lúc nào?
3. Hàng đã bị chặn khỏi luồng xuất, chia chọn và giao thông thường chưa?
4. Hàng đã quay về điểm nhận được phép, được kiểm đếm và cách ly chưa?
5. Những phần chưa thu được, chưa rõ vị trí hoặc chưa quyết toán đang do ai xử lý?

Có bốn kết quả khác nhau, không được gộp thành một trạng thái “đã thu hồi”:

- **Đã nhận lệnh:** kho hoặc đối tác xác nhận nhận yêu cầu; chưa chứng minh hàng đã dừng.
- **Đã chặn nghiệp vụ:** hệ thống không cho xuất hoặc giao theo quy tắc của đợt thu hồi; hàng có thể vẫn đang di chuyển.
- **Đã kiểm soát vật lý:** hàng được kiểm đếm tại khu cách ly được chỉ định và không còn khả năng đi vào luồng bán/giao thông thường.
- **Đã hoàn tất xử lý:** hàng được xử lý theo phương án được duyệt, hồ sơ ngoại lệ và các nghĩa vụ tiền hàng liên quan được giải quyết.

Đặc biệt, “đối tác đồng ý chặn” không đồng nghĩa “đã nhận lại đủ hàng”, và “đã hoàn tiền” không chứng minh “đã thu được sản phẩm”.

## 2. Xác định đúng đối tượng: lô, đơn, kiện, vận đơn và lần giao

### 2.1. Lô sản phẩm là điều kiện nhận diện, không phải đơn vị vận chuyển

Phạm vi nên có ít nhất chủ hàng, mã sản phẩm, mã lô và tiêu chí phân biệt cần thiết theo dữ liệu thực tế. Mã lô đứng một mình có thể không duy nhất giữa các chủ hàng hoặc giữa các sản phẩm. Nếu có số sê-ri, có thể truy vết từng sản phẩm. Nếu không có, cần truy vết theo lượng hàng có chứng từ và quan hệ đóng gói đủ tin cậy.

Không tự suy rằng mọi sản phẩm cùng tên, cùng ngày xuất hoặc cùng người nhận đều thuộc lô bị ảnh hưởng. Ngược lại, không được kết luận hàng không thuộc phạm vi chỉ vì trường mã lô bị thiếu.

| Đối tượng | Vai trò trong thu hồi | Điều không được suy diễn |
|---|---|---|
| Lô sản phẩm | Xác định tập hàng cần kiểm soát | Một lô chỉ nằm trong một kho hoặc một chuyến |
| Đơn hàng | Thể hiện yêu cầu mua, số lượng và nghĩa vụ thương mại | Đơn hoàn tất nghĩa là không còn cần thu hồi |
| Kiện hàng | Đơn vị vật lý có nhãn, có thể chứa nhiều dòng sản phẩm/lô | Mọi món trong kiện đều bị thu hồi khi chỉ một dòng bị ảnh hưởng |
| Vận đơn | Mã hồ sơ vận chuyển, gắn với bên vận chuyển và các kiện theo mô hình đã thỏa thuận | Một mã vận đơn luôn tương ứng đúng một kiện |
| Lần giao | Một lần nhân viên cố gắng bàn giao tại người nhận, có kết quả và bằng chứng | Một lần giao thất bại nghĩa là hàng đã quay về kho |
| Hồ sơ thu hồi | Theo dõi lượng hàng thuộc phạm vi, hành động, người giữ và bằng chứng | Một hồ sơ liên hệ khách tương ứng một sản phẩm |

Quan hệ cần giữ được là:

```mermaid
flowchart LR
    A["Đợt thu hồi đã phê duyệt"] --> B["Tiêu chí lô và phiên bản phạm vi"]
    B --> C["Sản phẩm hoặc lượng hàng thuộc phạm vi"]
    C --> D["Dòng đơn hàng"]
    D --> E["Lần đóng gói"]
    E --> F["Kiện và lịch sử nhãn cha con"]
    F --> G["Vận đơn"]
    G --> H["Chặng và bàn giao"]
    H --> I["Lần giao và bằng chứng"]
    C --> J["Yêu cầu nhận lại theo lượng"]
    I --> J
    J --> K["Kiện hoàn và chặng hoàn"]
    K --> L["Kiểm đếm tại vị trí cách ly"]
```

Sơ đồ biểu diễn liên kết truy vết, không khẳng định quan hệ một–một giữa các đối tượng. Hàng chưa tới người nhận đi thẳng vào nhiệm vụ chặn/điều chuyển cách ly phù hợp, không cần tạo một lần giao thành công giả để dùng luồng nhận lại.

Một đơn có thể giao nhiều phần; một kiện có thể được tách hoặc đóng lại ở trung chuyển. Vì vậy, quan hệ cha–con giữa kiện cũ và kiện mới, lượng sản phẩm chuyển sang từng kiện và sự kiện bàn giao không được mất khi đổi nhãn.

### 2.2. Khi thiếu dữ liệu lô

BA cần đặc tả một nhánh “nghi thuộc phạm vi, chờ xác minh” thay vì tự lấp mã lô. Theo chính sách được duyệt, hàng nghi vấn có thể được giữ tạm ở luồng riêng để kiểm tra nhãn, phiếu nhập hoặc hồ sơ đóng gói. Kết quả kiểm tra phải ghi người xác nhận, căn cứ và lượng hàng được đưa vào hoặc loại khỏi phạm vi.

Số lượng nghi vấn nên được báo riêng, không cộng vào số lượng đã xác nhận rồi lại cộng lần nữa khi xác minh xong. Nếu phải thay đổi phạm vi, phải tạo phiên bản mới có phê duyệt và giải thích biến động mẫu số của báo cáo.

## 3. Chốt phạm vi ban đầu và lập sổ kiểm soát lượng hàng

### 3.1. Hồ sơ khởi động đợt thu hồi

Trước khi phát lệnh, cần làm rõ:

- Mã đợt, phiên bản phạm vi, lý do nghiệp vụ và chủ thể phê duyệt.
- Các mã sản phẩm/lô, đơn vị tính, lượng đã xác nhận và lượng còn nghi vấn.
- Mốc chốt dữ liệu ban đầu, nguồn dữ liệu và thời điểm mới nhất của từng nguồn.
- Những kho, đối tác vận chuyển, tuyến, điểm nhận hoàn và chủ hàng liên quan.
- Các hoạt động phải chặn: giữ chỗ tồn, lấy hàng, đóng gói, xuất kho, giao, bán lại sau hoàn.
- Người được phép thay đổi phạm vi, cho phép di chuyển có kiểm soát hoặc duyệt ngoại lệ.
- Chính sách liên hệ, nhận lại, đổi hàng/hoàn tiền, phí và COD đã được phê duyệt.
- Điều kiện kết thúc đợt và cơ chế xử lý phần chưa thu được.

Lệnh thu hồi nên có mã tham chiếu thống nhất và phiên bản rõ ràng. Kho đã áp dụng phiên bản cũ cần được nhìn thấy là chưa áp dụng đủ, không chỉ được tính là “đã nhận thông báo”.

### 3.2. Hai góc nhìn phải tồn tại song song

**Ảnh chụp tại mốc khởi động** cho biết lượng hàng ban đầu ở từng nhóm. **Sổ theo dõi hiện tại** cho biết hàng đã di chuyển và được xử lý ra sao. Không sửa lại ảnh chụp để làm mất dấu điều gì đã biết tại thời điểm phát lệnh; cũng không dùng ảnh chụp cũ để chỉ đạo điều xe hiện tại.

Trong sổ hiện tại, mỗi lượng hàng đã xác nhận chỉ nằm trong đúng một nhóm kiểm soát tại một thời điểm. Có thể áp dụng quan hệ đối chiếu:

```text
Tổng lượng thuộc phạm vi đã xác nhận
= lượng đã cách ly có kiểm đếm
+ lượng đang vận chuyển có kiểm soát để thu hồi
+ lượng còn ở người nhận
+ lượng đã xác định ở điểm khác nhưng chưa được kiểm soát
+ lượng chưa xác minh được vị trí
+ lượng đã xử lý cuối theo phê duyệt
```

Các nhóm trên phải loại trừ nhau. Khi hàng chuyển từ “cách ly” sang “đã xử lý cuối”, lượng tương ứng phải rời nhóm cách ly, không cùng xuất hiện ở hai nhóm. Có thể giữ thêm chỉ số lũy kế “từng được cách ly”, nhưng chỉ số lũy kế đó không tham gia phép cộng tồn hiện tại.

Nếu đã xác nhận mất hàng nhưng chưa tìm lại được, tách rõ ngoại lệ mất hàng trong nhóm chưa thu được; không xóa lượng đó khỏi phạm vi để báo cáo đủ 100%. Chênh lệch điều chỉnh phạm vi chỉ được thực hiện theo căn cứ và quyền phê duyệt đã quy định.

### 3.3. Sổ kiểm soát tối thiểu

| Nhóm dữ liệu | Nội dung cần lưu |
|---|---|
| Nhận diện | Mã đợt, phiên bản, chủ hàng, sản phẩm, lô, sê-ri nếu có, đơn vị tính |
| Liên kết logistics | Dòng đơn, kiện hiện tại, lịch sử tách/gộp kiện, vận đơn đi/hoàn, chặng, lần giao |
| Lượng | Lượng thuộc phạm vi, lượng nhận lại, lượng đang thiếu, lượng không thuộc phạm vi nhận nhầm |
| Trách nhiệm | Đơn vị đang giữ, đơn vị có trách nhiệm chặng, người xử lý tiếp theo |
| Bằng chứng | Quét mã, bảng kê, biên bản kiểm đếm, ảnh/nhãn phù hợp, bằng chứng giao hoặc nhận lại |
| Thời gian | Thời điểm nghiệp vụ xảy ra, thời điểm máy chủ nhận, thời điểm xác minh |
| Kiểm soát | Lệnh chặn, thời điểm áp dụng, xác nhận vật lý, vị trí cách ly, trạng thái ngoại lệ |
| Tiền | COD phải thu theo phiên bản, đã thu, đã nộp, khoản chờ đối soát và tham chiếu hoàn tiền |

Chỉ thu thập thông tin người nhận cần cho việc liên hệ và nhận lại. Danh sách gửi từng đối tác phải giới hạn đúng các kiện họ phụ trách, không gửi toàn bộ dữ liệu khách hàng của đợt.

## 4. Chia luồng xử lý theo vị trí vật lý và điểm bàn giao

### 4.1. Hàng còn trong kho

Lệnh giữ phải bao phủ cả tồn khả dụng lẫn hàng đang lấy, đóng gói, chờ xuất hoặc nằm trong kiện hỗn hợp.

1. Chặn cấp phát mới cho phạm vi bị ảnh hưởng.
2. Tìm những nhiệm vụ lấy hàng/đóng gói đang mở và ngăn tiếp tục xuất bình thường.
3. Đối chiếu vị trí hệ thống với kiểm đếm thực tế, gồm khu chờ xuất và khu ngoại lệ.
4. Di chuyển có chứng từ vào khu cách ly, quét đúng vị trí đích và số lượng.
5. Xử lý các đơn bị thiếu hàng sau khi rút lô: chờ hàng khác, thay thế hoặc hủy theo chính sách, không tự chọn thay khách.
6. Tách phần hàng tốt trong kiện hỗn hợp khi được phép, đối chiếu lại nội dung và tạo nhãn/bảng kê mới nếu cần.

“Hủy phiếu xuất” không tự làm hàng đang nằm ở cửa xe quay về ô kệ. Nhiệm vụ di chuyển vật lý phải có người nhận và xác nhận hoàn thành riêng.

### 4.2. Hàng đã rời kho hoặc đang trung chuyển

Phân tích phải bắt đầu từ lần bàn giao đã có bằng chứng, không chỉ từ cờ “đã xuất”. Nếu phiếu xuất đã tạo nhưng xe chưa nhận hàng, trách nhiệm vật lý có thể vẫn ở kho. Nếu bảng kê đã ký nhận nhưng quét xuất bị thiếu, cần xác minh với chứng từ bàn giao thay vì mặc định hàng còn trong kho.

Quy trình đề xuất:

1. Gửi lệnh chặn đúng vận đơn/kiện và phiên bản cho đơn vị đang phụ trách.
2. Đối tác xác nhận đã nhận, xác nhận có áp dụng chặn được hay chưa và điểm có thể can thiệp.
3. Chọn điểm trung chuyển hoặc điểm dừng được phép tiếp nhận cách ly; không tạo yêu cầu thao tác tại vị trí không phù hợp.
4. Lập danh sách kiện cần rút khỏi chuyến, đối chiếu lúc dỡ và ghi nhận lượng thực nhận.
5. Tạo chặng hoàn/điều chuyển có kiểm soát về điểm cách ly được chỉ định.
6. Chuyển trách nhiệm khi bên nhận xác nhận số lượng và tình trạng, không chỉ khi bên gửi nhấn “đã bàn giao”.

Cần phân biệt **chặn giao thương mại** với **cấm mọi di chuyển**. Đợt thu hồi vẫn có thể cho phép chuyển hàng đến điểm cách ly bằng loại nhiệm vụ riêng, người duyệt riêng và bằng chứng bàn giao. Nếu chặn mọi quét mã, nhân viên có thể không ghi nhận được chính chuyến hoàn cần kiểm soát.

### 4.3. Hàng đang ở tuyến giao cuối

Điểm khó nhất là hàng có thể được giao trong thời gian phát lệnh hoặc thiết bị đang mất kết nối. BA phải làm rõ:

- Lệnh chặn có tới được người giao và có được xác nhận không?
- Người giao còn giữ kiện, đã mở giao một phần hay đã bàn giao xong?
- Ứng dụng hiển thị “chưa đồng bộ” có bị hiểu nhầm thành “chưa giao” không?
- Khi không xác nhận được trạng thái trực tiếp, ai liên hệ điều phối và ai xác minh bằng chứng?
- Hàng bị chặn quay về điểm nào, với bảng kê và túi/kiện hoàn nào?

Không dùng một cập nhật trạng thái mới để xóa một lần giao đã thực sự xảy ra. Nếu hàng đã tới người nhận trước khi thu hồi được áp dụng, chuyển sang luồng nhận lại tại người nhận và giữ nguyên lịch sử giao.

### 4.4. Hàng đã ở người nhận

Thông điệp, kênh liên hệ và lịch nhận lại phải được duyệt trước. Tác nghiệp cần phân biệt “đã gửi tin”, “đã liên hệ được”, “người nhận đồng ý”, “đã đặt lịch”, “đã nhận hàng” và “đã nhận vào cách ly”.

Một yêu cầu nhận lại nên chứa:

- Mã hồ sơ và phạm vi sản phẩm cần lấy, cách kiểm tra mã lô phù hợp với người nhận.
- Số lượng dự kiến, cửa sổ nhận hàng đã thống nhất, địa chỉ cần thiết và hướng dẫn đóng gói được duyệt.
- Cách xử lý khi khách chỉ còn một phần, không tìm thấy hàng, từ chối, vắng mặt hoặc giao nhầm sản phẩm.
- Nhân viên/đơn vị lấy hàng, vận đơn hoàn và bằng chứng bàn giao khi nhận.
- Quy định đổi hàng, hoàn tiền và phí nếu có; không để nhân viên tự hứa chính sách mới.

Nếu khách giao lại hai trong ba sản phẩm, hồ sơ phải phản ánh hai đã nhận và một chưa nhận. Không đóng cả hồ sơ chỉ vì đã có ảnh một túi hàng. Nếu khách không liên lạc được, giữ nghĩa vụ theo dõi theo số lần và lịch nhắc đã duyệt; không gán “đã thu hồi” vì hết số lần gọi.

## 5. Mô hình trạng thái: một trục không đủ

Nên tách trạng thái đợt khỏi trạng thái từng lượng hàng. Với từng lượng hàng, tiếp tục tách ba trục:

| Trục | Ví dụ giá trị | Câu hỏi nó trả lời |
|---|---|---|
| Kiểm soát hàng | Chờ xác minh, chưa chặn, đã chặn nghiệp vụ, đang nhận lại, đã cách ly, đã xử lý cuối | Hàng được kiểm soát đến đâu? |
| Vị trí và người giữ | Kho nguồn, trung chuyển, đơn vị giao, người nhận, kho cách ly, chưa rõ | Ai đang giữ và giữ ở đâu? |
| Tiền và quyền lợi | Chưa thu, đã thu chưa nộp, đã đối soát, chờ hoàn, đã hoàn, có tranh chấp | Nghĩa vụ tài chính đã giải quyết đến đâu? |

Một kiện có thể “đã nhận lại từ khách, đang trên chặng hoàn” nhưng chưa “đã cách ly”. Một lượng hàng có thể đã cách ly nhưng khoản hoàn tiền vẫn đang chờ xử lý. Không ép các sự thật này vào một nhãn “hoàn tất”.

### Bảng điều kiện chuyển trạng thái trọng yếu

| Sự kiện đề nghị | Điều kiện và bằng chứng | Kết quả hợp lệ | Trường hợp phải mở ngoại lệ |
|---|---|---|---|
| Áp dụng lệnh chặn | Đúng mã đợt/phiên bản, đúng phạm vi, bên phụ trách xác nhận áp dụng | Ghi đã chặn nghiệp vụ và thời điểm áp dụng | Chỉ gửi thông báo, chưa có xác nhận |
| Xác nhận nhận từ khách | Đúng hồ sơ, nhận diện hàng, lượng thực nhận và bằng chứng bàn giao | Chuyển lượng thực nhận sang người giữ trên chặng hoàn | Khác mã lô, lượng thiếu hoặc nhận hàng ngoài phạm vi |
| Nhận vào cách ly | Kiểm đếm thực tế, đúng điểm nhận, vị trí cách ly và người xác nhận | Chuyển lượng đã kiểm đếm sang đã cách ly | Chỉ có quét đến cổng, không có kiểm đếm hoặc sai điểm |
| Xác nhận không thuộc phạm vi | Có bằng chứng nhận diện và người có quyền duyệt | Giải phóng đúng lượng được loại trừ, lưu lịch sử | Chỉ dựa vào tên sản phẩm hoặc phỏng đoán nhân viên |
| Xử lý cuối | Phương án và quyền thực hiện hợp lệ, có chứng từ kết quả | Ghi lượng đã xử lý cuối, giảm lượng cách ly hiện tại | Thiếu phê duyệt hoặc chứng từ lượng xử lý |

Những trạng thái ngoại lệ như “chưa rõ vị trí”, “từ chối nhận lại” hoặc “lệch số lượng” phải có chủ xử lý, hạn xử lý nội bộ và điều kiện thoát; không chỉ là nhãn báo lỗi không ai chịu trách nhiệm.

## 6. Dùng nhật ký quét và bằng chứng để xử lý dữ liệu không hoàn hảo

### 6.1. Quét trùng

Một mã vạch có thể được đọc nhiều lần để xác nhận vị trí; số lượt quét không phải số sản phẩm thu hồi. Đặc tả cần có định danh sự kiện và quy tắc nhận diện bản gửi lại. Khi cùng sự kiện được gửi lại do thiết bị chưa nhận phản hồi, kết quả nghiệp vụ chỉ được tính một lần.

Tuy nhiên, hai sự kiện khác nhau cùng quét một kiện ở hai điểm không được tự xóa như bản trùng. Chúng có thể là hai lần bàn giao thật hoặc một mâu thuẫn cần xác minh. Việc chống ghi nhận trùng phải xét cả sự kiện, loại hành động và đối tượng, không chỉ so chuỗi mã vạch.

### 6.2. Cập nhật sai thứ tự

Nhật ký cần lưu cả thời điểm thực hiện và thời điểm hệ thống nhận. Một quét đến trung chuyển gửi muộn không được kéo hàng từ “đã cách ly” trở lại “đang trung chuyển”. Bản ghi muộn vẫn được giữ để giải thích lịch sử; trạng thái hiện tại được tính theo quy tắc chuyển trạng thái và bằng chứng phù hợp.

Nếu xuất hiện bằng chứng giao thành công mâu thuẫn với cách ly đã xác nhận, không tự coi bản nào đến sau là đúng. Cần kiểm tra đúng kiện, lượng hàng, thời điểm thực tế, bằng chứng ký nhận và khả năng dùng nhầm nhãn. Ngoại lệ phải ngăn việc tuyên bố đã thu đủ lượng đang tranh chấp.

### 6.3. Mất kết nối

Lệnh được phát tại trung tâm chưa chắc đã hiện trên thiết bị ngoại tuyến. Báo cáo phải phân biệt “đã phát lệnh”, “đã nhận lệnh” và “đã chặn được”. Quy trình dự phòng có thể dùng điều phối liên hệ qua kênh được duyệt, ghi thời điểm người giao xác nhận và danh sách kiện còn giữ.

Một chính sách chặn tại thiết bị ngoại tuyến cần chỉ rõ phạm vi dữ liệu đã lưu, tuổi dữ liệu tối đa và hành vi khi chưa thể xác minh. Công nghệ chỉ có giá trị nếu làm giảm khả năng giao nhầm; không mô tả nó như một bảo đảm tuyệt đối khi thiết bị chưa nhận được lệnh.

Khi kết nối lại, phải đối chiếu cả giao dịch giao hàng, thu tiền và lệnh chặn. Bằng chứng cho thấy đã giao trước lúc người giao nhận lệnh sẽ dẫn đến luồng thu tại người nhận; không sửa thời điểm để làm báo cáo đẹp hơn.

### 6.4. Giao một phần và kiện hỗn hợp

Giả sử một đơn có ba sản phẩm: hai thuộc lô cần thu hồi và một không thuộc phạm vi. Một sản phẩm thuộc lô đã giao, một còn trên xe; sản phẩm không thuộc phạm vi cũng đã giao. Khi đó:

- Phần đã giao thuộc lô đi vào luồng nhận lại tại người nhận.
- Phần còn trên xe phải bị chặn và chuyển về cách ly.
- Phần không thuộc phạm vi vẫn giữ kết quả giao thật; nếu cần lấy lại phải có căn cứ/phê duyệt riêng.
- Trạng thái đơn là kết quả tổng hợp; không ghi “chưa giao cả đơn” hoặc “thu hồi đủ cả đơn”.

Nếu ba sản phẩm nằm cùng một kiện chưa mở, có thể cần giữ toàn kiện tại điểm được phép để tách kiểm đếm. Phải ghi rõ đây là phạm vi **giữ kiện để xử lý**, không phải mở rộng phạm vi **sản phẩm bị thu hồi**.

## 7. COD và hoàn tiền: đối soát riêng, liên kết đủ

Một đợt thu hồi có thể tác động đến COD nhưng không cho phép tự thay số tiền phải thu theo số món còn trong kiện. BA cần làm rõ giá từng dòng, giảm giá phân bổ, phí và quyền cho phép giao một phần. Nếu hệ thống chưa có số COD điều chỉnh đã duyệt, không để người giao tự tính rồi thu một con số khác bảng kê.

### Tình huống COD minh họa độc lập

Một đơn gồm hai sản phẩm thuộc lô thu hồi, mỗi sản phẩm 200.000 đồng, và một sản phẩm ngoài phạm vi giá 100.000 đồng. Giả định không phí, không khuyến mại, ban đầu phải thu COD 500.000 đồng.

**Trường hợp A: chưa giao gì.** Hai sản phẩm bị rút khỏi kiện trước giao. Nếu chính sách cho phép khách nhận riêng sản phẩm còn lại, cần xác nhận với khách theo quy trình và phát hành giá trị COD mới 100.000 đồng cùng bảng kê/phiên bản phù hợp. Nếu chưa được duyệt giao một phần, phải giữ giao theo quy tắc ngoại lệ, không tự thu 100.000 đồng.

**Trường hợp B: đã giao đủ và đã thu 500.000 đồng.** Khách trả lại hai sản phẩm bị ảnh hưởng. Theo giả định chính sách hoàn đúng giá hai sản phẩm, số tiền cần hoàn là 400.000 đồng; hàng không thuộc phạm vi trị giá 100.000 đồng vẫn đã được giao. Khoản hoàn 400.000 đồng và khoản COD 500.000 đồng là hai nghiệp vụ liên kết, không xóa khoản COD cũ như thể chưa từng thu.

Nếu bảng kê cho thấy đã thu 500.000 đồng nhưng chỉ nộp 480.000 đồng, phần lệch 20.000 đồng là ngoại lệ đối soát phải có người xử lý. Khoản lệch này không tự giảm số tiền khách được hoàn. Việc hoàn tiền vào thời điểm nào vẫn theo chính sách đã duyệt, không tự đặt điều kiện mới cho khách chỉ vì đối tác chưa nộp đủ tiền.

Các tham chiếu cần đối chiếu gồm lần giao, phiếu thu/bằng chứng thu, bảng kê COD, khoản nộp, yêu cầu hoàn và giao dịch hoàn. “Đã tạo yêu cầu hoàn” phải khác “tiền đã được hoàn thành công”; gửi lại cùng yêu cầu không được tạo khoản hoàn thứ hai.

## 8. Tổ chức trách nhiệm và nhịp điều phối

Thu hồi thường thất bại ở khoảng trống giữa hai đội: bên gửi nói đã chuyển, bên nhận chưa xác nhận, còn báo cáo xem như đã xong. Mỗi nhiệm vụ cần có một chủ chịu trách nhiệm và một điểm hoàn tất có bằng chứng.

| Vai trò | Trách nhiệm vận hành chính | Bằng chứng kết thúc công việc |
|---|---|---|
| Chủ đợt thu hồi | Duyệt phạm vi, chính sách, ưu tiên và ngoại lệ vượt quyền | Phiên bản quyết định, các phê duyệt và kết luận đợt |
| Kho nguồn | Chặn cấp phát, tìm hàng đang xử lý, kiểm đếm/cách ly | Danh sách lượng chặn, phiếu di chuyển và xác nhận vị trí |
| Điều phối vận chuyển | Xác định bên giữ, can thiệp chặng, tổ chức đường hoàn | Xác nhận đối tác, bảng kê bàn giao và điểm nhận |
| Đơn vị giao/thu hồi | Không giao phần bị chặn khi đã áp dụng lệnh, nhận lại theo nhiệm vụ | Lần giao/lấy hàng, lượng thực nhận, chứng từ bàn giao |
| Chăm sóc khách hàng | Liên hệ theo thông điệp duyệt, thống nhất nhận lại và theo dõi ngoại lệ | Kết quả liên hệ, lịch hẹn, lý do chưa thu được |
| Kho nhận cách ly | Nhận, kiểm tra lô, đối chiếu lượng và bảo vệ khỏi xuất lại | Biên bản nhận, vị trí cách ly, chênh lệch |
| Tài chính/đối soát | Đối chiếu COD, phí và thực hiện hoàn theo quyền | Bảng đối soát, khoản hoàn thành công, hồ sơ lệch |
| BA và đầu mối dữ liệu | Đặc tả quy tắc, xác minh liên kết dữ liệu, thiết kế kiểm thử | Danh mục quy tắc, dữ liệu đối chiếu và kết quả nghiệm thu |

Nhịp điều phối không chỉ đọc tổng số đã thu được. Danh sách hành động nên sắp theo khả năng hàng tiếp tục bị giao, vị trí chưa rõ, độ cũ của bằng chứng và nhiệm vụ quá hạn. Thời hạn phản hồi/chuyển cấp do doanh nghiệp thống nhất theo mạng lưới; không dùng một con số chung cho mọi kho và tuyến.

## 9. Sản phẩm mẫu: 200 sản phẩm từ phát lệnh đến bàn giao tồn đọng

### 9.1. Dữ kiện giả định

Doanh nghiệp đã phê duyệt thu hồi lô L2406 của sản phẩm bộ hộp sắp xếp bàn vì bộ chia đi kèm không đúng quy cách đặt hàng. Tất cả số lượng dưới đây là **số sản phẩm thuộc lô**, không phải số đơn, số kiện hay số lượt quét. Có 200 sản phẩm đã xác nhận thuộc phạm vi, không có hàng nghi vấn ngoài mẫu số này.

Tại mốc T0:

| Nhóm ban đầu | Lượng | Chi tiết có ý nghĩa điều phối |
|---|---:|---|
| Còn ở kho nguồn | 80 | 50 trên kệ, 20 đã đóng gói, 10 ở khu chờ xuất chưa có xác nhận bàn giao cho xe |
| Đang trong mạng vận chuyển | 60 | 40 ở chặng trung chuyển, 20 đã phân tuyến giao cuối |
| Đã giao người nhận, có bằng chứng | 50 | Cần liên hệ để nhận lại |
| Chưa xác minh vị trí | 10 | Có trên bảng kê xuất nhưng thiếu chuỗi bằng chứng bàn giao/đến nơi |
| **Tổng** | **200** | Các nhóm không trùng nhau |

Đợt này chưa thực hiện xử lý cuối. Mọi sản phẩm đã nhận về phải còn trong khu cách ly. Điểm nhận hoàn đã được chỉ định, có quyền nhận hàng và có năng lực kiểm đếm. Việc đối chiếu COD được quản lý riêng theo từng đơn/lần giao, không quy đổi từ 200 sản phẩm thành 200 khoản thu.

### 9.2. Hành động tại T0

- Kho nguồn chặn toàn bộ 80, kể cả 10 ở khu chờ xuất, rồi kiểm đếm trước khi xác nhận cách ly.
- Điều phối tách 60 trong mạng thành danh sách theo bên đang giữ và điểm can thiệp; 20 ở tuyến cuối cần xác nhận người giao đã nhận lệnh.
- Chăm sóc khách hàng mở hồ sơ cho 50 đã giao theo người nhận và lượng cần nhận lại, không mặc định 50 sản phẩm là 50 khách.
- Đầu mối truy vết xử lý riêng 10 chưa rõ vị trí bằng bảng kê, quét mã, bằng chứng bàn giao và giao nhận. Không gán chúng về kho nguồn chỉ vì thiếu quét xuất.

### 9.3. Kết quả sau một kỳ rà soát

Kết quả dưới đây tính theo **nguồn gốc nhóm tại T0**, vì vậy có thể theo dõi cách từng nhóm được giải quyết mà không sửa ảnh chụp ban đầu:

| Nhóm tại T0 | Kết quả hiện tại | Kiểm tra tổng |
|---|---|---:|
| 80 ở kho nguồn | 80 đã cách ly, có kiểm đếm | 80 |
| 60 trong mạng | 54 đã về cách ly; 6 còn trên chặng hoàn có kiểm soát | 54 + 6 = 60 |
| 50 đã giao | 32 đã về cách ly; 10 đã hẹn nhận; 5 từ chối; 3 chưa liên hệ được | 32 + 10 + 5 + 3 = 50 |
| 10 chưa rõ vị trí | 6 được tìm thấy tại trung chuyển và đã cách ly; 4 được xác nhận đã giao, trong đó 1 đã về cách ly, 2 đã hẹn nhận, 1 chưa liên hệ được | 6 + 1 + 2 + 1 = 10 |

Từ bảng này, sổ **trạng thái hiện tại** phải cho kết quả:

| Trạng thái hiện tại, loại trừ nhau | Lượng |
|---|---:|
| Đã cách ly, có kiểm đếm | 80 + 54 + 32 + 6 + 1 = **173** |
| Đang trên chặng hoàn có kiểm soát | **6** |
| Còn ở người nhận, đã hẹn nhận | 10 + 2 = **12** |
| Còn ở người nhận, từ chối | **5** |
| Còn ở người nhận, chưa liên hệ được | 3 + 1 = **4** |
| Chưa xác minh vị trí | **0** |
| **Tổng** | **200** |

Đã xác định được vị trí của cả 200 không có nghĩa đã kiểm soát vật lý cả 200. Còn 27 sản phẩm chưa vào cách ly: 6 trên chặng hoàn và 21 ở người nhận. Bốn sản phẩm được xác nhận giao từ nhóm chưa rõ vị trí đã nằm trong các trạng thái hiện tại tương ứng; không cộng thêm bốn vào tổng 200.

Hai tỷ lệ phục vụ hai câu hỏi khác nhau:

- **Tỷ lệ đã kiểm soát vật lý của toàn phạm vi:** 173/200 = 86,5%. Mẫu số gồm cả hàng chưa rời kho nguồn.
- **Tỷ lệ đã nhận về cách ly trong số từng tới người nhận:** (32 + 1)/(50 + 4) = 33/54, xấp xỉ 61,1%.

Không gọi cả hai là “tỷ lệ thu hồi” mà bỏ công thức. Người điều hành có thể hiểu sai 86,5% là tỷ lệ thu được hàng từ khách trong khi phần lớn lượng đó chưa từng tới khách.

### 9.4. Bộ đầu ra bàn giao cho vận hành

Tại cuối kỳ rà soát, bộ đầu ra không phải một cờ “đã hoàn tất”, mà gồm sổ hiện tại ở mục 9.3 cùng danh sách nhiệm vụ dưới đây. Mỗi nhiệm vụ thực tế phải được gắn mã hồ sơ/kiện và chứng từ tương ứng trong sổ, không chỉ giữ tổng nhóm.

| Nhóm còn mở | Lượng | Chủ xử lý | Điều kiện hoàn tất nhiệm vụ |
|---|---:|---|---|
| Trên chặng hoàn | 6 | Điều phối và kho cách ly nhận | Bảng kê hai bên xác nhận, kiểm đếm đúng lô/đúng lượng tại vị trí cách ly |
| Đã hẹn nhận | 12 | Nhóm nhận lại phối hợp chăm sóc khách hàng | Nhận thực tế theo lịch; phần đã lấy theo dõi riêng trên chặng hoàn rồi mới tính cách ly |
| Người nhận từ chối | 5 | Đầu mối thu hồi có quyền xử lý ngoại lệ | Có kết quả theo chính sách được duyệt; không mặc định là đã thu được |
| Chưa liên hệ được | 4 | Chăm sóc khách hàng | Có lịch tiếp tục liên hệ/chuyển cấp theo chính sách và chủ xử lý tiếp |

Báo cáo bàn giao ghi phạm vi vẫn là 200; đã cách ly 173; chưa vào cách ly 27; chưa đủ điều kiện tuyên bố thu hồi đủ. Chủ đợt nhận danh sách tồn đọng và tiếp tục theo dõi. Khi sau này thực hiện xử lý cuối, chỉ chuyển lượng tương ứng từ cách ly sang đã xử lý cuối khi có phê duyệt và chứng từ; không làm mất mẫu số 200.

### 9.5. Lựa chọn thiết kế và tiêu chí nghiệm thu mẫu

Ba quyết định thiết kế giữ cho sản phẩm đầu ra kiểm chứng được:

1. **Giữ hai góc nhìn T0 và hiện tại:** bảng T0 chứng minh hàng xuất phát từ đâu, còn sổ hiện tại điều khiển tác nghiệp. Vì vậy 4 sản phẩm tìm thấy đã giao không làm phát sinh thêm phạm vi.
2. **Tách lượng, trách nhiệm và tiền:** 6 đang hoàn chưa được tính cách ly; một lần nhận một phần không đóng phần còn thiếu. COD và hoàn tiền đối soát bằng tham chiếu riêng, vì số sản phẩm không quyết định số khoản thu.
3. **Đòi bằng chứng tại điểm nhận:** lệnh chặn hay quét đến cổng không đủ tăng số cách ly. Chọn kiểm đếm tại vị trí hợp lệ để tránh báo cáo vượt lượng hàng thực kiểm soát.

| Mã | Given — điều kiện ban đầu | When — sự kiện | Then — đầu ra phải quan sát |
|---|---|---|---|
| NT-01 | Phạm vi 200, đang cách ly 173, đang hoàn 6, còn ở người nhận 21 | Nhân viên nhận 7 trong 12 đã hẹn, có chứng từ nhận nhưng chưa nhập cách ly | Cách ly vẫn 173; đang hoàn 13; đã hẹn còn 5; từ chối 5; chưa liên hệ 4; tổng vẫn 200 |
| NT-02 | Đúng 7 sản phẩm của NT-01 đang trên chặng hoàn | Kho kiểm đúng lô và đủ 7 tại vị trí cách ly hợp lệ | Cách ly 180, đang hoàn 6; tổng 200; tỷ lệ kiểm soát vật lý 90%; chỉ tăng một lần cho lần nhận này |
| NT-03 | NT-02 đã xử lý thành công | Thiết bị gửi lại cùng định danh sự kiện nhận 7 | Không tăng thêm lượng cách ly và không tạo thêm nghĩa vụ hoàn tiền |
| NT-04 | Có xác nhận cách ly và chuỗi bàn giao hợp lệ cho một lượng hàng | Quét trung chuyển xảy ra trước đó được gửi muộn | Lưu cả thời điểm xảy ra và nhận; không tự kéo trạng thái về trung chuyển; mâu thuẫn thật phải mở xác minh |
| NT-05 | Một lượng đang ghi từ chối tại người nhận | Người dùng chỉ đổi nhãn sang đã cách ly, không có chứng từ nhận/kiểm đếm | Từ chối chuyển trạng thái; giữ lượng chưa thu được và giao người xử lý, không làm tăng 173 |

NT-01 và NT-02 là hai bước nối tiếp của cùng một nhánh minh họa; NT-03 là bản gửi lại của NT-02. NT-04 và NT-05 là phép thử độc lập trên sổ gốc có 173 đã cách ly, không nối tiếp kết quả 180 của NT-02. Không cộng các dòng thành nhiều đợt thu hồi độc lập. Các điều kiện này bổ sung phép kiểm số học cho quy tắc TH và bộ nghiệm thu bên dưới.

## 10. Đặc tả các quy tắc nghiệp vụ then chốt

| Mã | Quy tắc cần thống nhất | Ý nghĩa kiểm soát |
|---|---|---|
| TH-01 | Chỉ người có quyền mới phát hành hoặc thay phạm vi; mọi thay đổi có phiên bản và lý do | Tránh phát lệnh chặn sai lô hoặc âm thầm đổi mẫu số |
| TH-02 | Lượng hàng đã xác nhận thuộc lô bị chặn khỏi xuất/giao thông thường; di chuyển thu hồi dùng luồng được phép riêng | Không phát tán tiếp nhưng vẫn cho phép nhận hoàn có kiểm soát |
| TH-03 | Thiếu mã lô hoặc quan hệ đóng gói tạo nhiệm vụ xác minh, không tự phân loại là ngoài phạm vi | Giảm bỏ sót do dữ liệu thiếu |
| TH-04 | Chuyển người chịu trách nhiệm phải có bằng chứng bên nhận; chênh lệch lượng được mở riêng | Không để hàng “trôi” giữa hai đơn vị |
| TH-05 | Mỗi lượng thực nhận chỉ ghi tăng một lần; bản gửi lại không tạo lượng hoặc khoản hoàn mới | Ngăn đếm trùng và hoàn tiền trùng |
| TH-06 | Sự kiện đến muộn được lưu, không tự kéo lùi trạng thái đã có bằng chứng mạnh hơn; mâu thuẫn cần xác minh | Bảo vệ lịch sử và trạng thái hiện tại |
| TH-07 | Chỉ lượng kiểm đếm tại vị trí cách ly hợp lệ mới được tính đã kiểm soát vật lý | Không nhầm quét đến cổng với hoàn tất thu hồi |
| TH-08 | Nhận một phần chỉ giải quyết lượng thực nhận; phần còn lại giữ chủ xử lý | Không đóng sớm khi thiếu hàng |
| TH-09 | COD điều chỉnh cần chính sách và phiên bản bảng kê hợp lệ; thu, nộp và hoàn là các nghiệp vụ liên kết nhưng tách biệt | Không dùng lệch tiền để che thiếu hàng hoặc ngược lại |
| TH-10 | Kết thúc đợt cần đối chiếu lượng, ngoại lệ và tài chính theo điều kiện đã duyệt | Không đóng đợt chỉ vì hết hạn chiến dịch |

BA cần chuyển các quy tắc này thành điều kiện kiểm tra ở những điểm thao tác thật: giữ chỗ tồn, xác nhận lấy hàng, tạo bảng kê xuất, giao cuối, nhập hoàn, cho phép xuất khỏi cách ly và quyết toán. Chỉ thêm một màn hình danh sách thu hồi mà không thay các điểm kiểm soát sẽ không ngăn hàng tiếp tục được giao.

## 11. Nghiệm thu qua những tình huống dễ làm sai

| Tình huống | Kết quả cần quan sát để chấp nhận |
|---|---|
| Hàng đã đóng kiện nhưng chưa bàn giao xe | Lệnh chặn tìm được dòng bị ảnh hưởng, không cho xuất thông thường; chỉ lượng thực kiểm đếm mới tăng số cách ly |
| Một vận đơn có nhiều kiện, chỉ một kiện chứa lô bị thu hồi | Đối tượng chặn và lượng bị ảnh hưởng đúng; việc giữ các kiện khác nếu cần được giải thích, không tính chúng thành sản phẩm thu hồi |
| Kiện được tách ở trung chuyển | Theo được nhãn con và lượng của từng nhãn; tổng lượng không tăng do tạo nhãn mới |
| Đã giao một phần trước lệnh | Bằng chứng lần giao được giữ; phần đã giao đi luồng nhận lại, phần còn giữ đi luồng chặn; đơn không bị đổi thành chưa giao toàn bộ |
| Thiết bị gửi lại cùng sự kiện nhận hoàn ba lần | Chỉ tăng lượng nhận một lần, không tạo ba yêu cầu hoàn tiền |
| Quét trung chuyển cũ đến sau xác nhận cách ly | Nhật ký có cả hai thời điểm; hàng không tự rời trạng thái cách ly |
| Thiết bị mất kết nối khi phát lệnh | Hiển thị chưa xác nhận áp dụng; có người nhận nhiệm vụ kiểm tra, không báo đã chặn thành công chỉ vì máy chủ đã phát lệnh |
| Khách chỉ trả 2 trong 3 sản phẩm bị ảnh hưởng | Ghi 2 đã nhận theo đúng chặng; còn 1 có lý do/chủ xử lý, hồ sơ không báo thu đủ |
| Kho nhận 5 sản phẩm nhưng 1 khác lô | Chỉ lượng thuộc phạm vi đã xác minh được tính vào đợt; hàng nhận nhầm có hồ sơ xử lý riêng, không tự nhập bán lại |
| Bảng kê COD đã thu 500.000 nhưng chỉ nộp 480.000 đồng | Có ngoại lệ 20.000 đồng, không sửa bằng chứng đã thu và không tự giảm khoản hoàn được duyệt |
| Cố xuất sản phẩm từ vị trí cách ly sang đơn mới | Bị ngăn hoặc phải theo đúng luồng giải phóng đã phê duyệt, có lưu người duyệt và căn cứ |
| Phạm vi thay đổi từ phiên bản 1 sang 2 | Biết đơn vị nào chưa áp dụng phiên bản 2; báo cáo giải thích thay đổi lượng, không trộn mẫu số giữa hai phiên bản |

Để nghiệm thu, bộ dữ liệu thử phải có liên kết xuyên suốt từ dòng đơn đến kiện, chặng, lần giao, yêu cầu nhận lại, nhận cách ly và đối soát. Ảnh chụp màn hình trạng thái cuối không đủ thay cho việc đối chiếu số lượng và chứng từ.

## 12. Khi nào được kết thúc đợt thu hồi?

Không đặt điều kiện “mọi khách đều phản hồi” nếu chính sách không yêu cầu; cũng không tự coi số hàng không phản hồi là đã thu đủ. Cần phân biệt:

- **Đã thu đủ và xử lý xong:** toàn bộ lượng trong phạm vi có kết quả cuối phù hợp, hồ sơ và tiền được đối chiếu theo tiêu chí đã duyệt.
- **Kết thúc hành chính còn tồn đọng được chấp thuận:** người có thẩm quyền chấp nhận đóng chiến dịch nhưng từng lượng chưa thu được vẫn được liệt kê, có căn cứ, trách nhiệm và hướng xử lý tiếp. Báo cáo không được gọi đây là thu hồi đủ 100%.
- **Chưa đủ điều kiện kết thúc:** còn lượng chưa rõ vị trí, thiếu chứng từ, mâu thuẫn hoặc ngoại lệ chưa được giải quyết/chấp thuận theo quy định nội bộ.

Bộ hồ sơ kết thúc nên cho phép đối chiếu phạm vi ban đầu và mọi phiên bản thay đổi; lượng giữ tại kho, lượng thu từ mạng và từ người nhận; lượng nhận sai/thiếu; chuỗi bàn giao; xử lý cuối; COD/hoàn tiền; cùng quyết định đối với phần chưa thu được. Quyền mở lại hồ sơ khi có hàng hoặc bằng chứng đến muộn cũng phải rõ.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| 1. Chỉ lọc đơn chưa hoàn tất, bỏ các đơn đã giao | Dùng đơn thay cho lượng thuộc lô, nên bỏ sót phần ở người nhận | Sai: loại đơn đã giao. Đúng: truy từ sản phẩm/lô qua dòng đơn, kiện và lần giao, mở nhiệm vụ nhận lại cho lượng đã giao |
| 2. Đánh dấu đã cách ly khi đối tác nhận thông báo hoặc kiện vừa đến cổng | Nhầm bằng chứng hành chính với kiểm soát vật lý, làm tăng giả kết quả | Chỉ tăng lượng cách ly khi có kiểm đếm đúng lô tại vị trí được phép; lưu riêng nhận lệnh, áp dụng chặn và nhận cách ly |
| 3. Cộng số lượt quét thành số sản phẩm nhận lại | Thiết bị gửi lại do chưa có phản hồi, dẫn đến đếm/hoàn tiền trùng | Định danh sự kiện nhận, kiểm tra bản gửi lại và trả lại kết quả cũ; hai lần bàn giao thật phải giữ riêng dù cùng mã kiện |
| 4. Lấy bản cập nhật đến máy chủ sau cùng làm trạng thái đúng | Không xét thời điểm nghiệp vụ và bằng chứng, nên quét cũ có thể kéo hàng ra khỏi cách ly | Lưu hai mốc thời gian; kiểm điều kiện chuyển, giữ lịch sử muộn; giao mâu thuẫn cho người xác minh thay vì tự ghi đè |
| 5. Đóng hồ sơ khi khách trả một phần hoặc khi hết lượt gọi | Gộp kết quả hồ sơ với lượng, làm mất nghĩa vụ đối với phần chưa nhận | Sai: nhận 2/3 rồi đóng đủ 3. Đúng: ghi 2 đã nhận ở đúng chặng; 1 còn mở có lý do, chủ xử lý và bước tiếp |
| 6. Xóa COD gốc hoặc trừ thiếu nộp vào tiền hoàn cho khách | Trộn đã thu, đã nộp và đã hoàn, che mất chênh lệch trách nhiệm | Giữ bảng kê đã thu 500.000 đồng, khoản nộp 480.000 đồng và ngoại lệ 20.000 đồng; khoản hoàn 400.000 đồng theo phê duyệt được theo dõi riêng |
| 7. Chặn toàn bộ giao dịch kể cả chặng thu hồi, hoặc mở khóa để xuất bán lại | Quy tắc không phân biệt mục đích di chuyển, khiến hàng ùn ở tuyến hoặc quay lại luồng thương mại | Chặn xuất/giao thông thường; cho phép nhiệm vụ hoàn/cách ly đúng phạm vi, quyền duyệt và chứng từ; không cho xuất cách ly bằng thao tác thường |

## Bài thực hành

Các bài 1–5 là tình huống độc lập; không cộng lượng hoặc tiền giữa các bài. Trong từng bài, chỉ các bước được nói rõ là nối tiếp mới dùng kết quả bước trước. Tất cả hàng là bộ hộp sắp xếp bàn thông thường, không nguy hiểm, không có yếu tố sinh học; việc thu hồi và các kênh tác nghiệp đã được phê duyệt.

1. **Đối chiếu sổ 200 sản phẩm.** Đầu vào: phạm vi 200, chưa xử lý cuối; cách ly 173, chặng hoàn 6, ở người nhận gồm đã hẹn 12, từ chối 5, chưa liên hệ 4; chưa rõ vị trí 0. Đây chính là cuối kỳ ở mục 9, không tạo dữ kiện khách hàng mới. Yêu cầu: (a) lập danh sách hành động còn mở và vai trò chủ xử lý; (b) giải thích vì sao biết vị trí 100% không phải hoàn tất; (c) cập nhật sổ khi lấy 7 trong 12 đã hẹn, mới đưa về trung chuyển; (d) sau đó cả 7 được kiểm đếm đúng lô vào cách ly, tính lại sổ và tỷ lệ kiểm soát vật lý, không có thay đổi khác; (e) nêu chuỗi bằng chứng để một sản phẩm đang ở nhóm từ chối được ghi cách ly.
2. **Quét trùng và sai thứ tự.** Đầu vào: một phạm vi riêng có 8 sản phẩm L2406 trong kiện K02, đã trên chặng hoàn; chưa có sản phẩm nào cách ly. Nhật ký có E20 quét trung chuyển xảy ra lúc 09:00, máy chủ nhận lúc 11:10; E21 kiểm đếm đủ 8 tại vị trí cách ly hợp lệ lúc 10:00, nhận lúc 10:02; E21 được gửi lại lúc 10:04 với cùng định danh và dữ liệu. Mọi mốc cùng ngày, đồng hồ đã đối chiếu, không có bàn giao sau 10:00. Yêu cầu: ghi kết quả xử lý từng bản tin theo thứ tự nhận, lượng cách ly cuối, hai mốc cần lưu và tiêu chí ngăn sai trạng thái.
3. **Giao một phần khi thiết bị ngoại tuyến.** Đầu vào: đơn D03, kiện K03, vận đơn V03 có 2 sản phẩm L2406 và 1 ngoài phạm vi. Chính sách đã cho phép giao một phần. Lần giao G03 lúc 08:55 có bằng chứng đã giao 1 sản phẩm thuộc lô và 1 ngoài phạm vi; người giao còn 1 thuộc lô trên xe. Trung tâm phát lệnh 09:00, thiết bị đang ngoại tuyến; điều phối nhận xác nhận qua kênh duyệt lúc 09:10 rằng người giao đã nhận lệnh và giữ lại 1 trên xe. G03 lên máy chủ lúc 09:20. Không có dữ kiện về kiểm đếm cách ly hoặc khoản thu. Yêu cầu: lập bảng lượng/vị trí/hành động cho cả 3 sản phẩm, trạng thái kiểm soát lệnh tại 09:00 và 09:10, cùng 2 tiêu chí nghiệm thu. Không suy diễn COD từ tình huống này.
4. **Đối soát COD và hoàn tiền.** Đầu vào: đơn riêng D04 đã giao đủ 2 sản phẩm thuộc lô giá 200.000 đồng/sản phẩm và 1 ngoài phạm vi giá 100.000 đồng, không phí/khuyến mại. Bằng chứng thu và bảng kê COD ghi đã thu 500.000 đồng, khoản nộp 480.000 đồng. Hai sản phẩm bị ảnh hưởng đã nhận lại đủ, và khoản hoàn 400.000 đồng đã được duyệt theo chính sách nhưng chưa thực hiện; yêu cầu hoàn R04 bị gửi lại cùng mã hai lần. Yêu cầu: lập bảng đã thu/đã nộp/lệch/cần hoàn/đã hoàn thành công; nêu người xử lý lệch, tham chiếu cần giữ và 2 tiêu chí ngăn sửa sai lịch sử hoặc hoàn trùng.
5. **Thiết kế nhận cách ly có chênh lệch.** Đầu vào: phạm vi riêng 5 sản phẩm L2406 dự kiến về kiện hoàn K05. Kho kiểm thực tế 5 sản phẩm, gồm 4 đúng L2406 và 1 lô khác; chưa biết vị trí sản phẩm L2406 thứ 5. Có bảng kê gửi 5 L2406, kho nhận được phép và chính sách yêu cầu giữ hàng nhận nhầm riêng, không tự nhập bán lại. Yêu cầu: viết sổ lượng cho đúng phạm vi 5, cách quản lý 1 hàng nhận nhầm ngoài phạm vi, ít nhất 3 quy tắc và 3 tiêu chí Given–When–Then để chấp nhận đúng 4, mở thiếu 1 và xử lý bản quét gửi lại. Giao rõ chủ xử lý và điều kiện đóng ngoại lệ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Sổ 200 sản phẩm:** (a) 6 trên chặng hoàn do điều phối phối hợp kho cách ly; 12 đã hẹn do nhóm nhận lại/chăm sóc khách hàng; 5 từ chối do đầu mối có quyền xử lý ngoại lệ phối hợp liên hệ; 4 chưa liên hệ được do chăm sóc khách hàng. Quyền quyết định trường hợp từ chối không mặc nhiên thuộc nhân viên giao hàng. (b) Còn 27 chưa vào cách ly nên biết vị trí không chứng minh đã kiểm soát vật lý; tài chính và xử lý cuối cũng chưa tự hoàn tất. (c) Sau khi nhận 7, cách ly vẫn 173; chặng hoàn 6 + 7 = 13; ở người nhận còn 5 đã hẹn, 5 từ chối, 4 chưa liên hệ. Tổng 173 + 13 + 5 + 5 + 4 = 200, tỷ lệ cách ly vẫn 86,5%. (d) Khi kiểm đếm 7 vào cách ly, cách ly 180, đang hoàn 6, đã hẹn 5, từ chối 5, chưa liên hệ 4; tổng 200 và tỷ lệ 180/200 = 90%. (e) Cần hồ sơ nhận lại đúng sản phẩm/lượng, chứng từ chuyển người giữ, chặng hoàn và biên bản kiểm đếm tại vị trí cách ly; không thể chỉ đổi nhãn từ chối và vẫn phải giữ lịch sử từ chối.
2. **Nhật ký:** máy chủ nhận E21 lúc 10:02 nên sau khi xác thực kiểm đếm ghi 8 cách ly, chặng hoàn giảm từ 8 xuống 0. Bản E21 lúc 10:04 trả lại kết quả đã xử lý, không cộng thêm 8. E20 nhận lúc 11:10 được lưu như sự kiện trước cách ly: xảy ra 09:00, nhận 11:10; không kéo hiện tại về trung chuyển. E21 giữ xảy ra 10:00, nhận lần đầu 10:02 và dấu nhận bản gửi lại nếu cần đối chiếu. Nghiệm thu: chỉ một lần tăng 8; mọi bản tin vẫn truy được; chỉ sự kiện chuyển hợp lệ kèm bằng chứng mới được đổi hiện tại, không dùng thứ tự đến đơn thuần.
3. **Ba sản phẩm:** 1 L2406 đã ở người nhận cần hồ sơ liên hệ/nhận lại; 1 L2406 còn trên xe cần chặn giao và chặng hoàn có kiểm soát; 1 ngoài phạm vi đã giao vẫn giữ kết quả giao, không đưa vào lượng thu hồi. Lúc 09:00 chỉ biết đã phát lệnh, chưa xác nhận áp dụng trên tuyến. Lúc 09:10 có bằng chứng người giao đã nhận và giữ 1, nên ghi áp dụng chặn đối với đúng phần còn giữ, chưa tính cách ly. Tiêu chí thứ nhất: G03 đồng bộ 09:20 giữ thời điểm và bằng chứng 08:55, không đổi cả đơn thành chưa giao. Tiêu chí thứ hai: chỉ 1 trên xe bị chuyển nhiệm vụ chặn/hoàn, 1 thuộc lô đã giao tiếp tục nhiệm vụ nhận lại; không có lượng cách ly nếu thiếu kiểm đếm. Không suy ra số tiền vì đề không có bằng chứng thu.
4. **Tiền:** đã thu 500.000, đã nộp 480.000, lệch thiếu nộp 20.000, cần hoàn đã duyệt 400.000, đã hoàn thành công 0 đồng. Đầu mối tài chính/đối soát phối hợp bên nộp xác minh lệch 20.000; không tự trừ lệch này khỏi 400.000 của khách. Giữ liên kết D04, lần giao, phiếu thu, phiên bản bảng kê, khoản nộp, phê duyệt hoàn, R04 và giao dịch hoàn khi có. Tiêu chí thứ nhất: bảng kê và bằng chứng thu gốc vẫn là 500.000, phần lệch có hồ sơ riêng. Tiêu chí thứ hai: hai bản gửi R04 cùng mã chỉ tạo một nghĩa vụ thực hiện; sau khi có xác nhận giao dịch thành công 400.000 mới đổi đã hoàn thành công, không ghi đã hoàn chỉ vì nhận yêu cầu.
5. **Nhận có chênh lệch:** sổ phạm vi là 4 đã cách ly và 1 chưa xác minh vị trí, tổng 5. Hàng khác lô số lượng 1 được ghi hồ sơ nhận nhầm riêng, không cộng thành 5 đã cách ly và không làm tổng phạm vi thành 6. Ba quy tắc: chỉ nhận diện đúng lô mới tính vào đợt; lưu bảng kê gửi và kết quả nhận thực tế, giao điều phối truy vết thiếu 1; hàng nhận nhầm do kho giữ riêng theo hướng xử lý được duyệt. Ba tiêu chí: Given bảng kê 5, When kiểm 4 đúng + 1 khác, Then cách ly phạm vi chỉ tăng 4 và có biên bản lệch; Given thiếu 1, When người dùng xin đóng thu đủ, Then từ chối nếu chưa có căn cứ/duyệt xử lý ngoại lệ; Given sự kiện nhận đã ghi 4, When gửi lại cùng sự kiện, Then không tăng thêm lượng hoặc tạo hồ sơ nhận nhầm trùng. Ngoại lệ thiếu do điều phối phối hợp bên gửi truy vết, chỉ đóng theo chứng từ tìm được/điều chỉnh có quyền hoặc kết luận tồn đọng được duyệt; hồ sơ nhận nhầm do kho phối hợp chủ hàng, chỉ đóng khi có chứng từ bàn giao/xử lý đúng quyết định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phải dùng cả chủ hàng, mã sản phẩm và mã lô thay vì chỉ một mã lô để xác định phạm vi?
2. Khi kho đã áp dụng phạm vi phiên bản 1 nhưng đợt thu hồi chuyển sang phiên bản 2, báo cáo cần thể hiện điều gì?
3. Vì sao không được dùng số kiện hoặc số lần liên hệ thay cho số sản phẩm thu hồi?
4. Một lượng hàng đã được xử lý cuối theo phê duyệt có còn thuộc nhóm cách ly hiện tại không? Chỉ số lũy kế khác gì?
5. “Chặn giao thương mại” khác “cấm mọi di chuyển” thế nào trong tác nghiệp thu hồi?
6. Khi được phép kết thúc hành chính còn tồn đọng, báo cáo và trách nhiệm còn phải giữ những gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã lô có thể lặp giữa chủ hàng hoặc sản phẩm. Tổ hợp nhận diện cùng tiêu chí bổ sung được duyệt giúp giữ đúng phạm vi, tránh chặn nhầm lẫn bỏ sót; thiếu thông tin cần xác minh chứ không tự điền.
2. Phải thấy phiên bản cần áp dụng, phiên bản từng đơn vị đã xác nhận và phần tác nghiệp chưa cập nhật. Nếu chỉ ghi “đã nhận thông báo” sẽ che việc đơn vị vẫn có thể xử lý thiếu phạm vi; thay đổi mẫu số báo cáo cũng phải giải thích theo phiên bản.
3. Kiện có thể hỗn hợp nhiều lô hoặc bị tách/đóng lại; một hồ sơ liên hệ có thể liên quan nhiều sản phẩm. Đơn vị đo cần là lượng thuộc phạm vi có quan hệ đóng gói/bàn giao, nếu không sẽ sai cả mẫu số và kết quả.
4. Không. Lượng đó rời cách ly hiện tại và vào nhóm đã xử lý cuối để tổng tồn không trùng. Chỉ số lũy kế “từng được cách ly” vẫn có thể chứa nó nhưng chỉ dùng đo tiến độ lịch sử, không cộng vào phương trình tồn hiện tại.
5. Chặn giao thương mại ngăn hàng tiếp tục đến khách hoặc quay lại bán bình thường, nhưng vẫn cho phép chặng hoàn/điều chuyển đã duyệt với chứng từ. Cấm mọi di chuyển sẽ chặn cả việc đưa hàng về điểm kiểm soát, dễ tạo luồng xử lý ngoài sổ.
6. Giữ lượng chưa thu được theo từng hồ sơ, căn cứ chấp thuận, người chịu trách nhiệm, hướng theo dõi tiếp và điều kiện mở lại khi có hàng/bằng chứng muộn. Không gọi quyết định đóng chiến dịch là thu hồi đủ, vì việc chấp thuận tồn đọng không tạo ra bằng chứng đã nhận hàng.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi có tổ hợp nhận diện lô/sản phẩm/chủ hàng, đơn vị tính, người duyệt và phiên bản áp dụng; lượng nghi vấn tách khỏi lượng đã xác nhận.
- [ ] Có thể truy từ lượng hàng đến dòng đơn, kiện/nhãn cha–con, vận đơn, chặng và lần giao; tách kiện không làm tăng lượng thuộc phạm vi.
- [ ] Điểm chặn bao phủ tồn trên kệ, đang lấy/đóng gói/chờ xuất, trung chuyển và tuyến giao; phần đã giao có luồng nhận lại riêng.
- [ ] Báo cáo phân biệt phát lệnh, nhận lệnh, áp dụng chặn và kiểm soát vật lý; thiết bị ngoại tuyến không tự được tính đã áp dụng.
- [ ] Ghi nhận cách ly yêu cầu đúng lô, lượng thực kiểm, điểm/vị trí hợp lệ và bên nhận xác nhận; quét đến cổng đơn lẻ không đủ.
- [ ] Cùng định danh sự kiện được gửi lại không tăng lượng, tạo nhiệm vụ hoặc khoản hoàn trùng; bàn giao thật khác nhau vẫn được giữ.
- [ ] Nhật ký lưu thời điểm nghiệp vụ và thời điểm máy chủ nhận; thử bản tin muộn không làm lùi trạng thái hoặc xóa bằng chứng mạnh hơn.
- [ ] Giao/nhận một phần cập nhật đúng lượng; phần thiếu, từ chối, nhận sai lô hoặc chưa rõ vị trí có chủ xử lý và điều kiện thoát.
- [ ] Sổ hiện tại loại trừ nhau và cộng về tổng phạm vi; báo cáo ghi công thức/mẫu số của từng tỷ lệ, không trộn ảnh chụp T0 với hiện tại.
- [ ] COD đã thu, đã nộp, lệch và tiền hoàn có tham chiếu/bằng chứng riêng; thay COD cần phiên bản duyệt, thiếu nộp không tự giảm tiền hoàn.
- [ ] Hàng cách ly không được xuất bán lại bằng luồng thường; mọi di chuyển thu hồi hoặc xử lý cuối tuân theo quyền và chứng từ đã duyệt.
- [ ] Hồ sơ kết thúc đối chiếu lượng và tiền, có quyết định cho tồn đọng và quyền mở lại; dữ liệu gửi đối tác chỉ gồm phần họ cần phụ trách.

## Kết luận

Một quy trình thu hồi tốt nối được **phạm vi lô → lượng hàng → kiện và bàn giao → người đang giữ → hành động chặn/nhận lại → cách ly → xử lý và đối soát**. Trọng tâm của BA logistics không phải làm một danh sách đơn hoàn thật dài, mà là đặc tả các điểm kiểm soát để hàng không tiếp tục đi sai luồng, lượng không bị đếm trùng, trách nhiệm không bị đứt đoạn và kết quả có bằng chứng kiểm chứng được.

## Tài liệu tham khảo

1. [GS1 Global Traceability Standard](https://ref.gs1.org/standards/global-traceability/) — Tra cứu khung truy vết, đối tượng cần nhận diện và liên kết dữ liệu giữa các bên để kiểm tra tính đầy đủ của phạm vi thu hồi.
2. [GS1 EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis) — Tra cứu mô hình sự kiện và ngữ cảnh nghiệp vụ phục vụ đối chiếu quét mã, địa điểm, bàn giao và thời điểm; không thay cho quy tắc phê duyệt vận hành riêng của doanh nghiệp.
3. [U.S. CPSC — Recall Checklist](https://www.cpsc.gov/Business--Manufacturing/Recall-Guidance/Recall-Checklist) — Tham khảo cấu phần kế hoạch logistics ngược và theo dõi triển khai thu hồi sản phẩm tiêu dùng, không dùng làm thời hạn pháp lý mặc định cho doanh nghiệp tại Việt Nam.
4. [U.S. CPSC — Guidelines for Retailers and Reverse Logistics Providers](https://www.cpsc.gov/Business--Manufacturing/Recall-Guidance/Guidelines-for-Retailers-and-Reverse-Logistics-Providers) — Tham khảo kiểm soát hàng thu hồi trong bán lẻ/logistics ngược và ngăn quay lại luồng thương mại; áp dụng thực tế cần chính sách và yêu cầu pháp lý có thẩm quyền của thị trường liên quan.
