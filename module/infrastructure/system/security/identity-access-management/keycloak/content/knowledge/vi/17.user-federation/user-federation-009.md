# Cache dữ liệu người dùng và độ trễ phản ánh thay đổi

Trong hệ thống dùng Keycloak kết nối LDAP hoặc Active Directory, một thay đổi ở thư mục không nhất thiết xuất hiện ngay trong trang tài khoản, lần đăng nhập tiếp theo hoặc token của ứng dụng. Dữ liệu có thể đi qua nhiều lớp lưu trữ và bộ nhớ đệm trước khi trở thành quyết định cấp quyền.

Hiểu đúng cache giúp giảm tải cho nguồn danh tính mà vẫn kiểm soát được độ trễ. Mục tiêu không phải xóa mọi cache, mà là biết dữ liệu nào đang cũ, lớp nào giữ dữ liệu đó và hệ thống chấp nhận độ trễ bao lâu đối với từng loại thay đổi.

Bài học tập trung vào user federation trong Keycloak, áp dụng cho các ứng dụng dùng đăng nhập tập trung mà không phụ thuộc ngôn ngữ hoặc framework của ứng dụng.

## 1. Những lớp thường bị gọi chung là cache

Không phải mọi dữ liệu cũ đều do user cache của Keycloak. Cần phân biệt ít nhất sáu lớp:

```mermaid
flowchart LR
    D[LDAP / Active Directory] -->|Sao chép thư mục nếu có| R[Endpoint thư mục mà Keycloak đọc]
    R -->|Import hoặc đồng bộ| I[Hồ sơ người dùng cục bộ]
    R -->|Đọc trực tiếp theo provider và mapper| C[User cache của Keycloak]
    I --> C
    C -->|Dữ liệu dùng khi phát hành| T[Token và thông tin phiên]
    T --> A[Session hoặc cache của ứng dụng]
```

Sơ đồ thể hiện các đường dữ liệu có thể tồn tại, không khẳng định mọi lần đọc đều đi qua toàn bộ các bước. Đường đi thực tế phụ thuộc import, mapper, loại thuộc tính và luồng xử lý.

| Lớp | Dữ liệu có thể được giữ | Vì sao có thể chậm |
|---|---|---|
| Thư mục và bản sao của thư mục | Tài khoản, nhóm, thuộc tính | Sao chép giữa các directory server có độ trễ |
| Hồ sơ đã import | Bản ghi liên kết và một số thuộc tính cục bộ | Chưa đồng bộ hoặc mapper không đọc lại nguồn |
| User cache của Keycloak | Biểu diễn người dùng và dữ liệu liên quan theo cơ chế cache | Chưa hết hạn hoặc chưa bị vô hiệu hóa |
| Phiên Keycloak | Trạng thái đăng nhập và dữ liệu phiên theo luồng | Phiên hiện hữu có vòng đời khác với hồ sơ nguồn |
| Token đã phát hành | Các claim tại thời điểm phát hành | Nội dung token không tự thay đổi sau khi ký |
| Ứng dụng | Session, hồ sơ hiển thị, kết quả đánh giá quyền | TTL và cơ chế cập nhật do ứng dụng quản lý |

Hồ sơ import là dữ liệu được lưu bền vững, không đơn thuần là một cache có TTL ngắn. Xóa user cache không có nghĩa bản ghi import được xóa hoặc tự đồng bộ lại đầy đủ từ LDAP.

## 2. User cache của Keycloak giải quyết bài toán nào?

Nếu mỗi lần xử lý yêu cầu đều truy vấn thư mục cho mọi thuộc tính, LDAP có thể trở thành điểm nghẽn về độ trễ và tải. User cache giúp giảm số lần đọc lặp lại và giảm chi phí lấy biểu diễn người dùng.

Ví dụ, trong khoảng thời gian ngắn, cùng một người dùng có thể được truy cập qua:

- Tra cứu trong luồng đăng nhập.
- Kiểm tra trạng thái tài khoản theo luồng.
- Đọc dữ liệu để phát hành token.
- Hiển thị hoặc quản trị hồ sơ.

