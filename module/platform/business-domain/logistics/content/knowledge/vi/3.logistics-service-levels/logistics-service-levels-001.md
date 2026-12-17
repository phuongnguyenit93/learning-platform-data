# Xác định phạm vi lấy hàng, vận chuyển, giao hàng và chuyển hoàn

> “Đã xử lý đơn” không cho biết dịch vụ đã làm đến đâu, ai đang giữ kiện và phần việc nào còn mở. Phạm vi dịch vụ phải chỉ rõ điểm bắt đầu, điểm kết thúc, đối tượng được xử lý và bằng chứng đủ để nghiệm thu từng phần, không chỉ liệt kê bốn tên công đoạn.

## Mục tiêu học tập

- Phân định công việc bao gồm và loại trừ của lấy hàng, vận chuyển, giao cuối và chuyển hoàn theo một cấu hình dịch vụ cụ thể.
- Xác định điểm đầu, điểm cuối và bằng chứng nghiệm thu cho đúng kiện, chặng hoặc lần giao thay vì đóng chung cả vận đơn.
- Lập bảng kết quả dự kiến, thực nhận, đã giao, đã nhận hoàn và phần việc còn mở từ một nhật ký vận hành.
- Xử lý chỉ dẫn hủy/hoàn, dữ liệu gửi trùng hoặc đến muộn mà vẫn giữ được bên nhận giữ và lịch sử có hiệu lực.
- Đối chiếu khoản COD thực thu với khoản nộp được xác nhận, tách điều kiện kết thúc hàng khỏi điều kiện kết thúc tiền.

Một doanh nghiệp có thể thuê trọn luồng từ lấy hàng tại kho đến giao người nhận, chỉ thuê chặng giữa hai kho, hoặc tự đưa hàng đến bưu cục rồi mua thêm dịch vụ chuyển hoàn khi phát sinh. Cùng có các màn hình lấy hàng, vận chuyển, giao hàng và hoàn hàng không có nghĩa mọi yêu cầu đều được hưởng toàn bộ những công việc đó.

Bài học tập trung vào cách mô tả **phạm vi nghiệp vụ logistics**: hàng nào được nhận xử lý, nhận ở đâu, giao cho ai, ai được quyết định khi không đi được luồng chính và lấy gì chứng minh đã làm xong. Mọi mã, số tiền và chính sách trong các ví dụ là dữ liệu học tập giả định; không phải điều kiện kinh doanh, mức cam kết hay kết luận trách nhiệm pháp lý của một nhà vận chuyển thực tế.

## 1. Phạm vi dịch vụ là một tập điều kiện có thể kiểm chứng

Một câu như “dịch vụ giao hàng toàn trình” cần được làm rõ trước khi dùng để thiết kế quy trình. “Toàn trình” có bao gồm đóng gói, bốc xếp, giao lên tầng, mở kiện kiểm hàng, thu tiền, giao lại, chuyển hoàn và đối soát không? Không được tự trả lời có chỉ vì tên dịch vụ nghe đầy đủ.

Một bản mô tả phạm vi nên trả lời ít nhất các câu hỏi sau:

| Thành phần | Nội dung cần chốt | Ví dụ cách diễn đạt rõ |
| --- | --- | --- |
| Đối tượng | Đơn, vận đơn, từng kiện hay một phần nội dung có định danh | Nhận xử lý hai kiện K-A và K-B; không mặc định gồm mọi kiện của đơn |
| Điểm đầu | Địa điểm, bên bàn giao và điều kiện chấp nhận | Tại cửa xuất kho W-S, sau xác nhận thực nhận theo từng kiện |
| Điểm cuối | Địa điểm, vai trò bên nhận và bằng chứng | Người nhận hợp lệ tại địa chỉ đã chấp thuận, có kết quả và POD đúng phạm vi |
| Công việc bao gồm | Các thao tác và công đoạn được cung cấp | Lấy kiện đã đóng gói, vận chuyển, một lần giao đầu và xử lý nhánh được phê duyệt |
| Công việc không bao gồm | Việc không tự suy ra từ công đoạn chính | Không bao gồm lấy sản phẩm từ kệ, lắp đặt hay tự mở kiện |
| Điều kiện thực hiện | Hàng sẵn sàng, khả năng tiếp cận, dữ liệu và hạn chế | Chỉ lấy khi kiện đã có mã, đủ thông tin và được bên nhận chấp thuận |
| Ngoại lệ | Người quyết định, việc tiếp theo và nơi giữ hàng | Không giao được thì lưu chờ có chủ thể xử lý, không tự coi đã hoàn |
| Mốc thời gian | Sự kiện bắt đầu/kết thúc đo lường và lịch áp dụng | Đo theo từng kiện đã nhận; lịch hẹn chưa phải thời điểm thực nhận |
| Phần tiền và chứng từ | Thu hộ, thu phí, nộp tiền và chuyển trả được bao đến đâu | Ghi khoản thu theo kiện đã giao; đối soát nộp tiền là mốc riêng |

Phải phân biệt **công việc được đặt**, **công việc đã chấp nhận thực hiện**, **công việc đang thực hiện** và **kết quả đã được chứng minh**. Một yêu cầu có thể tồn tại nhưng chưa đủ điều kiện nhận; hàng có thể được nhận giữ để chờ xác minh nhưng chưa được chấp nhận vào dịch vụ đã chọn. Quy trình phải thể hiện tình trạng đó thay vì ép mọi trường hợp vào “đã lấy” hoặc “chưa lấy”.

Bốn đối tượng sau luôn cần phạm vi riêng:

- **Đơn hàng:** yêu cầu thương mại và các dòng hàng cần thực hiện. Một kết quả vận chuyển không tự kết luận toàn bộ nghĩa vụ thương mại đã xong.
- **Kiện hàng:** đơn vị vật lý được nhận, di chuyển và bàn giao. Khi chỉ nhận được hai trong ba kiện thì phần thực nhận là hai kiện.
- **Vận đơn:** hồ sơ hoặc phạm vi dịch vụ vận chuyển liên kết với các kiện theo mô hình đã thống nhất. Việc tạo mã không chứng minh bên vận chuyển đã nhận hàng.
- **Lần giao:** một lượt thực hiện có phạm vi kiện và kết quả riêng. Gửi lại dữ liệu của một lần giao không tạo thêm một lần thực hiện.

## 2. Đặt bốn công đoạn vào đúng ranh giới

Trước khi đi sâu từng công đoạn, có thể dùng ma trận sau để phát hiện phần mô tả còn thiếu. Đây là khung phân tích, không phải quy tắc vận hành bắt buộc cho mọi doanh nghiệp.

| Công đoạn | Đầu vào cần có | Điểm bắt đầu cần định nghĩa | Điểm kết thúc cần chứng minh | Không được suy ra chỉ từ kết thúc đó |
| --- | --- | --- | --- | --- |
| Lấy hàng | Yêu cầu, địa điểm, danh sách kiện, điều kiện nhận | Nhận nhiệm vụ khác với thực nhận kiện; chọn mốc theo mục đích theo dõi | Phạm vi kiện được chấp nhận bàn giao, tình trạng và bên nhận giữ | Mọi kiện trong đơn đã lấy; hàng đã giao khách |
| Vận chuyển | Kiện đã vào phạm vi chặng, đầu/đích, điều kiện bàn giao | Chặng được mở và hàng thực sự được tiếp nhận theo quy tắc | Bên nhận tại đích chặng xác nhận đúng phạm vi | Đã giao người nhận cuối; tiền đã thu hoặc đã nộp |
| Giao hàng | Kiện ở nơi tổ chức phát, chỉ dẫn còn hiệu lực, lần giao | Một lần thực hiện được phân công hoặc bắt đầu theo quy tắc đã chốt | Kết quả từng kiện và bằng chứng giao/chưa giao | Toàn vận đơn thành công; COD đã đối soát |
| Chuyển hoàn | Quyết định hoàn hợp lệ, đúng kiện, nơi nhận hoàn | Phê duyệt hoàn khác với nhận kiện vào chặng hoàn | Bên nhận hoàn được chỉ định chấp nhận phạm vi hàng hoàn | Đã hoàn đủ nội dung, đã hoàn tiền khách hoặc đã nhập tồn bán |

