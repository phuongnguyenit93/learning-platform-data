# Thời hạn không hoạt động và thời hạn tối đa

Một phiên đăng nhập cần có giới hạn khi không còn hoạt động và giới hạn tổng thời gian tồn tại. Hai giới hạn này phục vụ mục đích khác nhau: idle timeout kết thúc phiên sau một khoảng không có hoạt động được tính; max timeout đặt trần tuổi thọ dù phiên vẫn được sử dụng.

Trong Keycloak, cần xem các giới hạn ở cả phiên SSO và phiên client. Access token, refresh token, cookie cùng phiên riêng của ứng dụng lại có vòng đời liên quan nhưng không đồng nhất. Hiểu đúng từng lớp giúp tránh cả đăng xuất bất ngờ lẫn những phiên được kéo dài ngoài chính sách.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt thời hạn không hoạt động và thời hạn tối đa.
- Giải thích SSO Session Idle/Max và Client Session Idle/Max ở mức khái niệm.
- Nhận biết hoạt động nào thực sự chạm tới phiên Keycloak.
- Phân biệt hết phiên, hết access token và thất bại khi refresh.
- Đánh giá tác động của refresh nền, Remember Me và offline access.
- Thiết kế cùng kiểm tra chính sách phiên cho nhiều ứng dụng và cụm Keycloak có nhiều instance.

Ví dụ sử dụng Keycloak làm nền tảng danh tính chung, không phụ thuộc ngôn ngữ hay framework. Tên trường, quyền override và cách kế thừa cần được đối chiếu với phiên bản triển khai; không suy rằng giá trị giống nhau ở mọi realm hoặc client.

## 2. Idle timeout và max timeout

### Idle timeout

Idle timeout giới hạn thời gian kể từ hoạt động gần nhất được hệ thống tính là duy trì phiên.

```text
Hạn idle dự kiến = thời điểm hoạt động được tính gần nhất + khoảng idle
```

Nếu có hoạt động hợp lệ mới trước khi phiên hết điều kiện, mốc idle có thể được cập nhật. Loại hoạt động nào được tính phụ thuộc lớp phiên và cơ chế triển khai.

### Max timeout

Max timeout giới hạn tuổi thọ tính từ mốc bắt đầu phiên áp dụng.

```text
Hạn max dự kiến = thời điểm bắt đầu phiên + khoảng max
```

Một lần refresh hoặc hoạt động mới không nên được hiểu là tự đặt lại tuổi thọ tối đa của cùng phiên. Nếu hệ thống tạo phiên mới qua một quy trình xác thực mới, đó là một vòng đời khác cần được quản trị theo chính sách.

### Kết hợp hai giới hạn

Mô hình khái niệm cho một phiên:

```text
Hạn phiên = giá trị sớm hơn của:
  thời điểm hoạt động cuối + idle
  thời điểm bắt đầu + max
```

Công thức giả định đã biết giá trị có hiệu lực sau kế thừa, override và chế độ phiên. Nó không mô tả mọi chi tiết cập nhật trạng thái, dung sai hoặc điều kiện vô hiệu hóa khác của Keycloak.

## 3. Ví dụ thời gian đơn giản

Giả sử phiên bắt đầu lúc 09:00:

```text
Idle: 30 phút
Max: 8 giờ
```

Nếu không có hoạt động được tính, hạn idle vào khoảng 09:30. Nếu có hoạt động hợp lệ lúc 09:20, hạn idle chuyển tới khoảng 09:50.

Nhưng hạn max của cùng phiên vẫn gắn với 17:00 theo giả định này. Hoạt động lúc 16:55 không làm phiên đó tự kéo dài thêm 8 giờ.

| Thời điểm | Sự kiện | Hệ quả khái niệm |
|---|---|---|
| 09:00 | Bắt đầu phiên | Bắt đầu tính idle và max |
| 09:20 | Hoạt động được tính | Cập nhật mốc idle |
| 09:50 | Không có hoạt động sau 09:20 | Phiên chạm hạn idle theo mô hình |
| Trước 17:00 | Liên tục có hoạt động hợp lệ | Idle có thể được duy trì |
| 17:00 | Đạt max của phiên | Không tiếp tục cùng phiên chỉ nhờ hoạt động |

