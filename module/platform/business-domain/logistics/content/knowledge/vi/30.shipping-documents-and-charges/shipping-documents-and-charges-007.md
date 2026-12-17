# Tính phí lưu, giao lại, đổi địa chỉ và chuyển hoàn

> **Trọng tâm bài học:** Xác định bốn khoản phí từ dịch vụ thực sự đã phát sinh trên đúng kiện, dựa vào chứng từ, nhật ký bàn giao và chính sách đã chấp thuận. **Nguyên tắc cốt lõi:** Mỗi nghĩa vụ thu phải truy về một dịch vụ gốc; quét trùng, đồng bộ muộn hoặc đổi trạng thái không tự tạo thêm phí, và phí dịch vụ phải tách khỏi tiền hàng COD.

## Mục tiêu học tập

- Phân biệt đơn vị tính phí theo kiện, vận đơn, đợt lưu, lần giao, yêu cầu đổi địa chỉ và ca hoàn.
- Tính phí lưu theo khối 24 giờ sau miễn lưu, hợp nhất khoảng miễn và làm tròn đúng một lần trong một đợt.
- Lập bảng điều kiện xác nhận phí giao lại, đổi địa chỉ và chuyển hoàn, gồm căn cứ, bên trả và trường hợp không thu.
- Thiết kế quy tắc chống thu trùng, xử lý dữ liệu mất kết nối, sai thứ tự và điều chỉnh khoản đã chốt mà vẫn giữ lịch sử.
- Đối chiếu phí với COD khi giao một phần và viết tiêu chí nghiệm thu kiểm tra cả số tiền lẫn chứng từ.

Trong chương **Chứng từ và cước**, bốn loại phí này cần được phân tích như bốn dịch vụ phát sinh có điều kiện, không phải bốn nhãn có thể cộng vào cước mỗi khi vận đơn đổi trạng thái. Câu hỏi trọng tâm là: **đã phát sinh công việc nào, cho đối tượng nào, theo thỏa thuận nào và ai chịu tiền?**

Một lần quét “giao không thành công” không tự chứng minh đã có lần giao lại tính phí. Hàng đang nằm trong kho không tự chứng minh mọi giờ lưu đều do khách hàng chịu. Một yêu cầu đổi địa chỉ chưa được chấp thuận cũng chưa tạo thành dịch vụ đổi địa chỉ đã hoàn thành. Vì vậy, BA logistics phải nối chứng từ, diễn biến vật lý và khoản thu thành một chuỗi có thể kiểm tra được.

Bài này dùng hàng hóa thông thường và các khoản tiền giả định để minh họa cách đặc tả nghiệp vụ. Mức phí, thời gian miễn lưu, cách làm tròn và thời điểm ghi nhận dưới đây là **chính sách của doanh nghiệp giả định**, không phải biểu phí thị trường hoặc quy định pháp luật. Không suy rộng các mức này sang một nhà vận chuyển cụ thể.

## 1. Xác định đúng đối tượng trước khi tính tiền

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không thay thế nhau

| Đối tượng | Vai trò trong phân tích | Rủi ro nếu dùng nhầm làm đơn vị tính phí |
|---|---|---|
| Đơn hàng | Cam kết thương mại giữa người bán và người mua; có thể tách thành nhiều lô vận chuyển | Một kiện phát sinh phí có thể làm cả đơn bị tính phí |
| Kiện hàng | Đơn vị vật lý có mã nhận diện, được lưu kho và bàn giao | Không biết kiện nào thực sự nằm kho hoặc chuyển hoàn |
| Vận đơn | Hồ sơ vận chuyển và tham chiếu điều kiện dịch vụ; có thể bao gồm nhiều kiện theo mô hình của doanh nghiệp | Cộng lặp khoản phí theo từng kiện khi biểu phí chỉ thu một lần cho vận đơn |
| Lần giao | Một lần thực hiện giao được nhận diện riêng, có danh sách kiện tham gia và kết quả từng kiện | Quét lại cùng một lần giao bị hiểu thành lần giao mới |

Ví dụ, đơn `DH-7201`, vận đơn `VD-7201` gồm `K-01` và `K-02`. Trong lần giao `LG-01`, `K-01` giao thành công, còn `K-02` giao không thành công. Lần giao sau chỉ mang `K-02` không được làm phát sinh phí giao lại cho `K-01`.

Bài này giả định bốn loại phí đều có thể quy về từng kiện. Khi áp dụng một biểu phí thu theo vận đơn, BA phải đổi quy tắc tổng hợp: xác định một nghĩa vụ thu cho vận đơn và không nhân thêm với số kiện. Không vừa thu theo vận đơn vừa thu theo kiện cho cùng một dịch vụ nếu thỏa thuận không quy định hai thành phần riêng.

### 1.2. Tách ba câu chuyện thường bị gộp

- **Hành trình vật lý:** kiện ở đâu, ai giữ, lần bàn giao nào đã xảy ra?
- **Thực hiện dịch vụ:** giữ hàng theo yêu cầu, giao lại, xử lý đổi địa chỉ hay chuyển hoàn đã thực sự đến đâu?
- **Khoản tiền:** mới ước tính, đủ điều kiện xác nhận, đã xuất bảng kê hay đã thanh toán?

Kiện được trả về kho sau lần giao không thành công chưa đồng nghĩa người gửi đã nhận lại hàng. Có yêu cầu chuyển hoàn chưa đồng nghĩa dịch vụ chuyển hoàn đã hoàn tất. Tương tự, ghi nhận một khoản phí phải thu chưa đồng nghĩa tiền đã được thu.

## 2. Chốt chính sách tính phí trước khi thiết kế luồng

Một dòng biểu phí chỉ có “giao lại: 12.000 đồng” là chưa đủ. BA cần chốt ít nhất các thành phần sau với bộ phận vận hành, kinh doanh và đối soát:

| Thành phần | Nội dung phải làm rõ |
|---|---|
| Đơn vị thu | Theo kiện, vận đơn, lần giao, yêu cầu thay đổi hay ngày lưu |
| Phạm vi | Tuyến, vùng, loại dịch vụ, hợp đồng, nhóm khách hàng và hàng hóa áp dụng |
| Sự kiện mở và kết thúc | Sự kiện nào bắt đầu ghi nhận dịch vụ, sự kiện nào đủ xác nhận khoản thu |
| Thời gian miễn phí | Bao lâu, tính từ mốc nào, có áp dụng lại khi kiện quay về kho không |
| Cách đếm và làm tròn | Ngày lịch hay từng khối 24 giờ; làm tròn theo đợt lưu hay từng đoạn |
| Nguyên nhân và trách nhiệm | Khách hẹn lại, sai địa chỉ, lỗi phân tuyến, chậm xử lý của đơn vị vận chuyển |
| Bên trả tiền | Người gửi, người nhận hoặc tài khoản hợp đồng; ai có quyền chấp thuận đổi bên trả |
| Phê duyệt | Khi nào phải báo giá, ai được miễn giảm, giới hạn nào cần duyệt |
| Quy tắc cộng phí | Phí nào được cộng vì có dịch vụ riêng; phí nào thay thế hoặc loại trừ nhau |
| Hiệu lực | Phiên bản biểu phí, mốc chọn phiên bản, cách xử lý trường hợp đang thực hiện |
| Điều chỉnh | Dữ liệu đến muộn, sai nguyên nhân, hủy dịch vụ, miễn giảm sau xác nhận |

Không có một quy tắc cộng phí đúng cho mọi doanh nghiệp. Ví dụ, giá chuyển hoàn có thể đã bao gồm một phần xử lý tại kho. Nếu vậy, không được thu thêm chính phần xử lý đó dưới một tên phí khác. Ngược lại, một lần giao lại đã thực hiện hợp lệ không tự mất hiệu lực chỉ vì sau đó kiện phải chuyển hoàn, nếu chính sách đã được khách hàng chấp thuận cho phép tính riêng hai dịch vụ.

### Bộ chính sách giả định dùng trong bài

| Loại phí | Đơn giá và cách tính | Điều kiện xác nhận trong ví dụ |
|---|---|---|
| Phí lưu | 4.000 đồng/kiện/khối 24 giờ tính phí, làm tròn lên một lần cho cả đợt lưu | Đợt lưu đóng, có căn cứ thời gian, nguyên nhân và bên trả; thời gian tính phí phải lớn hơn 0 |
| Phí giao lại | 12.000 đồng/kiện/lần giao lại hợp lệ | Lần giao bổ sung đã thực hiện, có kết quả và bằng chứng; không do lỗi đơn vị vận chuyển |
| Phí đổi địa chỉ | 5.000 đồng/kiện/yêu cầu đổi trong cùng vùng của ví dụ | Khách có thẩm quyền chấp thuận phí, địa chỉ mới được xác nhận và phương án phân tuyến mới đã có hiệu lực |
| Phí chuyển hoàn | 18.000 đồng/kiện/ca chuyển hoàn hoàn tất | Có lệnh hợp lệ, hành trình hoàn và bằng chứng bàn giao lại cho người gửi |