**Điểm đầu và điểm cuối phải phù hợp với phạm vi đang xét.** Khi phân tích chặng vận chuyển, điểm cuối có thể là kho đích. Khi phân tích giao cuối, kho đích mới là điểm đầu của công việc tiếp theo. Việc kho nhận hàng không được dùng như bằng chứng khách đã nhận.

Cũng cần chỉ rõ **địa giới bàn giao trong một địa điểm**. “Giao tại kho” có thể là ở cổng, tại cửa nhận hàng, trên xe hoặc sau khi dỡ vào khu nhận; bốn cách hiểu kéo theo công việc, năng lực và bằng chứng khác nhau. Không tự thêm thao tác dỡ, kiểm đếm nội dung hoặc đưa lên kệ nếu phạm vi chưa chấp thuận.

## 3. Lấy hàng: từ yêu cầu sẵn sàng đến phạm vi thực nhận

Một yêu cầu lấy hàng thường có nhiều mốc: đặt lịch, xác nhận lịch, phân công, nhân viên đến, kiểm nhận và bàn giao. Cần dùng mỗi mốc cho đúng câu hỏi:

- **Đã đặt lịch:** có nhu cầu. Chưa chứng minh nhân viên đã chấp nhận nhiệm vụ hoặc kiện đã sẵn sàng.
- **Đã phân công:** có người được giao việc. Chưa chứng minh người đó đang giữ kiện.
- **Đã đến lấy:** có sự kiện đến địa điểm theo cách xác minh được chấp thuận. Chưa chứng minh đã nhận đủ.
- **Đã nhận:** có phạm vi kiện và điều kiện tiếp nhận được xác nhận. Đây mới có thể là căn cứ chuyển bên nhận giữ theo quy tắc dịch vụ.

### 3.1. Phạm vi vật lý và việc chuẩn bị

Cần chốt ai đóng gói, ai in/dán nhãn, ai đo cân, ai kiểm dữ liệu, ai bốc xếp và ai được quyết định nhận kiện có bất thường. Các công việc này có thể được cung cấp thêm, nhưng không đồng nghĩa với việc “đến lấy hàng” mặc nhiên bao gồm tất cả.

Ví dụ, người gửi chuẩn bị năm kiện, nhân viên chỉ chấp nhận bốn kiện vì một kiện chưa đủ thông tin. Kết quả hợp lệ phải lưu:

1. Năm kiện dự kiến, bốn kiện được chấp nhận, định danh từng kiện.
2. Kiện nào chưa nhận, lý do, đang ở đâu và ai phải xử lý tiếp.
3. Bằng chứng bàn giao bốn kiện và tình trạng được kiểm ở thời điểm nhận.
4. Việc có tạo yêu cầu lấy bổ sung cho kiện còn lại hay không, dựa trên chỉ dẫn hợp lệ.

Không sửa số dự kiến từ năm xuống bốn để xóa dấu vết thiếu. Cũng không đánh dấu kiện thứ năm “đang chuyển hoàn” vì nó chưa từng được nhận vào mạng.

### 3.2. Hủy trước và sau khi đã nhận khác nhau

Trước thực nhận, hủy yêu cầu có thể chỉ đóng công việc chưa thực hiện theo chính sách. Sau thực nhận, “hủy giao” không làm kiện biến mất: phải biết ai đang giữ, được phép dừng ở đâu, ai duyệt đổi hướng và cần dịch vụ trả lại nào.

Nếu thiết bị đã nhận hàng khi mất mạng nhưng hệ thống trung tâm vẫn hiện chưa lấy, không được tự động kết luận việc hủy là hủy trước nhận. Cần kiểm tra thời điểm phát sinh, bằng chứng thực nhận và hiệu lực chỉ dẫn; trong lúc chưa xác minh phải có người sở hữu việc xử lý kiện đang giữ.

## 4. Vận chuyển: xác định chặng, bên nhận và điều kiện kết thúc

Vận chuyển không chỉ là “xe đang chạy”. Phạm vi chặng cần nối được **điểm nhận, điểm giao, tập kiện, bên thực hiện và điều kiện bàn giao**. Chuỗi đi thẳng, qua trung tâm chia chọn hoặc qua nhà thầu đều phải trả lời được ai đang giữ phần hàng nào.

### 4.1. Kế hoạch không thay cho việc đã thực hiện

| Dữ kiện | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Kiện có trong danh sách chuyến | Kiện thuộc kế hoạch hoặc danh sách cần đối chiếu | Kiện đã lên xe và xe đã đi |
| Có xác nhận thực xếp theo quy trình | Kiện đã được xếp trong phạm vi đã kiểm | Kho đích đã nhận |
| Có mốc rời điểm xuất | Chặng đã có diễn biến xuất phát theo bằng chứng | Mọi kiện dự kiến đều thực xuất |
| Xe đến kho đích | Phương tiện đã đến theo phạm vi xác minh | Bên nhận đã kiểm đủ kiện và chấp nhận |
| Kho đích chấp nhận danh sách thực nhận | Chặng kết thúc cho phần được chấp nhận theo quy tắc | Kiện đã được giao người nhận cuối |

Mức kiểm nhận cần được ghi rõ. Nhận một bao còn niêm phong theo mã bao khác với mở bao đối chiếu từng kiện. Nếu quy trình cho phép suy thành phần theo quan hệ gom, phải lưu căn cứ và mức xác nhận; không báo rằng đã kiểm trực tiếp từng kiện khi thực tế chỉ kiểm bao.

### 4.2. Đổi tuyến hoặc dùng nhà thầu

Thay đổi phương án thực hiện không tự thay đổi cam kết với bên đặt dịch vụ. Cần chốt phần nào được phép đổi nội bộ, phần nào phải xin chấp thuận vì ảnh hưởng điểm giao, điều kiện xử lý, thời gian hoặc chi phí.

Hồ sơ nội bộ phải biết nhà thầu nhận kiện nào, ở chặng nào và có nghĩa vụ báo lại bằng chứng gì. Bên phối hợp xử lý toàn dịch vụ không được biến mất khỏi luồng chỉ vì nhà thầu đang giữ hàng. Tuy nhiên, phân công vận hành cũng không đủ để kết luận trách nhiệm pháp lý hoặc bồi thường; các nội dung đó cần căn cứ riêng.

Khi một kiện thiếu tại đích chặng, không được đóng toàn chuyến là “nhận đủ” chỉ để cho các kiện khác đi tiếp. Cho phần đã xác nhận tiếp tục theo quy tắc; mở ngoại lệ cho phần thiếu, gắn bên xử lý và giữ sự khác nhau giữa kế hoạch xuất, xác nhận thực xuất và xác nhận thực nhận.

## 5. Giao hàng: một lần thực hiện và một kết quả đúng phạm vi

Giao hàng phải chốt được địa điểm, bên được nhận, điều kiện tiếp cận, việc có cho nhận thay, kiểm hàng hay giao một phần và cách xác minh kết quả. Các điều kiện này cần thuộc cấu hình/chỉ dẫn được chấp nhận, không phải để nhân viên tự quyết tại cửa giao.

### 5.1. Phạm vi người nhận và kết quả

