# Xử lý sinh, hủy và đồng bộ vòng đời thực thể

> **Trọng tâm bài học:** Đồng bộ đúng vòng đời nghĩa là xác định thực thể thuộc phiên thế giới nào, lần tồn tại nào và tiền tố lịch sử nào trước khi tạo hay cập nhật biểu diễn cục bộ. **Nguyên tắc cốt lõi:** Bảng logic là nguồn dữ liệu cho view; chỉ áp dụng sự kiện đúng thứ tự, cam kết baseline đầy đủ một lần và loại callback không còn đúng vé tác vụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt epoch, ID, generation và vé tạo view bằng một tình huống tái sử dụng ô chậu.
- Thiết kế thông điệp spawn, update, despawn với miền giá trị và tiền điều kiện áp dụng rõ ràng.
- Dựng baseline đủ bốn ô và kiểm chứng rằng nền không hợp lệ không thay một phần trạng thái.
- Kiểm chứng callback tới muộn bị loại sau despawn, đổi baseline hoặc đổi readiness.
- Tính giới hạn cửa sổ và thời hạn khoảng thiếu để quyết định lúc cần baseline mới.
- Viết kiểm tra xác định cho đảo thứ tự, bản lặp, thay baseline và tái sử dụng ID.

## 1. Vì sao vị trí đúng vẫn chưa đủ?

Trong trò chơi chăm sóc nhà kính hợp tác, hai người có thể thấy cùng độ ẩm của một chậu cây nhưng vẫn không chơi được cùng nhau: một máy còn hiển thị chậu đã được thu dọn, máy khác chưa tạo xong chậu mới; một cập nhật muộn của chậu cũ lại bị gắn vào chậu vừa tái sử dụng cùng số ID.

Đó là lỗi **vòng đời thực thể**, không phải lỗi nội suy chuyển động. Trước khi hỏi “chậu đang ở đâu?”, hệ thống phải trả lời:

1. Chậu này có tồn tại trong thế giới có thẩm quyền không?
2. Nó thuộc lần tồn tại nào của ID này?
3. Máy nhận đã biết trạng thái nền đủ mới chưa?
4. Đối tượng hiển thị cục bộ đã sẵn sàng chưa?
5. Một thông điệp hoặc tác vụ tải tài nguyên đến muộn còn được phép tác động không?

Bài học thuộc phần **Đồng bộ nhiều người** của nền tảng phát triển trò chơi. Ta xây dựng nguyên mẫu JavaScript thuần bộ nhớ cho một nhà kính ảo, tách luật tồn tại của cây khỏi việc tạo hình ảnh trên từng máy. Không có kết nối mạng thật, thư viện truyền tải hay mã tích hợp engine. Mục tiêu là hiểu và thử nghiệm hợp đồng vòng đời trước khi gắn nó vào vòng lặp cập nhật, giao diện và hệ thống tài nguyên.

**Kiến thức nên có:** đối tượng, Map, hàm, điều kiện, số nguyên an toàn trong JavaScript; khái niệm máy có thẩm quyền và bản sao phía người chơi. Bạn không cần cài engine để chạy ví dụ.

## 2. Các loại “đối tượng” dễ bị nhầm

### 2.1. Thực thể logic và view không có cùng vòng đời

**Thực thể logic** là dữ liệu có ý nghĩa với luật chơi: giống cây, độ ẩm, tình trạng còn tồn tại. Trong mô hình bài học, một bộ điều phối có thẩm quyền quyết định tạo và thu dọn cây; phía người chơi chỉ tiếp nhận kết quả đã được chấp nhận.

**View** là biểu diễn cục bộ: hình chậu, nhãn độ ẩm, hoạt ảnh xuất hiện. View có thể chưa tạo xong dù thực thể logic đã tồn tại. View cũng có thể bị thu hồi để đổi cảnh hoặc trả tài nguyên vào pool mà thực thể logic vẫn còn.

Không dùng sự kiện “view được tạo” để tự động tưới cây hoặc trừ hạt giống. Đó là hiệu ứng nghiệp vụ, phải dựa trên quyết định logic tương ứng. Nếu không, tải lại cảnh hoặc áp dụng baseline có thể thực hiện luật chơi thêm lần nữa.

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Thực thể logic | Cái gì đang tồn tại trong luật chơi? | Cây bạc hà, độ ẩm 40 |
| ID mạng | Địa chỉ nào dùng để tham chiếu thực thể trong phạm vi đã định? | Ô chậu số 1 |
| Thế hệ tồn tại, gọi là gen | Đây là lần sử dụng nào của địa chỉ đó? | Ô 1, thế hệ 2 |
| View cục bộ | Người chơi đang có biểu diễn nào để nhìn hoặc chọn? | Hình chậu đang tải |
| Vé tạo view | Tác vụ tạo view cụ thể nào còn hợp lệ? | Vé A bị thay bởi vé B |
| Mã nội dung | Loại tài nguyên nào cần dựng? | mint, fern |

Một mã prefab hoặc một tên node không tự động trở thành ID của từng thực thể. Hai cây cùng giống dùng cùng nội dung nhưng vẫn là hai thực thể riêng.

### 2.2. Khóa nhận dạng cần đủ phạm vi

Trong ví dụ, khóa logic là bộ ba:

\[
K = (\text{epoch}, \text{id}, \text{gen})
\]

- **epoch**: phiên thế giới do bộ điều phối cấp; không tái sử dụng trong phạm vi cần phân biệt.
- **id**: một trong bốn địa chỉ ô chậu 1..4.
- **gen**: bộ đếm tăng khi một ô chuyển từ đã nghỉ sang một lần tồn tại mới.

Ví dụ (7, 1, 1) đã bị hủy. Khi trồng cây khác vào ô 1, thực thể mới là (7, 1, 2). Cập nhật dành cho (7, 1, 1) không được sửa cây mới.

Tái sử dụng một object từ pool không làm hai thế hệ trở thành một. Ngược lại, thay view vì đổi mức chất lượng đồ họa không tạo thế hệ logic mới.

Epoch trong bài là số nguyên để dễ quan sát, không phải thời gian thực hay mã xác thực. Khi đổi thế giới, bộ điều phối phải đóng bản sao cũ rồi tạo bản sao có epoch mới. Không để bất cứ thông điệp tới nào tự ý thay epoch đang hoạt động.

### 2.3. Tồn tại, nhìn thấy và điều khiển là ba trục

- **Despawn có thẩm quyền:** kết thúc lần tồn tại logic.
- **Ra khỏi vùng quan tâm:** ngừng cung cấp hoặc hiển thị thực thể cho một người chơi; chưa chắc thực thể đã bị hủy trên thế giới.
- **Chuyển quyền điều khiển:** đổi người được gửi yêu cầu hợp lệ cho thực thể; không nhất thiết đổi ID hay thế hệ.
- **View chưa sẵn sàng:** máy chưa có tài nguyên hiển thị; không phải bằng chứng thực thể không tồn tại.

Bài này cố ý dùng **toàn bộ bốn ô nhà kính** làm một phạm vi đồng bộ cố định. Không triển khai thay vùng quan tâm. Nếu mở rộng sang nhiều khu nhà kính, cần định nghĩa rõ phạm vi của mỗi stream và của từng baseline, thay vì diễn giải “không có trong danh sách vừa nhận” thành “đã bị hủy”.

## 3. Hợp đồng vòng đời trước khi viết callback

### 3.1. Các trạng thái tối thiểu

Ở tầng logic, mỗi ô chậu có:

- **gen = 0, live = false**: chưa từng được sử dụng trong thế giới này.
- **gen >= 1, live = true**: thế hệ hiện tại đang tồn tại.
- **gen >= 1, live = false**: thế hệ đó đã kết thúc; vẫn giữ dấu thế hệ cuối.

Dòng cuối thường được gọi là **tombstone**, tức dấu ghi nhận lần tồn tại đã kết thúc. Nó không giữ cả cây cũ, chỉ giữ đủ thông tin để không nhầm cây cũ với cây mới.

Ở tầng view, trạng thái riêng là **không có → đang tạo → hiện hữu**. Hủy logic, đổi baseline hoặc mất readiness đều có thể làm vé tạo view hết hiệu lực.

```mermaid
flowchart TD
    A["Ô chưa dùng: gen 0, không sống"] -->|"spawn gen 1"| B["Đang sống: gen g"]
    B -->|"update cùng gen"| B
    B -->|"despawn cùng gen"| C["Đã nghỉ: giữ gen g"]
    C -->|"spawn gen g + 1"| B
    B -. "client sẵn sàng" .-> D["Vé tạo view mới"]
    D -->|"callback còn đúng vé"| E["View lấy trạng thái mới nhất"]
    D -->|"despawn / baseline / đổi readiness"| F["Vé cũ vô hiệu"]
```

Sơ đồ mô tả quan hệ logic, không yêu cầu view phải hoàn thành trước khi cập nhật tiếp theo được nhận.

### 3.2. Bất biến quan trọng

Một triển khai cần bảo vệ bất biến, không chỉ một thứ tự callback “thường chạy đúng”:

1. Mỗi ID có tối đa một thế hệ đang sống.
2. Spawn không được đè lên thực thể đang sống.
3. Update và despawn chỉ tác động đúng thế hệ đang sống.
4. Một thế hệ đã kết thúc không tự sống lại vì cập nhật muộn.
5. View không phải nguồn sự thật của logic.
6. Callback tạo view chỉ được gắn kết quả nếu vé của chính tác vụ ấy còn hiện hành.
7. Bản sao không đoán trạng thái qua một khoảng lịch sử đang thiếu.
8. Lấy baseline thất bại không được để lại nửa trạng thái mới.
9. Lượng dữ liệu chờ và thời gian chờ phải có giới hạn.
10. Hệ thống có đường phục hồi khi hết giới hạn; không chờ mãi.

Các bất biến không có nghĩa mọi máy luôn cập nhật đồng thời. Chúng có nghĩa mỗi máy biết mình đang có một tiền tố lịch sử hợp lệ đến đâu, và biết khi nào phải ngừng coi nó là trạng thái hiện tại.