Các thời điểm minh họa bỏ qua độ trễ và dung sai của triển khai. Trong kiểm tra thực tế, cần đo hành vi quanh ranh giới và xem cấu hình có hiệu lực.

## 4. Các lớp phiên trong Keycloak và ứng dụng

```text
Phiên SSO của người dùng tại Keycloak
  +-- phiên client A
  +-- phiên client B

Ứng dụng A
  +-- phiên ứng dụng A tự quản lý
  +-- access token và refresh token theo giao thức

Ứng dụng B
  +-- phiên ứng dụng B tự quản lý
```

Phiên SSO đại diện cho ngữ cảnh đăng nhập tại Keycloak. Phiên client liên kết người dùng với một client tham gia trong ngữ cảnh đó. Ứng dụng có thể còn giữ session riêng hoặc token đã được phát hành.

Không nên dùng một từ “session” để chỉ mọi thành phần rồi suy rằng một timeout sẽ làm tất cả chúng mất hiệu lực cùng lúc.

### Bảng phân biệt

| Thành phần | Câu hỏi chính |
|---|---|
| Phiên SSO | Người dùng còn có ngữ cảnh SSO hợp lệ tại Keycloak không? |
| Phiên client | Quan hệ phiên của client cụ thể còn hợp lệ để tiếp tục giao thức không? |
| Access token | API có chấp nhận token này theo chữ ký, thời gian, audience và chính sách không? |
| Refresh token | Có được dùng để xin token mới theo trạng thái phiên và điều kiện hiện tại không? |
| Phiên ứng dụng | Ứng dụng còn cho trình duyệt hoặc thiết bị sử dụng trạng thái đăng nhập riêng không? |
| Cookie | Trình duyệt còn lưu và gửi dữ liệu cookie theo thuộc tính của nó không? |

## 5. SSO Session Idle và SSO Session Max

SSO Session Idle giới hạn khoảng không hoạt động được tính cho phiên SSO. SSO Session Max đặt trần thời gian tồn tại của phiên SSO tương ứng.

Những tương tác xác thực và làm mới token phù hợp có thể tác động tới hoạt động của phiên theo cơ chế Keycloak. Không có nghĩa mọi request nghiệp vụ ở mọi ứng dụng đều được Keycloak quan sát.

Ví dụ một ứng dụng chỉ gửi access token tới API và API kiểm tra JWT cục bộ. Keycloak không nhận những request đó, nên không thể tự suy rằng người dùng vẫn hoạt động từ các request mà nó không thấy.

### Hết SSO không luôn nghĩa phải gõ lại password

Khi một phiên hết hiệu lực, client có thể cần bắt đầu một giao dịch xác thực mới. Cách người dùng được xác thực phụ thuộc chính sách, credential và khả năng tái sử dụng ngữ cảnh ở một IdP bên ngoài.

Do đó, max timeout không nên được xem như bằng chứng chắc chắn rằng người dùng đã nhập password hoặc MFA lại sau mỗi khoảng thời gian. Nếu cần độ mới hoặc mức xác thực cụ thể, thiết kế yêu cầu và kiểm tra kết quả theo chính sách tương ứng.

## 6. Client Session Idle và Client Session Max

Client Session Idle/Max giới hạn phiên của một client cụ thể. Các giá trị có thể lấy từ cấu hình realm và được override ở client theo khả năng phiên bản.

Một client có thể cần thời hạn ngắn hơn mặt bằng chung, chẳng hạn ứng dụng quản trị dữ liệu nhạy cảm.

Ví dụ:

```text
Realm:
  SSO idle = 30 phút
  SSO max = 8 giờ

Client finance-portal:
  client idle = 15 phút
  client max = 4 giờ
```

Phiên client không được giả định có thể sống vượt mọi giới hạn của phiên SSO chỉ vì đặt giá trị riêng dài hơn. Khả năng refresh online chịu điều kiện của cả phiên SSO, phiên client và token cùng những chính sách liên quan.

Mô hình suy luận:

```text
Để tiếp tục phiên online của client:
  phiên SSO còn hợp lệ
  AND phiên client còn hợp lệ
  AND refresh/token cùng các điều kiện liên quan còn hợp lệ
```

### Hoạt động ở client B không nhất thiết cứu client A

Một hoạt động của B có thể duy trì ngữ cảnh SSO theo cơ chế được áp dụng, nhưng A vẫn có giới hạn idle/max riêng.