Bằng chứng giao hàng, thường gọi là **POD**, phải cho biết nó xác nhận điều gì: nhận kiện nào, trong lần giao nào, ở đâu, bằng cách xác minh nào và có ghi nhận ngoại lệ gì. Không phải mọi POD đều đòi cùng một tập dữ liệu; cần chọn phương thức phù hợp dịch vụ và giới hạn quyền truy cập thông tin cá nhân.

Một chữ ký cho K-A không tự chứng minh K-B đã được giao. Ảnh kiện ở trước cửa không tự chứng minh việc giao không cần người nhận là được phép. Bản tin từ đối tác ghi “delivered” cũng cần liên kết đúng đối tượng và ý nghĩa đã thống nhất trước khi làm căn cứ kết thúc dịch vụ.

Đối với giao một phần, phải nói rõ mức cho phép:

- Nhận một số **kiện nguyên vẹn** trong vận đơn nhiều kiện.
- Hay cho phép nhận một số **món bên trong một kiện** sau kiểm hàng.

Hai phạm vi khác nhau. Trường hợp thứ hai cần thêm quy trình kiểm, ghi nhận lượng, đóng lại phần còn lại, người nhận giữ và cách phân bổ tiền; không suy ra chỉ vì dịch vụ cho giao tách kiện.

### 5.2. Không giao được chưa phải chuyển hoàn

Khi người nhận vắng, địa chỉ khó tiếp cận hoặc khách chưa chấp nhận nhận, lần giao có thể kết thúc với kết quả chưa thành công. Sau đó kiện có thể chờ lịch lại, chờ sửa chỉ dẫn, chuyển điểm nhận hoặc được phê duyệt hoàn. Cần xác định:

1. Ai đang giữ kiện sau lần giao.
2. Lý do và bằng chứng nào đủ để công nhận kết quả lần giao.
3. Ai được quyết định bước tiếp theo; thời hạn xử lý theo cấu hình nào.
4. Điều kiện tạo lần giao mới hoặc công việc hoàn.

Không đặt một số lần giao tối đa chung cho mọi dịch vụ. Nếu chưa có quy tắc được chấp thuận, phải ghi là thông tin cần chốt, không tự cài “sau lần thứ hai thì hoàn”.

### 5.3. COD là nghĩa vụ đi cùng nhưng không đồng nhất với giao hàng

Với thu hộ, cần biết khoản nào được phép thu, theo phần hàng nào và ai nhận tiền. Tách ít nhất các mốc: số phải thu theo điều kiện giao, số xác nhận thực thu, số đã nộp được bên nhận tiền xác nhận và số đã chuyển trả cho bên hưởng.

Đã giao không chứng minh đã thu đúng; đã thu không chứng minh đã nộp; đã nộp không chứng minh đã chuyển trả. Không tự mặc định trả trước hay trả sau bàn giao: trình tự và cách xử lý khi thu tiền thất bại phải được chốt cho từng dịch vụ. Hệ thống cần ghi đúng sự việc nếu vận hành thực tế không tuân theo trình tự đã quy định, thay vì sửa hồ sơ để mọi thứ trông hợp lệ.

## 6. Chuyển hoàn: dịch vụ ngược có đối tượng và nơi nhận riêng

“Hoàn hàng” có thể được dùng cho nhiều việc. Trong bài này cần tách:

| Trường hợp | Ý nghĩa | Phần phải làm rõ |
| --- | --- | --- |
| Chuyển hoàn sau giao chưa thành công | Kiện chưa được người nhận cuối chấp nhận, được chỉ dẫn đưa về nơi nhận hoàn | Thẩm quyền hoàn, tập kiện, nơi nhận, việc theo dõi chặng ngược |
| Thu hồi sau đã giao | Hàng đã ra khỏi phạm vi nhận giữ của luồng giao, phát sinh yêu cầu nhận lại | Một yêu cầu/dịch vụ ngược được liên kết, điều kiện nhận lại và nội dung hàng |
| Đổi trả thương mại | Quyết định chấp nhận đổi, hoàn tiền hoặc xử lý chất lượng | Không dùng kết quả vận chuyển để tự phê duyệt quyền đổi trả |
| Trả lại kiện chưa từng được lấy | Về vật lý, kiện vẫn ở người gửi; có thể chỉ là hủy việc chưa làm | Không sinh chặng hoàn giả để đóng trạng thái |

### 6.1. Nơi nhận hoàn không nhất thiết là nơi đã lấy

Một cửa hàng có thể chỉ định kho nhận hoàn khác kho xuất, hoặc thuê bên thứ ba tiếp nhận. Cần lưu địa điểm, vai trò bên được nhận, phạm vi quyền và phiên bản chỉ dẫn có hiệu lực. Không dùng mặc định địa chỉ người gửi trên nhãn nếu chỉ dẫn hoàn đã hợp lệ thay đổi.

Trước khi tạo chặng hoàn, xác định rõ loại kiểm nhận ở nơi hoàn: chỉ nhận số kiện, kiểm niêm phong, hay kiểm từng món. Kho nhận lại vỏ kiện không tự chứng minh đủ nội dung hoặc hàng đủ điều kiện bán. Nhập tồn, đánh giá chất lượng và hoàn tiền khách là các kết quả khác, chỉ nằm trong dịch vụ nếu đã được chỉ rõ.

### 6.2. Bốn mốc không được gộp

- **Đề nghị hoàn:** có yêu cầu, có thể đang chờ quyết định.
- **Phê duyệt hoàn:** có quyền thực hiện theo chỉ dẫn; hàng chưa chắc đã rời nơi giữ hiện tại.
- **Đang vận chuyển hoàn:** có diễn biến thực tế trong chặng ngược, với phạm vi và bên nhận giữ.
- **Đã nhận hoàn:** nơi nhận được chỉ định đã chấp nhận phạm vi hàng theo bằng chứng; các ngoại lệ còn lại vẫn được theo dõi.

Nếu nơi hoàn chỉ nhận K-A và từ chối K-B do hồ sơ không khớp, chỉ K-A đủ điều kiện kết thúc phần bàn giao đó. K-B phải có nơi giữ và người xử lý tiếp; không xóa khỏi danh sách để báo “đã hoàn đủ”.

Tiền COD chưa từng thu không trở thành một khoản hoàn tiền. COD đã thu trước khi phát sinh dịch vụ thu hồi cũng không tự đảo thành số âm khi kiện đi ngược; cần luồng tài chính và phê duyệt tương ứng. Giữ liên kết để đối chiếu nhưng không trộn hàng hoàn với tiền hoàn.

## 7. Mô hình luồng phải giữ được phần hàng chưa xong

Sơ đồ dưới đây minh họa các quyết định của một cấu hình có lấy hàng và cho phép chuyển hoàn. Đây là luồng công việc, không phải yêu cầu một trường trạng thái duy nhất phải chứa mọi ý nghĩa.

```mermaid
flowchart TD
    A["Yêu cầu và cấu hình dịch vụ"] --> B["Xác minh điều kiện nhận"]
    B --> C["Chấp nhận bàn giao từng kiện"]
    B --> X["Chưa nhận: xử lý hoặc hủy theo quy tắc"]
    C --> D["Vận chuyển và xác nhận đích chặng"]
    D --> E["Tạo lần giao đúng chỉ dẫn"]
    E --> F{"Kết quả từng kiện?"}
    F -->|"Được nhận"| G["Ghi POD và kết quả giao"]
    F -->|"Chưa giao"| H["Ghi lý do và bên giữ kiện"]
    H --> I["Quyết định giao lại hoặc điều chỉnh"]
    I --> E
    H --> J["Phê duyệt hoàn đúng phạm vi"]
    J --> K["Vận chuyển hoàn về nơi chỉ định"]
    K --> L["Xác nhận nhận hoàn hoặc mở chênh lệch"]
    G --> M["Đối chiếu phần việc và tiền còn mở"]
    L --> M
```