Cache có thể giúp các thao tác đó không phải lặp lại toàn bộ công việc truy cập nguồn. Tuy nhiên, không nên suy diễn rằng cache hồ sơ đồng nghĩa Keycloak lưu mật khẩu LDAP hoặc có thể xác thực ngoại tuyến khi LDAP mất kết nối.

Việc kiểm tra mật khẩu, sử dụng credential cục bộ, thực hiện MFA và tái sử dụng SSO là các vấn đề khác nhau. Phải kiểm tra từng luồng xác thực thực tế thay vì kết luận từ việc người dùng còn xuất hiện trong cache.

### 2.1. Cache hit không chứng minh dữ liệu mới

Một lần đọc cache nhanh chỉ chứng minh Keycloak có dữ liệu đáp ứng tra cứu. Nó không cho biết LDAP vừa được truy vấn hay thuộc tính đã phản ánh thay đổi mới nhất ở nguồn.

Ngược lại, cache miss cũng không tự chứng minh đã đọc LDAP. Nếu thuộc tính được lấy từ hồ sơ import, lần đọc sau khi mất cache có thể chỉ lấy lại giá trị cũ từ cơ sở dữ liệu Keycloak.

## 3. Chính sách cache và giới hạn của chúng

Keycloak có các chính sách cache cho user storage provider tùy phiên bản và loại provider. Khi cấu hình, cần đối chiếu đúng phiên bản triển khai để xác định các tùy chọn sẵn có và ý nghĩa chính xác.

Những nhóm chính sách thường gặp gồm:

| Chính sách | Ý nghĩa định hướng | Điểm cần lưu ý |
|---|---|---|
| Mặc định, thường hiển thị là `DEFAULT` | Dùng hành vi cache mặc định của môi trường | Không hiểu là dữ liệu luôn mới hoặc không bao giờ hết hạn |
| Giới hạn tuổi cache, thường là `MAX_LIFESPAN` | Giới hạn thời gian một mục cache được giữ theo cấu hình | Hết tuổi user cache chưa đảm bảo bản ghi import được cập nhật |
| Loại bỏ theo lịch ngày hoặc tuần | Buộc làm mới cache theo mốc lịch được cấu hình | Độ trễ tối đa có thể lớn ngay sau mốc làm mới |
| Không dùng cache của provider, thường là `NO_CACHE` | Tránh lớp cache người dùng tương ứng theo cơ chế provider | Không tắt cache thư mục, session, token hoặc cache ứng dụng |

Không chọn chính sách bằng tên gọi rồi bỏ qua đường đọc dữ liệu. Với cùng một TTL user cache, hai thuộc tính có thể có độ mới khác nhau nếu một thuộc tính được đọc từ LDAP còn thuộc tính kia chỉ cập nhật khi đồng bộ.

### 3.1. Vì sao `NO_CACHE` vẫn có thể thấy dữ liệu cũ?

Một số nguyên nhân có thể là:

1. LDAP endpoint được truy vấn là bản sao chưa nhận thay đổi.
2. Keycloak đọc giá trị từ hồ sơ import đã cũ.
3. Mapper không được cấu hình để cập nhật thuộc tính trong tình huống đang kiểm tra.
4. Người dùng đang dùng phiên SSO hiện hữu, không chạy lại bước xác thực mong đợi.
5. Ứng dụng tiếp tục dùng access token cũ.
6. Ứng dụng đã chép claim vào session riêng.

Chuyển sang `NO_CACHE` có thể làm tăng tải mà không giải quyết nguyên nhân thực tế.

### 3.2. Lịch loại bỏ không phải cam kết làm mới ngay lúc thay đổi

Nếu cache được loại bỏ mỗi ngày vào một mốc cố định, thay đổi xảy ra ngay sau mốc đó có thể phải đợi gần một ngày nếu không có cơ chế vô hiệu hóa khác. Đó có thể là lựa chọn chấp nhận được cho một số dữ liệu ít nhạy cảm, nhưng không phù hợp làm cơ chế duy nhất để thu hồi đặc quyền khẩn cấp.

