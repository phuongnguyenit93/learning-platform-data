# Sửa địa chỉ hoặc số điện thoại sau lần giao đầu tiên

> **Trọng tâm bài học:** Phân tích yêu cầu sửa địa chỉ hoặc số liên hệ cho phần hàng còn phải giao sau lần giao đầu tiên, từ xác minh thẩm quyền đến xác nhận người thực hiện đã nhận thông tin mới. **Nguyên tắc cốt lõi:** Không viết lại lịch sử lần giao, không chuyển trách nhiệm giữ hàng bằng thao tác sửa dữ liệu và không thay nghĩa vụ COD nếu chưa có quyết định riêng hợp lệ.

## Mục tiêu học tập

- Phân biệt phạm vi thay đổi của đơn hàng, vận đơn, kiện hàng và từng lần giao để không sửa lan sang phần hàng đã hoàn tất.
- Thiết kế điều kiện tiếp nhận, xác minh, duyệt và áp dụng phiên bản địa chỉ/số liên hệ mới cho nhiệm vụ còn mở.
- Kiểm chứng chuỗi bàn giao và xác nhận nhận thông tin trước khi cho phép giao lại hoặc chuyển tuyến.
- Xử lý quét trùng, sự kiện đến muộn, thiết bị ngoại tuyến và hai yêu cầu cạnh tranh mà không làm sai lịch sử giao nhận.
- Tính nghĩa vụ thu hộ còn lại khi giao một phần và xác định chênh lệch từ bằng chứng thu tiền, bảng kê COD và chứng từ nộp tiền.

Sau lần giao đầu tiên không thành công, một yêu cầu như “đổi giúp số điện thoại” hoặc “giao sang địa chỉ này” không chỉ là chỉnh hai trường dữ liệu. Nó có thể làm thay đổi tuyến giao, đơn vị đang chịu trách nhiệm, thời điểm hẹn lại và cách xác nhận người nhận. Nếu chỉ sửa thông tin trên màn hình đơn hàng, nhân viên giao nhận có thể tiếp tục dùng danh sách cũ trong khi tổng đài tin rằng yêu cầu đã được thực hiện.

Bài học này phân tích cách tiếp nhận, kiểm soát và triển khai thay đổi trong nghiệp vụ logistics. Trọng tâm là giữ được lịch sử lần giao đã xảy ra, đưa thông tin đúng tới người thực hiện lần giao tiếp theo và không làm sai trách nhiệm bàn giao, bằng chứng giao hàng hoặc tiền thu hộ. Các mã, địa chỉ, thời gian và số tiền dưới đây đều là dữ liệu minh họa cho hàng hóa thông thường; chúng không đại diện cho chính sách của một doanh nghiệp cụ thể.

## 1. Phân biệt đối tượng được sửa và đối tượng không được viết lại

| Đối tượng | Vai trò trong nghiệp vụ | Tác động khi sửa thông tin giao |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán, có thể được thực hiện qua nhiều chuyến hoặc nhiều vận đơn | Không mặc nhiên đồng bộ thay đổi vào mọi chuyến hàng của cùng đơn |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét mã, vận chuyển và bàn giao | Cần xác định kiện nào còn phải giao và đang ở đâu |
| Vận đơn | Hồ sơ dịch vụ vận chuyển, liên kết người gửi, người nhận, hành trình, các kiện và nghĩa vụ thu hộ | Lưu thông tin giao có hiệu lực, phiên bản và phạm vi thay đổi |
| Lần giao | Một lần thực hiện giao cụ thể của một hoặc nhiều kiện | Giữ địa chỉ, số liên hệ, kết quả và bằng chứng đúng với thời điểm thực hiện |
| Yêu cầu thay đổi | Hồ sơ đề nghị sửa thông tin sau khi phát sinh vận chuyển | Lưu người yêu cầu, căn cứ xác minh, thông tin cũ/mới, quyết định và việc triển khai |

Ví dụ, đơn `DH-310` có hai vận đơn thì sửa `VD-310A` không đương nhiên sửa `VD-310B`. Một vận đơn có ba kiện thì phạm vi yêu cầu phải cho biết sửa cho ba kiện còn lại hay chỉ một kiện chưa giao. Không thay thông tin giao của kiện đã hoàn tất để làm cho dữ liệu “đồng nhất”.

Cần tách hai cách nhìn:

- **Thông tin hiện hành:** dùng để lập kế hoạch cho phần việc còn lại.
- **Thông tin tại thời điểm thực hiện:** dùng để giải thích người giao đã đi đâu, gọi số nào và vì sao lần giao thất bại.

Thay số điện thoại hiện hành từ phiên bản 1 sang phiên bản 2 không được làm nhật ký cuộc gọi của lần giao 1 hiển thị như thể nhân viên đã gọi số mới. Tương tự, địa chỉ trên bằng chứng của một lần giao đã kết thúc không bị thay bằng địa chỉ được sửa sau đó.

## 2. Phân loại đúng yêu cầu trước khi quyết định

Không phải mọi nội dung khách cung cấp đều có cùng tác động vận hành.

| Dạng thay đổi | Ví dụ minh họa | Điều cần xác định |
|---|---|---|
| Chuẩn hóa cách ghi | Bổ sung dấu, chuẩn hóa cách viết đường mà không đổi điểm đến | Có thực sự cùng một điểm giao hay chỉ giống tên? |
| Bổ sung chỉ dẫn | Thêm số tầng hoặc lối vào của đúng điểm giao | Chỉ dẫn có đủ để giao và có ảnh hưởng điều kiện tiếp cận không? |
| Đổi số liên hệ | Thay số không còn sử dụng | Ai có quyền xác nhận số mới; cơ chế liên hệ/xác thực sẽ chuyển thế nào? |
| Đổi điểm giao trong cùng vùng | Chuyển sang một địa chỉ khác vẫn do cùng chi nhánh phục vụ | Có phải đổi tuyến, tài xế, thời gian hẹn hoặc phí không? |
| Đổi sang vùng phục vụ khác | Chuyển sang địa bàn do chi nhánh khác phụ trách | Có được phép chuyển hướng, cần bàn giao vật lý và chứng từ nào? |
| Đổi người nhận hoặc nội dung nghĩa vụ | Nhờ người khác nhận, yêu cầu bỏ thu hộ | Không được xử lý như một lần sửa địa chỉ/số điện thoại thông thường |

Một thay đổi có thể thuộc nhiều dòng. Bổ sung số nhà có thể khiến hệ thống xác định lại vùng phục vụ; vì vậy không được mặc định “bổ sung” luôn là thay đổi không ảnh hưởng tuyến.

Đặc biệt, đổi số liên hệ không tự động đồng nghĩa với đổi người nhận có quyền nhận hàng. Nếu quy trình sử dụng mã xác nhận hoặc chữ ký, cần xác định lại kênh nhận mã và người được phép xác nhận theo chính sách đã được phê duyệt. Không lấy việc “gọi được số mới” làm bằng chứng duy nhất rằng yêu cầu đổi số là hợp lệ.

## 3. Điều kiện tiếp nhận, thẩm quyền và điểm dừng

### 3.1. Tối thiểu phải biết điều gì?

Một yêu cầu cần xác định được:

1. Vận đơn và danh sách kiện chịu tác động.
2. Lần giao đầu tiên cùng kết quả đã được xác nhận, hoặc tình trạng kết quả đang chờ đồng bộ.
3. Ai đang giữ hàng: nhân viên giao, kho phát, đơn vị trung chuyển hay bộ phận hoàn.
4. Thông tin hiện hành, thông tin đề nghị và lý do sửa.
5. Nguồn yêu cầu, người yêu cầu và căn cứ kiểm tra quyền yêu cầu.
6. Tuyến/đơn vị phục vụ địa chỉ mới và điều kiện triển khai còn đáp ứng được hay không.
7. Cam kết hẹn lại, nghĩa vụ thu hộ và chi phí có bị tác động không.