Có thể theo dõi các chiều riêng thay vì ép vào một nhãn tổng:

| Chiều theo dõi | Ví dụ giá trị/câu hỏi | Căn cứ chính |
| --- | --- | --- |
| Phạm vi dịch vụ | Yêu cầu đã được chấp thuận tới đâu, phiên bản nào? | Cấu hình và chỉ dẫn được duyệt |
| Vị trí và nhận giữ | Kiện đang ở điểm nào, bên nào được xác nhận giữ? | Bàn giao và diễn biến theo phạm vi |
| Kết quả công việc | Lấy đủ chưa, chặng xong chưa, lần giao có kết quả gì? | Bằng chứng công việc tương ứng |
| Ngoại lệ | Thiếu, từ chối, chờ xác minh, ai phải hành động? | Hồ sơ sai lệch và phân công |
| Chứng từ | Đủ căn cứ kết thúc bước nào, có mâu thuẫn không? | POD, biên bản, xác nhận đối tác |
| Tiền | Phải thu, đã thu, đã nộp và chuyển trả đến đâu? | Giao dịch và bảng kê có xác nhận |

Trạng thái tổng của vận đơn phải được suy từ các kiện và chính sách công khai. “Một kiện giao, một kiện đã nhận hoàn” là kết quả hỗn hợp; không nên biến thành “giao thành công toàn bộ”. Có thể đóng phạm vi vận chuyển cho các kiện đã có kết quả cuối, trong khi hồ sơ chênh lệch tiền vẫn mở. Tên gọi cuối cùng tùy mô hình, nhưng không được làm mất ý nghĩa đó.

## 8. Dữ liệu và quy tắc sự kiện để phạm vi không bị lệch

Một bộ hồ sơ có thể gồm các nhóm dữ liệu sau; đây là sản phẩm phân tích nghiệp vụ, không phải schema kỹ thuật chuẩn bắt buộc.

| Nhóm | Nội dung tối thiểu cần xác định cho bài toán |
| --- | --- |
| Cấu hình đã chấp thuận | Mã/phiên bản, phần việc, điểm đầu/cuối, giới hạn, giao tách, COD, xử lý giao lại/hoàn |
| Phạm vi thực hiện | Mã đơn, vận đơn, danh sách kiện, nguồn yêu cầu và quan hệ giữa chúng |
| Bàn giao | Bên giao/nhận, địa điểm, phạm vi dự kiến/thực nhận/từ chối, tình trạng và bằng chứng |
| Lần giao | Định danh lần thực hiện, kiện tham gia, kết quả mỗi kiện, lý do và POD |
| Chỉ dẫn thay đổi | Người có quyền, thời điểm hiệu lực, phần hàng bị tác động và quyết định thay thế |
| Chặng hoàn | Liên kết luồng đi, quyết định hoàn, nơi nhận được duyệt, các mốc nhận giữ và kết quả |
| Tiền | Khoản phải thu theo điều kiện, khoản thu thực tế, bên thu, bảng kê nộp, xác nhận thực nhận và sai lệch |
| Sự kiện | Định danh và nguồn, thời điểm xảy ra/tiếp nhận, đối tượng, hành động, bằng chứng và kết quả áp dụng |

**Quét trùng:** lưu dấu vết tiếp nhận nhưng không nhân đôi hành động nghiệp vụ khi cùng một sự kiện được gửi lại. Không chỉ so mã kiện để loại trùng, vì cùng kiện có nhiều lần quét hợp lệ ở các công đoạn. Nếu hai bản mang cùng mã sự kiện nhưng dữ kiện mâu thuẫn, cần hồ sơ xung đột, không chọn tùy tiện một bản để ghi đè.

**Sai thứ tự:** mốc “đang giao” xảy ra trước POD nhưng tải lên sau không được tự kéo kiện đã giao quay về đang giao. Tuy vậy, cũng không chỉ sắp theo đồng hồ thiết bị rồi coi mọi thứ đúng. Cần kiểm tra quan hệ giữa sự kiện, phạm vi lần giao, hiệu lực chỉ dẫn và căn cứ; đồng hồ sai hoặc bằng chứng xung đột phải được xử lý rõ.

**Mất kết nối:** trước khi có dữ liệu xác minh, hiển thị mức chắc chắn phù hợp. Không biến “máy chủ chưa nhận POD” thành “chắc chắn chưa giao”, cũng không nhận lời báo miệng như đã đủ hồ sơ. Khi đồng bộ lại, giữ cả mốc xảy ra và mốc tiếp nhận để giải thích chậm cập nhật.

**Thay đổi cấu hình:** yêu cầu đổi địa chỉ hoặc thêm chuyển hoàn phải có quyền và hiệu lực. Không áp phiên bản dịch vụ mới ngược lên lịch sử để làm những công việc cũ bỗng trở thành “đã bao gồm”. Nếu thay đổi tác động phần hàng đã nhận, cần xác định ai chấp thuận và cách hoàn tất phần còn mở.

**Mốc cam kết:** phân biệt thời gian đến lấy, thời gian vận chuyển và thời gian giao; chốt phạm vi theo kiện hay vận đơn. Điều kiện tạm dừng tính, ngày làm việc hoặc trường hợp loại trừ phải dựa vào quy tắc đã thống nhất. Sự kiện được nhập muộn không được tùy ý dùng để làm đẹp thời gian thực hiện; phải theo cách đo đã chốt và giữ lịch sử sửa.

## 9. Ví dụ hoàn chỉnh: nhận hai kiện, giao một kiện, hoàn một kiện

### 9.1. Cấu hình dịch vụ đã được chấp thuận

Cửa hàng S đặt dịch vụ `DV-02` với nhà vận chuyển V. Kho lấy là `W-S`; kho nhận hoàn được chỉ định là `W-R`, không cùng địa chỉ với W-S. S là bên quyết định giao lại/hoàn trong phạm vi đã thỏa thuận; V điều phối thực hiện và giữ liên kết bằng chứng.

Quy tắc của tình huống:

- S chuẩn bị kiện đã đóng gói, có mã; V nhận tại cửa xuất theo xác nhận thực nhận từng kiện. Không bao gồm lấy sản phẩm từ kệ, lắp đặt hoặc mở kiện kiểm hàng.
- Cho phép giao từng kiện nguyên vẹn; COD được phân bổ trước, chỉ thu phần kiện được người nhận chấp nhận theo điều kiện giao.
- Sau lần giao chưa thành công, V xin chỉ dẫn; không mặc định mọi lần thất bại đều hoàn.
- Khi S duyệt hoàn, V đưa đúng kiện về W-R. Kết thúc chặng hoàn bằng xác nhận tiếp nhận của W-R theo mức kiểm số kiện và niêm phong; không tự xác nhận chất lượng sản phẩm bên trong.
- Phí dịch vụ do S thanh toán riêng, không nằm trong số COD và không được tự khấu trừ vào tiền nhân viên phải nộp trong ví dụ.

Đơn `DH-5501`, vận đơn đi `VD-5501` có ba kiện dự kiến:

| Kiện | Phần hàng quy ước | COD kế hoạch | Tình trạng tại lịch lấy |
| --- | --- | ---: | --- |
| K-A | Nhóm hàng A | 300.000 đồng | Sẵn sàng, V chấp nhận |
| K-B | Nhóm hàng B | 450.000 đồng | Sẵn sàng, V chấp nhận |
| K-C | Nhóm hàng C | 250.000 đồng | Chưa sẵn sàng, vẫn ở W-S |
| Tổng dự kiến | Ba kiện | 1.000.000 đồng | Chỉ hai kiện thực nhận |