Với chính sách theo lịch, cần kiểm tra múi giờ, mốc chạy và hành vi sau khi khởi động lại hoặc mở rộng cụm. Không dùng một quan sát trên một node để suy ra toàn bộ cụm có cùng trạng thái.

## 4. Import, mapper và đồng bộ quyết định dữ liệu gốc được đọc

Khi bật import, Keycloak có thể lưu một phần hồ sơ người dùng cục bộ. Các LDAP mapper xác định cách đọc và cập nhật từng thuộc tính.

Cần biết một thuộc tính thuộc trường hợp nào:

```text
A. Chủ yếu dùng dữ liệu cục bộ đã import
B. Được cập nhật khi chạy đồng bộ
C. Được đọc lại từ LDAP khi truy cập theo cấu hình mapper
D. Là dữ liệu cục bộ do Keycloak quản lý
```

Một cấu hình thực tế có thể kết hợp nhiều trường hợp, ví dụ:

| Dữ liệu | Nơi quản lý gốc | Cách phản ánh thay đổi được chọn |
|---|---|---|
| Họ tên | LDAP | Đồng bộ định kỳ |
| Phòng ban | LDAP | Đọc hoặc đồng bộ theo mapper đã kiểm chứng |
| Group dùng cấp quyền | LDAP | Chính sách riêng cho group mapper và vòng đời token |
| Credential MFA | Keycloak | Quản lý cục bộ theo luồng đăng ký và thu hồi |

Không gọi một lần xóa user cache là “đồng bộ LDAP”. Hai thao tác có mục đích khác nhau:

- **Đồng bộ** đưa thay đổi từ nguồn vào dữ liệu được quản lý theo cấu hình.
- **Vô hiệu hóa cache** buộc các lần đọc sau không dùng một số bản sao trong cache hiện tại.

Tùy đường xử lý, đồng bộ có thể kích hoạt cơ chế vô hiệu hóa liên quan. Vì vậy, khi tính độ trễ, phải đo hành vi thực tế; không mặc định hai thời gian luôn cộng độc lập hoặc luôn triệt tiêu nhau.

### 4.1. Đồng bộ người dùng thay đổi có phạm vi riêng

Đồng bộ thay đổi phụ thuộc cách provider nhận biết dữ liệu đã sửa. Một tài khoản bị xóa, chuyển ra ngoài base DN hoặc không còn nhìn thấy do ACL có thể không được xử lý giống một thuộc tính vừa được cập nhật.

Với nhóm và trạng thái tài khoản, cần kiểm thử riêng các biến cố:

- Thêm hoặc xóa một membership.
- Xóa một group hoặc thay DN của group.
- Khóa hoặc vô hiệu hóa tài khoản nguồn.
- Xóa đối tượng hoặc chuyển ra ngoài phạm vi tìm kiếm.

Không giả định một lịch đồng bộ người dùng đã tự bao phủ đầy đủ mọi thay đổi đó.

## 5. Phiên SSO và token tạo thêm một ranh giới về độ mới

### 5.1. Phiên SSO có thể tránh việc nhập mật khẩu lại

Người dùng đã có phiên Keycloak hợp lệ có thể truy cập một client khác mà không cần nhập lại mật khẩu thư mục. Vì thế, “đăng nhập vào ứng dụng lần nữa” chưa chắc là một lần LDAP xác thực mật khẩu mới.

Khi kiểm thử ảnh hưởng của thay đổi mật khẩu hoặc khóa tài khoản ở LDAP, phân biệt:

- Đăng nhập khi không còn phiên SSO.
- Truy cập client mới bằng phiên SSO hiện hữu.
- Refresh token.
- Yêu cầu phải xác thực lại theo flow và chính sách đã cấu hình.

Mỗi tình huống có thể đi qua các bước kiểm tra khác nhau. Một cấu hình cache hồ sơ không tự quyết định hành vi của tất cả các tình huống này.