Với phí lưu, mỗi đợt giữ hàng đủ điều kiện được miễn 24 giờ đầu. Một đợt mới chỉ được mở sau khi đợt trước đã kết thúc và có quyết định giữ hàng mới độc lập, không phải do quét lặp hoặc đổi vị trí trong cùng kho. Thời gian do lỗi của đơn vị vận chuyển được loại khỏi thời gian tính phí. Cước giao ban đầu, thuế và các dịch vụ khác không nằm trong phép tính của bài; các con số chỉ là tổng bốn khoản phát sinh trước những thành phần ngoài phạm vi đó.

## 3. Phí lưu: tính thời gian của kiện, không đếm số lần quét

### 3.1. Điểm bắt đầu và kết thúc một đợt lưu

Một đợt lưu cần có mã riêng, gắn với kiện và địa điểm chịu trách nhiệm giữ hàng. Điểm bắt đầu trong ví dụ là lúc kho xác nhận tiếp nhận kiện vào khu giữ hàng theo một yêu cầu hợp lệ, như người nhận hẹn ngày khác và người gửi chấp thuận giữ hàng. Thời gian kiện nằm tại kho trong quy trình khai thác thông thường không tự trở thành đợt lưu thu phí.

Điểm kết thúc là lúc bàn giao kiện ra khỏi khu giữ hàng để thực hiện công đoạn tiếp theo, có xác nhận bên nhận bàn giao. Không dùng thời điểm tạo danh sách giao, in nhãn hoặc dự kiến xuất kho làm mốc kết thúc nếu kiện vẫn nằm tại khu giữ hàng.

```mermaid
flowchart TD
    A["Tiếp nhận giữ hàng có chấp thuận"] --> B["Mở đợt lưu và chốt mốc miễn 24 giờ"]
    B --> C["Ghi nhận bàn giao thực tế ra khỏi khu giữ hàng"]
    C --> D{"Mốc thời gian và căn cứ đã đáng tin cậy?"}
    D -->|Chưa| E["Chờ xác minh, chỉ hiển thị tạm tính"]
    E --> D
    D -->|Có| F["Lấy thời gian sau miễn, trừ hợp các khoảng được miễn"]
    F --> G{"Thời lượng tính phí lớn hơn 0?"}
    G -->|Không| H["Đóng đợt, lưu kết quả 0 đồng"]
    G -->|Có| I["Làm tròn một lần theo khối 24 giờ"]
    I --> J["Xác nhận một nghĩa vụ thu cho kiện và đợt lưu"]
```

Việc đổi kệ, quét kiểm kê hoặc chuyển giữa hai vị trí trong cùng đợt không mở lại đồng hồ miễn lưu. Khi chuyển kho, cần quy tắc rõ đợt lưu có đóng không, thời gian vận chuyển có bị loại không và kho nào chịu trách nhiệm. Không tự áp dụng sơ đồ “mỗi lần vào kho là một phí mới”.

### 3.2. Công thức có thể kiểm thử

Trong ví dụ, dùng giờ Việt Nam `UTC+07:00` để hiển thị và đối chiếu nghiệp vụ. Mọi mốc thời gian phải có múi giờ; 24 giờ là thời lượng thực, không phải cứ qua nửa đêm là thêm một ngày phí.

```text
free_until = thời điểm bắt đầu đợt lưu + 24 giờ

Khoảng có thể thu = [free_until, thời điểm kết thúc đợt lưu)
Khoảng tính phí = Khoảng có thể thu trừ hợp các khoảng được miễn

T = tổng thời lượng của Khoảng tính phí
Số đơn vị = 0 nếu T <= 0; ngược lại ceil(T / 24 giờ)
Phí lưu = Số đơn vị × 4.000 đồng
```

Ký hiệu `[a, b)` nghĩa là lấy thời gian từ `a` đến ngay trước `b`, tránh tính hai lần tại điểm bàn giao. Các khoảng miễn chồng lấn phải được hợp nhất rồi mới trừ. Trong chính sách giả định, mốc `free_until` cố định sau khi xác nhận đầu vào; chỉ các khoảng miễn giao với phần sau mốc này mới làm giảm `T`, không cộng thêm một lần miễn nữa vì có khoảng gián đoạn.

**Không làm tròn riêng từng đoạn tính phí** sau mỗi lần tạm dừng. Cộng thời lượng hợp lệ trong cùng đợt trước, rồi làm tròn một lần. Nếu biểu phí thực tế yêu cầu tính theo ngày lịch, cần viết một công thức khác và kiểm thử các mốc nửa đêm; không thay thuật ngữ nhưng giữ nguyên phép tính 24 giờ.

### 3.3. Ví dụ thời gian và biên

Kiện `K-02` vào đợt giữ hàng lúc **06/06/2026 09:00**, miễn đến **07/06/2026 09:00**, được bàn giao đi giao lại lúc **08/06/2026 10:00**. Không có khoảng miễn bổ sung.

- Thời gian sau miễn lưu: 25 giờ.
- Số đơn vị tính phí: `ceil(25/24) = 2`.
- Phí lưu: `2 × 4.000 = 8.000 đồng`.

| Thời điểm kết thúc, cùng mốc bắt đầu trên | Thời gian tính phí | Phí lưu |
|---|---:|---:|
| 07/06/2026 09:00 | 0 giờ | 0 đồng |
| 07/06/2026 09:01 | 1 phút | 4.000 đồng |
| 08/06/2026 09:00 | 24 giờ | 4.000 đồng |
| 08/06/2026 10:00 | 25 giờ | 8.000 đồng |

Ở một tình huống độc lập, nếu trong 25 giờ sau miễn lưu có khoảng **07/06 12:00–22:00** được xác nhận là chậm xử lý do kho, thời gian thu còn 15 giờ và phí lưu là 4.000 đồng. Phải có căn cứ miễn, người phê duyệt và khoảng thời gian rõ ràng; không sửa nhật ký để che phần chậm của kho.

Nếu chưa đóng đợt lưu, hệ thống có thể hiển thị **tạm tính đến thời điểm X**, nhưng không trình bày như khoản cuối cùng. Thiếu mốc bắt đầu hoặc kết thúc đáng tin cậy thì chuyển xử lý ngoại lệ, không mặc định dùng giờ nhận dữ liệu để thu thêm tiền.

## 4. Phí giao lại: phân biệt kế hoạch, lần thực hiện và kết quả

### 4.1. Khi nào có một lần giao lại hợp lệ?

Trong chính sách minh họa, cần đồng thời có:

1. Kiện chưa được giao thành công và được phép tiếp tục giao.
2. Lần giao trước đã có kết quả theo từng kiện và nguyên nhân đủ tin cậy.
3. Có quyết định giao lại từ người có thẩm quyền hoặc từ điều kiện hợp đồng đã chấp thuận.
4. Có `attempt_id` mới, danh sách kiện tham gia và bằng chứng thực hiện phù hợp với quy trình.
5. Kết quả lần bổ sung đủ để xác định có phát sinh dịch vụ tính phí và ai chịu trách nhiệm.

Bằng chứng không nhất thiết giống nhau giữa giao thành công và thất bại. Giao thành công cần bằng chứng giao hàng phù hợp, chẳng hạn xác nhận nhận hàng được phép thu thập. Giao không thành công cần kết quả, nguyên nhân và dấu vết tác nghiệp mà doanh nghiệp chấp nhận. Không bắt buộc tạo bằng chứng nhận hàng giả khi không có người nhận.

Lần giao bổ sung có thể vẫn thất bại nhưng được tính phí nếu chính sách cho phép và lỗi không thuộc nhà vận chuyển. Trong ví dụ, “lái xe đến đúng điểm nhưng người nhận vắng mặt” có thể đủ điều kiện; “phân sai tuyến, chưa đến điểm nhận” thì không. Không coi một lần bấm “giao thất bại” là bằng chứng đầy đủ cho cả hai.

### 4.2. Những trường hợp không được đếm thêm