Không kết luận “người dùng vẫn làm việc ở một ứng dụng nên mọi client phải còn phiên”. Ngược lại, cũng không giả định client A hết phiên là phiên SSO và B đều phải kết thúc theo.

## 7. Timeline với hai client

Giả sử tại 09:00 người dùng mở A. Dùng các giá trị minh họa:

```text
SSO idle: 30 phút
SSO max: 8 giờ
A client idle: 15 phút
A client max: 4 giờ
```

Lúc 09:10, A refresh thành công và hoạt động đó cập nhật mốc phù hợp:

```text
Hạn idle SSO theo mốc này: khoảng 09:40
Hạn idle client A theo mốc này: khoảng 09:25
Hạn max SSO: khoảng 17:00
Hạn max client A: khoảng 13:00
```

Lúc 09:20, người dùng gọi API của A bằng JWT được API xác minh cục bộ. Request này không tự cập nhật mốc tại Keycloak.

Lúc 09:22, B có hoạt động phù hợp làm mới mốc SSO theo triển khai. SSO có thể tiếp tục, trong khi A vẫn có mốc idle riêng từ 09:10 nếu không có hoạt động mới được tính cho A.

Nếu A thử refresh sau khi đã vượt điều kiện idle của client, nó có thể bị từ chối dù SSO vẫn còn. Client cần xử lý giao thức và chính sách đăng nhập lại, không lặp refresh vô hạn.

Ví dụ nhằm tách các mốc. Hành vi thực tế phải xem token đang dùng, cấu hình có hiệu lực, dung sai và nguồn hoạt động được tính của hệ thống.

## 8. API activity không đồng nghĩa người dùng đang hoạt động ở Keycloak

Có ít nhất ba cách hiểu “hoạt động”:

| Loại hoạt động | Ví dụ | Keycloak có tự thấy không? |
|---|---|---|
| Tương tác giao diện | Di chuột, gõ một biểu mẫu chưa gửi | Không nếu ứng dụng không có cơ chế phù hợp gửi tới hệ thống liên quan |
| Request nghiệp vụ | Gọi API kiểm tra JWT cục bộ | Không phải một hoạt động tới Keycloak |
| Hoạt động giao thức | Xác thực hoặc refresh theo cơ chế hỗ trợ | Có thể được tính theo lớp phiên và cấu hình |

Không coi mọi cuộc gọi tới một endpoint bất kỳ là tự kéo dài phiên. Ví dụ việc đọc thông tin hoặc kiểm tra trạng thái có được tính vào idle hay không phải được xác minh theo chức năng thực tế.

### Tác động của refresh nền

Ứng dụng có thể tự refresh định kỳ dù người dùng đã rời bàn làm việc. Khi refresh được tính là hoạt động, idle của Keycloak có thể được duy trì trong khi không còn tương tác của con người.

Idle lúc đó phản ánh hoạt động giao thức, không phải bằng chứng người dùng vẫn đang hiện diện.

Nếu chính sách yêu cầu ngừng truy cập sau một khoảng không tương tác thực tế, ứng dụng cần thiết kế bổ sung ở lớp phiên và nghiệp vụ. Không chỉ đặt idle tại Keycloak rồi giữ một bộ refresh chạy liên tục trong nền.

## 9. Phiên ứng dụng và phát hiện không hoạt động

Ứng dụng có thể có idle timeout riêng, tính từ request hoặc hoạt động phù hợp với sản phẩm. Đây là một chính sách bổ sung cần thực thi ở nơi đáng tin cậy.

Một bộ đếm JavaScript chỉ ẩn giao diện có thể hỗ trợ trải nghiệm, nhưng người gọi vẫn có thể gửi request trực tiếp tới API. Không dùng nó làm điều kiện bảo vệ duy nhất.

Cần xác định:

- Hoạt động nào được tính tại ứng dụng.
- Request nền có được xem là hoạt động hay không.
- Máy chủ thực thi hạn phiên ứng dụng như thế nào.
- Khi hết hạn, token và refresh ở đâu được dọn hoặc thu hồi theo thiết kế.
- Có cần kết thúc SSO hay chỉ phiên của ứng dụng đó.
- Thao tác nhạy cảm cần xác thực lại dù phiên thông thường còn hiệu lực không.