### 5.2. Token là ảnh chụp đã phát hành

Giả sử access token được cấp lúc 10:00 chứa:

```json
{
  "sub": "user-example-123",
  "department": "operations",
  "resource_access": {
    "finance-api": {
      "roles": ["payment-approver"]
    }
  }
}
```

Đây chỉ là ví dụ claim rút gọn; token thực tế còn có issuer, audience, thời hạn cùng các thông tin khác cần được kiểm tra.

Nếu quyền phê duyệt bị gỡ ở LDAP lúc 10:01, token trên không tự mất claim `payment-approver`. Cần phân biệt:

1. Khi nào Keycloak nhận được thay đổi ở nguồn?
2. Khi nào token mới phản ánh thay đổi đó?
3. Ứng dụng có còn chấp nhận token hoặc session cũ không?

Xóa user cache không sửa được chữ ký và nội dung của token đã phát hành. Đăng xuất hoặc thu hồi phiên cũng không tự làm mọi API đang xác minh JWT cục bộ biết ngay rằng một access token còn hạn phải bị từ chối.

### 5.3. Refresh token không phải lời hứa về dữ liệu mới nhất

Refresh tạo cơ hội phát hành token mới, nhưng dữ liệu dùng để tạo claim vẫn phụ thuộc provider, mapper, cache và phiên. Cần kiểm thử claim thực tế sau refresh thay vì giả định refresh luôn truy vấn trực tiếp mọi thuộc tính LDAP.

Nếu ứng dụng có session riêng, việc nhận token mới còn phải được nối với cách cập nhật quyền trong session đó. Một ứng dụng có thể giữ quyền từ lần đăng nhập đầu tiên dù token mới đã thay đổi.

## 6. Đặt mục tiêu độ mới theo mức ảnh hưởng

Không phải dữ liệu nào cũng cần cập nhật trong cùng một khoảng thời gian.

| Thay đổi | Mục tiêu minh họa | Hệ quả thiết kế |
|---|---|---|
| Sửa tên hiển thị | Trong vài giờ | Có thể dùng đồng bộ định kỳ và cache dài hơn |
| Chuyển phòng ban dùng cho báo cáo | Trong vài chục phút | Kiểm tra lịch đồng bộ và dữ liệu ứng dụng |
| Gỡ quyền quản trị hoặc phê duyệt | Trong thời gian ngắn đã cam kết | Cần xét cả nguồn, token và kiểm tra quyền tại API |
| Nhân viên nghỉ việc hoặc tài khoản bị xâm phạm | Theo quy trình thu hồi khẩn cấp | Cần phối hợp tài khoản, phiên, token và nơi thực thi quyền |

Các con số phải do nhu cầu hệ thống quyết định. Bảng chỉ minh họa cách phân loại, không phải giá trị mặc định hoặc khuyến nghị cố định cho Keycloak.

Một yêu cầu tốt có dạng:

> Sau khi hệ thống nguồn ghi nhận gỡ quyền phê duyệt, mọi yêu cầu phê duyệt mới phải bị từ chối trong tối đa 60 giây trên toàn bộ API liên quan.

Yêu cầu này đo ở hành vi thực thi quyền. “Cache hết hạn sau 60 giây” chỉ mô tả một tham số, chưa chứng minh yêu cầu đã đạt.

## 7. Mô hình hóa độ trễ từ nguồn đến quyết định truy cập

Có thể xem tổng độ trễ theo các chặng:

```text
W_nguon      : thay đổi xuất hiện tại directory endpoint được đọc
W_nhan       : provider hoặc đồng bộ nhận được thay đổi
W_noi_bo     : cache và dữ liệu nội bộ liên quan phản ánh thay đổi
W_token      : token hoặc phiên cũ không còn được dùng theo chính sách
W_ung_dung   : ứng dụng bỏ kết quả hoặc session cũ
```

Trong một mô hình tuần tự mà mỗi chặng đều có giới hạn được xác nhận, một cận trên bảo thủ là:

```text
W_hieu_luc ≤ W_nguon + W_nhan + W_noi_bo + W_token + W_ung_dung
```

Đây là mô hình thiết kế, không phải công thức nội bộ của Keycloak. Các bước có thể chồng lấp hoặc được vô hiệu hóa cùng lúc; một chặng không có giới hạn rõ ràng sẽ khiến toàn bộ cam kết thiếu cơ sở. Lỗi đồng bộ và retry cũng có thể làm độ trễ vượt dự kiến nếu chưa được tính vào mô hình.

### 7.1. Ví dụ tính cận trên

Giả sử một hệ thống đã đo và xác nhận các giới hạn trong điều kiện hoạt động bình thường:

```text
Sao chép nguồn:                  30 giây
Nhận thay đổi qua đồng bộ:       5 phút
Dữ liệu nội bộ còn cũ tối đa:    1 phút
Token cũ được chấp nhận tối đa:  4 phút
Cache quyền tại ứng dụng:        30 giây
```

Cận trên bảo thủ là 11 phút. Nếu đồng bộ chủ động làm mất hiệu lực user cache liên quan, thực tế có thể ngắn hơn. Muốn cam kết ngắn hơn cần bằng chứng về cơ chế đó và độ trễ quan sát được trên toàn cụm.

Nếu yêu cầu gỡ quyền là 60 giây thì cấu hình này chưa đáp ứng. Chỉ giảm TTL user cache xuống 10 giây vẫn không khắc phục chặng đồng bộ 5 phút và token cũ 4 phút.

### 7.2. Tính cả lúc hệ thống suy giảm

Nếu đồng bộ thất bại hai lần liên tiếp, “chạy mỗi 5 phút” không còn có nghĩa dữ liệu mới trong 5 phút. Cần theo dõi thời điểm đồng bộ thành công gần nhất và có chính sách khi độ cũ vượt ngưỡng.

Đối với thao tác nhạy cảm, tổ chức có thể yêu cầu từ chối khi không xác định được quyền đủ mới, hoặc dùng một nguồn kiểm tra quyền bổ sung có SLA phù hợp. Quyết định đó phải được thiết kế ở nơi thực thi quyền; không tự tạo một đường đăng nhập dự phòng bỏ qua nguồn danh tính khi LDAP lỗi.

## 8. Chọn chính sách cache theo tải và độ mới

### 8.1. Bắt đầu từ đường đọc dữ liệu

Với mỗi thuộc tính quan trọng, ghi lại:

```text
Nguồn chuẩn
→ Cơ chế provider hoặc mapper đọc nguồn
→ Dữ liệu cục bộ nếu có
→ Cache liên quan
→ Claim hoặc quyết định sử dụng dữ liệu
→ Cơ chế làm mới tại ứng dụng
```

Nếu chưa biết thuộc tính được đọc ở đâu, việc thử nhiều TTL thường chỉ tạo thêm nhiễu.

### 8.2. Đo tải trước khi giảm mạnh TTL

TTL ngắn hoặc `NO_CACHE` có thể làm tăng truy vấn LDAP, tăng độ trễ đăng nhập và tăng mức phụ thuộc vào sự sẵn sàng của nguồn. Trong giờ cao điểm, tác động có thể lớn hơn nhiều so với thử nghiệm bằng một tài khoản.

Ước lượng sơ bộ có thể dựa vào:

```text
Truy vấn nguồn ≈ số thao tác cần dữ liệu
                 × tỷ lệ phải đọc nguồn
                 × số truy vấn trung bình mỗi thao tác
```

Đây chỉ là cách lập mô hình. Cần đo thực tế vì một luồng có thể phát sinh nhiều truy vấn người dùng, nhóm và thuộc tính; cache hit của một phần không đảm bảo toàn bộ luồng không truy vấn LDAP.

### 8.3. Tránh làm mới đồng loạt không cần thiết

Xóa cache toàn realm có thể tạo đợt tăng truy vấn khi nhiều người dùng cùng hoạt động trở lại. Trong cụm, đây có thể trở thành vấn đề tải nguồn và độ trễ, nhất là khi LDAP cũng đang gặp sự cố.