### 3.3. Vì sao chỉ “không có entity thì bỏ” chưa đủ?

Bỏ mọi cập nhật khi chưa thấy object cục bộ có thể làm mất cập nhật hợp lệ đến trước việc tạo view. Tự tạo object khi thấy cập nhật lại có thể làm sống lại thế hệ đã hủy.

Giải pháp không phải chọn một trong hai cực đoan. Cần phân biệt:

- Chưa có **thực thể logic** vì còn thiếu sự kiện trước đó.
- Đã có logic nhưng **view đang tải**.
- Đúng ID nhưng **sai thế hệ**.
- Đúng thế hệ nhưng **đã có trạng thái mới hơn**.
- Chưa có baseline đáng tin cho phiên hiện tại.

Mỗi trường hợp cần một nhánh xử lý được mô tả trong giao thức.

## 4. Chọn mô hình thứ tự rõ ràng

### 4.1. Mô hình dùng trong bài

Ta chọn một **luồng sự kiện logic được đánh số liên tiếp** cho cả bốn ô của nhà kính. Bộ điều phối cấp **seq = 1, 2, 3, ...** khi chấp nhận mỗi thay đổi. **Revision** ở máy nhận là số sự kiện cuối cùng đã áp dụng liên tiếp.

Đây là quy ước ứng dụng của nguyên mẫu, **không phải bảo đảm tự có của mọi engine hay mọi kênh truyền**. Thông điệp có thể được đưa vào hàm nhận không theo thứ tự. Máy nhận tự đợi phần thiếu trong một cửa sổ hữu hạn.

Ví dụ đã áp dụng tới 10, nhận 12 trước 11:

- Giữ 12 trong bộ đệm.
- Chưa áp dụng 12 và chưa nâng revision lên 12.
- Nhận 11 thì áp dụng 11 rồi 12.
- Không nhận được 11 đủ lâu thì bỏ hàng chờ, yêu cầu baseline mới.

Đổi lại sự dễ hiểu, một sự kiện thiếu của ô 1 có thể làm ô 2 phải chờ. Đó là **chặn đầu hàng**. Với thế giới lớn, có thể phân vùng stream hoặc dùng phiên bản từng thực thể, nhưng phải bổ sung hợp đồng cho quan hệ phụ thuộc và baseline. Không bỏ sequence toàn cục khỏi mã rồi vẫn giữ nguyên lập luận đúng của bài này.

### 4.2. Vai trò khác nhau của sequence và generation

| Trường | Phạm vi | Giải quyết việc gì? | Không thay thế được |
|---|---|---|---|
| epoch | Một thế giới đang hoạt động | Tách thông điệp giữa các phiên thế giới | Thứ tự thay đổi trong cùng phiên |
| seq | Stream của bốn ô | Thứ tự áp dụng và phát hiện khoảng thiếu | Định danh lần tái sử dụng ID |
| revision | Bản sao cục bộ | Tiền tố đã áp dụng tới đâu | Một đồng hồ thời gian thực |
| id | Một ô trong nhà kính | Tìm đúng địa chỉ logic | Danh tính thế hệ |
| gen | Từng ô, trong một epoch | Tách các lần tồn tại | Thứ tự mọi cập nhật cùng thế hệ |
| Vé view | Một tác vụ cục bộ | Loại callback của tác vụ đã hết hiệu lực | Khóa mạng có thể gửi giữa các máy |

Một thông điệp cũ hợp lệ giữ nguyên sequence cũ. Ví dụ sự kiện cập nhật **seq=2, gen=1** tới sau khi đã áp dụng **seq=6, gen=2** sẽ bị bỏ vì sequence không lớn hơn revision.

Ngược lại, một sự kiện **kế tiếp mới** mang thế hệ không khớp với trạng thái đã biết không được gọi là “chỉ đến muộn”. Nó vi phạm hợp đồng của stream. Bản sao dừng áp dụng và lấy baseline, không lặng lẽ bỏ sự kiện rồi giả vờ lịch sử vẫn liên tục.

### 4.3. Dạng thông điệp

| Loại | Trường bắt buộc | Điều kiện khi đến lượt áp dụng | Kết quả |
|---|---|---|---|
| spawn | epoch, seq, type, id, gen, state | Ô không sống; gen bằng thế hệ cuối + 1 | Tạo logic đầy đủ |
| update | epoch, seq, type, id, gen, state | Ô đang sống, cùng gen | Thay toàn bộ trạng thái cây |
| despawn | epoch, seq, type, id, gen | Ô đang sống, cùng gen | Xóa trạng thái cây, giữ gen |
| Baseline | epoch, revision, slots | Toàn bộ bốn ô hợp lệ, cùng epoch, không cũ hơn mức đã áp dụng | Thay nền một cách nguyên tử |

State chỉ có **kind** là **mint** hoặc **fern**, và **moisture** là số nguyên từ 0 đến 100. Trong bài, update là **trạng thái thay thế đầy đủ của cây**, không phải phép “cộng thêm 10”. Tuy nhiên vẫn cần sequence để không áp dụng bản thay thế cũ sau bản mới.

Đây không phải mô hình đồng bộ mọi thuộc tính ở mọi frame. Vị trí, hoạt ảnh và hiệu ứng ngắn hạn có thể dùng chiến lược khác, nhưng không được khiến luồng vòng đời bị hiểu sai.

### 4.4. Quy tắc xử lý khi nhận

1. Xác minh hình dạng dữ liệu và sao chép giá trị cần dùng; không giữ tham chiếu mutable của người gọi.
2. Nếu khác epoch hiện hành, bỏ trong bản sao này.
3. Nếu đang cần baseline, không nhận thêm sự kiện vào hàng chờ.
4. Nếu sequence không lớn hơn revision, coi là cũ; không thực hiện hiệu ứng lần nữa.
5. Nếu sequence đang chờ đã tồn tại:
   - Nội dung chuẩn hóa giống nhau: bản lặp, không tăng bộ đệm.
   - Nội dung khác nhau: mâu thuẫn, chuyển sang cần baseline.
6. Nếu vượt cửa sổ sequence hoặc dung lượng, chuyển sang cần baseline.
7. Đệm sự kiện rồi áp dụng liên tiếp từ **revision + 1**.
8. Khi đến lượt mà điều kiện vòng đời không khớp, giữ tiền tố đã đúng nhưng ngừng sử dụng nó như trạng thái hiện tại; lấy nền mới.

Không giữ toàn bộ lịch sử đã áp dụng. Vì vậy mã chỉ kiểm tra nội dung mâu thuẫn của **sequence còn trong hàng chờ**, không chứng minh hai bản rất cũ có giống nhau. Bảo đảm thực tế là “không lặp tác động cho các sự kiện cũ trong phiên bản sao này”, không phải một cam kết xử lý đúng-một-lần vĩnh viễn cho mọi phiên kết nối.

## 5. Baseline: bắt kịp bằng một lát cắt nhất quán

### 5.1. Baseline khác danh sách spawn rời rạc

Người vào nhà kính muộn không cần nhận mọi lần trồng và thu dọn từ đầu ngày. Họ cần một lát cắt:

- Cùng epoch.
- Có revision rõ ràng R.
- Có toàn bộ ô thuộc phạm vi đã cam kết.
- Chứa trạng thái sống hoặc thế hệ cuối đã nghỉ của từng ô.
- Phần sự kiện đi sau có sequence từ **R + 1**.

Ví dụ baseline ở revision 4 của chuỗi mẫu:

| Ô | Thế hệ cuối | Đang sống? | Trạng thái |
|---|---:|---|---|
| 1 | 1 | Không | Không có |
| 2 | 1 | Có | Dương xỉ, độ ẩm 60 |
| 3 | 0 | Không | Chưa dùng |
| 4 | 0 | Không | Chưa dùng |

Sau đó sự kiện 5 có thể trồng ô 1 với thế hệ 2. Nếu baseline chỉ gửi cây đang sống mà không có quy tắc bổ sung cho thế hệ các ô đã nghỉ, máy nhận không có đủ dữ liệu để kiểm tra chính xác quy tắc **gen + 1** của mô hình này.

Một giao thức khác có thể cho phép khởi tạo thế hệ đầu tiên từ baseline hoặc dùng định danh không tái sử dụng. Đó là lựa chọn hợp lệ, nhưng không phải hợp đồng đang chạy ở đây.

### 5.2. Áp dụng nguyên tử

Thực hiện theo ba bước:

1. **Dựng nền ứng viên:** đọc đủ dữ liệu vào cấu trúc tạm; kiểm tra đủ bốn ID, không trùng, trạng thái đúng miền.
2. **Cam kết một lần:** thay bảng logic, đặt revision, loại sự kiện chờ không còn mới.
3. **Nối hậu tố:** áp dụng các sự kiện còn chờ nếu chúng liên tiếp sau revision mới; dựng lại các vé view phù hợp.

Nếu một ô sai định dạng, giữ nguyên toàn bộ bản sao cũ. Không xóa cây đang có rồi mới phát hiện baseline thiếu nửa sau.

Trong vận hành thật, nền có thể chia nhiều phần. Khi đó cần mã baseline, số phần hoặc dấu hoàn tất, giới hạn kích thước và thời hạn. Không dùng từng phần chưa hoàn thành làm snapshot đầy đủ. Nguyên mẫu chỉ nhận baseline đã lắp xong trong bộ nhớ.

### 5.3. Vắng mặt không phải lúc nào cũng là bị hủy

Chỉ được kết luận theo đúng hợp đồng:

- Với baseline đầy đủ cả bốn ô của bài này, từng ô phải có một hàng; hàng **live=false** xác nhận không có thế hệ đang sống tại R.
- Với danh sách đã lọc theo khoảng cách, không có một cây chỉ có thể nghĩa là cây không thuộc phạm vi được gửi.
- Với một phần của baseline nhiều phần, chưa có hàng của cây có thể đơn giản là chưa nhận tới phần đó.

