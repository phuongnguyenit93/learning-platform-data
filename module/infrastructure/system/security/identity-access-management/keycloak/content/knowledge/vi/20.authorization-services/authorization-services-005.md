# Chính sách tổng hợp và chiến lược kết hợp kết quả

## 1. Một tập policy đúng chưa chắc tạo ra quyết định đúng

Một hành động nhạy cảm thường phải thỏa mãn nhiều điều kiện. Ví dụ, người duyệt hóa đơn phải có năng lực xét duyệt, lời gọi phải đến từ ứng dụng được chấp nhận và thời điểm xử lý phải nằm trong khoảng cho phép.

Mỗi policy có thể kiểm tra chính xác điều kiện của mình, nhưng hệ thống vẫn cấp quyền sai nếu cách kết hợp kết quả không phù hợp. Khi nghiệp vụ yêu cầu “có quyền xét duyệt **và** trong giờ cho phép”, việc dùng chiến lược “chỉ cần một điều kiện đạt” sẽ mở quyền ngoài mong muốn.

Trong Keycloak Authorization Services, cần phân biệt:

- **Policy đơn:** đánh giá một điều kiện hoặc một nhóm điều kiện theo loại policy đang dùng.
- **Aggregate policy:** tham chiếu các policy khác và kết hợp kết quả thành một policy có thể tái sử dụng.
- **Decision strategy:** quy tắc dùng để kết hợp các kết quả tại một tầng đánh giá.
- **Logic của policy:** lựa chọn diễn giải kết quả theo logic dương hoặc phủ định.

Bài học tập trung vào việc chuyển yêu cầu nghiệp vụ thành một cây quyết định rõ ràng, chọn chiến lược đúng ở từng tầng và chứng minh rằng các điều kiện bắt buộc không bị một nhánh cho phép rộng hơn vượt qua.

## 2. Từ câu nghiệp vụ đến biểu thức logic

Xét yêu cầu cho scope `approve` của API hóa đơn:

> Người dùng có role xét duyệt hoặc thuộc nhóm tài chính cấp cao; đồng thời lời gọi phải đến từ client được chấp nhận và nằm trong khung thời gian cho phép.

Ký hiệu các điều kiện:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `R` | Có role xét duyệt phù hợp |
| `G` | Thuộc nhóm tài chính cấp cao được cấu hình |
| `W` | Nằm trong khung thời gian cho phép |
| `C` | Ngữ cảnh client đáp ứng điều kiện được cấu hình |

Biểu thức mong muốn:

```text
(R OR G) AND W AND C
```

Dấu ngoặc rất quan trọng. Biểu thức sau có ý nghĩa khác:

```text
R OR (G AND W AND C)
```

Với biểu thức thứ hai, người có `R` có thể được cho phép dù không thỏa `W` hoặc `C`. Đây có thể là một đường bỏ qua kiểm soát mà người cấu hình không chủ ý tạo ra.

Cách viết “phải có role xét duyệt hoặc nhóm cấp cao và đúng giờ” trong tài liệu dễ gây hiểu nhầm. Trước khi cấu hình, hãy viết điều kiện bằng từ AND, OR và dấu ngoặc, rồi thống nhất ví dụ được phép và bị cấm.

Giới hạn tenant, trạng thái hóa đơn và nguyên tắc người tạo không được tự duyệt vẫn cần được thực thi ở nơi có dữ liệu đáng tin cậy. Nếu chưa có policy phù hợp để đánh giá chúng trong Keycloak, API phải kiểm tra. Không xem biểu thức trên là toàn bộ kiểm soát nghiệp vụ nếu yêu cầu còn các điều kiện khác.

## 3. Aggregate policy là một nút trong cây quyết định

Có thể tổ chức ví dụ thành hai aggregate policy:

```text
A-eligible-approver
  Strategy: Affirmative
  Children:
    P-has-approver-role
    P-in-senior-finance-group

A-approval-preconditions
  Strategy: Unanimous
  Children:
    A-eligible-approver
    P-within-approval-window
    P-accepted-client
```

Sau đó, permission cho scope `approve` tham chiếu `A-approval-preconditions`.

```mermaid
flowchart TD
    PERM[Permission: approve hóa đơn] --> ALL[Aggregate: điều kiện phê duyệt\nUnanimous]
    ALL --> ANY[Aggregate: đủ tư cách\nAffirmative]
    ANY --> R[Role xét duyệt]
    ANY --> G[Nhóm tài chính cấp cao]
    ALL --> W[Trong khung thời gian]
    ALL --> C[Client được chấp nhận]
```