Sau đó S hủy phần K-C trước khi V nhận. Hủy này được ghi đúng phạm vi K-C; không hủy luôn công việc đang thực hiện cho K-A và K-B. Quan hệ dự kiến với vận đơn được giữ trong lịch sử, còn danh sách thực nhận chỉ gồm A và B.

### 9.2. Nhật ký và quyết định theo bằng chứng

Các mốc D0, D1, D2 chỉ biểu thị thứ tự ngày học tập; không tạo cam kết thời gian cho một dịch vụ thực tế.

| Mốc | Diễn biến và bằng chứng | Kết quả được phép ghi | Việc còn mở |
| --- | --- | --- | --- |
| D0, lấy hàng | Biên bản BG-01 xác nhận V nhận K-A và K-B; K-C ghi chưa nhận | Lấy xong cho A/B; C vẫn ở S | Quyết định phần C và vận chuyển A/B |
| D0, sau lấy | S hủy phần C khi xác minh C chưa bàn giao | Đóng yêu cầu chưa thực hiện cho C | Không có chặng hoàn C |
| D1, nhận đích | Kho phát chấp nhận A/B theo BG-02 | Chặng đến kho phát hoàn tất cho hai kiện | Giao người nhận vẫn chưa xong |
| D1, lần LG-01 | A giao thành công, POD-A xác nhận đúng kiện; khoản THU-A là 300.000 đồng | A có kết quả giao và một khoản thực thu | Nộp/đối soát tiền A |
| D1, cùng LG-01 | B không giao vì người nhận vắng; ghi lý do và bên đang giữ | Kết thúc chi tiết lần giao B với kết quả chưa thành công | Chờ chỉ dẫn; B chưa tự hoàn |
| D1, đồng bộ | Thiết bị gửi lại cùng sự kiện của POD-A và THU-A | Không tăng số lần giao hoặc tổng thực thu | Giữ dấu vết gửi lại |
| D1, bản tin muộn | Bản phân công trước LG-01 tới máy chủ sau POD-A | Bổ sung lịch sử, không lùi A sang đang giao | Xác minh nếu dữ kiện có xung đột |
| D2, LG-02 | B giao lại theo chỉ dẫn; khách từ chối, không thu COD | Giữ hai kết quả lần giao B, B vẫn do V giữ | S quyết định bước tiếp |
| D2, duyệt hoàn | S chấp thuận đưa B về W-R, hồ sơ H-01 | B được phép vào công việc hoàn | Chưa ghi đã nhận hoàn |
| Sau đó, chặng ngược | V nhận và vận chuyển B theo bảng kê hoàn | B đang trên chặng về W-R | Chờ xác nhận của W-R |
| Nhận hoàn | W-R xác nhận nhận K-B, niêm phong theo mức kiểm đã chốt | Chặng hoàn B kết thúc theo phạm vi đó | Nếu cần, đánh giá nội dung/chất lượng là việc khác |
| Kỳ nộp tiền | Quỹ xác nhận thực nhận 290.000 đồng cho khoản THU-A | Đã nộp được xác nhận 290.000 đồng | Chênh lệch 10.000 đồng cần xử lý |

Không cộng K-C vào hàng đang nằm trong mạng, không coi 450.000 đồng dự kiến của B là tiền bị mất và không lập khoản “hoàn COD 450.000” vì B chưa từng phát sinh thực thu.

### 9.3. Sản phẩm đầu ra để vận hành cùng hiểu

Bảng nghiệm thu phạm vi tại thời điểm sau nhận hoàn:

| Đối tượng | Lấy/vận chuyển đi | Kết quả giao | Chuyển hoàn | COD và việc còn mở |
| --- | --- | --- | --- | --- |
| K-A | Đã thực nhận, đã đến kho phát | Đã giao trong LG-01, POD-A | Không có yêu cầu hoàn | Thực thu 300.000; quỹ nhận 290.000; chênh 10.000 |
| K-B | Đã thực nhận, đã đến kho phát | Hai lần chưa thành công; chưa có POD giao thành công | Đã nhận hoàn tại W-R theo H-01 | Thực thu 0; không phát sinh khoản phải nộp từ B |
| K-C | Chưa nhận; hủy phần việc trước thực nhận | Không tạo lần giao | Không tạo chặng hoàn | Thực thu 0; không phát sinh thiếu nộp |
| VD-5501 | Thực nhận hai trong ba kiện dự kiến; có lịch sử xử lý C | Kết quả hỗn hợp, không giao thành công toàn bộ | Một kiện đã nhận hoàn | Phần vận chuyển đã có kết quả; hồ sơ tiền còn chênh |
| DH-5501 | Theo từng phần hàng | A đã giao, B hoàn, C hủy | Liên kết đúng phần B | Kết quả thương mại của B do quy trình riêng quyết định |

Đối chiếu số kiện đã vào mạng tại thời điểm này:

```text
Thực nhận = Đã giao người nhận + Đã nhận hoàn + Còn trong mạng/chưa có kết quả cuối
2         = 1                 + 1            + 0
```

Công thức trên chỉ áp dụng cho bộ kiện trong ví dụ không có tách/gộp, mất hoặc xử lý cuối khác. Với mạng thực tế có thêm kết quả, phải khai báo đầy đủ các nhóm và quy tắc bảo toàn; không ép chênh lệch vào một nhóm để làm tổng cân.

Đối chiếu tiền:

```text
Thực thu đã xác nhận của A/B/C = 300.000 + 0 + 0 = 300.000 đồng
Nộp được quỹ xác nhận         = 290.000 đồng
Chênh lệch cần xử lý          = 300.000 - 290.000 = 10.000 đồng
```

Số 700.000 đồng COD kế hoạch của B/C không phải tiền thực thu chưa nộp. Chênh 10.000 đồng cũng chưa tự nói ai gian lận hoặc phải chịu bồi thường; hồ sơ cần giao đúng bên tra soát, căn cứ và quyết định xử lý.

### 9.4. Vì sao thiết kế như vậy và xử lý biên

1. **Tách dự kiến khỏi thực nhận:** giữ được lý do K-C không tham gia mạng mà không làm mất lịch sử đơn ba kiện; đồng thời không đẩy trách nhiệm giữ C sang V.
2. **Nghiệm thu theo kiện và lần giao:** POD-A chỉ kết thúc giao A; hai lần B chưa thành công được giữ riêng để giải thích vì sao có quyết định hoàn.
3. **Địa chỉ hoàn có quyền và hiệu lực:** W-R là nơi được duyệt, không tự quay về W-S. Hồ sơ H-01 cho biết ai cho phép và mức kiểm nhận nào đủ kết thúc.
4. **Tách hàng khỏi tiền:** B đã hoàn không khiến A mất kết quả giao; vận chuyển xong không che chênh lệch quỹ 10.000 đồng.

Trường hợp biên: khi đang chờ nhận hoàn, một bản tin cũ ghi “B đang giao” mới tới. Nếu đó là sự kiện trước quyết định H-01 và khớp lịch sử, lưu nó như dữ kiện đến muộn; không tự mở LG-03 và không hủy công việc hoàn. Nếu bản tin nói B thực sự đã giao sau khi có H-01, đây là xung đột cần xác minh với bên thực hiện, POD và nơi giữ hàng; không được áp quy tắc “trạng thái cao hơn thắng” để che mâu thuẫn.