Nếu chỉ một nhóm dữ liệu có vấn đề, xác định cơ chế cập nhật hoặc vô hiệu hóa có phạm vi phù hợp mà phiên bản và API hỗ trợ. Nếu cần xóa toàn bộ user cache, lập kế hoạch thời điểm, theo dõi tải và kiểm chứng kết quả thay vì lặp lại thao tác mỗi khi có phản ánh dữ liệu cũ.

## 9. Cache trong cụm Keycloak

Cơ chế cache và vô hiệu hóa trong cụm phụ thuộc cấu hình triển khai. Không mặc định mọi mục cache người dùng đều được sao chép nguyên vẹn tới mọi node hoặc mọi thay đổi đều có hiệu lực đồng thời tuyệt đối.

Những điểm cần xác minh gồm:

- Các node có tham gia đúng cụm và trao đổi thông tin vô hiệu hóa như thiết kế hay không.
- Mỗi node có cùng cấu hình provider và mapper hay không.
- Mỗi node truy cập cùng directory endpoint hay những bản sao khác nhau.
- Có một node giữ dữ liệu cũ lâu hơn hoặc không nhận cập nhật hay không.
- Load balancer và session affinity có làm phép thử chỉ đi qua một node hay không.

Ví dụ, mọi lần thử của quản trị viên đều vào node A nên thấy thay đổi. Người dùng khác vào node B vẫn thấy giá trị cũ. Nếu chỉ nhìn kết quả của node A, nhóm vận hành có thể kết luận sai rằng thay đổi đã có hiệu lực trên toàn hệ thống.

Khi đo độ mới, cần phủ các đường đi thực tế và ghi nhận node xử lý qua công cụ quan sát nội bộ phù hợp. Không cần đưa thông tin topology chi tiết ra giao diện người dùng cuối.

## 10. Kiểm thử độ trễ có thể lặp lại

### Bước 1: Chọn dữ liệu thử nghiệm

Dùng tài khoản kiểm thử và một thuộc tính không nhạy cảm trước, ví dụ phòng ban thử nghiệm. Với phép thử quyền, sử dụng role hoặc group không cấp quyền thực trên hệ thống sản xuất.

Ghi lại:

- UUID nguồn hoặc khóa nhận diện ổn định của đối tượng.
- ID người dùng trong Keycloak.
- Provider và mapper liên quan.
- Chính sách cache, lịch đồng bộ và thời hạn token đang dùng.
- Ứng dụng hoặc API dùng để quan sát.

### Bước 2: Ghi mốc thời gian ở từng lớp

Ví dụ nhật ký đo:

| Mốc | Sự kiện |
|---|---|
| `t0` | Thay đổi được ghi nhận ở nguồn chuẩn |
| `t1` | Endpoint LDAP mà Keycloak sử dụng trả giá trị mới |
| `t2` | Keycloak quan sát được giá trị mới theo đường đọc đang kiểm tra |
| `t3` | Token mới có claim mới |
| `t4` | API hoặc ứng dụng thực hiện hành vi mới |

Đồng bộ đồng hồ của các thành phần. Khi đọc token để kiểm tra claim, dùng công cụ kiểm tra nội bộ và không đưa token thật lên dịch vụ bên ngoài.

### Bước 3: Chạy các biến thể độc lập

1. Phiên SSO mới và access token mới.
2. Phiên SSO cũ nhưng phát hành token mới theo luồng được hỗ trợ.
3. Refresh token còn hợp lệ.
4. Access token cũ vẫn còn hạn.
5. Ứng dụng đã có session riêng.
6. Các node Keycloak và directory backend khác nhau.

Không đổi đồng thời nhiều tham số trong một phép thử. Giữ được mối liên hệ giữa thay đổi cấu hình và kết quả quan sát sẽ giúp xác định đúng lớp gây trễ.

### Bước 4: Kiểm thử khi lỗi xảy ra