Aggregate policy không tự xác định hóa đơn nào được bảo vệ. Permission vẫn là nơi nối policy với resource hoặc scope phù hợp.

Việc đặt tên các aggregate theo ý nghĩa nghiệp vụ giúp người đọc nhận ra vai trò của chúng. Một tên như `approval-preconditions` rõ hơn `policy-03`, nhưng tên tốt không thay thế việc xem chiến lược và các policy con thực tế.

Không tạo chu trình tham chiếu giữa các aggregate. Một cây hoặc đồ thị phụ thuộc có hướng không vòng sẽ dễ đánh giá, kiểm tra và quản lý hơn. Không thiết kế phụ thuộc vào hành vi xử lý lỗi khi cấu hình vòng lặp bị hệ thống từ chối.

## 4. Affirmative: một kết quả cho phép là đủ

Ở một tầng tổng hợp dùng `Affirmative`, ít nhất một policy con cho phép có thể tạo kết quả cho phép tại tầng đó.

Với hai policy `P1` và `P2`:

| `P1` | `P2` | Affirmative |
| --- | --- | --- |
| Từ chối | Từ chối | Từ chối |
| Cho phép | Từ chối | Cho phép |
| Từ chối | Cho phép | Cho phép |
| Cho phép | Cho phép | Cho phép |

Chiến lược này phù hợp với các **con đường thay thế hợp lệ**. Ví dụ, có role xét duyệt hoặc thuộc một nhóm được chấp nhận đều đủ thỏa điều kiện về tư cách.

Nó không phù hợp để nối các điều kiện bắt buộc đồng thời. Nếu “có role” và “đúng khung giờ” được nối bằng `Affirmative`, người ngoài khung giờ vẫn có thể được cho phép nhờ role.

Một policy con trả từ chối không có nghĩa nó sẽ phủ quyết các policy còn lại. Vì vậy, không gắn một policy có tên `block-outside-hours` vào một tập `Affirmative` rồi suy rằng nó có thể ngăn mọi nhánh cho phép khác.

## 5. Unanimous: tất cả điều kiện tham gia phải cho phép

`Unanimous` phù hợp khi mọi policy tham gia tại tầng đó đều là điều kiện bắt buộc.

| `P1` | `P2` | Unanimous |
| --- | --- | --- |
| Từ chối | Từ chối | Từ chối |
| Cho phép | Từ chối | Từ chối |
| Từ chối | Cho phép | Từ chối |
| Cho phép | Cho phép | Cho phép |

Trong ví dụ, `A-approval-preconditions` yêu cầu:

```text
Đủ tư cách AND đúng thời gian AND đúng client
```

Một điều kiện không đạt phải làm nút tổng hợp này từ chối.

Tuy nhiên, chỉ đặt một aggregate thành `Unanimous` chưa chứng minh quyết định cuối cùng không thể bị vượt qua. Nếu một permission khác hoặc tầng kết hợp bên ngoài vẫn cho phép qua một đường rộng hơn, request cuối cùng có thể có kết quả khác.

Cũng không nên gắn mọi điều kiện của mọi nghiệp vụ vào một aggregate chung. Điều kiện bắt buộc cho `approve` chưa chắc phải áp dụng cho `read`. Tái sử dụng cần bám theo ý nghĩa nghiệp vụ và phạm vi hành động.

## 6. Consensus: số kết quả cho phép phải chiếm ưu thế

Với `Consensus`, số policy cho phép phải lớn hơn số policy từ chối tại tầng tổng hợp đó. Khi hòa, kết quả không trở thành cho phép.

Với ba policy:

| Số cho phép | Số từ chối | Consensus |
| --- | --- | --- |
| 0 | 3 | Từ chối |
| 1 | 2 | Từ chối |
| 2 | 1 | Cho phép |
| 3 | 0 | Cho phép |

Với bốn policy, hai cho phép và hai từ chối là hòa; muốn cho phép phải có ít nhất ba kết quả cho phép.

Chiến lược này chỉ phù hợp khi nghiệp vụ thực sự chấp nhận cách tính theo đa số. Nó không thay thế điều kiện bắt buộc. Nếu “đúng tenant” là bắt buộc, không đưa điều kiện này vào một cuộc bỏ phiếu mà hai điều kiện khác có thể thắng nó.