Không bắt người dùng nhập lại toàn bộ thông tin đã có. Tuy nhiên, màn hình cần hiển thị đủ mã kiện và trạng thái để tránh chọn nhầm phần hàng đã giao hoặc đã hoàn.

### 3.2. Tách người tiếp nhận, người xác nhận và người thực hiện

Doanh nghiệp cần quy định rõ chủ thể nào được yêu cầu và duyệt từng loại sửa. Một thiết kế minh họa có thể là:

| Vai trò | Trách nhiệm |
|---|---|
| Nhân viên tiếp nhận | Ghi nhận yêu cầu, đối chiếu vận đơn, kiểm tra đủ dữ liệu; không tự hứa thay đổi đã có hiệu lực |
| Người có thẩm quyền phía gửi hàng | Xác nhận yêu cầu khi chính sách yêu cầu, nhất là đổi điểm giao hoặc người nhận |
| Điều phối giao nhận | Kiểm tra khả năng phục vụ, lịch hẹn, tuyến và đơn vị thực hiện |
| Đơn vị đang giữ hàng | Xác nhận có thể dừng giao cũ, tiếp tục giữ hoặc bàn giao hàng theo kế hoạch mới |
| Nhân viên được giao nhiệm vụ mới | Nhận thông tin đã duyệt, xác nhận phiên bản sử dụng trước khi đi giao |

Đây là ví dụ phân công, không phải khẳng định mọi doanh nghiệp đều cần cùng số cấp duyệt. BA phải làm rõ ai chịu trách nhiệm cho quyết định và ai chịu trách nhiệm cho hàng tại từng thời điểm.

### 3.3. Khi nào phải chờ hoặc từ chối?

- **Chờ xác minh:** nguồn yêu cầu chưa đủ căn cứ, có hai yêu cầu mâu thuẫn hoặc chưa rõ phạm vi kiện.
- **Chờ làm rõ hiện trạng:** thiết bị chưa đồng bộ kết quả lần giao, chưa xác định hàng còn trên xe hay đã nhập lại kho.
- **Chờ chấp thuận điều kiện mới:** địa chỉ mới phát sinh phí hoặc thời gian mà bên có trách nhiệm chưa đồng ý.
- **Không thuộc luồng sửa thông thường:** hàng đã giao thành công, đã hoàn xong hoặc không còn thuộc quyền kiểm soát của đơn vị vận chuyển.
- **Không thể phục vụ:** địa chỉ mới ngoài phạm vi được phép và không có phương án chuyển hướng hợp lệ.

Chờ xác minh không có nghĩa là hàng biến mất khỏi kế hoạch. Cần chỉ định nơi giữ, người chịu trách nhiệm, hạn xử lý và điều kiện dừng hoặc tiếp tục tuyến hiện tại. Không để một yêu cầu treo khiến hệ thống tự động phát hàng theo địa chỉ cũ mà không ai biết.

## 4. Luồng xử lý từ yêu cầu đến lần giao kế tiếp

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu và phạm vi kiện"] --> B{"Đủ quyền yêu cầu và rõ hiện trạng?"}
    B -->|Chưa đủ| C["Chờ xác minh; chỉ định nơi giữ và hạn xử lý"]
    C --> B
    B -->|Đủ| D["Đánh giá tuyến, lịch hẹn và nghĩa vụ tiền"]
    D --> E{"Được phép phục vụ và đủ điều kiện duyệt?"}
    E -->|Không| F["Ghi từ chối; xác định kế hoạch còn hợp lệ"]
    E -->|Có| G["Duyệt phiên bản mới; quy định dừng nhiệm vụ cũ"]
    G --> H{"Đã nhận thông tin và đủ bằng chứng bàn giao?"}
    H -->|Chưa| I["Giữ triển khai; không báo đã áp dụng đầy đủ"]
    I --> H
    H -->|Rồi| J["Xác nhận áp dụng; thực hiện nhiệm vụ mới"]
    J --> K["Ghi kết quả lần giao và bằng chứng theo phiên bản"]
    K --> L["Đối soát COD; mở chênh lệch nếu có"]