Nếu một người rời vùng quan tâm, có thể thu hồi view và cache theo quy ước riêng. Đừng ghi một despawn toàn thế giới chỉ vì riêng người đó không nhìn thấy cây nữa.

### 5.4. Baseline cũ, trùng và vượt qua khoảng thiếu

- **R < revision:** bỏ nền cũ, không quay ngược trạng thái.
- **R == revision**, bảng giống nhau khi đang hoạt động bình thường: coi là bản lặp, không dựng lại view.
- **R == revision**, bảng khác nhau khi đang hoạt động bình thường: báo mâu thuẫn, yêu cầu nền mới.
- **R > revision:** cho phép tiến tới nền đầy đủ mới hơn.
- Khi đã chuyển sang cần baseline, một nền hợp lệ không cũ hơn revision có thể phục hồi; máy có thẩm quyền chịu trách nhiệm cung cấp nền chính xác.

Một baseline ở R có thể vượt qua sự kiện bị thiếu trước R vì nó thay thế toàn bộ trạng thái thuộc phạm vi tới R. Nó không cho phép bỏ các khoảng thiếu sau R.

## 6. Readiness và callback tới muộn

### 6.1. Readiness không chỉ là “đã nối mạng”

Một máy có thể đã nhận baseline nhưng còn đang:

- Nạp cảnh nhà kính.
- Tạo bộ điều khiển giao diện.
- Nạp tài nguyên của giống cây.
- Gắn các phụ thuộc view.

Ta tách hai điều kiện:

- **Logic sẵn sàng:** có nền hợp lệ, không ở trạng thái cần đồng bộ lại.
- **Phía hiển thị sẵn sàng:** cảnh và hệ thống tạo view đã sẵn sàng.

Khi chỉ logic sẵn sàng, vẫn áp dụng update/despawn. Đến lúc phía hiển thị sẵn sàng, dựng view từ **bảng logic hiện tại**, không phát lại hàng loạt yêu cầu tạo hình từ lịch sử.

### 6.2. Một cuộc đua thường gặp

Giả sử:

1. Nhận spawn cây bạc hà ở ô 1, gen 1; yêu cầu tạo view A.
2. Trong lúc A đang tạo, nhận update độ ẩm từ 30 lên 40.
3. A hoàn thành.

Nếu A chép trạng thái lúc bắt đầu tải, người chơi sẽ thấy 30. Nếu A kiểm tra vé và đọc bảng logic mới nhất khi được chấp nhận, nó hiển thị 40.

Trường hợp khác:

1. Yêu cầu tạo A cho ô 1, gen 1.
2. Nhận despawn gen 1.
3. Nhận spawn gen 2 và yêu cầu tạo B.
4. A hoàn thành sau B.

Chỉ kiểm tra “ô 1 đang có cây” là sai. A thuộc thế hệ trước nên phải bị loại. Nhưng ngay cả kiểm tra đủ **(epoch,id,gen)** cũng chưa đủ trong mọi trường hợp: thay baseline hoặc bật lại readiness có thể tạo tác vụ B **cùng bộ ba** với A. Cần kiểm tra thêm **đúng vé tác vụ hiện hành**.

Trong mã, vé là một object được đóng băng; hai vé tạo mới có thể cùng ba trường nhưng khác tham chiếu. Vé chỉ tồn tại cục bộ, không được gửi như ID mạng.

### 6.3. Kết quả bị loại vẫn có thể cần thu hồi tài nguyên

Hàm **finishView(token)** của mô hình chỉ trả về **attached** hoặc **discard** để kiểm tra quyết định. Nó không thực sự tạo mesh hay texture.

Khi tích hợp engine:

- Nếu kết quả còn hợp lệ, gắn vào hệ thống hiển thị và áp dụng trạng thái mới nhất.
- Nếu kết quả hết hiệu lực, thu hồi kết quả đã tạo hoặc trả vào pool đúng quy tắc.
- Nếu view đang hiện hữu bị vô hiệu, gỡ liên kết và thu hồi tài nguyên của nó.
- Nếu hủy được tác vụ đang chờ thì nên hủy, nhưng vẫn phải kiểm tra callback: có tác vụ hoàn thành ngay trước khi yêu cầu hủy có hiệu lực.

Đừng coi việc xóa một mục trong Map là bằng chứng tài nguyên đồ họa đã được giải phóng. Đó chỉ là xóa quan hệ logic trong nguyên mẫu.

## 7. Ví dụ hoàn chỉnh: vòng đời nhà kính trong bộ nhớ

**Kịch bản đầu-cuối:** Bắt đầu tại epoch 7 với baseline revision 0, cả bốn ô chưa dùng. Bộ điều phối tạo sáu sự kiện trong mã: trồng bạc hà ô 1, đổi độ ẩm, trồng dương xỉ ô 2, thu dọn ô 1, rồi tái sử dụng ô 1 cho thế hệ 2. Máy nhận có thể nhận chúng ngược thứ tự, nhận bản lặp và hoàn thành việc tạo view muộn. Sản phẩm nộp là file **greenhouse-lifecycle.mjs** chạy độc lập, có trạng thái logic cuối cùng cùng các assert xác nhận quyết định của view.

| Điều kiện nghiệm thu của case | Đầu ra phải kiểm chứng được |
|---|---|
| Nhận đủ sáu sự kiện hợp lệ trong cửa sổ, không timeout | Revision 6; ô 1 gen 2, fern 65; ô 2 gen 1, fern 60; ô 3 và 4 chưa dùng |
| Cùng sự kiện tới hai lần | Không tạo thế hệ mới hay gắn thêm view chỉ vì bản lặp |
| Callback gen 1 hoàn thành sau khi ô 1 chuyển gen 2 | Trả discard; callback hiện hành của gen 2 lấy độ ẩm 65 |
| Thiếu tiền tố quá thời hạn, hoặc một hàng baseline không hợp lệ | Thiếu tiền tố: needsBaseline và vô hiệu view; baseline không hợp lệ: không thay bất kỳ phần nào của bản sao |

Ba lựa chọn cần giữ khi đọc mã là **stream liên tiếp** để phân biệt đã thấy với đã áp dụng, **bảng logic độc lập** để việc tải view không chặn dữ liệu, và **vé tác vụ riêng** để thay baseline cùng thế hệ vẫn loại được callback cũ. Phân tích chi tiết và đánh đổi nằm ở mục 7.5; các nhánh ngoại lệ đều có assert, không chỉ mô tả bằng lời.

### 7.1. Quy ước và giới hạn

- Bốn ô cố định, cây chỉ có giống và độ ẩm.
- Bắt đầu cần baseline; revision **-1** nội bộ nghĩa là chưa có nền, không phải revision gửi trên stream.
- Một stream liên tiếp cho cả bốn ô.
- Cửa sổ mặc định là 8 sequence; thời hạn một khoảng thiếu là 4 tick cục bộ.
- Tick là đồng hồ mô phỏng do bài kiểm tra gọi, không tự chạy theo thời gian thực.
- Khi cần baseline, xóa dữ liệu chờ và vô hiệu view; giữ bảng tiền tố để chẩn đoán nhưng không tiếp tục trình bày như trạng thái hiện hành.
- Baseline mới được chuẩn hóa, sao chép và kiểm tra trước khi thay bảng.
- Mỗi thao tác của mô hình chạy đồng bộ trong một lượt JavaScript. Việc “đến muộn” được mô phỏng bằng thứ tự gọi hàm.
- Đầu vào bài tập là các bản ghi dữ liệu thuần tương đương JSON trong bộ nhớ; đây không phải bộ phân tích dữ liệu công khai hay lớp kiểm soát truy cập.
- Số nguyên không quay vòng trong phiên. Khi hết miền định danh hoặc bộ đếm, cần quy ước chuyển phiên, không đặt lại một bộ đếm tại chỗ.

Lưu toàn bộ khối dưới đây thành **greenhouse-lifecycle.mjs** trên máy thực hành có Node.js 20 trở lên, chạy **node greenhouse-lifecycle.mjs**. Không cần cài gói ngoài. Mã dùng assert của Node để tự kiểm tra; có thể đọc các phép kiểm tra từ cuối lên để hiểu điều kiện đúng trước khi đọc phần triển khai.

### 7.2. Mã đầy đủ