### Đếm policy không đồng nghĩa đếm những bằng chứng độc lập

Nếu ba policy đều kiểm tra những role gần như tương đương, chúng không nhất thiết là ba nguồn bằng chứng độc lập. Việc thêm các policy tương đương có thể thay đổi kết quả đa số mà không tăng mức tin cậy của quyết định.

Ví dụ, hai policy dựa trên role đến từ cùng một nguồn quản trị cùng cho phép, trong khi điều kiện bắt buộc về thời gian từ chối. `Consensus` có thể cho phép theo tỷ lệ 2–1, dù nghiệp vụ muốn ngoài giờ phải bị chặn.

### Aggregate lồng nhau được tính theo từng tầng

Giả sử `A1` tổng hợp năm policy con và trả từ chối. Ở tầng ngoài, `A1` chỉ đóng góp kết quả của chính nó, không tự chuyển thành năm phiếu từ chối.

```text
A-final dùng Consensus:
  A1 -> Từ chối
  P6 -> Cho phép
  P7 -> Cho phép

Kết quả tại A-final: Cho phép
```

Không tính đa số bằng cách gom tất cả policy lá của cả cây. Cần đánh giá từ dưới lên theo cấu trúc thực tế.

## 7. Logic dương và logic phủ định

Logic dương giữ ý nghĩa kết quả của policy; logic phủ định đảo ý nghĩa kết quả theo cơ chế của policy đó.

Ví dụ dùng group:

```text
P-member-of-blocked-approvers
  Điều kiện: thuộc group blocked-approvers
  Logic dương:
    Có trong group    -> Cho phép về mặt kết quả policy này
    Không trong group -> Từ chối
```

Tên group có chữ `blocked` không làm kết quả tự trở thành từ chối. Policy đang kiểm tra tư cách thành viên; khi điều kiện đúng, kết quả dương của nó là đúng.

Để biểu diễn “không thuộc nhóm bị chặn”, có thể dùng logic phủ định phù hợp:

```text
P-not-blocked
  Điều kiện cơ sở: thuộc group blocked-approvers
  Logic phủ định:
    Có trong group    -> Từ chối
    Không trong group -> Cho phép
```

Sau đó, nếu yêu cầu là có tư cách xét duyệt **và** không bị chặn:

```text
A-final dùng Unanimous:
  A-eligible-approver
  P-not-blocked
```

Nếu dùng `Affirmative` cho hai policy này, một người bị chặn nhưng có tư cách xét duyệt vẫn có thể được cho phép bởi nhánh còn lại.

### Phủ định một aggregate làm đổi cả biểu thức

Với logic dương:

```text
A = P1 AND P2
```

Nếu phủ định kết quả của aggregate:

```text
NOT (P1 AND P2)
```

Biểu thức này tương đương:

```text
(NOT P1) OR (NOT P2)
```

Nó khác với “cả hai điều kiện đều không đạt”:

```text
(NOT P1) AND (NOT P2)
```

Do đó, đặt logic phủ định ở policy lá và đặt ở aggregate là hai thay đổi khác nhau. Khi dùng phủ định, phải viết lại biểu thức đầy đủ và kiểm tra các trường hợp biên; không chỉ nhìn tên policy.

## 8. Có nhiều tầng kết hợp kết quả

Một quyết định có thể đi qua các tầng sau:

| Tầng | Đang kết hợp gì? | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Aggregate policy | Kết quả của các policy con | AND, OR hay đa số đúng với nghiệp vụ? |
| Permission | Các policy liên kết với permission | Có policy nào tạo đường cho phép thay thế ngoài ý muốn? |
| Resource server | Các permission liên quan được đánh giá theo cấu hình | Một permission rộng có thể làm kết quả cuối cùng được cho phép không? |
| Điểm thực thi của API | Kết quả phân quyền với kiểm tra token và điều kiện nghiệp vụ | API có thực sự yêu cầu mọi điều kiện bắt buộc? |

Cách hiển thị tùy chọn và hành vi cụ thể cần được đối chiếu với phiên bản đang triển khai. Không suy rằng chỉ có một trường `Decision Strategy` áp dụng cho toàn bộ cây.

Ví dụ về đường cấp quyền vượt qua kiểm soát:

```text
Permission A: approve trên hóa đơn
  Policy: đủ tư cách AND đúng giờ
  Kết quả: Từ chối

Permission B: quyền rộng áp dụng cùng yêu cầu
  Policy: mọi người dùng trong nhóm employees
  Kết quả: Cho phép
```

Nếu tầng kết hợp các permission cho phép theo một kết quả chấp thuận, permission B có thể làm yêu cầu thành công dù permission A đã từ chối.

Cách xử lý không phải chỉ sửa tên hoặc thêm một policy từ chối vào permission A. Cần xác định toàn bộ permission áp dụng cho resource và scope, rồi thu hẹp hoặc loại bỏ đường cấp quyền thừa.

Đặc biệt chú ý permission áp dụng theo resource type, scope dùng chung, resource mặc định hoặc cấu hình mẫu ban đầu. Chúng có thể cùng tham gia những yêu cầu mà người cấu hình tưởng chỉ đi qua một permission riêng.

## 9. Quy trình xây dựng cây policy

### Bước 1: Viết hợp đồng truy cập

Nêu rõ chủ thể, resource, scope và các điều kiện bắt buộc. Ví dụ:

```text
Resource server: invoice-api
Scope: approve
Đối tượng: hóa đơn được yêu cầu
Điều kiện trong cây policy: (R OR G) AND W AND C
Điều kiện nghiệp vụ tại API: đúng tenant, trạng thái cho phép,
                           không vi phạm tách biệt nhiệm vụ
```

Phải chỉ rõ phần nào được kiểm tra ở Keycloak và phần nào nằm ở API. Một ô trống trong tài liệu không được hiểu là hệ thống tự kiểm tra.

### Bước 2: Chuẩn hóa các policy lá

Mỗi policy lá nên có ý nghĩa dễ kiểm chứng. Ví dụ, `P-within-approval-window` chỉ đại diện khoảng thời gian được phép; không đồng thời mang ý nghĩa “đúng thời gian hoặc quản trị viên”.

Kiểm tra dữ liệu đầu vào của từng loại policy:

- Role được lấy từ realm hay client nào, có composite hoặc kế thừa liên quan không?
- Group nào được tham chiếu, và membership ở nhóm con được xử lý như thế nào trong cấu hình?
- Thời gian được đánh giá theo thiết lập nào, gồm những biên bắt đầu và kết thúc nào?
- Client trong ngữ cảnh đánh giá được nhận diện thế nào, có đúng danh tính caller dự kiến không?

Không tin các giá trị role, group hoặc client do caller tự gửi trong một JSON tùy ý. Ngữ cảnh phân quyền phải được tạo từ dữ liệu đã xác thực và nguồn tin cậy.

### Bước 3: Tạo aggregate theo từng nhóm ý nghĩa

Tạo một aggregate OR cho các cách đáp ứng tư cách. Tạo aggregate AND bên ngoài cho các điều kiện bắt buộc. Chọn chiến lược một cách tường minh, không dựa vào giá trị mặc định mà người khác có thể hiểu khác.

Giữ số tầng vừa đủ để biểu đạt yêu cầu. Một cây quá sâu làm khó việc tìm nhánh nào cho phép và tăng nguy cơ hiểu sai ảnh hưởng của một thay đổi.

### Bước 4: Nối aggregate với permission đúng phạm vi

Chọn resource hoặc resource type, scope và policy tương ứng. Đảm bảo permission cho `read` không vô tình được dùng như căn cứ cho `approve`.

Rà soát các permission khác có thể cùng áp dụng, bao gồm cấu hình được tạo mặc định. Không chỉ xem permission vừa tạo.

### Bước 5: Kiểm tra đường thực thi của API

API phải xác thực token hoặc phản hồi quyết định theo hợp đồng tích hợp, kiểm tra đúng resource và scope rồi thực thi kết quả. Tài khoản hoặc token có quyền cho hóa đơn khác không được dùng để duyệt hóa đơn hiện tại.

Chế độ thực thi cần phù hợp với tài nguyên được bảo vệ. Không để chế độ dễ dãi hoặc một nhánh xử lý lỗi cho phép request vượt qua khi không có quyết định hợp lệ.

## 10. Ma trận kiểm thử cho biểu thức lồng nhau

Với biểu thức `(R OR G) AND W AND C`, các ca sau làm rõ từng điều kiện:

| `R` | `G` | `W` | `C` | Mong đợi | Điều được chứng minh |
| --- | --- | --- | --- | --- | --- |
| Không | Không | Có | Có | Từ chối | Thiếu mọi con đường đáp ứng tư cách |
| Có | Không | Có | Có | Cho phép | Role là một con đường hợp lệ |
| Không | Có | Có | Có | Cho phép | Group là con đường thay thế hợp lệ |
| Có | Có | Có | Có | Cho phép | Thỏa mọi nhóm điều kiện |
| Có | Không | Không | Có | Từ chối | Role không vượt qua giới hạn thời gian |
| Không | Có | Không | Có | Từ chối | Group không vượt qua giới hạn thời gian |
| Có | Không | Có | Không | Từ chối | Role không vượt qua giới hạn client |
| Không | Có | Có | Không | Từ chối | Group không vượt qua giới hạn client |
| Có | Có | Không | Không | Từ chối | Hai con đường tư cách cùng đúng vẫn chưa đủ |

Đây là ma trận tiêu biểu, không phải toàn bộ tổ hợp. Với một cây nhỏ, có thể liệt kê đầy đủ bảng chân trị để tránh bỏ sót. Với cây lớn, vẫn cần bảo đảm mỗi điều kiện bắt buộc có ít nhất một ca nó thất bại trong khi các điều kiện khác đều đạt.

Kiểm thử thêm:

- Thêm một policy con vào aggregate và xác nhận nó làm thay đổi kết quả theo đúng ý nghĩa mong muốn.
- Thay đổi membership, role kế thừa hoặc cấu hình client và dùng ngữ cảnh mới để kiểm tra.
- Truy cập resource khác, scope khác và tenant khác.
- Kiểm tra trước, đúng biên và sau khoảng thời gian được phép.
- Kiểm tra trường hợp không có permission phù hợp, policy lỗi hoặc dịch vụ quyết định không sẵn sàng.
- Kiểm tra đường truy cập trực tiếp vào API, không chỉ luồng từ giao diện.

Một ca đáng lẽ bị cấm nhưng API trả dữ liệu hoặc thay đổi trạng thái thành công là lỗi phân quyền, dù công cụ đánh giá policy riêng lẻ cho kết quả từ chối.

## 11. Chẩn đoán khi kết quả trái mong đợi

### Policy đơn đúng nhưng permission cho phép sai

Kiểm tra danh sách policy được liên kết và chiến lược của permission. Một policy khác có thể đang cho phép theo OR.

### Aggregate từ chối nhưng request vẫn thành công

Tìm tất cả permission áp dụng cho resource và scope. Kiểm tra tầng kết hợp permission, token quyền cũ, cache và điểm thực thi tại API. Có thể request đã đi qua một đường không sử dụng quyết định vừa quan sát.

### Người có role bất ngờ được phép

Mở rộng role composite và kiểm tra group kế thừa theo cấu hình. Tên role được gán trực tiếp chưa phản ánh mọi điều kiện role mà policy có thể nhìn thấy.

### Ngoài giờ vẫn được phép

Kiểm tra điều kiện thời gian có nằm trong aggregate AND bắt buộc hay chỉ là một nhánh OR. Xác định thời điểm policy được đánh giá và việc quyền đã cấp có được giữ trong token hoặc cache qua thời điểm kết thúc hay không.

### Thêm policy làm quyền rộng hơn

Với `Affirmative`, thêm một nhánh có thể tạo một con đường cho phép mới. Với `Consensus`, thêm một policy có thể làm thay đổi tỷ lệ phiếu. Việc “thêm kiểm tra” không mặc nhiên làm hệ thống chặt hơn.

### Tên policy là deny nhưng nó không phủ quyết

Xem logic dương hoặc phủ định và chiến lược của tầng chứa policy. Tên hiển thị không định nghĩa độ ưu tiên. Một kết quả từ chối tại một nhánh không tự có tính chất deny-overrides toàn cục.

Không sửa lỗi bằng cách cấp role quản trị rộng hoặc thêm một policy luôn cho phép để request chạy được. Cần tìm đúng nút trong cây đã đánh giá khác với hợp đồng.

## 12. Token, cache và thời điểm đánh giá

Một policy thời gian hoặc membership có thể thay đổi sau khi quyền đã được cấp. Nếu API sử dụng một token quyền còn hiệu lực hoặc cache quyết định, nó có thể chưa đánh giá lại ngay tại thời điểm dữ liệu thay đổi.

Ví dụ:

```text
16:55 -> Policy cho phép và quyền được cấp
17:00 -> Khung giờ kết thúc
17:02 -> API nhận request cùng token quyền còn hiệu lực
```

Kết quả ở 17:02 phụ thuộc thiết kế thực thi. Nếu API chỉ xác minh token còn hạn mà không đánh giá lại giới hạn thời gian, giới hạn kết thúc lúc 17:00 có thể chưa được áp dụng như nghiệp vụ kỳ vọng.

Cần quyết định rõ:

- Quyền phải phản ánh điều kiện tại lúc cấp hay tại lúc sử dụng?
- Mức trễ chấp nhận được sau khi đổi role, group hoặc policy là bao lâu?
- Thời hạn token và thời gian cache phù hợp là gì?
- Khi cần thu hồi khẩn cấp, có biện pháp nào được kiểm chứng?

Không mặc định sửa policy sẽ lập tức làm mọi token và cache đã tồn tại mất hiệu lực. Với điều kiện phải luôn đúng tại thời điểm ghi dữ liệu, cân nhắc đánh giá lại hoặc kiểm tra bổ sung ngay trong đường xử lý nghiệp vụ.

Các lỗi mạng, dữ liệu ngữ cảnh thiếu hoặc phản hồi không hợp lệ phải được xử lý theo hợp đồng bảo mật. Không coi lỗi đánh giá là một phiếu cho phép, cũng không tự động đổi sang chiến lược dễ dãi để duy trì khả dụng.

## 13. Quản lý thay đổi aggregate policy dùng chung

Một aggregate có thể được nhiều permission hoặc aggregate khác tham chiếu. Sửa một policy lá có thể lan tác động tới nhiều resource và scope.

Trước khi thay đổi, xác định:

| Nội dung cần biết | Lý do |
| --- | --- |
| Các aggregate và permission đang tham chiếu | Ước lượng phạm vi ảnh hưởng |
| Biểu thức logic trước và sau | Nhận ra thay đổi mở rộng hay thu hẹp quyền |
| Các role, group, client, thời gian liên quan | Chuẩn bị ngữ cảnh kiểm thử thực tế |
| Đường cấp quyền song song | Tránh bỏ sót một nhánh vẫn cho phép |
| Token và cache có thể còn hiệu lực | Hiểu thời điểm thay đổi tác động tới API |
| Cách quay lại cấu hình trước | Xử lý nhanh khi thay đổi gây kết quả ngoài dự kiến |

Một thay đổi tưởng nhỏ như thêm `P-emergency-access` vào aggregate `Affirmative` có thể mở một con đường truy cập mới cho mọi permission dùng aggregate đó. Nếu truy cập khẩn cấp cần điều kiện bổ sung, hãy biểu diễn điều kiện đó trong một nhánh có cấu trúc rõ ràng và kiểm thử riêng.

Với nghiệp vụ nhạy cảm, lưu mô tả biểu thức, bảng ca kiểm thử và dấu vết thay đổi cấu hình. Không lưu token hoặc secret thật trong tài liệu kiểm thử.

## 14. Tiêu chí hoàn thành một mô hình kết hợp policy

Một cấu hình có cơ sở để đưa vào sử dụng khi:

1. Yêu cầu nghiệp vụ đã được viết thành biểu thức có dấu ngoặc rõ ràng.
2. Từng policy lá có ý nghĩa, dữ liệu đầu vào và kết quả mong đợi được xác định.
3. Aggregate dùng đúng AND, OR hoặc đa số theo từng nhóm điều kiện.
4. Logic phủ định được kiểm tra bằng bảng chân trị, không dựa vào tên policy.
5. Permission và tầng kết hợp bên ngoài không tạo đường cấp quyền vượt qua điều kiện bắt buộc.
6. API thực thi đúng quyết định cho chủ thể, resource và scope cụ thể.
7. Các ca phủ định, trường hợp lỗi và độ trễ do token hoặc cache đã được kiểm tra.
8. Có chủ sở hữu và quy trình rà soát tác động khi thay đổi policy dùng chung.

Aggregate policy giúp chia một quy tắc phức tạp thành những phần có thể hiểu và tái sử dụng. Độ an toàn của mô hình phụ thuộc vào cách nối các phần đó và cách API thực thi kết quả, đặc biệt là việc giữ mọi điều kiện bắt buộc trên tất cả các đường có thể dẫn tới cho phép.