```

Sơ đồ thể hiện các cổng quyết định nghiệp vụ, không thay thế sự kiện vật lý: nếu giữ nguyên người giao thì chỉ cần chuỗi giữ hàng hiện hữu và xác nhận nhận nhiệm vụ mới; chỉ yêu cầu chứng từ nhập/xuất kho khi thực tế có bàn giao qua kho. Việc xác nhận đã áp dụng yêu cầu sửa ở bước J không đồng nghĩa kết quả giao tại bước K đã thành công.

### Bước 1: Ghi nhận, không sửa đè ngay

Tạo mã yêu cầu riêng, lưu thông tin được đề nghị và phiên bản vận đơn mà người tiếp nhận đang xem. Địa chỉ mới cần đủ các thành phần để xác định điểm giao; số điện thoại được kiểm tra định dạng và chuẩn hóa nhưng vẫn giữ dấu vết giá trị gốc theo quy định nội bộ.

Thông báo tiếp nhận phải phân biệt “đã nhận yêu cầu” với “đã áp dụng”. Nếu chưa xác minh, không gửi nội dung khiến bên yêu cầu hiểu rằng nhân viên giao đã được đổi tuyến.

### Bước 2: Đối chiếu lần giao và quyền giữ hàng

Xem kết quả lần giao đầu tiên, nhật ký quét mã, phản hồi liên hệ và bằng chứng liên quan. Nếu có mâu thuẫn, ví dụ tổng đài nhận báo thất bại nhưng kiện vừa được ghi giao thành công, tạm chặn áp dụng và xác minh trước.

Kiện đang trong túi/tải giao chưa kết thúc không thể được coi là đã ở kho chỉ vì tài xế báo “sẽ mang về”. Việc nhập lại kho hoặc bàn giao sang người khác phải có sự kiện bàn giao tương ứng.

### Bước 3: Đánh giá khả năng phục vụ địa chỉ mới

Điều phối xác định địa chỉ mới thuộc tuyến nào, còn khả năng hẹn giao trong khung đã cam kết hay không, có cần chuyển chi nhánh hay không. Nếu đổi số điện thoại mà không đổi điểm giao, vẫn cần cập nhật các kênh liên hệ cho lần giao sau, nhưng không phát sinh luồng trung chuyển chỉ vì số điện thoại thay đổi.

Nếu có phí thay đổi được áp dụng theo hợp đồng, ghi riêng mức phí, bên trả và căn cứ chấp thuận. Phí chuyển hướng không tự động được cộng vào số tiền COD mà nhân viên phải thu của người nhận.

### Bước 4: Phê duyệt và tạo phiên bản hiệu lực

Một quyết định được duyệt phải chỉ rõ:

- Vận đơn/kiện áp dụng và các trường được sửa.
- Phiên bản thông tin cũ và phiên bản mới.
- Thời điểm có hiệu lực, điều kiện dừng lệnh cũ và phạm vi nhiệm vụ bị thay thế.
- Người duyệt, căn cứ duyệt và kế hoạch giao mới hoặc nơi chờ xử lý.

Nếu một yêu cầu khác đã thay đổi vận đơn trong lúc chờ duyệt, phải so sánh lại với phiên bản hiện tại. Không áp dụng một bản duyệt dựa trên dữ liệu cũ bằng cách ghi đè yêu cầu mới hơn.

### Bước 5: Đưa thay đổi đến nơi thực hiện

Cập nhật dữ liệu trung tâm chưa đủ. Cần thu hồi/thay thế nhiệm vụ giao cũ khi cần, phát hành nhiệm vụ mới và nhận xác nhận của người/đơn vị thực hiện. Các nguồn vận hành liên quan gồm:

- Danh sách giao trên thiết bị cầm tay.
- Bảng phân tuyến và lịch hẹn của điều phối.
- Bảng kê giao nhận giữa kho, tài xế và chi nhánh.
- Thông tin liên hệ phục vụ cuộc gọi hoặc thông báo giao hàng.
- Nhãn hoặc giấy giao hàng đang được sử dụng tại điểm thao tác.

Nếu nhãn cũ không thể thay ngay, cần chỉ dẫn vận hành rõ ràng để nhân viên tra cứu thông tin đã duyệt theo mã kiện. Không tự cấp mã kiện mới chỉ vì sửa địa chỉ, vì điều đó có thể làm đứt lịch sử quét và tạo hai hồ sơ cho cùng một kiện vật lý.

### Bước 6: Giao lại và đóng yêu cầu

Lần giao tiếp theo dùng bản thông tin có hiệu lực cho nhiệm vụ đó, có mã lần giao mới khi thực sự bắt đầu một lần giao mới theo định nghĩa nghiệp vụ. Đóng yêu cầu sửa khi đã có bằng chứng áp dụng và các bên thực hiện đã nhận được nội dung cần thiết; không nhất thiết chờ giao thành công mới coi việc sửa dữ liệu đã hoàn tất.

Đồng thời, không dùng trạng thái “yêu cầu đã hoàn tất” để suy ra “kiện đã giao”. Hai kết quả này độc lập. Nếu giao lại vẫn thất bại, lưu nguyên nhân và bằng chứng của lần mới, không sửa kết quả lần đầu.

## 5. Trạng thái cần đi theo nhiều trục

Một trường trạng thái duy nhất thường không thể diễn tả đủ tình huống “giao lần đầu thất bại, yêu cầu đổi địa chỉ đã duyệt, hàng đang chờ chuyển kho”. Có thể tách như sau:

| Trục theo dõi | Ví dụ giá trị | Ý nghĩa |
|---|---|---|
| Kết quả lần giao | Đang thực hiện, thành công, thất bại, chưa xác định | Kết quả của một hoạt động giao cụ thể |
| Tiến trình yêu cầu sửa | Tiếp nhận, chờ xác minh, chờ duyệt, đã duyệt, đang triển khai, đã áp dụng, từ chối, hủy | Mức hoàn thành việc thay đổi thông tin |
| Tình trạng kiện | Đang đi giao, chờ xử lý, tại kho phát, đang chuyển hướng, chờ giao lại, đã giao, đã hoàn | Hiện trạng phục vụ của kiện |
| Quyền giữ hàng | Người/đơn vị giữ, thời điểm nhận, căn cứ bàn giao | Ai đang chịu trách nhiệm vật lý |
| Nghĩa vụ thu hộ | Phải thu, đã ghi nhận thu, đã đối soát, còn lệch | Tiền phải thu và tiền thực tế, không suy từ thao tác sửa địa chỉ |

Một số quy tắc chuyển trạng thái quan trọng:

- Tiếp nhận yêu cầu không đưa kiện từ “giao thất bại” về “mới tạo”.
- Duyệt địa chỉ mới không tự tạo sự kiện “đã nhập kho” hoặc “đã chuyển chi nhánh”.
- Chỉ có thể xác nhận thay đổi người giữ hàng bằng bàn giao hợp lệ, không bằng việc đổi tuyến trên màn hình.
- Yêu cầu bị từ chối không xóa lần giao thất bại và không tự mở thêm lần giao.
- Tạo kế hoạch giao lại chưa làm tăng số lần giao đã thực hiện. Hủy nhiệm vụ trước khi có hoạt động giao thực tế cũng không được đếm như một lần giao thất bại nếu định nghĩa nghiệp vụ không cho phép.

BA cần thống nhất mốc nào được tính là bắt đầu một lần giao: xuất tuyến, bắt đầu xử lý tại điểm giao hay một điều kiện vận hành khác. Tiêu chí phải được mô tả để đo được, tránh tăng/giảm số lần giao chỉ nhờ thao tác đổi thông tin.

## 6. Dữ liệu và bằng chứng cần nối được với nhau

Không cần người vận hành đọc mọi bản ghi kỹ thuật, nhưng phải truy được chuỗi lý do dẫn đến quyết định.

| Nhóm dữ liệu | Nội dung cần giữ | Câu hỏi được trả lời |
|---|---|---|
| Phạm vi | Mã yêu cầu, vận đơn, danh sách kiện, mã lần giao liên quan | Sửa cho phần hàng nào? |
| Nội dung sửa | Giá trị cũ/mới, trường thay đổi, phiên bản trước/sau, lý do | Điều gì đã đổi và từ khi nào? |
| Xác minh và duyệt | Nguồn yêu cầu, người có quyền, kết quả kiểm tra, người duyệt | Vì sao có thể tin và thực hiện yêu cầu? |
| Triển khai | Nhiệm vụ cũ/mới, tuyến cũ/mới, nơi giữ hàng, xác nhận nhận thay đổi | Ai thực sự đang giao theo thông tin nào? |
| Sự kiện vận hành | Mã sự kiện, thời điểm xảy ra, thời điểm nhận, thiết bị/người thao tác, mã kiện/lần giao | Đây là sự kiện mới, trùng hay đến muộn? |
| Giao hàng và tiền | Bằng chứng giao hàng, người nhận theo quy trình, số phải thu, số thực thu, bảng kê COD | Giao có hợp lệ và tiền có khớp không? |

Số điện thoại và địa chỉ là dữ liệu cá nhân phục vụ vận chuyển. Màn hình danh sách nên chỉ hiển thị mức cần thiết cho từng vai trò; quyền xem thông tin đầy đủ, xem lịch sử và sửa thông tin cần tách biệt. Nhật ký nghiệp vụ phải đủ truy vết nhưng không phát tán số liên hệ đầy đủ vào các ghi chú hoặc báo cáo không cần dùng nó.

## 7. Sản phẩm mẫu: sửa địa chỉ và số liên hệ sau lần giao đầu

### 7.1. Dữ kiện minh họa

- Đơn hàng `DH-310`, vận đơn `VD-310`, một kiện `K-310`.
- COD phải thu: **700.000 đồng**. Không có khoản thu nào trước tình huống này.
- Phiên bản giao `v1`: địa chỉ “12 đường Mẫu, vùng A”, số liên hệ cũ được lưu trong hồ sơ.
- Lần giao `LG-01` tại 09:10 thất bại vì không xác định được điểm giao từ địa chỉ đã ghi; nhật ký và bằng chứng phản ánh đúng việc này.
- Lúc 09:25, bộ phận tiếp nhận ghi yêu cầu `YC-07`: sửa thành “120 đường Mẫu, vùng A” và thay số liên hệ. Thông tin mới được xác minh qua kênh được doanh nghiệp chấp nhận; không chỉ dựa vào cuộc gọi từ số lạ.
- Trong tình huống này, địa chỉ mới vẫn thuộc cùng chi nhánh nhưng khác tuyến. Chính sách minh họa cho phép sửa sau khi phía gửi xác nhận và điều phối duyệt; không phát sinh phí, không đổi người nhận hoặc COD.

### 7.2. Diễn tiến mong đợi

| Thời điểm | Sự kiện | Kết quả nghiệp vụ |
|---|---|---|
| 09:12 | Kết quả `LG-01` được ghi nhận | Giữ kết quả thất bại, `K-310` còn phải giao |
| 09:25 | Tiếp nhận `YC-07` trên nền `v1` | Chưa dùng địa chỉ mới để phát hàng |
| 09:40 | Hoàn tất xác minh, duyệt và xác định tuyến mới | Tạo `v2`; thông báo cần thay nhiệm vụ cũ |
| 09:50 | Kho nhận lại kiện từ nhân viên giao, quét bàn giao | Trách nhiệm giữ hàng chuyển về kho theo bằng chứng nhận |
| 10:05 | Nhân viên tuyến mới nhận kiện và nhận nhiệm vụ dùng `v2` | Đủ điều kiện triển khai giao lại theo kế hoạch |
| 11:20 | `LG-02` giao thành công theo `v2` | Lưu bằng chứng giao hàng và ghi nhận thu 700.000 đồng |
| Sau giao | Đối chiếu bảng kê thu hộ và chứng từ nộp tiền | Xác nhận khớp hoặc mở xử lý chênh lệch; không suy ra đã nộp tiền chỉ từ trạng thái giao thành công |

Hồ sơ cuối cùng vẫn giải thích được rằng `LG-01` dùng `v1`, `LG-02` dùng `v2`, có một lần giao thất bại và một lần giao thành công. Không đổi nguyên nhân lần đầu thành “khách không nghe máy” chỉ vì số điện thoại sau đó cũng được sửa. Không phát sinh lần giao thứ ba do thao tác duyệt, bàn giao kho hoặc gửi lại dữ liệu.

### 7.3. Những quyết định không được suy diễn

Việc địa chỉ mới cùng vùng không có nghĩa là luôn giữ nguyên nhân viên giao. Trong ví dụ, đổi tuyến và có bàn giao vật lý. Nếu doanh nghiệp chọn để nhân viên hiện tại tiếp tục giao thì phải có xác nhận điều phối và nhận thông tin mới, nhưng không được tạo thêm một lần nhập/xuất kho không xảy ra.

Tương tự, phê duyệt `v2` lúc 09:40 không xóa trách nhiệm của người đang giữ kiện trước 09:50. Kho chỉ chịu trách nhiệm từ mốc nhận được xác nhận, không phải từ lúc tổng đài sửa dữ liệu.

### 7.4. Hồ sơ đầu ra và bộ quy tắc bàn giao cho vận hành

Đây là bộ đầu ra hoàn chỉnh cho đúng nhánh `YC-07`, không phải biểu mẫu yêu cầu bổ sung dữ liệu thật. Số điện thoại minh họa chỉ hiển thị dạng che `09** *** 101` ở `v1` và `09** *** 202` ở `v2`; giá trị đầy đủ chỉ nằm trong hồ sơ có quyền truy cập của tình huống giả định.

| Thành phần đầu ra | Giá trị/kết quả cần lưu trong ca mẫu |
|---|---|
| Phạm vi và nền quyết định | `YC-07`, `DH-310`, `VD-310`, chỉ `K-310`; xét duyệt trên `v1` |
| Nội dung được duyệt | Địa chỉ từ “12 đường Mẫu, vùng A” sang “120 đường Mẫu, vùng A”; số liên hệ sang bản mới; không đổi người nhận có quyền |
| Quyết định | Phía gửi xác nhận, điều phối duyệt lúc 09:40; không phí; COD giữ 700.000 đồng |
| Quy tắc hiệu lực | `v2` dùng cho nhiệm vụ mới; dừng/thay nhiệm vụ cũ có xác nhận trước khi giao lại; không sửa ảnh chụp dữ liệu của `LG-01` |
| Chuỗi giữ hàng | Nhân viên tuyến cũ chịu trách nhiệm đến 09:50; kho nhận 09:50; nhân viên tuyến mới nhận kiện lúc 10:05 theo bảng kê và quét nhận |
| Xác nhận triển khai | Trước 10:05, có xác nhận dừng nhiệm vụ cũ; lúc 10:05, nhân viên tuyến mới xác nhận nhiệm vụ dùng `v2`, mã kiện và COD đúng; `YC-07` được ghi đã áp dụng |
| Kết quả giao | `LG-01` thất bại theo `v1`; `LG-02` thành công lúc 11:20 theo `v2`, kèm bằng chứng giao và ghi nhận thu 700.000 đồng |
| Kết quả tiền | Phải thu 700.000 đồng, báo thu 700.000 đồng; đối soát/nộp tiền còn chờ chứng từ. Chỉ đóng phần tiền khi kiểm tra bảng kê và chứng từ tương ứng |

| Quy tắc kiểm thử | Given | When | Then |
|---|---|---|---|
| AC-01 — Nhận yêu cầu | `LG-01` thất bại; thông tin hiện hành `v1` | Tiếp nhận `YC-07` lúc 09:25 | Lưu đề nghị mới ở yêu cầu; chưa thay bản dùng cho nhiệm vụ giao |
| AC-02 — Duyệt có kiểm soát | Đủ xác minh; nền vẫn là `v1`; tuyến mới được chấp thuận | Duyệt lúc 09:40 | Tạo `v2` và điều kiện dừng nhiệm vụ cũ; không tạo sự kiện nhập kho hoặc sửa `LG-01` |
| AC-03 — Áp dụng đầy đủ | Kho đã nhận hàng; nhiệm vụ cũ được dừng có xác nhận | Tuyến mới nhận kiện và xác nhận `v2` lúc 10:05 | Ghi đã áp dụng `YC-07`; kế hoạch tiếp theo thu 700.000 đồng, chưa ghi kiện đã giao |
| AC-04 — Chốt lần giao mới | Nhiệm vụ mới dùng `v2` đang được thực hiện | Nhận bằng chứng hợp lệ và báo thu lúc 11:20 | Ghi `LG-02` thành công; giữ `LG-01`; tiền ở bước đã ghi nhận thu, chưa suy ra đã đối soát |
| AC-05 — Ngoại lệ chưa nhận bản mới | Trung tâm có `v2`; người giữ kiện ngoại tuyến còn `v1` | Có đề nghị đóng yêu cầu hoặc phát lại hàng | Giữ đang triển khai; điều phối xử lý dừng lệnh cũ qua kênh được phép; chưa chốt đã áp dụng |

Ba lựa chọn thiết kế cần giải thích khi bàn giao đặc tả:

1. **Lưu phiên bản theo lần giao:** bảo vệ bằng chứng về địa điểm và số liên hệ thực tế đã dùng; nếu chỉ lưu địa chỉ hiện hành thì không thể giải thích nguyên nhân thất bại lúc 09:10.
2. **Tách duyệt khỏi áp dụng và quyền giữ hàng:** quyết định lúc 09:40 cho phép thay đổi, nhưng chỉ quét nhận/bảng kê hợp lệ mới xác lập chuyển người giữ; nhờ đó không để kho gánh trách nhiệm trước khi có hàng.
3. **Tách đóng yêu cầu khỏi giao thành công và đối soát COD:** yêu cầu có thể hoàn tất triển khai lúc 10:05, giao kết thúc lúc 11:20, tiền còn chờ đối soát; gộp ba mốc sẽ tạo báo cáo sai dù từng màn hình trông hợp lý.

## 8. Ngoại lệ dễ làm sai lịch sử hoặc phát hàng nhầm

### 8.1. Quét trùng và gửi lại khi mất kết nối

Thiết bị có thể gửi lại kết quả của `LG-01` do chưa nhận được phản hồi. Nếu cùng mã sự kiện đã được xử lý, hệ thống xác nhận lại kết quả cũ, không tạo lần giao thất bại mới, không tăng bộ đếm và không sinh thêm yêu cầu hoàn hàng.

Nếu hai bản ghi khác mã nhưng có dấu hiệu cùng một hoạt động thực tế, không chỉ dựa vào giờ gần nhau để xóa một bản. Cần đối chiếu mã nhiệm vụ, kiện, loại sự kiện và bằng chứng; trường hợp chưa xác định đưa vào xử lý ngoại lệ. Hai lần gọi riêng biệt không nhất thiết là hai lần giao.

### 8.2. Sự kiện đến sai thứ tự

Ví dụ, sau khi `LG-02` đã hoàn tất, một bản ghi “đến điểm giao” của `LG-01` mới được đồng bộ. Bản ghi này được gắn vào lịch sử lần đầu theo thời điểm xảy ra và nguồn phát sinh, không kéo kiện từ “đã giao” về “đang giao”.

Cần giữ cả thời điểm xảy ra và thời điểm hệ thống nhận. Đồng hồ thiết bị có thể lệch nên không dùng quy tắc đơn giản “bản nào có giờ lớn hơn thì thắng”. Kiểm tra thêm mã lần giao, phiên bản thông tin, quan hệ nhiệm vụ và điều kiện chuyển trạng thái.

### 8.3. Thiết bị đang ngoại tuyến và còn bản địa chỉ cũ

Đây là rủi ro phát hàng thật, không chỉ là lỗi hiển thị. Khi thay đổi được duyệt nhưng người đang giữ kiện chưa xác nhận nhận bản mới:

1. Hiển thị yêu cầu đang triển khai, chưa coi toàn bộ chuỗi đã cập nhật xong.
2. Giữ hoặc chặn phát hành nhiệm vụ mới theo điều kiện đã thống nhất.
3. Điều phối liên hệ qua kênh vận hành được phép để dừng kế hoạch cũ nếu cần.
4. Chỉ cho tiếp tục nhiệm vụ mới khi người thực hiện đã nhận đủ thông tin có hiệu lực.

Nếu thiết bị gửi bằng chứng giao theo `v1` sau mốc chuyển sang `v2`, không tự loại bỏ bằng chứng đã phát sinh. Phải xác định sự kiện thực tế xảy ra trước hay sau mốc hiệu lực, người thực hiện đã nhận thông báo hay chưa và hàng hiện ở đâu. Lưu bằng chứng gốc, mở ngoại lệ để quyết định kết quả nghiệp vụ; không tự công nhận hoặc tự phủ nhận giao hàng chỉ theo thời điểm đồng bộ.

### 8.4. Hai thay đổi cạnh tranh

Một nhân viên đang duyệt đổi số trên `v1` trong khi nhân viên khác đã duyệt đổi địa chỉ thành `v2`. Yêu cầu đầu không được ghi cả bộ thông tin của `v1` trở lại và làm mất địa chỉ mới. Hiển thị phần xung đột, xác nhận lại dữ liệu hiện hành rồi mới tạo phiên bản tiếp theo. Không tự chọn yêu cầu gửi sau cùng nếu người gửi sau không có cùng thẩm quyền.

### 8.5. Hàng đang chuyển sang luồng hoàn

Cần biết kiện mới được đề nghị hoàn, đã bàn giao cho bộ phận hoàn hay đã trả người gửi. Nếu việc sửa còn được chấp nhận, phải có quyết định chặn hoặc thu hồi luồng hoàn và xác nhận nơi giữ kiện. Không hiển thị “chờ giao lại” trong khi bảng kê hoàn vẫn cho phép cùng kiện được tiếp tục chuyển đi.

Nếu đã hoàn tất hoàn, không mở lại vận đơn bằng thao tác sửa địa chỉ. Một lần gửi mới, nếu được yêu cầu, thuộc quy trình phát sinh dịch vụ mới hoặc quy trình khác đã quy định rõ.

## 9. Giao một phần và thu hộ: đổi thông tin không đổi nghĩa vụ tiền

Tình huống độc lập sau đây minh họa phạm vi theo kiện, không cộng tiền với tình huống `VD-310`.

Vận đơn `VD-420` có hai kiện. Doanh nghiệp trong ví dụ cho phép giao một phần và đã phân bổ COD trước khi giao:

| Kiện | COD phân bổ | Kết quả hiện tại | Phạm vi yêu cầu sửa |
|---|---:|---|---|
| `K-421` | 600.000 đồng | Đã giao; đã ghi nhận thu 600.000 đồng | Không sửa địa chỉ hoặc bằng chứng lần giao đã hoàn tất |
| `K-422` | 400.000 đồng | Giao thất bại; chưa thu tiền | Được xem xét đổi địa chỉ cho lần giao tiếp theo |
| Tổng | 1.000.000 đồng | Còn nghĩa vụ thu 400.000 đồng | Không chuyển thành nghĩa vụ thu lại 1.000.000 đồng |

Khi duyệt thay đổi cho `K-422`, nhiệm vụ mới phải thể hiện đúng 400.000 đồng phải thu. Bằng chứng của `K-421` vẫn gắn với thông tin và người nhận ở lần đã giao. Trạng thái tổng hợp của vận đơn cần phản ánh phần đã giao và phần còn mở, không biến toàn bộ vận đơn thành “chưa giao”.

Sau khi giao `K-422`, nếu bằng chứng ghi nhận thu 400.000 đồng nhưng bảng kê hoặc chứng từ nộp chỉ có 350.000 đồng thì phát sinh chênh lệch **50.000 đồng**. Không sửa COD của kiện xuống 350.000 đồng và không sửa địa chỉ để “hợp thức hóa” thiếu tiền. Cần giữ riêng số phải thu, số nhân viên báo thu, số thực nộp và kết quả đối soát; phân công người xử lý phần lệch.

Phân bổ tiền theo kiện trong ví dụ là một điều kiện đã được cho phép. Nếu doanh nghiệp chỉ cho thu toàn bộ theo vận đơn hoặc không cho giao một phần, BA phải mô tả cách chặn/đưa về xử lý thay vì tự chia tiền bằng số kiện. Đổi địa chỉ cũng không phải quyền giảm thu hộ, miễn phí hay đổi người chịu phí.

## 10. Tiêu chí nghiệm thu có thể kiểm chứng

Các tiêu chí dưới đây áp dụng cho thiết kế minh họa; cần thay các vai trò và điều kiện duyệt bằng chính sách thực tế khi triển khai.

| Ca kiểm tra | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| Sửa hợp lệ sau lần đầu | `LG-01` đã thất bại, kiện chưa giao; yêu cầu được xác minh và duyệt | Có phiên bản mới, phạm vi kiện rõ, lịch sử `LG-01` giữ nguyên |
| Chưa có quyền xác nhận | Người gọi cung cấp số mới nhưng không đáp ứng căn cứ xác minh | Chỉ ghi nhận/chờ xác minh; thông tin giao có hiệu lực chưa bị thay |
| Chỉ đổi số liên hệ | Địa chỉ, người nhận có quyền và COD không đổi | Nhiệm vụ sau dùng số mới; không tự chuyển kho, đổi người nhận hay đổi COD |
| Địa chỉ ngoài vùng | Điểm đến không được chi nhánh hiện tại phục vụ | Đánh giá phương án chuyển hướng hoặc từ chối; không hứa giữ lịch cũ khi chưa có căn cứ |
| Đã duyệt nhưng chưa triển khai | Trung tâm có `v2`, thiết bị người giữ hàng còn `v1` | Hiển thị thiếu xác nhận; áp dụng cơ chế giữ/dừng đã quy định, không đánh dấu mọi nơi đã cập nhật |
| Xung đột phiên bản | Duyệt yêu cầu trên nền `v1` trong khi hiện hành đã là `v2` | Chặn ghi đè, yêu cầu đối chiếu; không mất thay đổi đã có |
| Gửi trùng kết quả | Nhận lại cùng mã sự kiện thất bại của `LG-01` | Một kết quả nghiệp vụ, không tăng số lần giao, không sinh thêm luồng hoàn |
| Sự kiện cũ đến muộn | Nhận sự kiện của `LG-01` sau khi `LG-02` đã thành công | Bổ sung đúng lịch sử, không kéo lùi trạng thái hiện tại hoặc đổi lại địa chỉ |
| Bằng chứng dùng bản cũ | Có kết quả thực tế theo `v1` gần hoặc sau mốc hiệu lực `v2` | Giữ bằng chứng, phân loại ngoại lệ và trách nhiệm; không tự bỏ hoặc tự chốt kết quả |
| Chuyển tuyến có bàn giao | Kiện được giao từ tài xế cũ về kho rồi cho tài xế mới | Mỗi lần đổi người giữ có bằng chứng; không có khoảng trách nhiệm bị bỏ trống |
| Giao một phần | Chỉ `K-422` còn phải giao, yêu cầu sửa áp dụng cho kiện này | Không sửa bằng chứng `K-421`; nhiệm vụ mới chỉ thu 400.000 đồng trong ví dụ |
| Lệch tiền thu hộ | Phải thu 400.000, báo thu 400.000, nộp 350.000 đồng | Mở chênh lệch 50.000 đồng; không thay số phải thu để làm khớp giả |
| Hủy yêu cầu sửa | Hủy trước khi áp dụng; hàng vẫn chưa giao | Giữ lịch sử yêu cầu hủy, xác định lại kế hoạch hợp lệ; không xóa kết quả giao đầu |
| Đã hoàn xong | Yêu cầu sửa đến sau xác nhận trả người gửi | Không mở lại luồng giao chỉ bằng sửa dữ liệu |

Bằng chứng nghiệm thu nên gồm cả màn hình lịch sử, nhật ký sự kiện, nhiệm vụ trên thiết bị, bảng kê bàn giao và dữ liệu COD tương ứng. Chỉ xem một màn hình có địa chỉ mới chưa chứng minh rằng thay đổi đã đi hết tới hoạt động giao nhận.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Sửa địa chỉ hiện hành rồi để lịch sử `LG-01` tự hiển thị địa chỉ mới | Chỉ lưu một bản thông tin nên báo cáo cho thấy nhân viên đi sai dù đã làm đúng theo bản cũ | Sai: mọi lần giao dùng địa chỉ hiện hành → Đúng: lưu phiên bản/ảnh chụp dữ liệu của từng lần; `LG-01` giữ `v1`, nhiệm vụ sau dùng `v2` |
| 2 | Gọi được số mới là duyệt luôn, kể cả thay người nhận có quyền | Nhầm khả năng liên hệ với thẩm quyền thay đổi, có thể giao sai người hoặc gửi mã xác nhận sai kênh | Kiểm tra quyền yêu cầu qua kênh đã chấp thuận; nếu đổi người nhận thì chuyển đúng luồng duyệt riêng, chưa thay thông tin hiệu lực khi thiếu căn cứ |
| 3 | Duyệt xong là đánh dấu kho đã nhận và yêu cầu đã áp dụng | Nhầm quyết định dữ liệu với bàn giao vật lý; hàng còn trên xe nhưng kho bị gán trách nhiệm | Chỉ chuyển người giữ khi có nhận bàn giao; kiểm tra dừng nhiệm vụ cũ và người thực hiện xác nhận bản mới trước khi đóng triển khai |
| 4 | Cứ nhận một bản ghi là tăng số lần giao, hoặc bản đến sau luôn thắng | Không tách sự kiện, lần giao và thời điểm nhận; gây đếm thất bại trùng hoặc kéo kiện đã giao về đang giao | Tra mã sự kiện và mã lần giao; bản trùng trả kết quả cũ; sự kiện đến muộn bổ sung đúng lịch sử, không tự chuyển lùi trạng thái hiện tại |
| 5 | Đổi địa chỉ một kiện chưa giao rồi sửa cả vận đơn thành chưa giao và thu lại tổng COD | Phạm vi yêu cầu không theo kiện, bỏ qua phần đã giao/đã thu; dễ thu trùng và làm mất bằng chứng | Chốt danh sách kiện còn mở và COD đã phân bổ hợp lệ; chỉ phát nhiệm vụ cho phần này, giữ trạng thái tổng hợp phản ánh giao một phần |
| 6 | Sửa số phải thu bằng số nộp để bảng kê hết lệch | Gộp nghĩa vụ, báo thu và thực nộp; che mất trách nhiệm thiếu tiền | Giữ ba số riêng; ví dụ phải thu/báo thu 400.000, nộp 350.000 → mở chênh lệch 50.000 đồng, giao người xử lý và theo dõi kết quả |
| 7 | Duyệt cả bản dữ liệu cũ để đổi riêng số điện thoại | Không kiểm tra phiên bản nền nên địa chỉ vừa duyệt bị ghi đè | So sánh phiên bản hiện hành khi duyệt; gặp xung đột thì đối chiếu và xác nhận lại phần thay đổi, không ghi lại nguyên bộ `v1` lên `v2` |

## Bài thực hành

Các bài là bốn ca độc lập, chỉ dùng dữ liệu được nêu trong từng ca; không cộng tiền hoặc nối các mã vận đơn giữa các bài. Địa chỉ và số liên hệ đều là dữ liệu giả định hoặc đã che.

### Bài 1 — Xác định phạm vi thay đổi

**Đầu vào:** Đơn `DH-510` có hai vận đơn `VD-511` và `VD-512`, mỗi vận đơn một kiện. Kiện `K-511` của `VD-511` giao lần đầu thất bại; `K-512` của `VD-512` đã giao thành công. Người có thẩm quyền đã được xác minh đề nghị chỉ thay số liên hệ của `K-511` từ `09** *** 111` sang `09** *** 222`; địa chỉ, người nhận có quyền và COD 300.000 đồng giữ nguyên. Điều phối xác nhận không đổi tuyến.

**Yêu cầu đầu ra:** Viết bốn dòng quy tắc gồm đối tượng/trường được thay, dữ liệu lịch sử phải giữ, đối tượng không bị tác động và nghĩa vụ trên nhiệm vụ giao tiếp theo. Nêu thêm một xác nhận triển khai cần có trước khi báo đã áp dụng.

### Bài 2 — Đối chiếu sự kiện trùng và đến muộn

**Đầu vào:** `VD-610` chỉ có `K-610`. `LG-61` thất bại theo `v1` lúc 08:10, sự kiện `E-61` đã nhận lúc 08:12. Yêu cầu đổi địa chỉ được duyệt `v2` và triển khai đúng trước khi giao lại. `LG-62` thành công theo `v2` lúc 09:10, nhận lúc 09:12, bằng chứng hợp lệ. Lúc 09:13, hệ thống nhận lại đúng `E-61`; lúc 09:14, nhận mới `E-60` ghi “đến điểm giao” của `LG-61`, thực tế xảy ra lúc 08:05. Hai lần giao đã được xác nhận là hai hoạt động thực tế; không có sự kiện nào khác.

**Yêu cầu đầu ra:** Lập bảng xử lý cho hai bản nhận lúc 09:13 và 09:14: nhận diện trùng hay muộn, nơi lưu, tác động đến kết quả hiện tại và bộ đếm lần giao. Kết luận trạng thái kiện, phiên bản cho lần giao thành công và số lần giao đã thực hiện tại 09:15.

### Bài 3 — Sửa phần còn lại và đối soát COD

**Đầu vào:** `VD-710` có hai kiện, được phép giao một phần và phân bổ COD đã duyệt: `K-711` là 550.000 đồng, `K-712` là 250.000 đồng. `K-711` đã giao, thu và nộp đủ 550.000 đồng. `K-712` giao lần đầu thất bại, chưa thu; yêu cầu sửa địa chỉ chỉ cho `K-712` đã hợp lệ, không phí và không sửa nghĩa vụ tiền. Sau lần giao lại, bằng chứng hợp lệ ghi thành công, báo thu 250.000 đồng, bảng kê và chứng từ nộp xác nhận thực nộp 220.000 đồng.

**Yêu cầu đầu ra:** Lập bảng phạm vi sửa theo kiện; tính số phải thu trên nhiệm vụ mới, tổng báo thu và tổng thực nộp toàn vận đơn, chênh lệch còn mở. Viết hai tiêu chí Given–When–Then: một cho phạm vi sửa, một cho xử lý lệch tiền; không dùng điều chỉnh COD để làm khớp số.

### Bài 4 — Thiết kế cổng đóng yêu cầu khi thiết bị còn bản cũ

**Đầu vào:** Dùng riêng tình huống `VD-310` ở mục 7. Sau khi `v2` được duyệt lúc 09:40, đến 09:45 thiết bị của người đang giữ kiện vẫn hiển thị `v1` và chưa có xác nhận nhập lại kho. Một nhân viên đề nghị đóng `YC-07` vì “địa chỉ trên hệ thống đã đúng”. Đồng thời, hệ thống nhận thêm bản sao sự kiện thất bại đã ghi lúc 09:12. Phương án đã chọn vẫn là bàn giao qua kho rồi cho tuyến mới, không phải giao thẳng bằng người hiện tại.

**Yêu cầu đầu ra:** Viết quyết định tại 09:45 và bộ điều kiện có thể kiểm chứng để đóng triển khai sau đó, trả lời đủ năm ý:

1. Có nên đóng yêu cầu như đã áp dụng đầy đủ không? Đơn vị nào đang giữ trách nhiệm vật lý?
2. Bản sao sự kiện có làm tăng số lần giao và đưa kiện vào luồng hoàn không?
3. Những bằng chứng nào còn thiếu trước khi giao cho tuyến mới?
4. COD trong nhiệm vụ mới là bao nhiêu nếu không có quyết định sửa nghĩa vụ thu hộ?
5. Nếu kết quả `LG-02` về sau giao thành công, phải lưu thông tin nào để giải thích sự khác nhau với `LG-01`?

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Bốn dòng quy tắc và xác nhận cần có:

1. Chỉ thay trường số liên hệ của phần giao còn mở `VD-511`/`K-511`, tạo phiên bản mới theo phê duyệt; không thay địa chỉ hoặc người nhận có quyền vì yêu cầu không bao gồm chúng.
2. Lần giao đầu của `K-511` giữ số liên hệ/phiên bản đã dùng, kết quả và bằng chứng cũ; nếu sửa hồi tố sẽ không còn giải thích được hoạt động thực tế.
3. Không sửa `VD-512`/`K-512` hoặc bằng chứng đã giao chỉ vì chúng cùng `DH-510`; phạm vi vận chuyển của yêu cầu đã được giới hạn.
4. Nhiệm vụ tiếp theo của `K-511` dùng số mới, địa chỉ/tuyến cũ, COD 300.000 đồng; đổi số không tạo căn cứ đổi tiền hay bàn giao kho giả.
5. Trước khi báo đã áp dụng, phải có xác nhận người thực hiện đã nhận nhiệm vụ dùng bản mới và xử lý bản cũ theo quy định, vì thay ở trung tâm chưa chứng minh thiết bị đã cập nhật.

**Bài 2.**

| Bản nhận | Xử lý đúng | Kết quả và số lần giao |
|---|---|---|
| 09:13, `E-61` | Là bản gửi lại cùng mã sự kiện; ghi nhận lần gửi lại phục vụ truy vết nếu cần, trả kết quả đã xử lý; không tạo thêm kết quả nghiệp vụ | `LG-61` vẫn chỉ một thất bại; kiện vẫn đã giao sau `LG-62`; số lần giao vẫn 2 |
| 09:14, `E-60` | Là sự kiện mới đến muộn thuộc `LG-61`; gắn vào lịch sử với giờ xảy ra 08:05 và giờ nhận 09:14 | Không ghi đè `LG-62` hoặc đổi lại `v1`; số lần giao vẫn 2 vì sự kiện đến điểm không phải một lần giao mới |

Tại 09:15, `K-610` đã giao, lần thành công là `LG-62` dùng `v2`, tổng 2 lần giao. Kết luận dựa vào quan hệ lần giao và bằng chứng đã xác nhận, không dựa vào bản nào đến hệ thống cuối cùng.

**Bài 3.**

| Kiện | Phạm vi sửa và nhiệm vụ tiếp theo | Số tiền liên quan |
|---|---|---:|
| `K-711` | Không sửa địa chỉ hoặc bằng chứng đã hoàn tất; không giao/thu lại | Đã thu và nộp 550.000 đồng |
| `K-712` | Chỉ sửa cho phần giao lại; nhiệm vụ dùng phiên bản mới | Phải thu 250.000 đồng; báo thu 250.000 đồng; thực nộp 220.000 đồng |

Tổng báo thu toàn vận đơn = 550.000 + 250.000 = **800.000 đồng**. Tổng thực nộp = 550.000 + 220.000 = **770.000 đồng**. Chênh lệch báo thu so với thực nộp = **30.000 đồng**, thuộc phần tiền của `K-712`; không mặc định khách còn nợ vì bằng chứng đang ghi đã thu đủ.

- **AC phạm vi:** Given `K-711` đã hoàn tất và yêu cầu chỉ gồm `K-712`, When áp dụng địa chỉ mới, Then chỉ nhiệm vụ còn mở của `K-712` dùng bản mới và thu 250.000 đồng, không đổi bằng chứng `K-711`. Lý do: phân bổ và phần đã hoàn tất là căn cứ xác định nghĩa vụ còn lại.
- **AC tiền:** Given phải thu/báo thu 250.000 đồng và chứng từ nộp 220.000 đồng, When đối soát, Then mở lệch 30.000 đồng, lưu đủ chứng từ và chỉ định người xử lý, không hạ COD xuống 220.000 đồng. Lý do: chênh lệch nộp tiền không phải quyết định giảm nghĩa vụ thu hộ.

**Bài 4.**

1. Chưa đủ căn cứ để coi đã triển khai xong, giữ `YC-07` ở đang triển khai. Người giữ kiện trước đó vẫn chịu trách nhiệm cho đến khi bàn giao được xác nhận; dữ liệu trung tâm có `v2` không thay thế việc bàn giao.
2. Không tăng số lần giao và không tự đưa vào luồng hoàn. Nhận diện lại cùng sự kiện thì trả kết quả đã xử lý, không tạo hoạt động giao mới hoặc suy diễn thêm căn cứ hoàn hàng.
3. Cần xác nhận dừng/thay nhiệm vụ cũ, bằng chứng kho thực nhận theo phương án đã chọn, bàn giao cho người mới và xác nhận nhiệm vụ mới dùng `v2`. Cổng đóng triển khai chỉ đạt khi phạm vi `K-310`, nhiệm vụ cũ/mới, người giữ và xác nhận phiên bản đều đối chiếu được; nếu thiếu một mắt xích thì chưa báo đã áp dụng đầy đủ.
4. Vẫn là 700.000 đồng. Không dùng thao tác sửa địa chỉ hoặc số liên hệ để thay nghĩa vụ thu hộ.
5. Giữ mã từng lần giao, phiên bản địa chỉ/số liên hệ đã dùng, thời điểm xảy ra/nhận, kết quả, bằng chứng, người thực hiện và chuỗi bàn giao. `LG-01` vẫn thất bại theo `v1`; `LG-02` thành công theo `v2`. Nhờ vậy phân biệt được lịch sử thực hiện, thời điểm đổi thông tin và trách nhiệm thực tế mà không tạo một lần giao giả.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao sửa một vận đơn không mặc nhiên sửa các vận đơn khác của cùng đơn hàng?
2. “Đã duyệt”, “đã áp dụng” yêu cầu sửa và “đã giao thành công” khác nhau ở bằng chứng nào?
3. Vì sao số điện thoại mới liên hệ được chưa đủ để công nhận đổi người nhận có quyền?
4. Điều gì phải xảy ra khi yêu cầu đổi số được duyệt trên nền `v1` nhưng địa chỉ hiện hành đã là `v2`?
5. Khi nào đổi tuyến không cần một sự kiện nhập kho mới, và làm sao vẫn xác định được người giữ hàng?
6. Vì sao lệch giữa báo thu và thực nộp không được xử lý bằng cách hạ COD trên vận đơn?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Một đơn hàng có thể được thực hiện qua nhiều vận đơn với tình trạng, kiện và nhiệm vụ khác nhau. Chỉ sửa đúng phạm vi đã xác minh/phê duyệt, vì sửa lan có thể làm sai phần đã giao hoặc một dịch vụ vận chuyển độc lập.
2. “Đã duyệt” cần quyết định hợp lệ và phạm vi/phiên bản rõ; “đã áp dụng” cần bằng chứng triển khai, xử lý nhiệm vụ cũ và người thực hiện nhận bản mới; “đã giao thành công” cần kết quả của lần giao với bằng chứng hợp lệ. Ba mốc khác nhau, tiền còn phải được đối soát riêng.
3. Liên hệ được chỉ chứng minh kênh đang có người phản hồi, không chứng minh họ có quyền yêu cầu sửa hoặc nhận hàng. Phải xác minh theo chính sách, phân biệt số liên lạc với danh tính/quyền nhận và xử lý riêng việc đổi người nhận nếu có.
4. Chặn ghi đè nguyên bộ dữ liệu cũ, đối chiếu bản hiện hành và xác nhận lại phạm vi sửa trước khi tạo phiên bản tiếp. Nhờ vậy địa chỉ ở `v2` không bị mất chỉ vì một yêu cầu đổi số được mở từ trước.
5. Nếu điều phối cho phép người đang giữ kiện tiếp tục thực hiện nhiệm vụ mới và không có bàn giao qua kho, không được tạo nhập kho giả. Người giữ hiện hữu vẫn chịu trách nhiệm; xác nhận nhận nhiệm vụ/phiên bản mới và chuỗi bàn giao trước đó là căn cứ truy vết.
6. COD phải thu là nghĩa vụ đã phê duyệt, còn báo thu và thực nộp mô tả hai hoạt động tiền thực tế. Hạ COD sẽ xóa dấu chênh lệch; phải giữ các số, mở xử lý tiền và kiểm tra chứng từ thay vì làm khớp giả.

</details>

## Checklist nghiệm thu

- [ ] Yêu cầu chỉ rõ vận đơn và từng kiện còn mở; không bao gồm phần đã giao/hoàn ngoài phạm vi được phép.
- [ ] Có kết quả xác minh quyền yêu cầu; đổi người nhận hoặc đổi COD không bị giấu trong thao tác sửa địa chỉ/số liên hệ.
- [ ] Lần giao đầu giữ nguyên phiên bản thông tin, nguyên nhân và bằng chứng tại thời điểm thực hiện.
- [ ] Quyết định duyệt nêu phiên bản nền, phiên bản mới, điều kiện hiệu lực và kiểm tra xung đột trước khi ghi.
- [ ] Địa chỉ mới được đánh giá vùng phục vụ, tuyến, lịch hẹn, phí và bên chấp thuận trước khi hứa triển khai.
- [ ] Có xác nhận xử lý nhiệm vụ cũ và người thực hiện nhận bản mới; thiết bị ngoại tuyến chưa xác nhận không bị ghi đã áp dụng đầy đủ.
- [ ] Mỗi lần đổi người giữ có bằng chứng nhận/bàn giao; không phát sinh nhập kho hay chuyển chi nhánh chỉ từ thao tác đổi tuyến.
- [ ] Kiểm thử gửi lại cùng mã sự kiện không tăng số lần giao hoặc tự sinh căn cứ hoàn hàng.
- [ ] Kiểm thử sự kiện cũ đến muộn giữ đúng lịch sử và không kéo lùi trạng thái kiện đã giao hợp lệ.
- [ ] Ca giao một phần giữ nguyên kiện đã hoàn tất và chỉ giao/thu phần còn lại theo phân bổ đã cho phép.
- [ ] Số phải thu, báo thu, thực nộp và chênh lệch COD được đối chiếu riêng; không đóng phần tiền chỉ vì yêu cầu sửa đã hoàn tất.
- [ ] Màn hình, bảng kê và báo cáo chỉ hiển thị địa chỉ/số liên hệ ở mức cần thiết; ví dụ đào tạo dùng dữ liệu giả định/đã che.

## Kết luận

Sửa địa chỉ hoặc số điện thoại sau lần giao đầu tiên là thay đổi có kiểm soát đối với phần nghĩa vụ giao còn lại. Thiết kế đúng phải trả lời được bốn câu hỏi cùng lúc: ai cho phép sửa, phiên bản nào có hiệu lực, ai đang giữ hàng và nhiệm vụ tiếp theo phải giao/thu những gì. Lịch sử lần giao, bằng chứng bàn giao và bảng kê COD là căn cứ đối chiếu, không phải dữ liệu có thể viết lại để khớp với thông tin mới.

## Tài liệu tham khảo

1. [UPU — Addressing Solutions và chuẩn S42](https://www.upu.int/en/postal-solutions/programmes-services/addressing-solutions). Tra cứu thành phần và mẫu biểu diễn địa chỉ theo quốc gia, hỗ trợ phân biệt chuẩn hóa cách ghi với thay đổi điểm đến; không dùng chuẩn định dạng để suy ra thẩm quyền sửa hoặc khả năng phục vụ.
2. [GS1 — EPCIS](https://www.gs1.org/standards/epcis). Tra cứu mô hình chia sẻ dữ liệu sự kiện chuỗi cung ứng làm nền đối chiếu quét nhận/giao và lịch sử; quy tắc duyệt sửa, đếm lần giao và chốt trạng thái trong bài là thiết kế minh họa cần chốt riêng với doanh nghiệp.
3. [GS1 — Logistic Label Guideline](https://ref.gs1.org/guidelines/logistic-label/). Tra cứu định danh đơn vị logistics và hướng dẫn nhãn để đánh giá việc sửa thông tin giao/nhãn mà vẫn nối đúng kiện vật lý với hồ sơ; mã `K-310` trong bài là mã nội bộ giả định, không tự nhận là mã SSCC đạt chuẩn.