```javascript
import assert from "node:assert/strict";

const IDS = Object.freeze([1, 2, 3, 4]);
const integer = (x, min = 0) => Number.isSafeInteger(x) && x >= min;
const object = x => x !== null && typeof x === "object" && !Array.isArray(x);
function requireThat(ok, message) {
  if (!ok) throw new Error(message);
}
function shape(x, names) {
  requireThat(object(x), "object required");
  requireThat(Object.keys(x).sort().join("|") === [...names].sort().join("|"),
    "unexpected fields");
}
function plant(raw) {
  shape(raw, ["kind", "moisture"]);
  requireThat(["mint", "fern"].includes(raw.kind), "unknown kind");
  requireThat(integer(raw.moisture) && raw.moisture <= 100, "bad moisture");
  return { kind: raw.kind, moisture: raw.moisture };
}
function eventCopy(raw) {
  const carriesState = raw?.type === "spawn" || raw?.type === "update";
  shape(raw, carriesState
    ? ["epoch", "seq", "type", "id", "gen", "state"]
    : ["epoch", "seq", "type", "id", "gen"]);
  requireThat(integer(raw.epoch, 1) && integer(raw.seq, 1), "bad ordering");
  requireThat(IDS.includes(raw.id) && integer(raw.gen, 1), "bad identity");
  requireThat(["spawn", "update", "despawn"].includes(raw.type), "bad type");
  const result = { epoch: raw.epoch, seq: raw.seq, type: raw.type,
    id: raw.id, gen: raw.gen };
  if (carriesState) result.state = plant(raw.state);
  return result;
}
function baselineCopy(raw) {
  shape(raw, ["epoch", "revision", "slots"]);
  requireThat(integer(raw.epoch, 1) && integer(raw.revision), "bad baseline");
  requireThat(Array.isArray(raw.slots) && raw.slots.length === IDS.length,
    "baseline must contain all four slots");
  const slots = new Map();
  for (const row of raw.slots) {
    shape(row, ["id", "gen", "live", "state"]);
    requireThat(IDS.includes(row.id) && !slots.has(row.id), "duplicate slot");
    requireThat(integer(row.gen) && typeof row.live === "boolean", "bad slot");
    requireThat(!row.live || row.gen >= 1, "live generation must be positive");
    requireThat(row.live || row.state === null, "retired slot has no state");
    slots.set(row.id, { gen: row.gen, live: row.live,
      state: row.live ? plant(row.state) : null });
  }
  return { epoch: raw.epoch, revision: raw.revision, slots };
}
function rowsOf(slots) {
  return IDS.map(id => {
    const s = slots.get(id);
    return { id, gen: s.gen, live: s.live,
      state: s.live ? { ...s.state } : null };
  });
}
function createReplica(epoch, { window = 8, gapTicks = 4 } = {}) {
  requireThat(integer(epoch, 1), "bad epoch");
  requireThat(integer(window, 1) && window <= 64, "bad window");
  requireThat(integer(gapTicks, 1) && gapTicks <= 1000000, "bad gapTicks");
  let slots = new Map(IDS.map(id => [id, { gen: 0, live: false, state: null }]));
  let revision = -1, needsBaseline = true, reason = "initial";
  let ready = false, closed = false, now = 0, gapSince = null;
  const pending = new Map(), views = new Map();
  const metrics = { attached: 0, detached: 0, discarded: 0, resyncs: 0 };
  function invalidate(id) {
    const old = views.get(id);
    if (old?.visible) metrics.detached++;
    views.delete(id); // Pending callbacks lose their matching token, too.
  }
  function requestView(id) {
    const s = slots.get(id);
    if (needsBaseline || !ready || !s.live || views.has(id)) return;
    const token = Object.freeze({ epoch, id, gen: s.gen });
    // Equality of token objects, not only equality of their three fields.
    views.set(id, { token, visible: false, state: null });
  }
  function rebuildViews() {
    for (const id of IDS) invalidate(id);
    if (ready) for (const id of IDS) requestView(id);
  }
  function needBaseline(why) {
    needsBaseline = true;
    reason = why;
    pending.clear();
    gapSince = null;
    metrics.resyncs++;
    for (const id of IDS) invalidate(id); // Do not present an uncertain prefix as current.
  }
  function apply(e) {
    const s = slots.get(e.id);
    if (e.type === "spawn") {
      if (s.live || e.gen !== s.gen + 1) return false;
      slots.set(e.id, { gen: e.gen, live: true, state: { ...e.state } });
      requestView(e.id);
      return true;
    }
    if (!s.live || e.gen !== s.gen) return false;
    if (e.type === "update") {
      s.state = { ...e.state };
      const v = views.get(e.id);
      if (v?.visible) v.state = { ...s.state };
    } else {
      slots.set(e.id, { gen: s.gen, live: false, state: null });
      invalidate(e.id);
    }
    return true;
  }
  function drain() {
    let progressed = false;
    while (pending.has(revision + 1)) {
      const next = pending.get(revision + 1).event;
      if (!apply(next)) { needBaseline("lifecycle"); return; }
      pending.delete(next.seq);
      revision = next.seq;
      progressed = true;
    }
    if (!pending.size) gapSince = null;
    else if (progressed || gapSince === null) gapSince = now;
  }
  const api = {
    installBaseline(raw) {
      if (closed) return "closed";
      let b;
      try { b = baselineCopy(raw); } catch { return "invalid"; }
      if (b.epoch !== epoch) return "other-world";
      if (b.revision < revision) return "stale";
      if (b.revision === revision && !needsBaseline) {
        if (JSON.stringify(rowsOf(slots)) === JSON.stringify(rowsOf(b.slots)))
          return "duplicate";
        needBaseline("baseline-conflict");
        return "needs-baseline";
      }
      // Validation above completed before any current state is replaced.
      slots = b.slots;
      revision = b.revision;
      needsBaseline = false;
      reason = null;
      for (const seq of pending.keys()) if (seq <= revision) pending.delete(seq);
      gapSince = null;
      rebuildViews();
      drain(); // A retained suffix can immediately follow this baseline.
      return needsBaseline ? "needs-baseline" : "installed";
    },
    receive(raw) {
      if (closed) return "closed";
      let e;
      try { e = eventCopy(raw); } catch { return "invalid"; }
      if (e.epoch !== epoch) return "other-world";
      if (needsBaseline) return "waiting-baseline";
      if (e.seq <= revision) return "stale";
      const fingerprint = JSON.stringify(e);
      const old = pending.get(e.seq);
      if (old) {
        if (old.fingerprint === fingerprint) return "duplicate-buffered";
        needBaseline("sequence-conflict");
        return "needs-baseline";
      }
      if (e.seq - revision > window || pending.size >= window) {
        needBaseline("window");
        return "needs-baseline";
      }
      pending.set(e.seq, { event: e, fingerprint });
      drain();
      return needsBaseline ? "needs-baseline"
        : (e.seq <= revision ? "applied" : "buffered");
    },
    setReady(value) {
      requireThat(typeof value === "boolean", "ready must be boolean");
      if (closed) return "closed";
      if (ready === value) return "unchanged";
      ready = value;
      rebuildViews();
      return "changed";
    },
    tokenFor(id) { return views.get(id)?.token ?? null; },
    finishView(token) {
      const v = token && views.get(token.id);
      const s = token && slots.get(token.id);
      if (closed || needsBaseline || !ready || !v || v.token !== token || v.visible ||
          !s?.live || s.gen !== token.gen || token.epoch !== epoch) {
        metrics.discarded++;
        return "discard";
      }
      v.visible = true;
      v.state = { ...s.state }; // Read newest state, not a spawn-time copy.
      metrics.attached++;
      return "attached";
    },
    advanceTo(tick) {
      requireThat(integer(tick) && tick >= now, "time must be monotone");
      if (closed) return "closed";
      now = tick;
      if (!needsBaseline && gapSince !== null && now - gapSince >= gapTicks) {
        needBaseline("gap-timeout");
        return "needs-baseline";
      }
      return "ok";
    },
    close() {
      if (closed) return "closed";
      closed = true;
      ready = false;
      for (const id of IDS) invalidate(id);
      pending.clear();
      gapSince = null;
      return "closed";
    },
    inspect() {
      return { epoch, revision, needsBaseline, reason, ready, closed,
        bufferSize: pending.size, gapSince, slots: rowsOf(slots),
        views: [...views].sort(([a], [b]) => a - b).map(([id, v]) => ({
          id, gen: v.token.gen, visible: v.visible,
          state: v.state ? { ...v.state } : null
        })), metrics: { ...metrics } };
    }
  };
  return Object.freeze(api);
}

const initial = (epoch = 7) => ({ epoch, revision: 0,
  slots: IDS.map(id => ({ id, gen: 0, live: false, state: null })) });
const state = (kind, moisture) => ({ kind, moisture });
const events = [
  { epoch: 7, seq: 1, type: "spawn", id: 1, gen: 1, state: state("mint", 30) },
  { epoch: 7, seq: 2, type: "update", id: 1, gen: 1, state: state("mint", 40) },
  { epoch: 7, seq: 3, type: "spawn", id: 2, gen: 1, state: state("fern", 60) },
  { epoch: 7, seq: 4, type: "despawn", id: 1, gen: 1 },
  { epoch: 7, seq: 5, type: "spawn", id: 1, gen: 2, state: state("fern", 55) },
  { epoch: 7, seq: 6, type: "update", id: 1, gen: 2, state: state("fern", 65) }
];
function fresh(options) {
  const r = createReplica(7, options);
  assert.equal(r.installBaseline(initial()), "installed");
  return r;
}
function baselineAt(r) {
  const s = r.inspect();
  return { epoch: s.epoch, revision: s.revision, slots: s.slots };
}
function* permutations(xs) {
  if (!xs.length) { yield []; return; }
  for (let i = 0; i < xs.length; i++) {
    const rest = [...xs.slice(0, i), ...xs.slice(i + 1)];
    for (const tail of permutations(rest)) yield [xs[i], ...tail];
  }
}
const reference = fresh();
for (const e of events) reference.receive(e);
const expected = baselineAt(reference);
let orders = 0;
for (const order of permutations(events)) {
  const r = fresh();
  for (const e of order) {
    r.receive(e);
    r.receive(e); // A duplicate may be buffered or already applied.
    assert.ok(r.inspect().bufferSize <= 8);
  }
  assert.deepEqual(baselineAt(r), expected);
  assert.equal(r.inspect().needsBaseline, false);
  orders++;
}
assert.equal(orders, 720);

// Catch up from every baseline cut; suffix arrives in reverse order.
for (let cut = 0; cut <= events.length; cut++) {
  const authority = fresh();
  for (const e of events.slice(0, cut)) authority.receive(e);
  const r = createReplica(7);
  assert.equal(r.installBaseline(baselineAt(authority)), "installed");
  for (const e of events.slice(cut).reverse()) r.receive(e);
  assert.deepEqual(baselineAt(r), expected);
}

// Loading is independent of logical life; late completion cannot resurrect.
const r = fresh();
r.receive(events[0]); // Logical plant exists; client view is not ready.
assert.equal(r.tokenFor(1), null);
r.setReady(true);
const oldToken = r.tokenFor(1);
r.receive(events[1]); // Moisture changed while loading.
assert.equal(r.finishView(oldToken), "attached");
assert.equal(r.inspect().views[0].state.moisture, 40);
r.receive(events[2]);
r.receive(events[3]); // Generation 1 ends.
r.receive(events[4]); // Same slot, generation 2.
const newToken = r.tokenFor(1);
assert.notEqual(newToken, oldToken);
assert.equal(r.finishView(oldToken), "discard");
r.receive(events[5]);
assert.equal(r.finishView(newToken), "attached");
assert.equal(r.finishView(newToken), "discard");
assert.equal(r.inspect().views[0].state.moisture, 65);
assert.equal(r.receive(events[1]), "stale");
assert.equal(r.inspect().slots[0].gen, 2);

// Baseline replacement invalidates an old loading operation, even same gen.
const b = fresh();
b.setReady(true);
b.receive(events[0]);
const beforeBaseline = b.tokenFor(1);
const authority2 = fresh();
authority2.receive(events[0]); authority2.receive(events[1]);
assert.equal(b.installBaseline(baselineAt(authority2)), "installed");
assert.equal(b.finishView(beforeBaseline), "discard");
assert.equal(b.finishView(b.tokenFor(1)), "attached");
assert.equal(b.installBaseline(baselineAt(authority2)), "duplicate");
const viewToken = b.tokenFor(1);
b.setReady(false); b.setReady(true);
assert.equal(b.finishView(viewToken), "discard");

// Despawn can finish before any local construction completion.
const loading = fresh();
loading.setReady(true);
for (const e of events.slice(0, 3)) loading.receive(e);
const loadingToken = loading.tokenFor(1);
loading.receive(events[3]);
assert.equal(loading.finishView(loadingToken), "discard");
assert.equal(loading.inspect().views.some(v => v.id === 1), false);

// A pre-baseline ready scene cannot create views from unknown state.
const earlyReady = createReplica(7);
earlyReady.setReady(true);
assert.equal(earlyReady.receive(events[0]), "waiting-baseline");
assert.equal(earlyReady.tokenFor(1), null);
earlyReady.installBaseline(expected);
assert.ok(earlyReady.tokenFor(1));

// Invalid full baseline has no partial effect.
const atomic = fresh();
const before = atomic.inspect();
const badBaseline = initial();
badBaseline.slots[3].id = 1;
assert.equal(atomic.installBaseline(badBaseline), "invalid");
assert.deepEqual(atomic.inspect(), before);

// An incoming object is copied before waiting, not retained by reference.
const copied = fresh();
const late = { ...events[1], state: { ...events[1].state } };
assert.equal(copied.receive(late), "buffered");
late.state.moisture = 99;
copied.receive(events[0]);
assert.equal(copied.inspect().slots[0].state.moisture, 40);

// Finite gaps, capacity and inconsistent lifecycle have explicit recovery.
const gap = fresh({ gapTicks: 3 });
gap.receive(events[1]);
assert.equal(gap.advanceTo(2), "ok");
assert.equal(gap.advanceTo(3), "needs-baseline");
assert.equal(gap.inspect().bufferSize, 0);
assert.equal(gap.inspect().views.length, 0);
assert.equal(gap.receive(events[0]), "waiting-baseline");
assert.equal(gap.installBaseline(expected), "installed");
assert.deepEqual(baselineAt(gap), expected);
const small = fresh({ window: 2 });
assert.equal(small.receive(events[2]), "needs-baseline");
assert.equal(small.inspect().reason, "window");
const conflict = fresh();
conflict.receive(events[1]);
assert.equal(conflict.receive({ ...events[1], state: state("mint", 41) }),
  "needs-baseline");
assert.equal(conflict.inspect().reason, "sequence-conflict");
const wrongGen = fresh();
assert.equal(wrongGen.receive({ ...events[0], gen: 2 }), "needs-baseline");
assert.equal(wrongGen.inspect().revision, 0);

// A missing operation can be bridged by a full baseline without inventing it.
const bridge = fresh();
bridge.receive(events[2]); bridge.receive(events[3]); // seq 3,4 wait for 1,2.
assert.equal(bridge.installBaseline(baselineAt(authority2)), "installed");
assert.equal(bridge.inspect().revision, 4);
assert.equal(bridge.inspect().slots[0].live, false);

// Close a world before switching the coordinator's active replica.
const oldWorld = fresh();
oldWorld.setReady(true); oldWorld.receive(events[0]);
const abandoned = oldWorld.tokenFor(1);
oldWorld.close();
assert.equal(oldWorld.finishView(abandoned), "discard");
assert.equal(oldWorld.receive(events[1]), "closed");
const newWorld = createReplica(8);
newWorld.installBaseline(initial(8));
assert.equal(newWorld.receive(events[0]), "other-world");
assert.throws(() => newWorld.advanceTo(-1));
assert.equal(newWorld.receive({ ...events[0], epoch: 8, state: state("mint", NaN) }),
  "invalid");
assert.equal(newWorld.inspect().revision, 0);
console.log("PASS: 720 event orders, 7 baseline cuts, lifecycle/readiness/bounds cases");
```