Nếu tách giao diện và API, thống nhất chính sách giữa chúng. Ẩn nút đăng nhập hoặc xóa một biến phía trình duyệt không chứng minh API đã ngừng chấp nhận token.

## 10. Access token lifespan không phải session idle

Access token thường có thời điểm hết hiệu lực được biểu diễn bằng `exp`. API xác minh token theo hợp đồng, bao gồm chữ ký, issuer, audience và thời gian.

Session idle/max lại kiểm soát trạng thái phiên và những hoạt động giao thức liên quan.

| Tình huống | Điều có thể xảy ra |
|---|---|
| Access token hết hạn, phiên còn hợp lệ | Client có thể refresh nếu được phép và đủ điều kiện |
| Phiên không còn hợp lệ, access token đã cấp chưa hết hạn | API xác minh cục bộ có thể vẫn chấp nhận token theo điều kiện của nó |
| Refresh thất bại | Không tự suy rằng mọi token cũ đã bị mọi API từ chối |
| Ứng dụng tự hết phiên | Cần thiết kế riêng việc xử lý SSO, token và trạng thái client |

Không nên giả định chính xác access token được cắt tới mốc nào nếu chưa đọc giá trị thực tế và cấu hình. Khi cần thời gian thu hồi cụ thể, kiểm tra toàn bộ đường xác minh và phiên thay vì chỉ một con số timeout.

### Refresh token cũng chịu điều kiện khác ngoài exp

Refresh token có thể bị từ chối do phiên, client, credential, trạng thái người dùng, chính sách hoặc cơ chế luân chuyển theo cấu hình. Đọc một thời điểm hết hạn trong token không đủ để chứng minh refresh chắc chắn thành công tới mốc đó.

## 11. Remember Me có thời hạn riêng

Nếu realm và trải nghiệm đăng nhập cho phép Remember Me, Keycloak có thể dùng những giá trị idle/max tương ứng dành cho chế độ này theo cấu hình.

Remember Me không có nghĩa:

- Phiên tồn tại vô hạn.
- Mọi thao tác đều không cần xác thực lại.
- Password được lưu trong cookie.
- Offline access tự được cấp.

Cần kiểm tra người dùng có thực sự chọn chế độ đó hay không và những giá trị nào có hiệu lực. Không thử một tài khoản Remember Me rồi dùng kết quả để kết luận timeout cho mọi người dùng.

### Đóng trình duyệt không phải bằng chứng kết thúc phiên

Cookie có thể có vòng đời khác nhau, trình duyệt có thể phục hồi phiên và trạng thái phía máy chủ vẫn có thể tồn tại. Không dùng việc đóng tab hoặc đóng trình duyệt làm cơ chế thu hồi duy nhất.

Nếu sản phẩm cần thao tác đăng xuất rõ ràng, hãy triển khai logout và kiểm tra tác động với phiên ứng dụng cùng Keycloak theo hợp đồng.

## 12. Offline session là một ngữ cảnh riêng

Offline access cho phép những kịch bản tiếp tục truy cập khi không dựa vào phiên SSO online thông thường theo cách tương ứng. Nó có các giới hạn idle và có thể có giới hạn max riêng khi được bật hoặc cấu hình phù hợp.

Không áp dụng trực tiếp SSO Session Idle/Max để suy rằng mọi offline token sẽ mất hiệu lực cùng thời điểm.

Những cấu hình có thể cần xem gồm:

```text
Offline Session Idle
Điều kiện giới hạn Offline Session Max
Giá trị Offline Session Max khi áp dụng
Những override liên quan ở client nếu được hỗ trợ
```

Tên và cách kích hoạt giới hạn cần được đối chiếu với phiên bản. Đừng chỉ nhập một giá trị max rồi giả định nó đã được thực thi nếu còn một điều kiện bật giới hạn riêng.

### Refresh nền có thể duy trì offline idle

Nếu một tác vụ dùng offline token đều đặn, nó có thể liên tục duy trì điều kiện idle theo cơ chế được áp dụng. Vì vậy, idle không thay thế max khi tổ chức cần một trần tuổi thọ.

Cấp offline access cần có chủ sở hữu, nhu cầu và cách thu hồi khi tài khoản hoặc thiết bị ngừng sử dụng. Không dùng nó để tránh xử lý timeout của một ứng dụng tương tác chưa được thiết kế đúng.

## 13. Kế thừa, override và giá trị đặc biệt