Trong môi trường kiểm soát, thử LDAP timeout, đồng bộ thất bại, một node mất kết nối và cache vừa bị làm rỗng. Quan sát:

- Đăng nhập nào thành công hoặc thất bại và vì sao.
- Thuộc tính nào còn đọc được từ dữ liệu cục bộ.
- Có dùng giá trị cũ vượt ngưỡng hay không.
- Có cảnh báo về lần cập nhật thành công cuối cùng hay không.
- Thao tác nhạy cảm có tuân thủ chính sách khi quyền không đủ mới hay không.

Không dùng kết quả của một tài khoản đã có phiên để kết luận hệ thống vẫn xác thực mới được khi LDAP không sẵn sàng.

## 11. Xử lý khi cần phản ánh thay đổi khẩn cấp

Một thay đổi như gỡ quyền quản trị cần quy trình nhiều lớp, phù hợp với kiến trúc:

1. Ghi nhận thay đổi ở nguồn quản lý quyền chuẩn và xác minh endpoint đọc đã thấy nó.
2. Kích hoạt hoặc kiểm tra cơ chế để Keycloak nhận thay đổi đối với đúng user, group hoặc mapper.
3. Vô hiệu hóa cache liên quan nếu cần và bằng cơ chế được hỗ trợ.
4. Đánh giá phiên Keycloak, refresh token, phiên offline và phiên ứng dụng theo phạm vi cần thu hồi.
5. Bảo đảm API thực thi chính sách đối với access token cũ theo yêu cầu của hệ thống.
6. Kiểm tra hành vi từ chối thực tế và ghi lại mốc có hiệu lực.

Bước 4 không tự giải quyết mọi access token đã phát hành. API xác minh JWT cục bộ có thể tiếp tục chấp nhận token còn hạn nếu không có một cơ chế kiểm tra trạng thái hoặc quyền mới đáp ứng yêu cầu thu hồi.

Với SLA ngắn hơn thời gian còn sống của token, cần cơ chế phù hợp ở nơi thực thi, chẳng hạn kiểm tra quyền hiện hành từ dịch vụ có thẩm quyền cho thao tác nhạy cảm, hoặc một cơ chế kiểm tra trạng thái token được hệ thống hỗ trợ và đã kiểm chứng. Phải tính cả TTL của kết quả kiểm tra đó.

Không coi một tùy chọn thu hồi hoặc một lời gọi introspection bất kỳ là bảo đảm tổng quát. Hành vi đối với loại token, trạng thái phiên và các cache liên quan cần được xác nhận trong cấu hình triển khai.

## 12. Chẩn đoán theo biểu hiện

| Biểu hiện | Khả năng cần kiểm tra |
|---|---|
| LDAP trả giá trị mới nhưng hồ sơ Keycloak còn cũ | Import, mapper, lịch đồng bộ hoặc user cache |
| Hồ sơ Keycloak mới nhưng access token cũ | Token được phát hành trước thay đổi |
| Token mới vẫn có claim cũ | Đường dữ liệu của protocol mapper, phiên hoặc cache liên quan |
| Token mới đúng nhưng giao diện còn dữ liệu cũ | Session, cache hồ sơ hoặc dữ liệu lưu riêng của ứng dụng |
| Chỉ một số người dùng bị trễ | Mapper, phạm vi nguồn, tài khoản chưa import hoặc đường truy cập khác |
| Chỉ một số node thấy dữ liệu mới | Cụm, vô hiệu hóa cache, cấu hình hoặc directory endpoint khác nhau |
| Xóa cache nhiều lần vẫn không cập nhật | Dữ liệu cũ ở lớp import, nguồn hoặc mapper; không chỉ user cache |
| Tắt cache làm đăng nhập chậm nhưng không mới hơn | Đường đọc khác vẫn dùng dữ liệu cũ; LDAP trở thành điểm nghẽn |

Bắt đầu từ nguồn chuẩn rồi đi dần đến quyết định ở ứng dụng. Cách này tránh việc sửa TTL của Keycloak trong khi vấn đề nằm ở token hoặc cache của API.