### 7.3. Đọc kết quả kiểm tra

Khi toàn bộ assert đều đúng, chương trình in:

```text
PASS: 720 event orders, 7 baseline cuts, lifecycle/readiness/bounds cases
```

Các con số có ý nghĩa cụ thể:

- **720 thứ tự** là toàn bộ 6! hoán vị của sáu sự kiện mẫu. Mỗi sự kiện được đưa vào hai lần để kiểm tra cả bản lặp đang chờ lẫn bản đã áp dụng.
- **7 điểm baseline** là lát cắt từ trước sự kiện đầu tới sau sự kiện cuối. Với mỗi lát cắt, hậu tố còn lại được đưa vào theo thứ tự đảo ngược.
- Các ca còn lại kiểm tra việc đổi thế hệ, view hoàn thành muộn, thay baseline cùng thế hệ, readiness bật/tắt, baseline sai không làm đổi nửa trạng thái, sao chép dữ liệu chờ, giới hạn cửa sổ, timeout, mâu thuẫn sequence và đóng thế giới.

Khối mã này đã được chạy bằng Node.js 24.24.0 với kết quả PASS như trên. Đây là kiểm tra xác định của **mô hình trong bộ nhớ**. Chúng không đo độ trễ mạng thật, không xác nhận vòng đời tài nguyên engine, không chạy trên thiết bị điều khiển và không chứng minh mọi trạng thái của một trò chơi hoàn chỉnh.

### 7.4. Theo dõi chuỗi mẫu bằng tay

| Sequence | Thay đổi | Ô 1 sau thay đổi | Ô 2 sau thay đổi |
|---:|---|---|---|
| 0 | Baseline ban đầu | Chưa dùng, gen 0 | Chưa dùng, gen 0 |
| 1 | Spawn ô 1, gen 1 | Bạc hà, ẩm 30 | Chưa dùng |
| 2 | Update ô 1, gen 1 | Bạc hà, ẩm 40 | Chưa dùng |
| 3 | Spawn ô 2, gen 1 | Bạc hà, ẩm 40 | Dương xỉ, ẩm 60 |
| 4 | Despawn ô 1, gen 1 | Đã nghỉ, giữ gen 1 | Dương xỉ, ẩm 60 |
| 5 | Spawn ô 1, gen 2 | Dương xỉ, ẩm 55 | Dương xỉ, ẩm 60 |
| 6 | Update ô 1, gen 2 | Dương xỉ, ẩm 65 | Dương xỉ, ẩm 60 |

Dù gọi hàm nhận theo thứ tự 6, 5, 4, 3, 2, 1, bảng logic vẫn chỉ thay đổi khi có đủ tiền tố. Sự kiện 1 tới cuối sẽ cho phép drain lần lượt cả chuỗi. Đây là lý do mẫu không cần một hàng chờ cập nhật riêng cho từng thực thể chưa spawn.

Nếu bạn chọn giao thức không có stream liên tiếp, cách xử lý “update tới trước spawn” phải được thiết kế lại, thường cần giới hạn chờ theo khóa thế hệ và một spawn chứa đủ trạng thái nền. Không áp dụng kết luận của stream toàn cục cho giao thức khác mà bỏ điều kiện của nó.

### 7.5. Phân tích thiết kế và các đánh đổi

**Sao chép trước khi đệm.** Hàm eventCopy tạo object mới và sao chép state. Sửa object đầu vào sau khi gọi receive không làm thay đổi sự kiện đã chờ trong bản sao.

**Kiểm tra hết baseline rồi mới cam kết.** Hàm baselineCopy tạo Map ứng viên. Mã không gán từng hàng vào bảng hiện hành trong lúc kiểm tra. Việc kiểm tra này xác nhận cấu trúc và miền giá trị; nó không phát lại toàn bộ lịch sử để chứng minh máy có thẩm quyền chưa từng tạo một nền sai.

**Không dùng riêng “sequence lớn nhất đã nhìn thấy”.** Revision chỉ tăng khi apply thành công sự kiện kế tiếp. Đã nhìn thấy 6 nhưng thiếu 1 không có nghĩa đã áp dụng tới 6.

**Không làm mất tombstone.** Despawn đặt live=false, state=null nhưng giữ nguyên gen. Spawn sau đó phải tăng gen đúng một bước.

**Kiểm tra vé tác vụ theo tham chiếu.** Token được tạo mới mỗi lần dựng lại view. Hai token có cùng ba giá trị vẫn không bằng nhau theo phép so sánh tham chiếu.

**Lấy state mới nhất lúc hoàn thành view.** Token chỉ định lần tạo view, không đóng băng độ ẩm lúc bắt đầu. View được chấp nhận phải lấy state hiện hành.

**Thiếu bằng chứng thì vô hiệu view.** Khi cần baseline, mã dọn hàng chờ và view. UI thật nên thể hiện trạng thái “đang đồng bộ”, không cho rằng cây đột nhiên bị thu dọn theo luật chơi.

**Đóng trước khi đổi thế giới.** Close vô hiệu tác vụ cũ. Máy điều phối bên ngoài chịu trách nhiệm chỉ định replica mới; một thông điệp không được tự chuyển phiên.

## 8. Chờ có giới hạn, phục hồi có chủ đích

### 8.1. Giới hạn số lượng chưa đủ

Giả sử chỉ có một sự kiện seq 2 bị đệm mãi vì thiếu seq 1. Bộ đệm không tăng nhưng bản sao không tiến được. Vì vậy cần hai giới hạn:

- **Cửa sổ:** sequence tới không được vượt quá revision cộng window, đồng thời số sự kiện chờ không vượt dung lượng.
- **Thời hạn khoảng thiếu:** nếu không tạo được tiến triển liên tiếp trong gapTicks thì chuyển sang lấy baseline.

Trong mẫu, nhận thêm sự kiện phía sau cùng một khoảng thiếu **không kéo dài thời hạn mãi**. Khi thực sự áp dụng được một tiền tố mới mà vẫn còn khoảng thiếu tiếp theo, đồng hồ chờ bắt đầu lại tại tick hiện tại.

Hàm advanceTo phải được vòng lặp chủ động gọi bằng đồng hồ đơn điệu. Nếu ứng dụng không gọi hàm này khi không có sự kiện mới, timeout sẽ không tự xảy ra. Trong triển khai thật, lịch kiểm tra timeout phải sống độc lập với tần suất nhận thông điệp.

### 8.2. Không đoán phần đã mất

Khi hết thời hạn, mẫu:

1. Đánh dấu needsBaseline.
2. Ghi một lý do hữu hạn như window hoặc gap-timeout.
3. Xóa hàng chờ.
4. Vô hiệu các view hiện hành và vé đang tạo.
5. Từ chối sự kiện tiếp theo cho tới khi có baseline hợp lệ.

Nó **không** tăng revision qua chỗ thiếu, không tự spawn từ update và không suy ra despawn chỉ từ sự im lặng.

Một lớp điều phối thực tế còn phải có trạng thái “đã yêu cầu nền, đang chờ kết quả”, gộp các yêu cầu trùng, giới hạn nhịp thử lại, báo lỗi có thể hiểu được khi không phục hồi. Mẫu chỉ đưa ra quyết định cần nền mới, không tự triển khai truyền yêu cầu hay tự nối lại dịch vụ.

### 8.3. Tombstone phải có chính sách giữ

Mẫu giữ đúng bốn hàng ô chậu suốt epoch, kể cả khi không có cây. Đây là cách giữ dấu thế hệ **hữu hạn theo số địa chỉ**, không phải xóa tombstone sau một số giây.

Nếu hệ thống thực dùng ID mới không ngừng, giữ mọi tombstone mãi sẽ tăng bộ nhớ. Nhưng xóa tùy ý cũng không an toàn về tính đúng: dữ liệu của đời cũ còn có thể tới sau khi dấu đã bị quên.

Các lựa chọn cần hợp đồng rõ:

- Miền ID hữu hạn có thế hệ như mẫu.
- ID không tái sử dụng trong toàn bộ phạm vi lịch sử còn có thể tới.
- Một mốc revision/epoch đủ để loại lịch sử cũ trước khi tra thực thể.
- Một giới hạn lưu chuyển được hệ thống thực sự bảo đảm, kèm quy tắc hết hạn và phục hồi.

Chỉ ghi “giữ 5 giây” không tạo ra bảo đảm nếu chưa biết giới hạn thông điệp có thể tới muộn bao lâu. Đồng hồ máy gửi và máy nhận cũng không tự đồng bộ chỉ vì cùng dùng đơn vị mili giây.

### 8.4. Chi phí của mô hình

Với N ô, cửa sổ W:

- Bảng logic và dấu thế hệ: O(N).
- Sự kiện chờ: O(W), với kích thước state mỗi sự kiện cũng phải hữu hạn.
- Vé/view hiện hành: tối đa O(N).
- Vùng tạm kiểm tra một baseline: O(N).
- Áp dụng một sự kiện: tra Map và cập nhật một ô; một lượt drain có thể áp dụng tới W sự kiện.
- Baseline và dựng lại view: O(N).
- Hàm inspect dùng sắp xếp view để cho đầu ra kiểm tra ổn định; đó là chi phí chẩn đoán, không cần chạy mỗi frame.

Trong mã N=4, W mặc định 8 và mọi chuỗi state đều thuộc tập nhỏ cố định. Con số đó **không** giới hạn bộ nhớ tài nguyên đồ họa của engine hoặc số tác vụ tải mà một lớp ngoài triển khai thiếu kiểm soát. Khi tích hợp cần ngân sách tải đồng thời, thu hồi kết quả hết hạn và theo dõi bộ nhớ riêng.

Việc dựng lại toàn bộ view khi nhận baseline mới ưu tiên tính rõ ràng. Với nhiều cây, có thể đối chiếu bảng cũ và mới để giữ view không đổi, nhưng vẫn phải vô hiệu đúng các vé bị thay; không tối ưu bằng cách bỏ kiểm tra thế hệ hoặc giữ vé cũ bất chấp thay nền.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Biểu hiện / hệ quả | Nguyên nhân | Cách sửa cụ thể |
|---|---|---|---|
| Chỉ dùng ID | Độ ẩm của cây cũ xuất hiện trên cây mới | ID chỉ là địa chỉ, không xác định lần tồn tại | Giữ epoch/id/gen; update chỉ áp dụng khi cùng gen đang sống, không chỉ khi tìm thấy ID |
| Spawn luôn tạo thêm object | Một cây có hai hình chậu sau bản lặp | Không phân biệt bản cũ, bản đang chờ và thế hệ mới | Kiểm tra seq trước; bản lặp đang chờ phải cùng fingerprint; chỉ spawn khi ô đã nghỉ và gen tăng đúng một |
| View sẵn sàng mới nhận update | Cây vừa hiện ra đã lạc hậu | Gắn tiến trình logic vào tải hình ảnh | Vẫn cập nhật bảng logic khi ready=false; callback hợp lệ đọc state mới nhất, không giữ bản sao lúc spawn |
| Update tự tạo thực thể chưa biết | Cây đã thu dọn xuất hiện lại | Suy tồn tại từ một thuộc tính rời rạc | Đệm trong cửa sổ để chờ tiền tố; nếu vi phạm vòng đời hoặc hết hạn thì lấy baseline, không tự spawn |
| Despawn xóa luôn dấu thế hệ | Không kiểm tra được lần tái sử dụng ID | Quên gen cuối và cho rằng ô trống là ô chưa từng dùng | Đặt live=false, state=null nhưng giữ gen; spawn tiếp phải dùng gen+1 hoặc thiết kế ID không tái sử dụng rõ ràng |
| Chỉ kiểm tra bộ ba trong callback | Tác vụ cũ gắn nhầm sau baseline cùng thế hệ | Khóa logic không phân biệt hai lần tải tài nguyên | So sánh v.token===token; vô hiệu vé khi thay nền/readiness, thu hồi kết quả của vé cũ |
| Trộn từng phần baseline vào bảng sống | Nửa nhà kính bị xóa hoặc khác thời điểm | Cam kết trước khi xác nhận phạm vi đầy đủ | Dựng Map ứng viên đủ bốn ID không trùng, kiểm tra tất cả rồi thay một lần; sai một hàng thì giữ nguyên bản sao |
| Coi danh sách đã lọc là toàn thế giới | Cây ngoài vùng nhìn bị coi là đã hủy | Đồng nhất visibility với tồn tại có thẩm quyền | Ghi rõ phạm vi stream/baseline; thu hồi view riêng không tạo despawn toàn cục |
| Nâng revision theo số lớn nhất nhận | Bỏ qua một despawn còn thiếu | Nhầm đã nhìn thấy với đã áp dụng tiền tố | Chỉ nâng revision sau apply(revision+1) thành công; nhận 12 khi thiếu 11 phải giữ ở hàng chờ |
| Đặt timeout lại với mọi sự kiện tới | Dữ liệu tới đều nhưng không bao giờ phục hồi | Sự kiện phía sau không lấp được khoảng thiếu vẫn gia hạn | Chỉ đổi gapSince khi áp dụng được tiền tố mới; nhận thêm seq phía sau cùng khoảng thiếu không đổi mốc |
| Chỉ giới hạn số mục chờ | Một sự kiện có thể chờ vô hạn | Dung lượng không giới hạn tuổi của khoảng thiếu | Cấu hình window và gapTicks; gọi advanceTo bằng đồng hồ đơn điệu ngay cả khi không nhận thêm sự kiện |
| Tắt view được coi là thu dọn cây | Đổi cảnh làm mất cây hoặc trừ tài nguyên | Trộn luật chơi với biểu diễn cục bộ | Tách setReady/invalidate khỏi despawn; không trừ hạt giống hay sửa logic từ callback view |
| Chỉ xóa Map, không thu hồi kết quả tải | Bộ nhớ đồ họa tăng sau nhiều lần vào/ra | Xóa quan hệ logic không giải phóng tài nguyên engine | Adapter phải gỡ view và trả tài nguyên vào pool/giải phóng khi bị loại; kiểm tra riêng với API engine đang dùng |
| Đặt lại gen về 1 trong cùng epoch | Thông điệp cũ khớp cây mới | Tái sử dụng bộ đếm làm mất tính phân biệt | Giữ bộ đếm trong miền số nguyên an toàn; trước khi cạn miền phải có quy tắc đóng/chuyển epoch, không reset tại chỗ |

Khi chẩn đoán, ghi khóa thế giới, ID, gen, seq/revision, loại chuyển trạng thái và lý do bỏ/chờ. Tránh ghi từng cập nhật mỗi frame nếu điều đó làm chìm mất sự kiện vòng đời. Các bộ đếm hữu ích là số callback bị loại, số lần lấy nền lại, độ lớn hàng chờ và tuổi khoảng thiếu.

Trong mẫu, attached/detached đếm lần gắn/gỡ **view giả lập**, discarded đếm callback bị từ chối, resyncs đếm lần chuyển sang cần baseline do lỗi hợp đồng hoặc chờ quá giới hạn. Chúng không phải số byte đã giải phóng hay số cây bị hủy theo luật chơi.

## Bài thực hành

Mỗi bài có dữ kiện riêng, không cộng dồn trạng thái giữa các bài. Trình tự đi từ xác định phạm vi và tính chi phí, qua cuộc đua vòng đời, tới thời hạn và ma trận kiểm tra tổng hợp. Hãy ghi lời giải trước khi mở phần đối chiếu.