Timeout có thể được cấu hình ở realm và được client override theo khả năng hỗ trợ. Một giá trị trống hoặc số 0 có thể có ý nghĩa kế thừa hay ý nghĩa đặc biệt tùy trường.

Không tự áp dụng quy tắc:

```text
0 luôn nghĩa là không giới hạn
```

hoặc:

```text
0 luôn nghĩa là hết hạn ngay
```

Cần xác định giá trị có hiệu lực cho đúng trường và chế độ phiên.

### Một bảng rà soát hữu ích

| Lớp | Giá trị cần ghi nhận |
|---|---|
| Realm online | SSO idle/max, client idle/max nền nếu áp dụng |
| Client | Override thực tế và trường đang kế thừa |
| Remember Me | Idle/max có hiệu lực và điều kiện chọn chế độ |
| Offline | Idle, max cùng điều kiện bật giới hạn |
| Token | Lifespan và thời gian thực tế được phát |
| Ứng dụng | Idle/max riêng, chính sách refresh và cookie |

Bảng này giúp phát hiện một client có thời hạn khác realm hoặc một scheduler giữ phiên sống lâu hơn dự định.

## 14. Cách chọn chính sách theo nhu cầu

Không có một cặp idle/max tối ưu cho mọi ứng dụng. Cần cân nhắc:

- Độ nhạy cảm của dữ liệu và hành động.
- Môi trường thiết bị cá nhân hay dùng chung.
- Thời gian làm việc và mức gián đoạn chấp nhận được.
- Hoạt động nền có tiếp tục khi người dùng rời đi không.
- Yêu cầu xác thực lại cho thao tác đặc biệt.
- Khả năng thu hồi tại API và thời hạn access token.
- Nhu cầu chạy offline hoặc tác vụ dài hạn.

Ví dụ, ứng dụng báo cáo thông thường và cổng quản trị credential có thể cần client timeout hoặc chính sách xác thực lại khác nhau dù cùng realm.

### Không dùng max dài để che lỗi refresh

Nếu client liên tục mất phiên vì xử lý sai token hoặc không duy trì trạng thái đúng, tăng max rất dài có thể che triệu chứng nhưng không sửa nguyên nhân.

Nếu idle quá ngắn so với một quy trình nhập liệu dài không phát sinh request, thiết kế có thể cần cảnh báo hết hạn, lưu nháp an toàn hoặc cách xác thực lại phù hợp. Đừng tự coi một biểu mẫu đang mở là bằng chứng người dùng vẫn có quyền vô hạn.

## 15. Trải nghiệm khi refresh bị từ chối

Client cần xử lý có kiểm soát:

1. Dừng retry refresh vô hạn bằng cùng credential không còn hợp lệ.
2. Không tiếp tục coi phiên ứng dụng chắc chắn còn đủ điều kiện.
3. Bảo vệ dữ liệu đang nhập theo chức năng và chính sách cho phép.
4. Bắt đầu lại xác thực khi cần bằng giao dịch mới, đúng state, nonce và PKCE theo luồng.
5. Không tạo một chuỗi chuyển hướng lặp nếu chính sách vẫn không thể đáp ứng.

Nếu access token hiện tại còn được API chấp nhận, ứng dụng vẫn cần có quyết định rõ ràng về trải nghiệm và mức rủi ro. Không suy diễn rằng refresh lỗi cho phép bỏ kiểm tra ở API.

### Lỗi không phải lúc nào cũng do idle

Refresh có thể thất bại vì token đã xoay, client credential sai, người dùng bị vô hiệu hóa hoặc chính sách thay đổi. Chẩn đoán theo bằng chứng thay vì luôn tăng timeout khi gặp lỗi.

## 16. Nhiều instance, cập nhật hoạt động và độ trễ

Trong một cụm Keycloak, trạng thái phiên và thời điểm hoạt động có cơ chế lưu trữ, cache và đồng bộ theo phiên bản cùng kiến trúc. Việc hết hạn cũng có thể có dung sai hoặc cửa sổ cập nhật liên quan.

Không nên lấy một phép đo duy nhất đúng tại một giây ranh giới rồi kết luận toàn bộ chính sách sai. Cần kiểm tra những thời điểm trước, quanh và sau hạn, cùng cách phiên được cập nhật.