Trường hợp khác: W-R chưa mở cửa và V mới đến cổng. Mốc đến nơi chưa đủ để ghi B đã nhận hoàn. Phải giữ bên đang giữ B, bằng chứng lần đến và phương án tiếp theo; nếu lịch hẹn bị lỡ thì xử lý theo quy tắc dịch vụ, không tạo chữ ký hoặc thời điểm nhận thay.

## 10. Viết tiêu chí nghiệm thu từ ranh giới đã chốt

Bảng dưới đây dùng cấu hình DV-02 của ví dụ, không sao chép nguyên sang mọi sản phẩm.

| Mã | Given: dữ kiện trước đó | When: sự việc | Then: kết quả cần kiểm chứng |
| --- | --- | --- | --- |
| AC-01 | Có ba kiện dự kiến; C chưa sẵn sàng | V xác nhận chỉ nhận A/B | Tập thực nhận có A/B; C vẫn chưa nhận, có lý do và người xử lý |
| AC-02 | A/B đã nhận; C xác minh chưa nhận | S hủy phần C | Chỉ đóng phần C; không làm mất công việc A/B và không tạo hoàn C |
| AC-03 | Xe đến kho phát nhưng chưa có xác nhận nhận | Ghi mốc đến địa điểm | Chưa nghiệm thu nhận đủ kiện theo BG-02 |
| AC-04 | Chỉ A có POD trong LG-01 | Xác nhận kết quả | A hoàn tất giao; B chưa giao; vận đơn không thành công toàn bộ |
| AC-05 | POD-A/THU-A đã được tiếp nhận | Gửi lại cùng sự kiện và dữ kiện | Chỉ một kết quả giao, một khoản thu 300.000; có dấu vết gửi lại |
| AC-06 | A đã có POD; phân công trước đó đến muộn | Nhận bản tin cũ | Lịch sử được nối đúng; không lùi kết quả A hay tạo lần giao mới |
| AC-07 | B chưa giao, chưa có quyết định hoàn | Kết thúc lần giao thất bại | Có nơi giữ và chủ thể chờ quyết định, chưa ghi đang hoàn/đã hoàn |
| AC-08 | H-01 duyệt hoàn B về W-R | Chặng hoàn mới được lập | Giữ liên kết B và chỉ dẫn; không coi lập kế hoạch là nhận hoàn |
| AC-09 | B đến W-R nhưng chưa bàn giao được | Ghi mốc đến | Vẫn giữ trách nhiệm nhận giữ được xác nhận hiện hành, mở việc tiếp theo |
| AC-10 | W-R xác nhận đúng B theo mức kiểm đã chốt | Nghiệm thu nhận hoàn | Chỉ đóng phạm vi chuyển hoàn B; không tự xác nhận chất lượng hay hoàn tiền |
| AC-11 | Thực thu 300.000, quỹ nhận 290.000; không có khấu trừ được duyệt | Đối chiếu kỳ nộp | Chênh 10.000; không sửa COD kế hoạch hoặc số thực thu cho khớp |

Một tiêu chí tốt không chỉ nói “cập nhật đúng trạng thái”. Nó phải chỉ rõ đối tượng, bằng chứng, kết quả được phép và kết quả phải bị chặn. Với dữ liệu chưa đủ, kết quả đúng có thể là “chờ xác minh, có người xử lý”, không bắt buộc phải tự chọn một kết luận hoàn tất.

## Lỗi thường gặp và cách sửa

| Cách mô tả sai hoặc thiếu | Hệ quả thực tế | Cách sửa |
| --- | --- | --- |
| “Lấy hàng là đơn vị vận chuyển làm tất cả trước khi xe đi” | Nhân viên phải đóng gói/bốc xếp ngoài năng lực hoặc tranh chấp tại điểm lấy | Liệt kê người thực hiện từng thao tác và điều kiện kiện sẵn sàng |
| “Vận chuyển đến kho là giao hàng xong” | Khách chưa nhận nhưng chăm sóc khách báo hoàn tất | Phân biệt đích chặng với người nhận cuối, dùng bằng chứng tương ứng |
| “Lấy/giao theo vận đơn, không cần chi tiết kiện” | Nhận thiếu hoặc giao một phần bị che | Có tập dự kiến, thực nhận, kết quả từng kiện và quy tắc tổng hợp |
| “Giao thất bại chuyển thẳng sang đã hoàn” | Mất theo dõi nơi giữ và bỏ qua quyết định của bên có quyền | Tách kết quả lần giao, quyết định hoàn, chặng ngược và xác nhận nhận hoàn |
| “Nhà thầu báo thành công thì đóng toàn dịch vụ” | Không có POD hoặc không biết mã báo cáo tương ứng kiện nào | Chốt ý nghĩa sự kiện, quan hệ mã và mức bằng chứng trước khi nghiệm thu |
| “Hoàn về thì tự đảo toàn bộ COD” | Sinh khoản hoàn tiền chưa từng thu hoặc xóa tiền đã thu của kiện khác | Liên kết hàng và giao dịch nhưng theo dõi nghĩa vụ tiền riêng |
| “Bản tin cuối cùng luôn đúng” | Mạng chậm làm hồi sinh lần giao hoặc kéo lùi kiện đã nhận hoàn | Kiểm quan hệ sự kiện, hiệu lực chỉ dẫn và bằng chứng; có nhánh xung đột |

## Bài thực hành

Các bài dưới đây là tình huống độc lập, không cộng chung số kiện hoặc số tiền với ví dụ DH-5501.

### Bài 1. Chỉ mua chặng liên kho

Khách Q tự đưa bốn kiện đến cửa nhận kho A. Hợp đồng dịch vụ của tình huống chỉ bao gồm vận chuyển A đến cửa nhận kho B và bàn giao cho nhân sự kho được Q chỉ định. Không bao gồm đến lấy tại Q, dỡ lên kệ, giao cuối hoặc COD. Nhân viên kho B xác nhận nhận ba kiện; kiện thứ tư chưa xác định thực nhận.

Hãy lập bảng phạm vi lấy/vận chuyển/giao cuối/chuyển hoàn; nêu bằng chứng kết thúc cho từng phần có trong dịch vụ và ba kết luận không được phép đưa ra. Đề xuất hồ sơ cho kiện thứ tư, chỉ rõ điều gì đã biết và điều gì còn phải xác minh.

### Bài 2. Đến kho hoàn nhưng chưa được chấp nhận

Vận đơn có hai kiện X và Y đã được duyệt chuyển hoàn tới kho R. Lúc giao lại, R nhận X, còn Y bị từ chối do mã trên nhãn không khớp hồ sơ. Nhân viên vận chuyển vẫn giữ Y; không có xác nhận nội dung bên trong X. Điều kiện trong bài chỉ cho đóng chặng hoàn sau xác nhận của R theo từng kiện.

Hãy viết bảng kết quả X/Y ở thời điểm đó, dữ kiện cần lưu cho Y và hai tiêu chí Given–When–Then ngăn việc đóng toàn vận đơn. Phân biệt việc nhận hoàn X với nhập tồn bán hoặc quyết định hoàn tiền.

### Bài 3. Giao đủ không có nghĩa nộp đủ

Hai kiện M và N có COD phân bổ lần lượt 180.000 và 220.000 đồng. Có POD hợp lệ và khoản thu đã xác nhận cho cả hai. Nhân viên giao gửi lại cùng sự kiện thu của M sau khi mất mạng; quỹ chỉ xác nhận nhận 390.000 đồng cho cả đợt. Phí dịch vụ thanh toán riêng; không có khoản khấu trừ nào được phê duyệt.

Hãy tính thực thu hợp lệ và chênh lệch, mô tả dữ liệu không được nhân đôi, phần việc hàng có thể kết thúc và phần việc tiền phải giữ mở. Thêm cách xử lý nếu sự kiện gửi lại của M mang cùng mã nhưng số tiền đổi thành 190.000 đồng.