## 13. Giám sát những gì?

Một hệ thống federation cần quan sát cả hiệu năng và độ mới:

- Thời gian kết nối, bind và truy vấn LDAP theo khả năng đo của hạ tầng.
- Tỷ lệ lỗi truy vấn và số lần đồng bộ thất bại.
- Thời điểm đồng bộ thành công gần nhất cùng số lượng bản ghi lỗi.
- Chỉ số cache có sẵn trong phiên bản triển khai và độ trễ theo từng node.
- Thời gian từ một thay đổi thử nghiệm đến khi API phản ánh thay đổi.
- Mức tăng truy vấn sau triển khai, khởi động node hoặc xóa cache.

Không khẳng định hệ thống đạt độ mới chỉ dựa vào tỷ lệ cache hit cao hoặc độ trễ đăng nhập thấp. Hai chỉ số đó có thể tốt trong khi dữ liệu quyền vẫn cũ.

Đặt cảnh báo theo ngưỡng dữ liệu cũ có ảnh hưởng nghiệp vụ. Ví dụ, cảnh báo khi thời điểm đồng bộ thành công cuối cùng vượt quá cửa sổ đã được phép, thay vì chỉ báo lỗi một lần rồi im lặng khi tiến trình vẫn đang retry.

## 14. Tình huống thực tế

Một tổ chức yêu cầu quyền phê duyệt thanh toán bị gỡ trong tối đa một phút sau quyết định nghỉ việc. Họ cấu hình user cache tối đa 30 giây và cho rằng đã đáp ứng yêu cầu.

Kiểm thử cho thấy:

- Group ở LDAP chỉ được phản ánh qua lịch đồng bộ 10 phút.
- Access token có thể được API chấp nhận trong 5 phút sau khi phát hành.
- Ứng dụng giữ quyền phê duyệt trong session đến khi người dùng đăng xuất.

Trong thiết kế này, TTL user cache 30 giây không phải giới hạn hiệu lực của quyền. Session ứng dụng thậm chí còn khiến độ trễ không có cận trên phù hợp với yêu cầu một phút.

Nhóm thiết kế lại đường thu hồi: xác minh nguồn đã cập nhật, dùng cơ chế nhận thay đổi phù hợp, phối hợp thu hồi phiên và bổ sung kiểm tra quyền hiện hành tại thao tác phê duyệt. Họ đo từ thời điểm quyết định được ghi nhận đến lúc API từ chối, trên các node khác nhau và cả khi hệ thống suy giảm.

Họ vẫn dùng cache cho dữ liệu hồ sơ ít nhạy cảm, vì việc giảm tải LDAP vẫn có giá trị. Chính sách độ mới được gắn với loại dữ liệu và nơi thực thi quyền thay vì áp một TTL cho mọi vấn đề.

## 15. Tiêu chí hoàn thành

Một thiết kế cache và độ mới rõ ràng cần trả lời được:

- Mỗi thuộc tính quan trọng được đọc từ LDAP, hồ sơ import hay dữ liệu cục bộ nào?
- Cache nào có thể giữ giá trị đó và điều gì làm nó hết hiệu lực?
- Đồng bộ, mapper, phiên và token tác động đến thời điểm phản ánh thay đổi ra sao?
- Hành vi có nhất quán trên mọi node và endpoint thư mục không?
- Độ trễ tối đa được cam kết ở hồ sơ, token hay hành vi cấp quyền tại API?
- Khi nguồn hoặc đồng bộ lỗi, hệ thống chấp nhận dữ liệu cũ trong bao lâu?
- Quy trình khẩn cấp đã được kiểm thử với token và session hiện hữu chưa?

Khi các câu hỏi này có bằng chứng đo lường, cache trở thành một lựa chọn hiệu năng có thể quản lý. Khi chỉ biết một TTL mà chưa biết đường dữ liệu, hệ thống chưa có cơ sở để cam kết thay đổi danh tính hoặc quyền sẽ có hiệu lực đúng hạn.