### Bài 1. Nửa baseline và phạm vi nhìn thấy

**Dữ kiện:** Máy nhận đang ở revision 37, ô 2 còn sống ở gen 2. Bộ điều phối muốn gửi baseline đầy đủ ở revision 40 với các hàng:

| Ô | Gen | Live | State |
|---:|---:|---|---|
| 1 | 3 | true | fern, 61 |
| 2 | 2 | false | null |
| 3 | 0 | false | null |
| 4 | 1 | true | mint, 44 |

Phần đầu mới tới chỉ chứa hàng của ô 1 và ô 4. Phần sau chưa tới.

**Yêu cầu:** Có được xóa ô 2 ngay không? Khi đủ nền, thế hệ nào hợp lệ cho lần spawn kế tiếp của ô 2? Nếu danh sách 1 và 4 thực ra chỉ là danh sách đã lọc theo vùng quan tâm thì kết luận khác gì?

<details>
<summary>Đối chiếu Bài 1</summary>

Chưa được xóa ô 2 theo nghĩa hủy logic. Phần đầu chưa phải baseline đầy đủ và cũng chưa qua kiểm tra đủ bốn hàng. Cần giữ bảng hiện tại cho tới khi có nền ứng viên hoàn chỉnh; nếu ứng dụng không muốn trình bày dữ liệu cũ thì có thể báo đang đồng bộ, nhưng không biến suy đoán thành despawn.

Khi cả bốn hàng của baseline 40 được cam kết, ô 2 đã nghỉ, giữ gen 2. Lần spawn tiếp theo theo hợp đồng bài này phải là gen 3.

Nếu 1 và 4 chỉ là danh sách nhìn thấy theo bộ lọc, việc vắng ô 2 không chứng minh cây đã bị hủy trên toàn thế giới. Có thể thu hồi biểu diễn của riêng máy này theo hợp đồng visibility, không ghi tombstone hủy toàn cục chỉ từ sự vắng mặt ấy.

</details>

### Bài 2. Ước lượng bộ nhớ trước khi tăng quy mô

**Dữ kiện độc lập:** Một phiên bản thiết kế giả định có N=200 ô, W=32 sự kiện chờ. Để tính dung lượng dữ liệu thiết kế, quy ước mỗi hàng logic 56 byte, mỗi sự kiện chờ 160 byte và mỗi vé/view metadata 48 byte. Tối đa một vé/view metadata hiện hành mỗi ô. Khi kiểm tra baseline, giữ thêm một bảng ứng viên đủ N hàng bên cạnh bảng hiện hành. Bỏ qua mọi overhead runtime, Map, chuỗi bổ sung, resource đồ họa và dữ liệu do người gọi còn giữ.

**Yêu cầu:** Tính dung lượng thường xuyên cực đại và đỉnh tạm thời khi dựng baseline ứng viên. Vì sao không được dùng kết quả này làm dự báo trực tiếp heap của chương trình JavaScript?

<details>
<summary>Đối chiếu Bài 2</summary>

Dung lượng thường xuyên theo giả định:

- Bảng logic: 200 × 56 = 11.200 byte.
- Hàng chờ: 32 × 160 = 5.120 byte.
- Vé/view metadata: 200 × 48 = 9.600 byte.
- Tổng: **25.920 byte**.

Khi có thêm bảng baseline ứng viên: 25.920 + 11.200 = **37.120 byte**.

Đây chỉ là mô hình chi phí từ các kích thước giả định, không phải số đo. Object, Map, tham chiếu, căn chỉnh bộ nhớ, bộ gom rác và biểu diễn chuỗi có overhead riêng; tải đồ họa thường còn lớn hơn nhiều. Cần đo runtime và adapter tài nguyên thực tế trước khi chốt ngân sách.

Giới hạn N và W làm rõ số mục có thể giữ. Nó không tự chứng minh mỗi mục có kích thước nhỏ nếu thiết kế cho phép một trường chứa chuỗi hoặc mảng không giới hạn.

</details>

### Bài 3. ID được tái sử dụng trong khi view đang tải

**Dữ kiện:** Cùng epoch 7, baseline đầy đủ ở revision 20. Ô 3 đang sống ở gen 4, cây bạc hà độ ẩm 35. Ba ô còn lại không đổi trong các sự kiện dưới đây. Client đã sẵn sàng hiển thị và có vé A đang tạo cho ô 3, chưa có view nào được gắn.

| Seq | Loại | Ô | Gen | State nếu có |
|---:|---|---:|---:|---|
| 21 | update | 3 | 4 | mint, 42 |
| 22 | despawn | 3 | 4 | Không có |
| 23 | spawn | 3 | 5 | fern, 70 |
| 24 | update | 3 | 5 | fern, 75 |

Thứ tự gọi receive là 23, 24, 21, 22, 21. Cửa sổ đủ lớn và không có timeout. Khi gen 5 được áp dụng, gọi vé mới là B.

**Yêu cầu:** Ghi revision sau mỗi lần nhận, trạng thái cuối và kết quả nếu callback A rồi callback B hoàn thành sau cùng.

<details>
<summary>Đối chiếu Bài 3</summary>

| Lần nhận | Revision sau xử lý | Giải thích |
|---:|---:|---|
| 23 | 20 | Đợi 21, giữ 23 |
| 24 | 20 | Vẫn thiếu 21 |
| 21 | 21 | Áp dụng 21, còn thiếu 22 |
| 22 | 24 | Áp dụng 22 rồi drain 23 và 24 |
| 21 lần nữa | 24 | Bản cũ, không có tác động |

Kết quả logic: ô 3 đang sống, gen 5, dương xỉ, độ ẩm 75. Despawn 22 đã vô hiệu A. Callback A bị loại, callback B được gắn và lấy độ ẩm mới nhất là 75.

Không được gắn A chỉ vì ô 3 hiện có một cây. Ô đó đã thuộc một lần tồn tại khác.

</details>

### Bài 4. Cùng khóa logic nhưng khác vé tác vụ

**Dữ kiện:** Máy đã có baseline ở revision 100, epoch 9. Ô 1 sống ở gen 9; client sẵn sàng; vé A cho cây này đang chờ, chưa từng gắn view nào. Baseline đầy đủ mới ở revision 105 vẫn giữ ô 1 gen 9, cập nhật độ ẩm thành 80. Theo mẫu, baseline mới dựng lại vé thành B. Sau đó callback A hoàn thành, callback B hoàn thành, rồi callback B bị gọi lại một lần nữa. Các ô khác không tạo view trong bài này.

**Yêu cầu:** Nếu chỉ so sánh epoch/id/gen thì thiếu gì? Tính attached, detached, discarded của mô hình cho chuỗi trên.

<details>
<summary>Đối chiếu Bài 4</summary>

A và B có thể cùng epoch/id/gen nhưng là hai yêu cầu tạo view khác nhau. Cần kiểm tra vé A có đúng là vé hiện hành hay không. Sau baseline 105, chỉ B còn hiện hành.

- A hoàn thành: discard.
- B hoàn thành lần đầu: attached, hiển thị độ ẩm 80.
- B hoàn thành lần hai: discard vì view của vé này đã được gắn.

Kết quả: attached = 1, detached = 0, discarded = 2. Không có view đã hiện hữu trước khi baseline đổi, nên không tăng detached. Một adapter thật vẫn phải thu hồi các kết quả tạo tài nguyên bị loại, điều mà bộ đếm mô hình không thực hiện thay.

</details>

### Bài 5. Chờ bao lâu là đủ?

**Dữ kiện:** Client hoạt động bình thường ở revision 50, tick cục bộ 10; window=4, gapTicks=3. Ô 1 đã nghỉ ở gen 5, ô 2 đã nghỉ ở gen 1. Hai ô khác không liên quan. Lịch sử hợp lệ tiếp theo là:

- Seq 51: spawn ô 2, gen 2, mint độ ẩm 30.
- Seq 52: update ô 2, gen 2, mint độ ẩm 40.
- Seq 53: spawn ô 1, gen 6, fern độ ẩm 60.

Client nhận 52 ở tick 10, gọi advanceTo(12), nhận 53 vẫn ở tick 12, rồi gọi advanceTo(13). Sau đó 51 mới tới. Cuối cùng client nhận baseline đầy đủ hợp lệ ở revision 53.

**Yêu cầu:** Timeout có xảy ra không? Nhận 53 có đặt lại hạn chờ không? 51 tới sau timeout được xử lý ra sao? Nếu ở revision 50 nhận thẳng seq 55 với window=4 thì sao?

<details>
<summary>Đối chiếu Bài 5</summary>

Khoảng thiếu 51 bắt đầu ở tick 10. Tới tick 12 mới chờ 2 tick nên chưa timeout. Nhận 53 không giúp áp dụng thêm tiền tố nào, nên không đặt lại mốc chờ. Tới tick 13 đã chờ đủ 3 tick: chuyển sang needsBaseline, xóa hàng chờ và vô hiệu view.

Seq 51 tới sau đó trả về waiting-baseline, không được tự dùng để khởi động lại hàng chờ. Baseline đầy đủ ở revision 53 phục hồi trực tiếp trạng thái ô 2 gen 2 độ ẩm 40 và ô 1 gen 6 độ ẩm 60; không cần diễn lại hoạt ảnh spawn.

Nếu đang ở revision 50 mà nhận 55, chênh lệch là 5, vượt window=4. Mô hình yêu cầu baseline ngay vì lý do window, không cần chờ đủ 3 tick.

</details>

### Bài 6. Phân loại thông điệp muộn và lỗi hợp đồng

**Dữ kiện:** Baseline epoch 12, revision 8; ô 1 sống ở gen 2, mint độ ẩm 42. Client sẵn sàng, không timeout trong bài. Mọi thông điệp sau đều có hình dạng đúng, trừ khi điều kiện vòng đời không khớp:

1. Epoch 11, seq 100, update ô 1 gen 2, độ ẩm 70.
2. Epoch 12, seq 7, despawn ô 1 gen 1.
3. Epoch 12, seq 10, update ô 1 gen 2, độ ẩm 44.
4. Lặp lại đúng thông điệp 3.
5. Người gọi sửa object đầu vào của thông điệp 3 thành độ ẩm 99, không gọi receive lại.
6. Epoch 12, seq 9, update ô 1 gen 2, độ ẩm 43.
7. Epoch 12, seq 11, despawn ô 1 gen 1.

**Yêu cầu:** Ghi kết quả từng bước, revision cuối và độ ẩm còn lưu để chẩn đoán. Giải thích vì sao bước 2 và 7 không cùng cách xử lý. Cuối cùng, thiết kế bảng nghiệm thu ít nhất bốn hàng Given–When–Then để kiểm tra riêng khác epoch, bản lặp đang chờ, sao chép đầu vào và sai generation ở sequence kế tiếp; mỗi hàng phải nêu revision hoặc trạng thái cần quan sát.

<details>
<summary>Đối chiếu Bài 6</summary>

1. other-world: khác epoch, revision vẫn 8.
2. stale: seq không mới hơn revision, không làm gì; không cần tái dựng lịch sử của bản cũ.
3. buffered: chờ seq 9, revision vẫn 8.
4. duplicate-buffered: nội dung giống, không tăng số mục chờ.
5. Không tác động vào bản sao: dữ liệu đã được sao chép khi đưa vào hàng chờ.
6. applied: áp dụng 9 rồi drain 10; revision 10, độ ẩm 44, không phải 99.
7. needs-baseline với lý do lifecycle: đây là sequence kế tiếp nhưng gen 1 không khớp gen 2 đang sống. Revision giữ 10; bảng tiền tố còn độ ẩm 44 để chẩn đoán, view bị vô hiệu.

Một ma trận nghiệm thu tối thiểu, chạy mỗi hàng trên bản sao độc lập có đúng trạng thái Given:

| Given | When | Then |
|---|---|---|
| Epoch 12, revision 8 | Nhận update epoch 11 | other-world; revision vẫn 8, logic không đổi |
| Epoch 12, revision 8, seq 10 đang chờ | Nhận lại đúng nội dung seq 10 | duplicate-buffered; một mục chờ, revision 8 |
| Seq 10 độ ẩm 44 đã được đệm | Sửa object người gọi thành 99 rồi nhận seq 9 hợp lệ | Revision 10, độ ẩm 44; bản sao không giữ tham chiếu đầu vào |
| Revision 10, ô 1 sống gen 2 | Nhận seq 11 despawn gen 1 | needs-baseline, reason=lifecycle; revision 10, view bị vô hiệu |

Bước 2 là dữ liệu lịch sử đã qua mốc áp dụng. Bước 7 tự nhận là thay đổi kế tiếp của stream nhưng vi phạm tiền điều kiện. Bỏ qua bước 7 rồi nâng revision sẽ che giấu việc lịch sử không còn đáng tin.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số lượng cây đang hiển thị không nhất thiết bằng số thực thể logic đang sống?
2. Một cập nhật độ ẩm tới trước khi view hoàn thành có nên bị bỏ không?
3. Nếu ID được tái sử dụng, vì sao một version thuộc tính đơn lẻ có thể chưa đủ?
4. Khi nào sự vắng mặt trong baseline được diễn giải là không tồn tại?
5. Vì sao hủy tác vụ tải chưa thay thế được kiểm tra vé lúc callback?
6. Nhận seq 20 trước seq 19 có cho phép đặt revision thành 20 không?
7. Mẫu có phát hiện nội dung mâu thuẫn của mọi sequence đã áp dụng từ đầu phiên không?
8. Vì sao giới hạn số mục chờ không thay thế được timeout?
9. Đổi quyền điều khiển có bắt buộc tăng gen không?
10. Một chương trình in PASS có chứng minh adapter engine thu hồi mesh đúng không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. View có thể đang tải, bị tắt hoặc chưa sẵn sàng; logic vẫn tiếp tục nhận thay đổi.
2. Không. Áp dụng vào logic; khi view hoàn thành hợp lệ, lấy trạng thái mới nhất.
3. Version cần có phạm vi. Hai đời của cùng ID không được nhầm lẫn; cần thế hệ hoặc định danh tương đương.
4. Chỉ khi baseline hoàn chỉnh, có phạm vi đầy đủ đã cam kết và ngữ nghĩa vắng mặt rõ. Mẫu yêu cầu đủ bốn hàng và live=false để biểu diễn ô không có cây sống.
5. Tác vụ có thể hoàn thành sát thời điểm hủy; callback vẫn cần kiểm tra tính hiện hành.
6. Không theo hợp đồng stream liên tiếp. Phải chờ 19 hoặc phục hồi bằng nền đầy đủ đủ mới.
7. Không. Mẫu giữ fingerprint của hàng đang chờ; sequence đã qua revision chỉ bị loại như dữ liệu cũ.
8. Một mục cũng có thể chờ vô hạn và làm bản sao không tiến được.
9. Không nhất thiết. Đó là thay đổi quyền, không tự động là một lần tồn tại mới.
10. Không. Bộ kiểm tra chỉ xác nhận quyết định trong mô hình thuần bộ nhớ.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi thế giới, stream, ID và generation đã được ghi rõ.
- [ ] Chỉ nguồn có thẩm quyền quyết định thay đổi vòng đời logic theo thiết kế.
- [ ] Spawn chứa đủ trạng thái để tạo thực thể, không phụ thuộc một update đã bị bỏ.
- [ ] Update và despawn có điều kiện đúng thế hệ.
- [ ] Có quy tắc riêng cho bản cũ, bản lặp đang chờ và bản có nội dung mâu thuẫn.
- [ ] Revision phản ánh phần đã áp dụng, không phải số lớn nhất đã nhìn thấy.
- [ ] Baseline có mốc R, phạm vi rõ, được kiểm tra đủ trước khi thay bảng.
- [ ] Readiness hiển thị không ngăn logic tiếp nhận thay đổi hợp lệ.
- [ ] Callback tạo view kiểm tra vé tác vụ hiện hành, không chỉ kiểm tra ID.
- [ ] Kết quả tạo view hết hạn có đường thu hồi ở adapter.
- [ ] Có ngân sách dữ liệu chờ, đồng hồ timeout được gọi chủ động và đường lấy nền lại.
- [ ] Tombstone hoặc cơ chế thay thế có giới hạn bộ nhớ và điều kiện loại lịch sử cũ.
- [ ] Đã thử người vào muộn ở nhiều lát cắt, callback muộn, đổi baseline và đổi thế giới.
- [ ] Kết quả mô phỏng và kết quả tích hợp engine được báo riêng, không đánh đồng.

## Kết luận

Đồng bộ vòng đời không chỉ là gửi “tạo” và “xóa”. Nó là thỏa thuận về **đúng thế giới, đúng lần tồn tại, đúng thứ tự, đủ trạng thái nền và đúng tác vụ hiển thị**.

Với nhà kính ảo, ta giữ bảng logic độc lập, đánh số stream liên tiếp, tăng generation khi tái sử dụng ô, cam kết baseline nguyên tử và loại callback đã hết hiệu lực. Khi lịch sử thiếu quá mức cho phép, hệ thống không đoán: nó vô hiệu biểu diễn hiện tại và phục hồi từ nền đầy đủ. Đó là nền tảng để trải nghiệm nhiều người ổn định trước khi mở rộng sang nhiều vùng, nhiều loại thực thể và tài nguyên hiển thị phức tạp.

## Tài liệu tham khảo

Các nguồn dưới đây giúp nhận diện những vấn đề tương ứng trong engine. **Mô hình stream, schema và thuật toán JavaScript ở bài này là thiết kế giảng dạy riêng**, không phải mã nội bộ hay cam kết hành vi của các engine được dẫn.

- **Godot 4.5, MultiplayerSpawner:** tài liệu mô tả việc sao chép các node có thể spawn từ phía có thẩm quyền sang các peer, cùng cơ chế custom spawn và tín hiệu spawn/despawn. Điểm đối chiếu là “tạo đối tượng cục bộ” phải nằm trong một hợp đồng sinh/hủy nhất quán, không phải mọi máy tự tạo tùy ý. [Tài liệu MultiplayerSpawner](https://docs.godotengine.org/en/4.5/classes/class_multiplayerspawner.html).
- **Godot 4.5, MultiplayerSynchronizer:** tài liệu mô tả đồng bộ thuộc tính và điều khiển visibility; với node được spawner tạo, visibility có thể chi phối spawn/despawn ở peer. Tài liệu cũng lưu ý các instance ID riêng từng peer không dùng để đồng bộ như một định danh chung. Đây là lý do cần phân biệt hiện diện theo peer với tồn tại logic và không lấy một tham chiếu cục bộ làm khóa mạng. [Tài liệu MultiplayerSynchronizer](https://docs.godotengine.org/en/4.5/classes/class_multiplayersynchronizer.html).
- **Unreal Engine, Replicated Object Execution Order:** tài liệu phân biệt các bảo đảm thứ tự, nêu rằng callback RepNotify của các biến khác nhau không có thứ tự xác định và thứ tự RPC giữa nhiều actor không được bảo toàn như một chuỗi toàn cục. Vì vậy, sequence toàn nhà kính của bài là quy tắc ứng dụng phải tự xây dựng nếu lựa chọn dùng nó; không suy ra từ tên gọi “replication”. [Tài liệu thứ tự thực thi đối tượng sao chép](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicated-object-execution-order-in-unreal-engine).

Khi chuyển sang engine, hãy cố định phiên bản đang dùng, đọc đúng hợp đồng spawn/despawn, đồng bộ cảnh và thứ tự callback của phiên bản ấy, rồi viết kiểm tra tích hợp riêng. Không cộng thêm một lớp spawn tự viết lên hệ thống có sẵn mà không xác định lớp nào sở hữu vòng đời.