### Bài 4. Hủy trong lúc thiết bị chưa đồng bộ

Dịch vụ giả định `DV-17` có lấy hai kiện P/Q tại kho S và giao cuối; không có COD. Quy tắc đã chấp thuận: kiện chưa thực nhận có thể hủy phần việc chưa làm; kiện đã thực nhận phải giữ được người đang giữ và có chỉ dẫn hợp lệ cho chặng tiếp theo. Dịch vụ chuyển hoàn chỉ được mở khi chủ hàng duyệt nơi nhận; kết thúc bằng xác nhận nhận từng kiện, chỉ kiểm số kiện và niêm phong.

Nhật ký đã được các bên xác minh sau khi đồng bộ:

| Mốc | Sự kiện và bằng chứng |
| --- | --- |
| 09:00 | Nhân viên V và S ký biên bản nhận P; Q chưa sẵn sàng, vẫn ở S. Thiết bị V mất mạng nên biên bản chưa tới máy chủ. |
| 09:10 | S yêu cầu hủy cả P/Q. Máy chủ đang hiển thị chưa nhận kiện nào; chưa có xác nhận xử lý hủy. |
| 09:25 | Sau khi kiểm tra với V, người có quyền của S duyệt trả P tới kho R; Q được hủy trước thực nhận. V tiếp tục giữ P. |
| 10:00 | Biên bản nhận P lúc 09:00 mới tới máy chủ, không có lần nhận P mới. |
| 11:00 | V đến cổng R với P nhưng chưa có người tiếp nhận. |
| 11:15 | R ký nhận đúng P, xác nhận niêm phong còn nguyên theo phạm vi đã thỏa thuận. Không mở kiểm sản phẩm. |

Hãy lập bảng P/Q tại ba mốc 09:10, 11:00 và 11:15, gồm phần việc đã xác nhận, bên nhận giữ và phần việc còn mở. Ở mốc 09:10, phân biệt thông tin máy chủ đang có với diễn biến vật lý được xác minh về sau; không đòi hệ thống tự biết chứng từ chưa nhận. Viết ba tiêu chí Given–When–Then để chặn hủy sau nhận như thể chưa nhận, chặn đóng hoàn tại cổng và chặn suy ra chất lượng hàng từ xác nhận niêm phong. Nêu cách tiếp nhận bản tin 10:00 để không sinh thêm lần lấy hoặc một chặng hoàn giả cho Q.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bài 1.** Ma trận phạm vi cần tách dịch vụ vận chuyển được mua khỏi các việc không được mua:

   | Phần việc | Phạm vi trong bài | Điều kiện nghiệm thu |
   | --- | --- | --- |
   | Đến lấy tại Q | Không bao gồm; Q tự đưa hàng tới A | Không tạo kết quả đã hoàn thành dịch vụ đến lấy tại Q |
   | Vận chuyển A–B | Có; bàn giao tại cửa nhận B cho nhân sự được chỉ định | Xác nhận nhận đúng phạm vi từng kiện tại B; hiện mới có ba kiện |
   | Giao cuối hoặc dỡ lên kệ | Không bao gồm | Không dùng xác nhận tại cửa B làm bằng chứng thực hiện các việc này |
   | Chuyển hoàn | Chưa được đặt hay phê duyệt trong dữ kiện | Không tự mở hoặc đóng hoàn cho kiện thứ tư |

   Không kết luận khách cuối đã nhận, COD đã thu hoặc hàng đã lên kệ. Ba kiện được B nhận có thể kết thúc chặng theo phạm vi được xác nhận; kiện thứ tư vẫn là ngoại lệ. Hồ sơ cần đối chiếu danh sách dự kiến, bằng chứng nhận tại A, thực xuất A, thực nhận B, nơi giữ được xác nhận cuối, thời điểm và người được giao tra soát. Đề chưa xác nhận hàng đã nhận đủ tại A, nên chưa đủ căn cứ quy thiếu tại B cho một bên cụ thể. Giữ mức chưa chắc chắn này thay vì tự điền một mốc nhận đủ.

2. **Bài 2.** Bảng kết quả đúng phạm vi:

   | Kiện | Kết quả nhận hoàn | Bên giữ được xác nhận | Việc còn mở |
   | --- | --- | --- | --- |
   | X | R đã nhận theo mức kiểm của bài | R | Nội dung, chất lượng, nhập tồn bán hoặc hoàn tiền nếu có quy trình riêng |
   | Y | Chưa được R chấp nhận | Nhân viên vận chuyển | Xác minh mã và hồ sơ, chỉ dẫn tiếp theo, bàn giao hợp lệ |

   Hồ sơ Y cần mã trên nhãn, mã kỳ vọng, vận đơn/hồ sơ hoàn liên kết, lý do từ chối, thời điểm, nơi giữ, bằng chứng và người có quyền sửa liên kết. Hai tiêu chí mẫu: **Given** R chỉ xác nhận X, **When** ghi nhận bàn giao, **Then** chỉ đóng phần X, giữ Y và kết quả chưa nhận đủ; **Given** Y bị từ chối vì không khớp mã, **When** nhân viên tới địa điểm hoàn, **Then** lưu lần đến và ngoại lệ, không tạo nhận hoàn Y hay đóng đủ vận đơn. Nhận X chỉ kết thúc phạm vi bàn giao đã chốt, vì không có kiểm nội dung để kết luận bán được hoặc quyết định tài chính để hoàn tiền.

3. **Bài 3.** Thực thu hợp lệ là 180.000 + 220.000 = **400.000 đồng**; chênh với quỹ là 400.000 − 390.000 = **10.000 đồng**. Bản gửi lại cùng sự kiện không tăng khoản thu, số lần giao hay số POD. Kết quả giao M/N có thể được nghiệm thu đúng phạm vi, nhưng đối soát nộp tiền còn mở và phải gắn khoản thiếu với đợt nộp, người/bộ phận tra soát. Cùng mã sự kiện mà khác số tiền là xung đột cần xác minh và lưu dấu vết sửa hợp lệ; không tự đổi 180.000 thành 190.000 hoặc thêm một khoản thu mới. Bằng chứng giao được giữ nguyên vì sai lệch tiền không tự phủ định việc khách đã nhận hàng.