Đồng thời, không dùng độ trễ như lý do chấp nhận vô hạn những phiên vượt chính sách. Mục tiêu kiểm tra là biết hành vi thực tế và xác nhận nó đáp ứng yêu cầu.

### Bản ghi còn tồn tại không đồng nghĩa phiên còn hợp lệ

Việc dọn dữ liệu hoặc hiển thị danh sách phiên có thể có thời điểm khác với kiểm tra hợp lệ của request. Một bản ghi chưa bị xóa vật lý không tự chứng minh refresh còn được phép.

Ngược lại, chỉ nhìn giao diện không thấy phiên cũng không thay kiểm tra token mà API đang chấp nhận. Hãy xác minh tại những đường giao thức và tài nguyên quan trọng.

## 17. Kịch bản thực hành

Dùng realm thử nghiệm với idle/max ngắn vừa đủ quan sát, không sửa cấu hình sản xuất để chờ hết hạn thử.

### Thử idle không có refresh nền

1. Đăng nhập và ghi lại các mốc bằng mã tương quan, không lưu token thật vào log.
2. Dừng những scheduler có thể refresh.
3. Chỉ gọi API xác minh JWT cục bộ theo kế hoạch thử.
4. Sau mốc idle, thử refresh và một giao dịch xác thực mới.
5. So sánh với hành vi API đối với token còn hoặc hết hiệu lực.

### Thử refresh nền

1. Đăng nhập một phiên mới.
2. Bật refresh theo lịch hợp lệ.
3. Không tương tác giao diện.
4. Quan sát idle có được duy trì không và max vẫn áp dụng thế nào.

### Thử hai client

1. Đăng nhập A và B trong cùng ngữ cảnh SSO phù hợp.
2. Chỉ tạo hoạt động được tính cho B.
3. Kiểm tra phiên A theo client idle/max riêng.
4. Xác nhận không suy từ trạng thái SSO ra kết quả của mọi client.

Nếu dùng Remember Me hoặc offline access, thực hiện thành những kịch bản riêng với cấu hình và token tương ứng.

## 18. Ma trận kiểm tra

| Trường hợp | Điều cần xác minh |
|---|---|
| Không có hoạt động được tính | Phiên kết thúc theo idle có hiệu lực |
| Hoạt động trước hạn idle | Mốc được cập nhật theo cơ chế áp dụng |
| Hoạt động liên tục tới max | Không kéo dài cùng phiên vô hạn |
| Chỉ gọi API xác minh JWT cục bộ | Không giả định Keycloak thấy hoạt động |
| Refresh nền khi người dùng không tương tác | Đánh giá tác động lên idle và chính sách hiện diện |
| Client idle ngắn hơn SSO idle | Client có thể hết điều kiện trước SSO |
| Client B hoạt động, A không hoạt động | Phân biệt giới hạn riêng từng client |
| Override hoặc giá trị kế thừa | Ghi đúng giá trị hiệu lực, không đoán từ số 0 |
| Remember Me | Dùng đúng idle/max của chế độ đó |
| Offline access | Kiểm tra giới hạn riêng và điều kiện max |
| Access token cũ sau hết phiên | Biết API còn chấp nhận đến khi nào |
| Refresh đồng thời hoặc token đã xoay | Không quy mọi lỗi cho timeout |
| Callback/refresh qua instance khác | Chính sách hoạt động đúng trong cấu trúc nhiều instance |
| Đóng rồi khôi phục trình duyệt | Không coi thao tác đóng là logout chắc chắn |

## 19. Quan sát và chẩn đoán

Với một sự cố timeout, cần thu thập những mốc không chứa bí mật:

```text
Realm và client
Chế độ online, Remember Me hoặc offline
Giá trị idle/max có hiệu lực
Thời điểm bắt đầu phiên theo nguồn phù hợp
Hoạt động giao thức gần nhất được quan sát
Thời điểm phát và hết hiệu lực token theo dữ liệu đã xử lý an toàn
Thời điểm cùng loại lỗi refresh
Phiên ứng dụng và scheduler đang hoạt động
```

Không ghi refresh token, access token hay cookie phiên vào log để chứng minh thời gian. Dùng mã tương quan và số đo cần thiết.

Những câu hỏi chẩn đoán quan trọng:

- Có refresh nền mà người điều tra chưa biết không?
- Client đang dùng override hay giá trị realm?
- Người dùng có chọn Remember Me không?
- Đây là phiên offline hay online?
- Một lỗi refresh có thật sự do phiên hết hạn không?
- API đang xác minh cục bộ hay kiểm tra trạng thái theo cơ chế khác?
- Thời gian hạ tầng có nhất quán không?

## 20. Thay đổi timeout trên hệ thống đang hoạt động

Giảm timeout có thể làm phiên hiện tại gặp giới hạn sớm hơn hoặc thay đổi hành vi cấp token theo cơ chế của triển khai. Tăng timeout cũng không nên được coi là chắc chắn hồi sinh một phiên đã mất hiệu lực.

Trước khi thay đổi:

1. Xác định client và chế độ phiên bị ảnh hưởng.
2. Kiểm tra ứng dụng có xử lý refresh thất bại đúng không.
3. Thử với phiên được tạo trước và sau thay đổi.
4. Đánh giá token đã phát hành cùng yêu cầu thu hồi thực tế.
5. Cập nhật nguồn cấu hình tự động, template và tài liệu vận hành.

Không thay một giá trị realm dùng chung mà chỉ thử một ứng dụng rồi kết luận không có tác động khác. Những client kế thừa giá trị đó cần được đưa vào phạm vi đánh giá.

Với thao tác nhạy cảm, có thể cần chính sách độ mới và mức xác thực riêng thay vì ép mọi phiên thông thường có cùng thời hạn rất ngắn.

## 21. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| Idle là thời gian không di chuột | Xác định hoạt động được tính ở đúng lớp phiên |
| Gọi API bằng JWT luôn kéo dài SSO | Kiểm tra request có thực sự chạm Keycloak theo cơ chế duy trì không |
| Refresh nền chứng minh người dùng hiện diện | Tách hoạt động giao thức khỏi tương tác con người |
| Hoạt động liên tục vượt được max | Dùng trần tuổi thọ của cùng phiên đúng ý nghĩa |
| Client B hoạt động nên A luôn còn phiên | Xem client idle/max riêng |
| Token hết hạn nghĩa là phải nhập password ngay | Có thể refresh nếu phiên và chính sách còn cho phép |
| Phiên hết hạn nghĩa mọi JWT cũ mất hiệu lực lập tức | Kiểm tra cơ chế xác minh tại API |
| Remember Me là offline access | Xem hai chế độ và giới hạn riêng |
| Số 0 luôn nghĩa không giới hạn | Đối chiếu ý nghĩa của đúng trường và giá trị kế thừa |
| Đóng trình duyệt là logout | Dùng quy trình đăng xuất và thu hồi rõ ràng |
| Tăng timeout để sửa mọi lỗi refresh | Chẩn đoán token rotation, credential, trạng thái và cấu hình thực tế |

## 22. Câu hỏi tự đánh giá

1. Idle timeout và max timeout khác nhau ở mốc bắt đầu tính như thế nào?
2. Vì sao refresh đều đặn có thể giữ idle nhưng không nên kéo dài max của cùng phiên?
3. Người dùng gọi API liên tục nhưng không refresh có chắc duy trì SSO không?
4. Client Session Idle khác SSO Session Idle ở phạm vi nào?
5. Khi B hoạt động còn A bị idle, những trạng thái nào có thể cùng tồn tại?
6. Vì sao access token còn hợp lệ có thể tiếp tục được API chấp nhận sau khi phiên mất điều kiện?
7. Một ứng dụng muốn ngừng sau thời gian không tương tác cần thiết kế gì ngoài timeout Keycloak?
8. Remember Me và offline access có thể ảnh hưởng cách chọn timeout ra sao?
9. Những ý nghĩa đặc biệt nào của trường trống hoặc số 0 cần được kiểm tra thay vì suy đoán?
10. Khi giảm timeout, tại sao phải thử cả phiên cũ, phiên mới và token đã phát hành?

Idle đặt giới hạn cho khoảng không có hoạt động được tính; max đặt trần tuổi thọ của cùng phiên. Trong Keycloak, hãy tính cả phiên SSO, phiên client, chế độ Remember Me hoặc offline và vòng đời token. Sau đó phối hợp với phiên ứng dụng cùng nơi thực thi quyền để chính sách được thực thi nhất quán với nhu cầu, thay vì chỉ có một con số trên màn hình cấu hình.