| Diễn biến | Cách xử lý trong ví dụ |
|---|---|
| Tạo lịch giao lại rồi hủy trước khi thực hiện | Không có phí giao lại |
| Cùng một thiết bị gửi lại kết quả do mất kết nối | Cập nhật đúng lần giao cũ, không tạo thêm phí |
| Đổi tài xế giữa ca nhưng chưa có lần giao riêng | Không tự tăng số lần giao |
| Hệ thống tạo trùng hai lịch cho cùng kiện | Chặn hoặc gộp lịch; không đẩy chi phí lỗi hệ thống sang khách |
| Lần giao bổ sung bị lỗi phân tuyến của đơn vị vận chuyển | Không tính phí giao lại cho khách theo chính sách ví dụ |
| Một vận đơn có hai kiện nhưng chỉ một kiện đi giao lại | Chỉ tính kiện thực sự tham gia và đủ điều kiện |

Phải tách `không thành công`, `được phép giao lại`, `đã lập kế hoạch giao lại`, `đang thực hiện` và `đã có kết quả`. Nếu gom thành một trạng thái “giao lại”, bộ phận thu phí không thể xác định lúc nào phát sinh nghĩa vụ trả tiền.

## 5. Phí đổi địa chỉ: kiểm soát yêu cầu và thời điểm có hiệu lực

Đổi địa chỉ ảnh hưởng tới tuyến, khu vực phục vụ, điểm bàn giao và có thể cả mức cước. Vì vậy, BA cần mô tả một **yêu cầu thay đổi** thay vì cho phép sửa đè ô địa chỉ trên vận đơn.

Một yêu cầu tối thiểu có địa chỉ cũ và mới, người yêu cầu, căn cứ xác thực quyền yêu cầu, các kiện chịu tác động, lý do, báo giá, bên trả phí, thời điểm chấp thuận và thời điểm địa chỉ mới có hiệu lực. Chỉ đọc và lưu các chi tiết cần cho xử lý giao nhận; không gom thêm dữ liệu cá nhân không liên quan.

### 5.1. Luồng xử lý đề xuất

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu đổi địa chỉ"] --> B{"Đúng thẩm quyền, còn kiện có thể đổi và phục vụ được?"}
    B -->|Không| C["Từ chối có lý do, không xác nhận phí"]
    B -->|Có| D["Báo giá, bên trả và danh sách kiện chịu tác động"]
    D --> E{"Đã chấp thuận và yêu cầu còn hiệu lực xử lý?"}
    E -->|Chưa| F["Chờ hoặc hủy theo hạn xử lý, chưa xác nhận phí"]
    E -->|Rồi| G["Cập nhật phương án khai thác và phân tuyến"]
    G --> H["Xác nhận hiệu lực và chuyển chỉ dẫn cho đơn vị giữ kiện"]
    H --> I["Xác nhận một nghĩa vụ thu cho mỗi kiện thuộc yêu cầu"]
```

Nếu kiện đang trên đường giao, cần quy định điểm chặn an toàn về nghiệp vụ: tài xế phải nhận và xác nhận phương án mới hay phải đưa về kho trước. Không cho rằng việc lưu địa chỉ mới trên màn hình văn phòng đồng nghĩa nhân viên giao nhận đã biết phải đi đâu.

Trong ví dụ, 5.000 đồng là phí xử lý một yêu cầu đổi cùng vùng đã hoàn tất cập nhật phân tuyến. Yêu cầu bị từ chối, thiếu chấp thuận hoặc bị hủy trước khi cập nhật có hiệu lực không phát sinh khoản này. Nếu yêu cầu đã hoàn tất rồi khách yêu cầu hoàn hàng, phí đổi địa chỉ vẫn giữ vì đó là công việc riêng đã thực hiện theo thỏa thuận.

### 5.2. Không nhầm phí thay đổi với phần chênh cước

Địa chỉ mới khác vùng có thể làm thay đổi cước giao. BA phải chỉ rõ:

- Phí xử lý thay đổi là một khoản riêng hay đã nằm trong cước mới.
- Chênh cước tính trên phần dịch vụ còn thực hiện hay phải báo lại toàn bộ phương án.
- Có cần tạo vận đơn mới và quan hệ tham chiếu với vận đơn cũ không.
- Yêu cầu đang chờ chấp thuận có chặn giao đến địa chỉ cũ hay không.

Ví dụ giả định khác: phí xử lý 5.000 đồng và chênh cước được báo giá riêng 7.000 đồng thì khách nhìn thấy hai dòng với lý do riêng, tổng 12.000 đồng, trước khi chấp thuận. Không tự áp dụng mức chênh này cho tình huống cùng vùng của bài, cũng không thu cả cước cũ lẫn cước mới đầy đủ chỉ vì thay đổi một địa chỉ.

Khi hai yêu cầu liên tiếp đến gần nhau, phải kiểm tra phiên bản: yêu cầu sau cần biết yêu cầu trước đã có hiệu lực chưa. Một yêu cầu gửi lặp không thành hai dịch vụ; hai yêu cầu khác nhau cũng không mặc nhiên tạo hai phí nếu yêu cầu đầu chưa được xử lý và đã bị thay thế.

## 6. Phí chuyển hoàn: lệnh hoàn không phải bằng chứng hoàn tất

Chuyển hoàn là hành trình đưa kiện chưa giao thành công trở về người gửi hoặc điểm nhận hoàn được ủy quyền. Nó có luồng bàn giao, trách nhiệm bảo quản và bằng chứng hoàn riêng, không chỉ là đổi trạng thái vận đơn sang “hoàn”.

### 6.1. Các mốc cần phân biệt

| Mốc nghiệp vụ | Ý nghĩa đối với khoản phí trong ví dụ |
|---|---|
| Đề nghị chuyển hoàn | Chưa đủ để xác nhận phí |
| Lệnh hoàn được chấp thuận | Có thể tạo khoản dự kiến và ngăn lập lịch giao mới |
| Kiện được bàn giao vào luồng hoàn | Xác nhận đã bắt đầu thực hiện; chưa coi người gửi đã nhận |
| Bàn giao giữa các kho/đơn vị trên đường hoàn | Duy trì chuỗi trách nhiệm, không nhân thêm phí hoàn mỗi chặng |
| Người gửi hoặc điểm nhận được ủy quyền xác nhận nhận lại | Đủ mốc xác nhận phí 18.000 đồng nếu các điều kiện khác đạt |
| Thiếu kiện, hư hỏng hoặc tranh chấp lúc nhận hoàn | Chuyển ngoại lệ theo chính sách, không tự đóng ca như bình thường |

Bằng chứng hoàn cần thể hiện kiện nào được nhận lại, người hoặc đơn vị nhận có thẩm quyền, thời điểm, tình trạng và những sai lệch nếu có. Bằng chứng giao thành công cho người nhận cuối không thay thế bằng chứng nhận hoàn của người gửi.

Nếu mới hoàn về kho trung tâm, hệ thống không được hiển thị “đã hoàn cho người gửi”. Nếu người gửi từ chối nhận, cần một trạng thái ngoại lệ, trách nhiệm xử lý tiếp và quy tắc phí riêng đã thống nhất. Không tự áp dụng mức hoàn hoàn tất cho ca còn tranh chấp.

### 6.2. Hủy hoàn và giao một phần

- Lệnh hoàn hủy trước khi dịch vụ được thực hiện: hủy khoản dự kiến; không thu phí hoàn hoàn tất.
- Đang trong luồng hoàn rồi đổi ý giao tiếp: kiểm tra điểm có thể dừng, quyền phê duyệt, dịch vụ đã thực hiện và báo giá mới. Không chỉ đổi nhãn trạng thái rồi tiếp tục cộng phí tự động.
- Một phần kiện đã giao: chỉ các kiện còn lại được đưa vào lệnh hoàn. Chứng từ hoàn phải có danh sách thực tế, không lấy toàn bộ số kiện ban đầu.
- Nhiều chặng trung chuyển trên một ca hoàn: vẫn một dịch vụ hoàn theo đơn vị tính đã chọn; các lần quét bàn giao không phải những ca hoàn độc lập.

## 7. Nối bốn khoản phí với chứng từ, nhật ký và COD

### 7.1. Hồ sơ tối thiểu cho một khoản thu

| Nhóm dữ liệu | Nội dung phục vụ đối chiếu |
|---|---|
| Nhận diện | Mã khoản phí, loại phí, mã vận đơn, mã kiện và mã dịch vụ liên quan |
| Căn cứ nghiệp vụ | Đợt lưu, lần giao, yêu cầu đổi địa chỉ hoặc ca hoàn; nguồn chứng từ và nhật ký liên quan |
| Căn cứ định giá | Phiên bản biểu phí, đơn vị tính, số lượng, đơn giá, điều kiện miễn giảm |
| Thời gian | Thời điểm xảy ra nghiệp vụ, thời điểm ghi nhận dữ liệu, mốc bắt đầu/kết thúc nếu có |
| Quyền và trách nhiệm | Bên trả tiền, người chấp thuận, nguyên nhân, người duyệt ngoại lệ |
| Trạng thái tiền | Dự kiến, chờ xác minh, đã xác nhận, đã đưa vào bảng kê, đã thu hoặc đã điều chỉnh |
| Lịch sử điều chỉnh | Khoản gốc, lý do điều chỉnh, khoản tăng/giảm, người thực hiện và bằng chứng |

Nhật ký quét mã xác định dấu vết vận hành. Chứng từ và quyết định phê duyệt giải thích ý nghĩa kinh doanh của dấu vết đó. Bảng kê cước tổng hợp nghĩa vụ thu. Các nguồn phải tham chiếu được với nhau; không coi một ảnh chụp hoặc một mã quét đơn lẻ luôn đủ để chứng minh mọi khoản phí.

Trong ví dụ, phiên bản biểu phí được chốt theo thời điểm chấp thuận dịch vụ tương ứng: bắt đầu đợt giữ hàng đã được duyệt, chấp thuận lần giao lại, chấp thuận đổi địa chỉ hoặc chấp thuận lệnh hoàn. Các khoản của tình huống dưới đều dùng cùng một phiên bản. Nếu đơn giá đổi trong khi đợt lưu còn mở, vẫn giữ phiên bản đã chốt cho đợt đó; không áp giá mới hồi tố chỉ vì dữ liệu đồng bộ muộn.

### 7.2. Không trộn phí vận chuyển với tiền hàng thu hộ

COD là tiền hàng thu hộ theo chỉ dẫn; phí lưu, giao lại, đổi địa chỉ và hoàn là khoản dịch vụ. Phải có cột và trạng thái riêng, kể cả khi người thu tiền thực hiện cả hai trong một lần.

```text
Tiền hàng COD phải thu theo kết quả giao
Tiền hàng COD thực thu có bằng chứng
Chênh lệch COD cần xử lý