4. **Bài 4.** Diễn biến được tái dựng theo chứng từ đã xác minh như sau:

   | Mốc/kiện | Phần việc đã xác nhận về sau | Bên đang giữ vật lý theo bằng chứng | Việc còn mở tại mốc đó |
   | --- | --- | --- | --- |
   | 09:10, P | Đã nhận lúc 09:00; mới có yêu cầu hủy | V | Máy chủ chưa có chứng từ nên phải xác minh việc nhận trước khi chốt hủy; chưa có chỉ dẫn trả đã duyệt |
   | 09:10, Q | Chưa thực nhận; mới có yêu cầu hủy | S | Chờ xác nhận xử lý phần hủy trước nhận |
   | 11:00, P | Đã duyệt trả về R; đã đến cổng | V | Chờ R tiếp nhận, chưa đóng chặng hoàn |
   | 11:00, Q | Đã xác nhận hủy trước nhận lúc 09:25 | S | Không còn việc vận chuyển thuộc yêu cầu này; không có chặng hoàn |
   | 11:15, P | R nhận đúng kiện và niêm phong; đóng phạm vi chặng hoàn | R | Không tự kết luận nội dung/chất lượng hay nhập tồn bán |
   | 11:15, Q | Không thay đổi kết quả hủy trước nhận | S | Không tạo thêm công việc từ bản tin muộn của P |

   Ở 09:10, máy chủ chỉ biết có yêu cầu hủy và chưa nhận biên bản; “chưa có dữ liệu nhận” không chứng minh “chưa từng nhận”. Bảng trên là góc nhìn tái dựng sau xác minh, không phải đòi hỏi màn hình lúc đó hiển thị ngay dữ kiện chưa đến. Khi biên bản đến lúc 10:00, nối nó với đúng sự kiện nhận P lúc 09:00, lưu hai mốc thời gian và giữ chỉ dẫn trả đã duyệt lúc 09:25. Không tạo lần nhận mới, không coi P chưa từng vào mạng và không áp sự kiện P lên Q.

   Ba tiêu chí mẫu: **Given** yêu cầu hủy đến khi chưa có biên bản nhận, **When** bằng chứng xác minh P đã nhận trước yêu cầu, **Then** xử lý P theo nhánh sau nhận và chỉ dẫn có quyền, không xóa lịch sử như hủy trước nhận; **Given** P đang trên chặng hoàn được duyệt, **When** V đến cổng R nhưng R chưa tiếp nhận, **Then** giữ bên đang giữ là V và chặng chưa kết thúc; **Given** R chỉ nhận số kiện và kiểm niêm phong, **When** ký nhận P, **Then** đóng đúng phạm vi bàn giao, không tự xác nhận nội dung, chất lượng hoặc nhập tồn bán. Không có COD nên không phát sinh khoản thu, nộp hoặc hoàn COD giả.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phạm vi chặng kết thúc tại kho đích có thể đã hoàn thành nhưng dịch vụ giao cuối vẫn chưa hoàn thành?
2. Một yêu cầu lấy có năm kiện dự kiến nhưng chỉ bốn kiện được chấp nhận. Cần giữ những tập dữ liệu nào để không xóa dấu vết kiện chưa nhận?
3. Phê duyệt hoàn, hàng đến cổng kho hoàn và bên nhận ký tiếp nhận khác nhau ở điều kiện kết thúc nào?
4. Cho phép giao một phần theo kiện có tự bao gồm quyền mở kiện để người nhận chọn một số món không? Vì sao?
5. Vì sao bản phân công đến muộn sau POD không được tự tạo lại lần giao hoặc kéo lùi kết quả, dù có thời điểm máy chủ mới hơn?
6. Một kiện đã nhận hoàn trong khi khoản COD của kiện khác còn thiếu nộp. Có thể dùng việc hoàn đó để tự đóng hồ sơ tiền không?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. Kho đích là bên nhận của một chặng, không mặc nhiên là người nhận cuối. Xác nhận tại kho chỉ chứng minh đúng phạm vi bàn giao chặng; giao cuối còn cần lần giao, đúng bên nhận và bằng chứng tương ứng.
2. Giữ danh sách năm kiện dự kiến, bốn kiện thực nhận có định danh và bằng chứng, cùng kiện chưa nhận, lý do, nơi giữ và bên xử lý. Không hạ danh sách dự kiến xuống bốn để xóa nhu cầu chưa thực hiện; một kiện chưa nhận không tự trở thành kiện hoàn.
3. Phê duyệt trao quyền mở công việc theo chỉ dẫn, đến cổng chứng minh lần đến, còn ký tiếp nhận theo phạm vi đã chốt mới đủ kết thúc bàn giao hoàn. Nếu chỉ nhận một phần thì chỉ phần đó được nghiệm thu; phần còn lại vẫn có bên giữ và việc xử lý.
4. Không. Nhận một số kiện nguyên vẹn khác với nhận một số món trong kiện; mở kiểm cần quyền, quy trình kiểm đếm, đóng lại, nhận giữ và phân bổ tiền riêng. Suy thêm quyền này có thể làm thay đổi phạm vi dịch vụ chưa được chấp thuận.
5. Thứ tự tiếp nhận không phải thứ tự xảy ra. Phải nối sự kiện với đúng lần giao và bằng chứng, kiểm hiệu lực chỉ dẫn rồi bổ sung lịch sử; nếu dữ kiện xung đột thì mở xác minh, không lấy bản đến sau làm kết luận tự động.
6. Không. Kết quả hàng hoàn và nghĩa vụ nộp tiền là hai phạm vi khác nhau. Chỉ đối chiếu khoản thực thu, khoản nộp được xác nhận và điều chỉnh được duyệt mới đủ căn cứ xử lý hồ sơ tiền; hoàn kiện chưa từng thu cũng không tạo khoản tiền hoàn.

</details>

## Checklist nghiệm thu

- [ ] Cấu hình dịch vụ nêu rõ công việc bao gồm và loại trừ cho từng công đoạn.
- [ ] Mỗi điểm đầu/cuối xác định được địa điểm, bên giao/nhận và mức kiểm cần có.
- [ ] Tập kiện dự kiến, thực nhận và chưa nhận được giữ riêng, đối chiếu theo định danh.
- [ ] Kết quả giao liên kết đúng kiện, lần giao và POD; giao một phần không đóng nhầm cả vận đơn.
- [ ] Sau lần giao chưa thành công vẫn xác định được bên giữ kiện, người quyết định và việc tiếp theo.
- [ ] Chuyển hoàn có chỉ dẫn hợp lệ, đúng nơi nhận; đến địa điểm không tự thành đã nhận hoàn.
- [ ] Nhận hoàn theo số kiện/niêm phong không tự xác nhận nội dung, chất lượng, tồn bán hay hoàn tiền.
- [ ] Bản tin trùng/muộn và tình huống mất mạng có quy tắc đối chiếu; không nhân đôi hoặc xóa lịch sử.
- [ ] COD kế hoạch, thực thu, nộp được xác nhận và chuyển trả được tách; chênh lệch còn chủ thể xử lý.
- [ ] Thay đổi phạm vi có quyền và hiệu lực, không ghi lùi cấu hình mới lên công việc đã thực hiện.

## Ghi nhớ khi chốt phạm vi

Đừng bắt đầu bằng việc chọn bốn trạng thái có tên giống bốn công đoạn. Hãy bắt đầu bằng **kiện nào, được làm việc gì, từ ai đến ai, trong điều kiện nào và bằng chứng nào đủ để kết thúc**. Sau đó mới thiết kế các công việc, sự kiện và cách tổng hợp.

Một mô tả phạm vi đủ tốt phải vẫn giải thích được vận hành khi chỉ nhận một phần, giao một phần, bản tin gửi lặp, lịch sử đến muộn, mất mạng hoặc tiền không khớp. Nó không kết thúc mọi nghĩa vụ chỉ vì một màn hình đổi sang màu xanh; cũng không mở công việc hoàn cho một kiện chưa từng rời người gửi.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): tham khảo mô hình chia sẻ dữ liệu sự kiện để mô tả đối tượng, thời điểm và bối cảnh vận hành giữa các ứng dụng. Đây không phải nguồn quy định về COD, số lần giao hay phạm vi DV-02 của ví dụ.
- [GS1 — Logistic Label Guideline](https://ref.gs1.org/guidelines/logistic-label/): tra cứu cách định danh và dùng thông tin đơn vị logistics trong công việc gửi/nhận; định danh giúp nối bằng chứng với đúng đối tượng, không thay cho điều kiện nghiệm thu dịch vụ.
- [UNECE UN/CEFACT — Integrated Track and Trace for Multi-Modal Transportation, Business Requirements Specifications](https://unece.org/trade/documents/2022/09/business-requirements-specifications-brs-integrated-track-and-trace-multi): tham khảo bài toán theo dõi xuyên nhiều bên và nhiều chặng. Các bảng phạm vi, mã trạng thái nghiệp vụ, quy tắc tiền và tiêu chí nghiệm thu trong bài là mô hình học tập riêng, không được coi là điều khoản do tài liệu này ban hành.