Phí dịch vụ phải thu theo bên trả
Phí dịch vụ thực thu có bằng chứng
Chênh lệch phí dịch vụ cần xử lý
```

Không tự lấy tiền COD của kiện đã giao để bù phí của kiện chuyển hoàn. Chỉ khi có thỏa thuận bù trừ được ủy quyền, khoản cấn trừ mới được ghi riêng, hiển thị trên bảng kê và giữ nguyên khả năng truy vết tiền hàng gốc. Không đổi số COD thực thu để làm bảng kê trông như đã cân.

Đơn giao một phần cần có chỉ dẫn phân bổ COD được phê duyệt theo kiện hoặc theo phần giao. Không chia đều theo số kiện cho thuận tiện nếu người gửi chưa cho phép.

### 7.3. Dữ liệu trùng, đến muộn và sai thứ tự

| Vấn đề | Quy tắc nghiệp vụ cần đặc tả | Tác động tới phí |
|---|---|---|
| Quét trùng | Cùng sự kiện được gửi lại giữ cùng định danh; kiểm tra thêm đối tượng và loại nghiệp vụ | Không tạo thêm đợt lưu, lần giao hoặc khoản thu |
| Mất kết nối | Giữ thời điểm phát sinh và thời điểm máy chủ nhận riêng; kiểm tra độ tin cậy của đồng hồ thiết bị | Không dùng giờ đồng bộ làm giờ xuất kho để kéo dài lưu |
| Kết quả giao đến sau lệnh hoàn | Kiểm tra thời điểm nghiệp vụ, danh sách kiện và bằng chứng; tạm chặn xung đột | Không vừa xác nhận giao thành công vừa thu hoàn cho cùng kiện mà chưa làm rõ |
| Sự kiện bàn giao cũ đến sau sự kiện mới | Giữ lịch sử, không ghi đè trạng thái hiện hành chỉ theo thứ tự nhận | Không mở lại đợt lưu đã đóng bằng một sự kiện cũ |
| Sửa nguyên nhân thất bại | Có người duyệt và lịch sử trước/sau; đánh giá lại trách nhiệm | Có thể chuyển phí từ đủ điều kiện sang miễn hoặc chờ xác minh |
| Sai lệch tiền thu | So sánh nghĩa vụ, bằng chứng thu và khoản nộp theo người thu/ca/bảng kê | Mở sai lệch; không tự sinh “phí giao lại” để bù thiếu |

Ngăn thu trùng cần dựa vào **dịch vụ gốc**, không chỉ mã bản tin. Hai bản tin khác mã vẫn có thể mô tả cùng một lần giao. Có thể quy định nhận diện nghĩa vụ thu bằng các tổ hợp sau:

- Phí lưu: loại phí + mã kiện + mã đợt lưu.
- Phí giao lại: loại phí + mã kiện + mã lần giao.
- Phí đổi địa chỉ: loại phí + mã kiện + mã yêu cầu thay đổi đã có hiệu lực.
- Phí hoàn: loại phí + mã kiện + mã ca hoàn.

Bản tính lại phải cập nhật phiên bản hoặc tạo khoản điều chỉnh của nghĩa vụ cũ, không tạo một nghĩa vụ thu độc lập chỉ vì kết quả tính thay đổi. Khi khoản đã vào bảng kê đã chốt, giữ dòng gốc và lập dòng điều chỉnh có tham chiếu. Không xóa lịch sử để khớp số mới.

## 8. Sản phẩm mẫu: giao một phần rồi chuyển hoàn

### 8.1. Dữ kiện và quyền chấp thuận

Đơn `DH-7201`, vận đơn `VD-7201` có hai kiện `K-01`, `K-02`. Người gửi là bên trả cả bốn loại phí theo bộ chính sách giả định ở mục 2. Người gửi đã cho phép giao một phần và chỉ dẫn COD: `K-01` là **250.000 đồng**, `K-02` là **350.000 đồng**. Đây là phân bổ đã được chấp thuận, không phải kết quả chia theo trọng lượng hay số kiện.

Ngày **06/06/2026**, lần giao `LG-01` giao thành công `K-01`, có bằng chứng và thu đủ 250.000 đồng. `K-02` chưa giao được vì người nhận hẹn lại. Lần giao đầu nằm trong dịch vụ ban đầu, không tính là giao lại của bài. Không có phí lỗi vận hành hoặc khoản miễn bổ sung nào trong tình huống chính.

| Thời điểm, đều là UTC+07:00 | Diễn biến của K-02 | Căn cứ dùng để tính phí |
|---|---|---|
| 06/06/2026 09:00 | Kho tiếp nhận giữ hàng sau kết quả LG-01, theo chấp thuận của người gửi | Đợt lưu `LUU-02`; bắt đầu miễn 24 giờ |
| 07/06/2026 09:00 | Hết miễn lưu | Mốc tính thời lượng có thể thu |
| 08/06/2026 10:00 | Bàn giao thực tế cho LG-02 theo lịch giao lại đã duyệt | Đóng đợt lưu; danh sách giao chỉ có K-02 |
| 08/06/2026 10:40 | LG-02 không thành công do người nhận vắng mặt; có bằng chứng theo quy trình | Một lần giao lại đủ điều kiện, không phải lỗi đơn vị vận chuyển |
| 08/06/2026 11:30 | Yêu cầu `DC-02` đổi cùng vùng đã được người gửi duyệt phí và cập nhật phân tuyến có hiệu lực | Một dịch vụ đổi địa chỉ hoàn tất |
| 09/06/2026 09:00 | Người gửi yêu cầu và được chấp thuận chuyển hoàn trước khi có lần giao tiếp theo | Ca `HOAN-02`; không phát sinh LG-03 |
| 10/06/2026 14:00 | Người gửi nhận lại K-02, chứng từ hoàn hợp lệ | Hoàn tất ca chuyển hoàn |

Sau `LG-02`, kiện được xử lý trong luồng chờ khai thác và chuyển hoàn thông thường; không có yêu cầu giữ hàng thu phí mới. Do đó không mở đợt lưu thứ hai cho khoảng này. Đây là một dữ kiện của tình huống, không phải quy tắc miễn mọi thời gian sau giao lại.

### 8.2. Kết quả tự đối chiếu

| Khoản | Phép tính | Số tiền |
|---|---|---:|
| Lưu K-02 | Sau miễn có 25 giờ, làm tròn thành 2 khối × 4.000 | 8.000 đồng |
| Giao lại K-02 | LG-02 hợp lệ, 1 × 12.000 | 12.000 đồng |
| Đổi địa chỉ K-02 | DC-02 đã có hiệu lực, 1 × 5.000 | 5.000 đồng |
| Chuyển hoàn K-02 | HOAN-02 đã bàn giao lại, 1 × 18.000 | 18.000 đồng |
| **Tổng bốn khoản phát sinh** | 8.000 + 12.000 + 5.000 + 18.000 | **43.000 đồng** |

`K-01` không chịu bốn khoản trên. Phí đổi địa chỉ không bị hủy vì yêu cầu đã được thực hiện trước khi có lệnh hoàn; `LG-03` không tồn tại nên không có phí giao lại tiếp theo. Các chặng trung chuyển hoàn không tạo thêm khoản 18.000 đồng.

Bảng kê COD cho biết đã thu **250.000 đồng** từ phần giao `K-01`; phần COD **350.000 đồng** gắn với `K-02` không còn phải thu ở người nhận sau khi ca hoàn hoàn tất, và thực thu là **0 đồng**. Đây là phần không phát sinh do không giao, không phải tiền nhân viên thu thiếu. Chỉ được kết luận phần đã giao không lệch COD nếu có đủ bằng chứng đối chiếu thực thu và nộp quỹ; giả sử tình huống có xác nhận nộp đủ 250.000 đồng. Phí 43.000 đồng là khoản người gửi phải trả riêng, không mặc định khấu trừ khỏi 250.000 đồng tiền hàng.

### 8.3. Các biến thể độc lập, không cộng dồn vào tình huống chính

| Thay đổi duy nhất so với tình huống chính | Kết quả |
|---|---|
| Bản tin kết quả LG-02 gửi ba lần | Vẫn chỉ 12.000 đồng giao lại; tổng vẫn 43.000 đồng |
| Bàn giao ra khỏi khu lưu thực tế lúc 08/06 10:00, đồng bộ lúc 08/06 18:00 | Nếu thời điểm thực tế được xác minh, vẫn 25 giờ và 8.000 đồng lưu |
| Có 10 giờ miễn do lỗi kho trong phần sau miễn lưu | Lưu còn 4.000 đồng; tổng bốn khoản còn 39.000 đồng |
| DC-02 bị hủy trước khi có hiệu lực và chưa thực hiện xử lý tính phí | Không thu đổi địa chỉ; tổng còn 38.000 đồng |
| LG-02 bị xác nhận là lỗi phân tuyến của đơn vị vận chuyển, những dữ kiện khác giữ nguyên | Không thu giao lại cho khách; tổng còn 31.000 đồng |
| Chưa có bằng chứng người gửi nhận K-02 | 18.000 đồng hoàn chưa đủ xác nhận; 25.000 đồng khoản khác đã đủ căn cứ và 18.000 đồng hoàn còn dự kiến |

Các biến thể chỉ minh họa một thay đổi tại một thời điểm. Khi nhiều dữ kiện cùng thay đổi, phải dựng lại hành trình và áp chính sách từ đầu, không lấy các mức tổng trong bảng cộng hoặc trừ tùy ý.

### 8.4. Bộ quy tắc và đầu ra bàn giao cho vận hành, đối soát

Bảng dưới là sổ nghĩa vụ thu sau khi người gửi đã nhận lại hàng ngày 10/06. Đặt tên phiên bản biểu phí giả định ở mục 2 là `BP-MH-01`; đây là mã nội bộ của ví dụ, không phải chuẩn ngành. Mọi dòng đều gắn `VD-7201`, `K-02`, bên trả **người gửi**, phiên bản `BP-MH-01`, trạng thái **đã xác nhận, chưa thu phí**. Các chứng từ nêu trong bảng là điều kiện đã có của tình huống; nếu thiếu thì không dùng trạng thái này.

| Mã dòng phí | Dịch vụ gốc và đơn vị thu | Căn cứ đối chiếu bắt buộc | Số tiền |
|---|---|---|---:|
| PH-7201-LUU | LUU-02; 2 khối 24 giờ tính phí | Chấp thuận giữ hàng; bàn giao vào 06/06 09:00 và ra 08/06 10:00; bản tính 25 giờ sau miễn | 8.000 đồng |
| PH-7201-GL | LG-02; 1 kiện trong 1 lần giao lại | Chấp thuận giao lại; danh sách chỉ K-02; kết quả vắng mặt và bằng chứng thực hiện | 12.000 đồng |
| PH-7201-DC | DC-02; 1 yêu cầu có hiệu lực cho 1 kiện | Người có quyền duyệt báo giá; địa chỉ cũ/mới; xác nhận phân tuyến có hiệu lực 08/06 11:30 | 5.000 đồng |
| PH-7201-HOAN | HOAN-02; 1 ca hoàn cho 1 kiện | Lệnh hoàn 09/06; chuỗi bàn giao; chứng từ người gửi nhận lại 10/06 14:00 | 18.000 đồng |

Tổng nghĩa vụ phí là **43.000 đồng**, nhưng phí thực thu vẫn **0 đồng theo giả định chưa thu phí**. Bảng kê COD riêng ghi K-01 phải thu 250.000, thực thu và nộp đủ 250.000; K-02 không giao nên thực thu 0 và đóng phần COD không phát sinh 350.000 khi hoàn tất hoàn. Không dùng trạng thái “đã xác nhận phí” để đánh dấu “đã thu”, không đưa 350.000 vào thiếu tiền mặt của nhân viên.

**Ba quyết định thiết kế và lý do:**

1. **Nhận diện khoản thu bằng kiện + loại phí + dịch vụ gốc.** Hai bản tin khác mã cùng mô tả LG-02 vẫn tra về PH-7201-GL. Cách này chặn thu trùng ngay cả khi thiết bị tạo lại mã bản tin sau mất kết nối.
2. **Chốt mốc thực tế đã xác minh và phiên bản chính sách.** Mốc máy chủ nhận không kéo dài LUU-02; phiên bản BP-MH-01 giữ phép tính có thể tái hiện khi đối soát. Khoảng miễn có phê duyệt được ghi riêng, không xóa dấu vết kho giữ hàng.
3. **Tách trạng thái dịch vụ, nghĩa vụ phí và tiền thực thu.** HOAN-02 có thể đang vận chuyển trong khi các phí khác đã xác nhận; COD của K-01 vẫn phải được nộp đủ. Nhờ vậy thiếu chứng từ hoàn hoặc thiếu tiền thu hộ không bị che bằng một tổng ròng.

**Quy tắc nghiệm thu dạng Given–When–Then:**

| Mã | Given: điều kiện ban đầu | When: sự kiện được xử lý | Then: đầu ra phải đạt |
|---|---|---|---|
| AC-01 | LUU-02 có mốc vào/ra và BP-MH-01 như bảng | Đóng đợt sau xác minh bàn giao | PH-7201-LUU là 2 khối, 8.000 đồng; không có phí lưu K-01 |
| AC-02 | PH-7201-GL đã có; thiết bị lưu hai bản tin cho cùng LG-02 | Đồng bộ lại cả hai bản tin | Giữ một nghĩa vụ 12.000 đồng, không tạo LG-03; giữ dấu vết tiếp nhận để giải thích xử lý trùng |
| AC-03 | Chỉ có quét hoàn về kho trung tâm, chưa có chứng từ người gửi nhận | Đề nghị chốt bảng kê bốn khoản | Chưa xác nhận 18.000 đồng hoàn; tách 25.000 đồng đủ căn cứ và 18.000 đồng dự kiến, không gọi tổng 43.000 là đã xác nhận |
| AC-04 | Dòng giao lại đã chốt bảng kê 12.000 đồng | Có quyết định hợp lệ xác minh lỗi phân tuyến | Giữ dòng gốc, tạo điều chỉnh giảm 12.000 tham chiếu PH-7201-GL; tổng phí ròng còn 31.000 đồng và COD không đổi |

AC-03 và AC-04 là các nhánh độc lập như mục 8.3, không cùng sửa vào sổ kết quả chính. Gói bàn giao hoàn chỉnh gồm bộ chính sách mục 2, nhật ký mục 8.1, bảng phí/COD trên, quy tắc nhận diện nghĩa vụ và bốn tiêu chí nghiệm thu; người thực hiện chỉ cần quyền xem các căn cứ liên quan đến nhiệm vụ của mình.

## 9. Chuyển quy tắc thành tiêu chí nghiệm thu vận hành

Tiêu chí tốt phải kiểm tra được cả **số tiền** lẫn **tính đúng đối tượng và chứng từ**. Không chỉ kiểm tra màn hình hiển thị tổng cộng.

| Ca nghiệm thu | Dữ kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| Giao một phần | VD-7201 có K-01 đã giao, chỉ K-02 tham gia LG-02 | Dòng giao lại gắn K-02 và LG-02; không tính K-01 |
| Biên miễn lưu | Đóng LUU-02 đúng 07/06 09:00 | 0 đồng lưu, vẫn giữ đầy đủ hồ sơ đợt |
| Vượt biên một phút | Đóng LUU-02 lúc 07/06 09:01 | 1 đơn vị lưu, 4.000 đồng |
| Đúng 24 giờ tính phí | Đóng lúc 08/06 09:00, không miễn thêm | 1 đơn vị, không làm tròn thành 2 |
| Quét trùng | Gửi lại cùng kết quả LG-02 hoặc cùng bàn giao kho | Không thêm lần giao, không thêm đợt lưu, không thêm khoản thu |
| Mất kết nối | Bàn giao có chứng cứ lúc 10:00, tải lên lúc 18:00 | Hiện được cả hai mốc; phí dùng mốc nghiệp vụ đã xác minh |
| Sai thứ tự | Một sự kiện vào khu lưu cũ đến sau sự kiện đóng đợt | Không mở lại đợt lưu và không đưa kiện quay về trạng thái cũ |
| Đổi địa chỉ chưa duyệt | Có yêu cầu nhưng chưa có chấp thuận báo giá | Không có phí đã xác nhận; giao nhận tuân thủ trạng thái chặn/cho phép đã định |
| Đổi địa chỉ gửi lặp | DC-02 được gửi lại sau khi đã có hiệu lực | Một dịch vụ, một nghĩa vụ thu; không thu thêm 5.000 đồng |
| Hoàn mới đến kho | Có quét về kho trung tâm nhưng chưa bàn giao người gửi | Không đánh dấu hoàn tất và chưa xác nhận 18.000 đồng |
| Xung đột giao và hoàn | Nhận bằng chứng giao thành công trước lệnh hoàn nhưng đồng bộ đến sau | Chặn xác nhận phí hoàn cho tới khi làm rõ kiện và thời điểm; giữ cả hai dấu vết |
| COD thiếu thực tế | K-01 phải thu 250.000, chứng từ thực thu 240.000 | Mở sai lệch 10.000 đồng; không hạ COD phải thu hoặc sinh phí bù |
| Điều chỉnh sau chốt | Phí giao lại 12.000 đã chốt, sau đó xác minh lỗi phân tuyến | Lập điều chỉnh giảm tham chiếu khoản gốc theo quyền duyệt, không xóa dòng cũ |

Với mỗi ca, người nghiệm thu cần mở được đường dẫn nghiệp vụ từ dòng phí về đúng chứng từ và nhật ký được phép xem. Nhân viên kho thấy phần cần để bàn giao và giải quyết thời gian lưu; nhân viên đối soát thấy căn cứ tiền và phê duyệt. Không cần trao quyền đọc toàn bộ hồ sơ khách hàng chỉ để kiểm tra một dòng phí.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Nhân phí giao lại với toàn bộ số kiện ban đầu trên vận đơn | Dùng vận đơn thay danh sách kiện thực tế của lần giao; kiện đã giao xong cũng bị thu thêm | Sai: VD có 2 kiện nên thu 24.000. Đúng: chỉ K-02 tham gia LG-02 hợp lệ nên thu 12.000; kiểm tra đơn vị biểu phí trước khi tổng hợp |
| Đếm mỗi lần quét vào kho là một ngày lưu, hoặc làm tròn riêng từng đoạn sau miễn | Quét kiểm kê bị hiểu thành dịch vụ mới; cùng một đợt bị làm tròn nhiều lần và tăng tiền không có căn cứ | Giữ mã đợt lưu xuyên suốt, trừ hợp các khoảng miễn rồi làm tròn một lần. Hai đoạn hợp lệ 10 giờ và 13 giờ trong cùng đợt chỉ là 1 khối 24 giờ, không phải 2 |
| Dùng giờ máy chủ nhận thay giờ bàn giao, hoặc chỉ chống trùng bằng mã bản tin | Mất kết nối làm tăng thời gian lưu giả; bản tin khác mã của cùng dịch vụ vẫn sinh khoản thu mới | Lưu cả hai mốc và xác minh mốc thực tế; đối chiếu kiện + dịch vụ gốc + loại phí. Bàn giao 10:00 tải lên 18:00 vẫn đóng đợt lúc 10:00 khi đủ bằng chứng |
| Có yêu cầu đổi địa chỉ là thu ngay, sửa đè địa chỉ cũ | Chưa chứng minh thẩm quyền, chấp thuận hoặc tuyến mới có hiệu lực; khách bị thu cho yêu cầu bị hủy, tài xế còn chỉ dẫn cũ | Quản lý mã yêu cầu, phiên bản, báo giá và xác nhận hiệu lực; yêu cầu chỉ mới tiếp nhận có phí xác nhận bằng 0. Giữ địa chỉ cũ trong lịch sử có phân quyền |
| Quét về kho trung tâm thì ghi đã hoàn người gửi và chốt phí hoàn | Gộp mốc trung chuyển với mốc kết thúc ca; mất dấu trách nhiệm giữ kiện và thu trước điều kiện chính sách | Giữ trạng thái đang hoàn, đơn vị đang giữ và khoản dự kiến; chỉ xác nhận 18.000 khi có chứng từ nhận hoàn hợp lệ, hoặc chuyển ngoại lệ khi tranh chấp |
| Lấy COD phần đã giao trừ mọi phí để báo “đã cân”, ghi COD của kiện đã chuyển hoàn là tiền thu thiếu | Trộn nghĩa vụ dịch vụ với tiền hàng và không xét kết quả giao một phần; che sai lệch thu/nộp, dễ quy trách nhiệm sai | Lập cột COD phải thu, thực thu, thực nộp và cột phí riêng; đóng phần COD không phát sinh theo kết quả hoàn. Chỉ cấn trừ bằng giao dịch được ủy quyền, không sửa số tiền thực thu |
| Sửa đè dòng phí đã chốt hoặc áp giá mới vì sự kiện cũ đến muộn | Không giữ phiên bản chính sách và lịch sử phê duyệt; khách, đối soát không tái hiện được khoản đã thu | Chọn phiên bản theo mốc chấp thuận đã quy định; nếu sai phí đã chốt, giữ dòng gốc và tạo tăng/giảm tham chiếu, có người duyệt và lý do. Lỗi phân tuyến sau chốt 12.000 được xử lý bằng điều chỉnh giảm 12.000 |

## Bài thực hành

Bốn bài dưới **độc lập**, dùng bộ chính sách giả định mục 2 và mốc hiển thị `UTC+07:00`. Không cộng kết quả giữa các bài; chỉ xét bốn khoản phí trong phạm vi bài học, không thêm thuế hay cước ban đầu.

### Bài 1. Tính một đợt lưu có khoảng miễn

Xét đợt lưu của `K-09`:

- Bắt đầu: **01/07/2026 08:00**; kết thúc: **03/07/2026 10:00**; cả hai có bàn giao được xác minh.
- Có một khoảng được miễn do kho, đã duyệt: **02/07/2026 12:00–15:00**.
- Một lần giao lại đã được lập lịch nhưng bị hủy trước khi thực hiện.
- Người gửi đã chấp thuận giữ hàng và là bên trả phí; không có đổi địa chỉ hoặc chuyển hoàn.

**Đầu ra:** Tính thời gian sau miễn lưu, thời gian tính phí sau loại trừ, số đơn vị và tổng phí; liệt kê ít nhất bốn căn cứ cần lưu. Nêu cách xử lý nếu bản tin kết thúc đợt đến muộn một ngày, gồm trường hợp mốc thời gian chưa đáng tin cậy.

### Bài 2. Đối chiếu quét trùng và bàn giao ngoại tuyến

Kiện `K-18` có đợt `LUU-18` được duyệt, vào khu giữ hàng **05/07/2026 08:00**, bàn giao thực tế ra khỏi khu giữ hàng **07/07/2026 09:00**, không có khoảng miễn bổ sung. Thiết bị mất kết nối, máy chủ nhận kết quả lúc **07/07/2026 20:00**. Hai bản tin `E-181`, `E-182` khác mã cùng mô tả đúng một bàn giao ra đã xác minh. Lần giao lại `LG-18` đã duyệt, chỉ có K-18, thực hiện đúng điểm nhưng người nhận vắng mặt, đủ bằng chứng và không do lỗi nhà vận chuyển. Kết quả LG-18 được tải lại ba lần. Người gửi trả phí; không có đổi địa chỉ, hoàn hoặc đợt lưu mới.

**Đầu ra:** Lập danh sách nghĩa vụ phí duy nhất kèm tổ hợp nhận diện, số đơn vị và số tiền; tính tổng. Viết hai tiêu chí Given–When–Then kiểm tra chống thu trùng và dùng đúng mốc khi mất kết nối; nêu trạng thái đợt lưu khi một bản tin mở đợt cũ đến sau các bản tin đóng đợt.

### Bài 3. Tách phí với hai tầng sai lệch COD

Vận đơn `VD-8300` có `K-A`, `K-B`. Người gửi cho phép giao một phần và phân bổ COD: K-A **300.000 đồng**, K-B **500.000 đồng**. K-A giao thành công; bằng chứng thu hợp lệ ghi **290.000 đồng**, chứng từ nộp tiền ghi **280.000 đồng**; không có khoản miễn, giảm hay cấn trừ nào được phê duyệt. K-B có một lần giao lại hợp lệ, sau đó hoàn tất hoàn về người gửi với đủ chứng từ; không thu tiền hàng ở K-B. Người gửi chịu phí giao lại và hoàn. Không phát sinh phí lưu hoặc đổi địa chỉ; chưa thu phí dịch vụ.

**Đầu ra:** Lập bảng COD theo kiện, phân biệt phải thu theo kết quả giao, thực thu, thực nộp và phần không phát sinh. Tính riêng sai lệch phải thu so với thực thu, thực thu so với thực nộp và tổng khoảng chưa được giải trình của phần đã giao; tính tổng phí dịch vụ. Đề xuất cách mở hồ sơ đối soát mà không tự sửa COD, không tự quy kết nguyên nhân hay cấn trừ.

### Bài 4. Thiết kế chốt phí khi yêu cầu bị thay thế và hoàn chưa xong

Kiện `K-40` có yêu cầu đổi cùng vùng `DC-40A`, được tiếp nhận rồi hủy hợp lệ trước khi phân tuyến có hiệu lực, chưa thực hiện xử lý tính phí. Yêu cầu khác `DC-40B` được người gửi có thẩm quyền duyệt báo giá 5.000 đồng và phân tuyến có hiệu lực. Sau đó người gửi duyệt ca hoàn `HOAN-40`; hiện chỉ có bằng chứng kiện về kho trung tâm, chưa có chứng từ người gửi nhận lại. Một bản tin **tiếp nhận DC-40A cũ** đến muộn sau khi DC-40B có hiệu lực. Không có phí lưu hoặc giao lại; người gửi trả phí, chưa thanh toán. Phiên bản chính sách đã chốt là bộ giả định mục 2.

**Đầu ra:** Viết bảng quyết định cho DC-40A, DC-40B, bản tin cũ và HOAN-40, chỉ rõ trạng thái, số tiền đã xác nhận, số tiền dự kiến và căn cứ chặn/chốt. Tính hai nhóm tiền tại thời điểm hiện tại và sau khi có chứng từ người gửi nhận hoàn hợp lệ. Viết ba tiêu chí nghiệm thu kiểm tra hủy trước hiệu lực, sự kiện đến sai thứ tự và mốc hoàn tất hoàn, kèm quyền xem/phê duyệt tối thiểu.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.** Miễn 24 giờ đầu đến 02/07 08:00. Từ mốc đó đến 03/07 10:00 là **26 giờ**, trừ 3 giờ miễn được **23 giờ**. Làm tròn một lần thành **1 khối**, phí lưu **4.000 đồng**. Lần giao chỉ mới lên lịch rồi hủy nên không có phí giao lại; tổng bốn khoản là **4.000 đồng**. Cần hồ sơ mở/đóng đợt, căn cứ và duyệt khoảng miễn, phiên bản biểu phí, bên trả phí và lịch sử hủy lịch. Nếu mốc kết thúc thực tế đáng tin cậy, đồng bộ muộn không làm tăng phí vì thời điểm nhận dữ liệu không phải thời điểm giữ hàng kết thúc; nếu mốc chưa được xác minh, đưa vào ngoại lệ thay vì tự thu thêm.

**Bài 2.** Mốc hết miễn là 06/07 08:00; đến 07/07 09:00 có **25 giờ** tính phí, bằng **2 khối**, phí **8.000 đồng**. Có đúng hai nghĩa vụ: `lưu + K-18 + LUU-18` là 8.000 và `giao lại + K-18 + LG-18` là **12.000 đồng**; tổng **20.000 đồng**. Không tạo nghĩa vụ theo E-181/E-182 hoặc theo số lần tải kết quả vì chúng không chứng minh các dịch vụ độc lập.

- Given nghĩa vụ LG-18 đã tồn tại; When nhận ba lần cùng kết quả; Then vẫn một lần giao và một khoản 12.000, giữ dấu vết bản tin gửi lặp.
- Given bàn giao 09:00 đã xác minh, nhận dữ liệu 20:00; When đóng LUU-18; Then dùng 09:00, phí 8.000 và hiển thị được cả hai mốc. Bản tin mở cũ đến sau không mở lại đợt đã đóng; giữ lịch sử, đối chiếu dịch vụ và chuyển xác minh nếu nó mâu thuẫn với hồ sơ đã chốt.

**Bài 3.** Bảng đối chiếu tại lúc hoàn K-B đã hoàn tất:

| Kiện | COD phải thu theo kết quả giao | Thực thu | Thực nộp | COD phân bổ không phát sinh do hoàn |
|---|---:|---:|---:|---:|
| K-A | 300.000 | 290.000 | 280.000 | 0 |
| K-B | 0 | 0 | 0 | 500.000 |

K-A lệch **10.000 đồng** giữa phải thu và thực thu, **10.000 đồng** giữa thực thu và thực nộp; tổng khoảng từ phải thu đến thực nộp là **20.000 đồng**. Không cộng thêm 20.000 vào hai khoản 10.000, vì đó là số tổng hợp của cùng hai tầng chênh lệch. K-B không phải ca thiếu 500.000 tiền mặt: nghĩa vụ COD không phát sinh sau hoàn, có chứng từ đóng phần này. Phí người gửi phải trả riêng là **12.000 + 18.000 = 30.000 đồng**, chưa thu. Mở hồ sơ sai lệch gắn VD-8300, K-A, lần giao, người thu/ca thu, bằng chứng thu và chứng từ nộp; xác minh cả thiếu thu lẫn thiếu nộp, chưa kết luận nguyên nhân hay trách nhiệm khi chưa đủ căn cứ. Không sửa số gốc hoặc tự trừ 30.000 vào COD.

**Bài 4.** Bảng quyết định tối thiểu:

| Đối tượng hoặc sự kiện | Trạng thái và căn cứ | Phí xác nhận | Phí dự kiến |
|---|---|---:|---:|
| DC-40A | Đã hủy trước hiệu lực, có lịch sử hủy; không có dịch vụ tính phí | 0 | 0 |
| DC-40B | Đã có hiệu lực, đủ duyệt giá và xác nhận tuyến | 5.000 | 0 |
| Bản tin tiếp nhận DC-40A đến muộn | Chỉ bổ sung lịch sử theo thời điểm nghiệp vụ; không khôi phục yêu cầu hoặc địa chỉ cũ | Không thêm | Không thêm |
| HOAN-40 hiện tại | Đang hoàn; kho trung tâm còn giữ kiện, thiếu chứng từ nhận của người gửi | 0 | 18.000 |
| HOAN-40 sau khi nhận hoàn hợp lệ | Hoàn tất, đối chiếu đúng kiện và bên nhận được phép | 18.000 | 0 |

Hiện tại **5.000 đồng đã xác nhận**, **18.000 đồng dự kiến**, không gọi 23.000 là khoản đã xác nhận. Sau khi đủ nhận hoàn: **23.000 đồng đã xác nhận**, dự kiến 0; chưa thanh toán nên không đánh dấu đã thu. Ba tiêu chí có thể viết: (1) Given DC-40A đã hủy trước hiệu lực; When tính phí đổi; Then không có dòng thu cho DC-40A. (2) Given DC-40B có hiệu lực và DC-40A đã hủy; When nhận bản tin tiếp nhận cũ; Then không đổi địa chỉ hiện hành, không thu thêm và không mất lịch sử. (3) Given HOAN-40 mới về kho; When chốt phí; Then chặn xác nhận 18.000 cho tới khi có chứng từ người gửi nhận đúng kiện. Kho xem chỉ dẫn và bàn giao cần thiết; đối soát xem căn cứ tiền/chứng từ liên quan; chỉ người được phân quyền mới duyệt giá, hủy hoặc xử lý ngoại lệ. Mỗi vai trò không mặc nhiên được đọc toàn bộ hồ sơ khách hàng.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao một dòng phí đã xác nhận vẫn có thể là khoản chưa thu? Phải đối chiếu thêm nguồn nào trước khi báo đã thanh toán?
2. Một lần giao lại thất bại có luôn được miễn phí không? Yếu tố nào phân biệt nó với lịch giao bị hủy trước khi thực hiện?
3. Hai khoảng miễn 12:00–15:00 và 14:00–17:00 cùng ngày, đều sau mốc hết miễn 24 giờ, phải trừ tổng bao nhiêu giờ? Vì sao không cộng riêng từng khoảng?
4. Hai bản tin khác mã mô tả một lần giao có đủ căn cứ tạo hai nghĩa vụ phí không? Cần đối chiếu tổ hợp nào?
5. Vì sao ảnh kiện về kho trung tâm không thay được chứng từ người gửi nhận hoàn? Trạng thái nào cần giữ khi thiếu chứng từ cuối?
6. Vì sao COD phân bổ cho kiện đã hoàn không tự thành thiếu tiền của người giao? Nếu phần đã giao thực thu thấp hơn nghĩa vụ thì phải xử lý ra sao?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 sau khi tự trả lời</summary>

1. **Xác nhận nghĩa vụ không phải xác nhận dòng tiền.** Cần bằng chứng thu, phân bổ tiền vào đúng khoản và đối chiếu nộp/ghi nhận thanh toán theo kênh được phép; việc chốt bảng kê chỉ xác nhận số phải trả.
2. **Không luôn miễn.** Theo chính sách ví dụ, lần bổ sung thực sự thực hiện, được chấp thuận, đủ bằng chứng và không do lỗi nhà vận chuyển vẫn thu 12.000 dù thất bại. Lịch bị hủy trước thực hiện không tạo dịch vụ nên không thu.
3. **Trừ 5 giờ**, là hợp khoảng 12:00–17:00; khoảng 14:00–15:00 không được miễn hai lần. Việc trừ hợp khoảng chỉ áp dụng phần giao với thời gian sau mốc miễn, giữ nguyên quy tắc mốc miễn cố định của ví dụ.
4. **Không.** Mã bản tin chỉ giúp nhận diện lần gửi dữ liệu; phải đối chiếu `loại phí + mã kiện + mã lần giao` cùng căn cứ thực hiện. Một dịch vụ được báo hai lần vẫn một nghĩa vụ.
5. **Kho trung tâm mới là bên giữ trung gian**, chưa chứng minh người gửi đã nhận. Giữ ca đang hoàn và phí dự kiến/chờ xác minh; nếu có tranh chấp thì mở ngoại lệ, không ghi hoàn tất để chốt 18.000 đồng.
6. **Phải xét kết quả giao và chỉ dẫn COD theo kiện.** Kiện không giao đã hoàn tất hoàn có phần COD không phát sinh, cần chứng từ đóng phần này thay vì gán tiền thu thiếu. Với phần đã giao thực thu thấp hơn phải thu, mở sai lệch có chứng từ, xác minh và giữ riêng phí dịch vụ; không tự hạ nghĩa vụ hoặc sinh phí bù.

</details>

## Checklist nghiệm thu

- [ ] Mỗi khoản chỉ rõ loại phí, kiện/vận đơn, dịch vụ gốc và đơn vị tính; thử vận đơn nhiều kiện nhưng chỉ một kiện phát sinh.
- [ ] Biểu phí có phiên bản, mốc chọn phiên bản, bên trả và chứng cứ chấp thuận; dữ liệu đến muộn không tự đổi giá hồi tố.
- [ ] Đợt lưu có mốc bàn giao vào/ra đã xác minh, múi giờ và hồ sơ giữ hàng; không dùng quét kiểm kê để mở đợt mới.
- [ ] Phép tính lưu qua được các biên 0 giờ, 1 phút, đúng 24 giờ sau miễn; hợp nhất khoảng miễn và làm tròn một lần cho đợt.
- [ ] Phí giao lại chỉ bám lần đã thực hiện, đúng danh sách kiện và trách nhiệm; lịch hủy, lỗi phân tuyến và quét lặp không thu thêm.
- [ ] Phí đổi địa chỉ chỉ xác nhận khi đúng thẩm quyền, đã duyệt giá và có hiệu lực phân tuyến; giữ lịch sử yêu cầu bị thay thế/hủy.
- [ ] Chuyển hoàn giữ được chuỗi bàn giao; quét về kho không thay chứng từ người gửi nhận và không chốt phí hoàn sớm.
- [ ] Gửi lặp cùng mã hoặc khác mã cho cùng dịch vụ không tăng phí; bản tin cũ không lùi trạng thái và sự kiện mâu thuẫn được chặn để xác minh.
- [ ] Mất kết nối vẫn thấy cả giờ phát sinh và giờ nhận dữ liệu; không dùng giờ đồng bộ kéo dài lưu nếu mốc thực tế đã được xác minh.
- [ ] COD có chỉ dẫn phân bổ khi giao một phần; đối chiếu riêng phải thu, thực thu, thực nộp và phần không phát sinh, không bù phí khi chưa được ủy quyền.
- [ ] Khoản phí dự kiến, đã xác nhận, đã vào bảng kê và đã thu được phân biệt; điều chỉnh sau chốt tham chiếu dòng gốc và có quyền duyệt.
- [ ] Từ từng dòng phí mở được căn cứ được phép xem; quyền kho, giao nhận và đối soát giới hạn đúng phần việc, không công khai dữ liệu khách hàng không cần thiết.

## Kết luận

Một khoản phí logistics có thể nghiệm thu khi trả lời rõ được: **kiện nào, dịch vụ nào, bằng chứng nào, cách tính nào, ai chịu và đã thu hay chưa**. Phí lưu bám thời lượng đủ điều kiện; giao lại bám lần thực hiện có căn cứ; đổi địa chỉ bám yêu cầu đã được chấp thuận và có hiệu lực; chuyển hoàn bám hành trình và bằng chứng nhận hoàn. Dữ liệu quét mã là nền để nối các mốc đó, không phải lý do tự động cộng tiền. Giữ riêng trạng thái hàng, trạng thái dịch vụ, khoản phí và COD giúp vận hành xử lý ngoại lệ mà không mất dấu trách nhiệm hoặc thu trùng khách hàng.

## Tài liệu tham khảo

Các nguồn dưới dùng để đối chiếu cách mô tả chỉ dẫn vận chuyển, khoản tiền và sự kiện bàn giao. Chúng **không ấn định** các mức 4.000/12.000/5.000/18.000 đồng, quyền thu hoặc điều kiện miễn của doanh nghiệp giả định trong bài; chính sách thực tế phải được chốt theo thỏa thuận áp dụng.

1. [UNECE, UN/EDIFACT IFTMIN, Release D.01C: Instruction message](https://service.unece.org/trade/untdid/d01c/trmd/iftmin_c.htm) — Tra mô tả chỉ dẫn vận chuyển, bên liên quan, `CPI` về chỉ dẫn thanh toán phí và `TCC` về tính cước/phí; dùng để rà thông tin bên trả và căn cứ dịch vụ khi đổi địa chỉ hoặc hoàn.
2. [UNECE, UN/EDIFACT INVOIC, Release D.24A: Invoice message](https://service.unece.org/trade/untdid/d24a/trmd/invoic_c.htm) — Tra cấu trúc khoản tăng/giảm `ALC`, số tiền `MOA` và tham chiếu `RFF` để phân biệt dòng phí, điều chỉnh và tổng tiền trong chứng từ đối soát; không thay cho quy định hóa đơn tại nơi áp dụng.
3. [GS1, EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/2.0.1/) — Tra `eventTime`, `recordTime`, nhận diện đối tượng và bối cảnh sự kiện; hỗ trợ tách giờ bàn giao thực tế khỏi giờ lưu dữ liệu khi xác minh thời gian lưu, lần giao và hành trình hoàn.
