# Phân biệt channel, track, risk và revision

Khi đọc một dòng như `6.0/stable`, bạn đang thấy một đường phát hành để theo dõi cập nhật. Khi đọc `Rev 412`, bạn đang thấy định danh một bản đóng gói cụ thể. Hai giá trị này liên quan nhưng không thay thế nhau.

Nhầm chúng có thể dẫn đến những quyết định sai: tưởng stable là một version cố định, tưởng đổi track không ảnh hưởng tương thích, hoặc lấy revision lớn nhất làm bản thích hợp nhất cho máy chủ.

Bài học dùng Ubuntu để quan sát Snap qua dòng lệnh. Những snap có tên lab-editor, lab-server và các revision trong ví dụ đều là dữ liệu giả định. Phần thực hành chỉ đọc thông tin; các lệnh cài, switch, refresh và revert được giải thích về ý nghĩa, không yêu cầu chạy trên máy đang phục vụ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tách channel thành track, risk và branch tùy chọn.
- Giải thích track khác version hiển thị và khác bản Ubuntu như thế nào.
- Đọc bốn risk stable, candidate, beta, edge theo phạm vi của cùng một track.
- Phân biệt revision của bản snap với version do nhà phát hành đặt.
- Đọc các cột Version, Rev, Tracking trong snap list và bảng channels trong snap info.
- Giải thích vì sao một revision có thể nằm trên nhiều channel và một channel có thể đổi revision theo thời gian.
- Phân biệt đổi đường theo dõi với thay bản đang cài.
- Chọn dữ kiện cần ghi khi đánh giá chuyển channel hoặc báo lỗi.

## 1. Bốn khái niệm trả lời bốn câu hỏi

| Khái niệm | Câu hỏi chính | Ví dụ giả định |
|---|---|---|
| Channel | Theo đường phát hành nào để nhận bản snap? | 6.0/stable |
| Track | Theo dòng phát hành nào của sản phẩm? | 6.0 |
| Risk | Theo mức sẵn sàng/thử nghiệm nào trong dòng ấy? | stable |
| Revision | Đang nói tới bản snap cụ thể nào? | 412 |

Có một giá trị nữa thường xuất hiện: **Version**. Đây là nhãn phần mềm do nhà phát hành đặt, chẳng hạn 6.0.3 hoặc 6.1.0-rc1. Nó không phải phần thứ tư của channel và cũng không phải tên khác của revision.

Một cách đọc đầy đủ:

```text
Snap:       lab-server
Channel:    6.0/stable
Track:      6.0
Risk:       stable
Version:    6.0.3
Revision:   412
```

Từ đó có thể nói: “Máy đang theo dòng 6.0 ở risk stable, với bản snap revision 412 mang nhãn version 6.0.3.”

Không nên rút gọn thành “đang dùng stable 412” nếu người nhận cần biết track, vì một snap có thể có nhiều track đều có stable.

### Đường theo dõi và bản hiện tại

Mối quan hệ cơ bản:

```text
Tracking channel: 6.0/stable
             |
             | Store cung cấp bản cho channel theo môi trường phù hợp
             v
Một revision cụ thể, ví dụ 412
             |
             v
Bản được cài và kích hoạt trên máy theo kết quả giao dịch
```

Channel giống một đường phát hành có nội dung thay đổi theo thời gian. Revision nhận diện một lần đóng gói, không phải đường cập nhật.

Nếu publisher phát hành revision 418 vào 6.0/stable, tên channel vẫn giữ nguyên. Máy theo dõi channel ấy có thể nhận revision mới qua refresh khi các điều kiện cập nhật cho phép.

### Đừng bỏ tên snap khi ghi revision

Revision 412 của lab-server và revision 412 của một snap khác không đại diện cùng phần mềm hoặc cùng nội dung.

Biên bản kỹ thuật nên gắn revision với tên/định danh snap, kiến trúc và thời điểm. Không gửi riêng “máy tôi chạy 412” rồi chờ người khác suy ra toàn bộ ngữ cảnh.

## 2. Cấu trúc channel

Dạng đầy đủ:

```text
<track>/<risk>/<branch>
```

Branch là phần tùy chọn. Dạng thường gặp chỉ có:

```text
<track>/<risk>
```

Ví dụ:

| Channel giả định | Track | Risk | Branch |
|---|---|---|---|
| latest/stable | latest | stable | Không có |
| 6.0/stable | 6.0 | stable | Không có |
| 6.0/candidate | 6.0 | candidate | Không có |
| 7.0/beta | 7.0 | beta | Không có |
| latest/edge | latest | edge | Không có |
| 6.0/stable/fix-login | 6.0 | stable | fix-login |

Cấu trúc và ý nghĩa channel được mô tả trong [Snap — Channels and tracks](https://snapcraft.io/docs/explanation/how-snaps-work/channels-and-tracks/).

Các tên trong bảng là ví dụ cách phân tích cú pháp, không chứng minh một snap ngoài thực tế có những channel đó.

### Số dấu gạch chéo không thay thế việc hiểu thành phần

`6.0` là tên track trong ví dụ, không phải revision 6 hoặc 0. `stable` là risk, không phải tên track của bản Ubuntu.

Một branch mang tên `fix-login` cũng không trở thành risk thứ năm. Khi thấy ba thành phần, hãy tách đúng vai trò thay vì gọi tất cả là “version”.

### Không phải snap nào cũng có cùng danh sách track

Một snap có thể chỉ công bố latest. Snap khác có thêm track theo dòng major, dòng hỗ trợ dài hạn hoặc quy ước riêng.

Tên track không được suy từ tên sản phẩm rồi dùng làm lệnh cài. Trước khi chọn, đọc channel thật đang được công bố bằng `snap info` và tài liệu của publisher.

Nếu một track không có sẵn cho môi trường/kiến trúc của bạn, việc cú pháp hợp lệ không làm nó trở thành lựa chọn cài được.

## 3. Track: chọn dòng phát hành

Track tổ chức các dòng cập nhật song song của cùng một snap. Publisher có thể dùng track để tách dòng major, dòng bảo trì hoặc một nhánh hỗ trợ có mục tiêu riêng.

Ví dụ sản phẩm giả định lab-server có:

```text
6.0/stable   → dòng 6.0 đang được dùng với plugin hiện tại
7.0/stable   → dòng 7.0 có thay đổi cấu hình cần đánh giá
latest/stable → dòng mà publisher duy trì theo chính sách latest
```

Cả ba đều có stable nhưng không vì thế mà cùng nội dung hoặc cùng khả năng tương thích.

### Tên track và version thường liên quan, nhưng không đồng nhất

Track 6.0 có thể nhận các version 6.0.1, 6.0.2, 6.0.3. Theo dõi track đó không có nghĩa cài mãi 6.0.1.

Tên track là một phần của chính sách phát hành. Cần đọc cam kết của publisher về dòng version và vòng đời hỗ trợ, không tự áp một quy tắc chung cho mọi sản phẩm.

Một track đặt tên esr hoặc lts không có nghĩa thời hạn hỗ trợ đã được xác định chỉ từ ba chữ. Phải biết hỗ trợ cái gì, đến khi nào và cách chuyển dòng về sau.

### Latest là tên track

`latest` không phải phép tính “chọn revision có số lớn nhất toàn Store”. Nó cũng không hứa mọi lần refresh sẽ nhảy tới major cao nhất đang tồn tại.

Nếu publisher quản lý latest theo một dòng phát hành cụ thể, việc chọn latest tuân theo dòng ấy. Không dùng tên này làm bằng chứng rằng đã có tính năng mới nhất của mọi nhánh.

Khi muốn duy trì tương thích trong một dòng rõ ràng, ưu tiên hiểu track mà publisher cung cấp thay vì đoán ý nghĩa latest.

### Track mặc định cần được xác minh

Thông thường latest là track mặc định khi publisher chưa chọn khác. Publisher có thể chỉ định một track khác làm mặc định cho các lần cài mới không nêu lựa chọn đầy đủ.

Vì thế, lệnh cài không chỉ rõ channel không nên được diễn giải cứng thành “luôn luôn latest/stable trong mọi snap”. Cần xác nhận mặc định của snap và kiểm tra Tracking sau cài. Cơ chế thay default track được mô tả trong [Snapcraft — Manage revisions and releases](https://ubuntu.com/docs/snapcraft/9/how-to/publishing/manage-revisions-and-releases/).

Trong tài liệu vận hành muốn tránh nhập nhằng, ghi đầy đủ track/risk, chẳng hạn 6.0/stable.

Thay đổi mặc định của publisher và việc máy đã cài đang theo channel nào là hai dữ kiện khác nhau. Với máy hiện có, hãy đọc Tracking thật thay vì suy lại từ mặc định hiện tại của một lần cài mới.

### Track không đóng băng revision

Theo dõi 6.0/stable cho phép nội dung channel chuyển từ revision này sang revision khác trong chính dòng ấy. Nếu nhu cầu là tái lập đúng một artifact đã kiểm định, chỉ ghi track là chưa đủ.

Ngược lại, biết revision hiện tại cũng chưa nói máy sẽ tiếp tục theo dòng 6.0 hay sau này theo 7.0. Đó là vai trò của channel đang theo dõi.

## 4. Risk: chọn mức sẵn sàng trong một track

Bốn risk chuẩn:

```text
stable → candidate → beta → edge
mức kỳ vọng ổn định giảm dần về phía phải
```

Đây là kỳ vọng phát hành do publisher áp dụng, không phải phép đo bảo đảm ứng dụng không có lỗi.

| Risk | Mục đích thường gặp | Câu hỏi vận hành nên đặt |
|---|---|---|
| stable | Sử dụng thông thường, triển khai đã được publisher coi là sẵn sàng | Có đáp ứng yêu cầu tương thích và hỗ trợ của mình không? |
| candidate | Kiểm tra bản gần sẵn sàng trước khi vào stable | Có môi trường thử nghiệm đại diện để xác nhận không? |
| beta | Thử tính năng và thay đổi còn cần đánh giá | Dữ liệu và cấu hình có thể chịu thay đổi chưa hoàn tất không? |
| edge | Theo phát triển đang diễn ra, thường cập nhật nhanh | Có chấp nhận lỗi và có khả năng chẩn đoán không? |

Ý nghĩa chuẩn của các risk được mô tả trong [Snap — Channels and tracks](https://snapcraft.io/docs/explanation/how-snaps-work/channels-and-tracks/).

### Risk chỉ có ý nghĩa đầy đủ cùng track

`6.0/stable` và `7.0/stable` cùng risk nhưng thuộc hai dòng phát hành khác nhau.

`6.0/candidate` và `6.0/stable` cùng track, khác nhóm sẵn sàng để theo dõi.

Một ứng dụng 7.0/stable có thể đã sẵn sàng theo tiêu chí publisher nhưng chưa tương thích plugin chỉ hỗ trợ 6.0. Risk stable không thay thế phép kiểm tra tương thích của bạn.

### Candidate trong Snap không phải Candidate của APT

Trong Snap, `candidate` là tên một risk của channel.

Trong APT, Candidate trong đầu ra policy là version ứng viên mà policy đang chọn. Hai chữ giống nhau nhưng thuộc hai mô hình khác nhau.

Đọc `6.0/candidate` phải hiểu là “track 6.0, risk candidate”, không phải “Snap tự chọn ứng viên tốt nhất cho máy”.

### Risk không phải confinement

Stable/beta/edge mô tả đường phát hành và mức sẵn sàng. Strict/classic/devmode liên quan cách snap bị giới hạn hoặc truy cập hệ thống.

Một snap classic không tự là edge; một snap strict cũng không tự là stable. Khi đánh giá, đọc các trường riêng của chúng. [Snap confinement](https://snapcraft.io/docs/explanation/security/snap-confinement/)

Không thêm --classic hoặc --devmode để “chuyển risk”. Những tùy chọn ấy có ý nghĩa quyền và confinement khác với chọn channel.

### Không xếp mọi bản theo risk thành thứ tự version

Không có quy tắc bắt buộc số version ở edge phải lớn hơn mọi version ở beta, candidate và stable tại mọi thời điểm.

Publisher có thể tạm giữ một nhánh, thử bản khác hoặc đưa cùng một revision vào nhiều risk. Đọc bảng cụ thể thay vì dùng thứ tự tên risk làm phép so version.

## 5. Revision: định danh một bản snap cụ thể

Snap Store gán revision khi một bản snap được upload. Số này phân biệt các lần upload của snap; nó không phải version phần mềm do bạn tự chọn.

Ví dụ publisher build lại lab-server 6.0.3 để cập nhật thư viện đi kèm:

| Bản đóng gói giả định | Version | Revision | Nội dung thay đổi |
|---|---|---|---|
| Bản trước | 6.0.3 | 412 | Bản đóng gói đã phát hành |
| Bản build lại | 6.0.3 | 416 | Cập nhật thành phần đóng gói, nhãn version giữ nguyên |

Version giống nhau chưa chứng minh bản snap giống nhau. Revision giúp chỉ đúng bản đang cần chẩn đoán.

Cơ chế gán và cách đọc revision được mô tả trong [Snap — Revisions](https://snapcraft.io/docs/explanation/how-snaps-work/revisions/).

### Revision lớn hơn không bảo đảm phần mềm mới hơn theo chức năng

Số revision tăng theo lần upload, nhưng thứ tự phát hành ra channel không bị ép phải tăng theo số đó.

Publisher có thể đưa một revision đã có vào stable sau khi thử nghiệm, hoặc phát hành lại một bản phù hợp hơn cho channel. Snapd theo lựa chọn được Store/publisher cung cấp cho đường đang theo dõi, không tự lấy số lớn nhất của toàn bộ snap. [Snap glossary — Revision](https://snapcraft.io/docs/reference/glossary/#revision)

Do đó:

- Revision 430 không tự có nghĩa phù hợp với máy chủ hơn revision 412.
- Revision ở edge không phải mục tiêu bắt buộc của máy theo stable.
- Một lần chuyển bản có số thấp hơn không tự chứng minh hệ thống bị lỗi.
- Không so số revision của hai snap khác tên để xếp mức cập nhật.

Những nhận xét này chỉ giới hạn điều được suy từ con số. Để chọn bản thực tế vẫn cần channel, release notes và khả năng tương thích.

### Revision không phải tên channel

Bạn có thể gặp những cách ghi:

```text
6.0/stable
6.0.3
412
```

Chúng lần lượt là channel, version và revision trong ví dụ. Không dùng `--channel=412` để yêu cầu revision 412 nếu ý định thực là chọn artifact có số ấy; cú pháp đó có thể bị hiểu như một track hoặc bị từ chối.

Tùy chọn `--revision` có ở một số thao tác Snap để yêu cầu revision cụ thể, nhưng không phải cơ chế chung để ghim cập nhật vĩnh viễn. Khả năng lấy revision còn phụ thuộc việc nó có sẵn và quyền/chính sách liên quan; lần refresh về sau thường có thể đưa snap về bản của channel đang theo. [snap(8)](https://manpages.debian.org/unstable/snapd/snap.8.en.html)

Không thử các revision đoán theo phép cộng/trừ một. Bản 412 không làm mọi số 411, 410 trở thành bản phù hợp hoặc tải được cho máy bạn.

### Kiến trúc là một phần ngữ cảnh

Cùng snap và cùng version ứng dụng có thể có những revision khác nhau cho amd64 và arm64 vì đó là những artifact build khác nhau. Một bản có thể hỗ trợ nhiều kiến trúc theo cách publisher đóng gói, nên không dùng quy tắc “mỗi kiến trúc chắc chắn luôn có một revision riêng” cho mọi trường hợp.

Khi so hai máy, ghi:

```text
Tên/snap-id + kiến trúc + version + revision + tracking channel + thời điểm
```

Hai máy cùng channel nhưng khác kiến trúc không bắt buộc có cùng số Rev. Trước khi đánh giá chênh lệch, xác định đúng đối tượng phân phối.

### Revision cố định trong báo cáo, channel tiếp tục thay đổi

Một báo lỗi “lab-server 6.0/stable gặp lỗi” có thể khó tái hiện vì channel đã đổi bản khi người hỗ trợ đọc.

Báo cáo tốt hơn:

```text
lab-server, amd64
Tracking: 6.0/stable
Version: 6.0.3
Revision: 412
Lỗi quan sát lúc 2026-12-15T09:00:00Z
```

Bạn đã giữ được danh tính bản lỗi ngay cả khi Store sau đó phát hành revision khác vào cùng channel.

## 6. Một channel có thể đổi bản; một bản có thể ở nhiều channel

Quan hệ này không phải một-một.

### Cùng revision ở nhiều risk

Tình huống giả định:

```text
Ngày 1:
  6.0/beta       → revision 418
  6.0/candidate  → revision 412
  6.0/stable     → revision 412

Ngày 3:
  6.0/beta       → revision 418
  6.0/candidate  → revision 418
  6.0/stable     → revision 412

Ngày 5:
  6.0/beta       → revision 418
  6.0/candidate  → revision 418
  6.0/stable     → revision 418
```

Giả định revision 418 không được build lại giữa các mốc. Publisher chỉ mở rộng nơi phát hành sau khi có kết quả kiểm tra.

Máy theo candidate và máy theo stable có thể cùng revision ở ngày 5. Nhưng khi candidate nhận bản kế tiếp, hai máy lại có thể khác.

Publisher có thể promote một revision đã phát hành sang channel khác mà không tạo lại artifact; quy trình này được mô tả trong [Snapcraft — Promote a revision](https://ubuntu.com/docs/snapcraft/9/how-to/publishing/manage-revisions-and-releases/#promote-a-revision).

### Channel thay đổi không đồng nghĩa đã thay bản cài

Nếu máy đổi Tracking từ 6.0/stable sang 6.0/candidate nhưng hai channel cùng trỏ revision 418, không cần có một binary khác chỉ để phản ánh tên channel khác.

Nếu máy chỉ đổi Tracking mà chưa refresh, nó cũng có thể vẫn chạy revision cũ trong khi Store cung cấp revision khác.

Bởi vậy phải đọc riêng hai câu:

1. Máy theo dõi đường nào cho các lần cập nhật?
2. Bản nào hiện đang được cài/kích hoạt?

Không dùng kết quả của câu thứ nhất làm câu trả lời cho câu thứ hai.

### Cùng channel không bảo đảm cùng revision tức thời

Hai máy có thể theo cùng 6.0/stable nhưng cập nhật ở hai thời điểm khác nhau. Chúng cũng có thể khác kiến trúc, có hold, đang chờ điều kiện refresh hoặc chịu chính sách quản trị riêng.

Một máy vừa revert cũng có thể có bản cài khác bản hiện được channel cung cấp.

Đừng bắt đầu bằng xóa snap hoặc đổi channel chỉ vì Rev chưa bằng nhau. Trước hết đọc thời điểm, trạng thái cập nhật và điều kiện của từng máy. Cơ chế refresh được giải thích trong [Snap — Manage updates](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

## 7. Branch: phần tùy chọn cho nhánh ngắn hạn

Đề bài tập trung vào channel, track, risk và revision, nhưng branch cần được nhận diện để không đọc sai cấu trúc channel đầy đủ.

Ví dụ:

```text
6.0/stable/fix-login
  |      |       |
track   risk    branch
```

Branch thường dùng cho thử một bản sửa cụ thể trong phạm vi hẹp, thay vì tạo một dòng hỗ trợ dài hạn.

Tên branch có thể do publisher cung cấp trực tiếp và không hiện như một lựa chọn phổ thông trong snap info. Theo tài liệu Snap, branch không nhận cập nhật thêm sẽ tự đóng sau 30 ngày; khi đóng, việc chọn bản quay về đường phù hợp của channel cha. [Snap — Branches](https://snapcraft.io/docs/explanation/how-snaps-work/channels-and-tracks/#branches)

### Branch không phải cơ chế lưu trữ vĩnh viễn

Nếu một nhóm dùng branch để kiểm tra lỗi đăng nhập, cần ghi:

- Branch nào và do publisher nào cung cấp.
- Revision đã thử.
- Mục tiêu và kết quả kiểm tra.
- Khi nào trở lại đường phát hành thông thường.
- Dữ liệu/cấu hình có thay đổi gì cần xử lý.

Không suy từ tên fix-login rằng bản ấy đã được kiểm định toàn bộ hoặc sẽ được duy trì lâu dài.

### Channel đóng và fallback trong cùng track

Khi một risk channel đóng, Store có thể cung cấp bản từ risk ổn định hơn trong **cùng track**. Chẳng hạn beta đóng có thể dùng candidate; nếu candidate không có thì xét stable.

Không diễn giải thành quy tắc “đổi sang track khác để luôn tìm một bản”. Việc chọn một dòng major khác là quyết định riêng.

Nếu channel gốc mở lại, đường theo dõi có thể lại nhận bản từ nó. Vì vậy, trong lúc beta đang nhận bản fallback giống stable, không nên kết luận máy đã chuyển Tracking vĩnh viễn về stable. [Snap — Closing channels](https://snapcraft.io/docs/explanation/how-snaps-work/channels-and-tracks/#closing-channels)

### Mũi tên trong snap info

Trong bảng channels, có thể gặp dấu `↑` thay cho một dòng version riêng. Nó thường biểu thị việc dùng lựa chọn từ risk ổn định hơn ở phía trên, theo cách bảng đang trình bày.

Không đọc mũi tên là số revision, không hiểu là “tự nhảy lên track có số lớn hơn”, và không suy mọi dòng đều có một artifact riêng.

Nếu không có bản phù hợp, công cụ có thể báo không sẵn có thay vì cài một lựa chọn theo ý bạn. Đọc thông báo thực tế; fallback không phải cam kết mọi yêu cầu channel sẽ luôn cài thành công.

## 8. Không trộn bốn trục với bản Ubuntu hoặc APT

Trong module Linux, bạn có thể vừa dùng APT vừa dùng Snap, nhưng hai hệ dùng cách đặt tên và quản lý riêng.

| Giá trị nhìn thấy | Thuộc hệ nào? | Không nên hiểu thành |
|---|---|---|
| noble / jammy trong nguồn APT | Series Ubuntu trong cấu hình nguồn | Track của mọi snap trên máy |
| Candidate trong apt-cache policy | Lựa chọn version theo policy APT | Risk candidate của Snap |
| 6.0/stable | Channel Snap | Phiên bản hệ điều hành Ubuntu |
| Rev 412 trong snap list | Revision Snap | Revision đóng gói Debian/Ubuntu của APT |
| core22 trong snap list | Tên một base snap | Bằng chứng host đang chạy Ubuntu 22.04 |
| strict/classic trong thông tin snap | Confinement | Risk stable/edge |

Snap chạy trên Ubuntu vẫn có dòng phát hành riêng của publisher. Không dùng `apt-cache policy` để xác định channel đang theo dõi của một snap.

Tương tự, cập nhật chỉ mục APT không tự đổi Tracking của snap. Để biết bản snap thực tế, dùng công cụ Snap và ghi đúng các trường của nó.

## 9. Đọc trạng thái bằng snap list và snap info

Trước hết xác nhận môi trường có công cụ Snap:

```bash
snap version
```

Lệnh hiển thị các phiên bản/thông tin môi trường liên quan đến snap và snapd. Nếu không có lệnh hoặc daemon không truy cập được, ghi nhận giới hạn; không cài thêm snapd chỉ để hoàn thành phần đọc của bài.

### Snap list: trạng thái các snap trên máy

```bash
snap list
```

Đầu ra giả định, rút gọn:

```text
Name        Version  Rev  Tracking    Publisher  Notes
lab-server  6.0.3    412  6.0/stable  lab-team   -
```

Đọc từng cột:

| Cột | Ý nghĩa trong ví dụ |
|---|---|
| Name | Snap/instance đang được liệt kê |
| Version | Nhãn 6.0.3 do publisher đặt |
| Rev | Revision 412 của bản đang được hiển thị |
| Tracking | Đường 6.0/stable đang theo dõi |
| Publisher | Chủ thể phát hành được công cụ báo |
| Notes | Những thuộc tính/trạng thái bổ sung nếu có |

Không lấy Tracking làm bằng chứng Store hiện còn cung cấp đúng revision 412 ở channel đó. Cần thông tin Store tại thời điểm quan sát để đối chiếu.

Cách xem bản đã cài và phân biệt Version/Rev được giới thiệu trong [Snap — Get started](https://snapcraft.io/docs/tutorials/get-started/).

### Snap info: ghép thông tin Store với trạng thái máy

Chọn một snap thật để truy vấn. Với tên giả định trong ví dụ:

```bash
snap info lab-server
```

Không chạy lệnh trên nếu mục tiêu thật không mang tên lab-server. Trong thực hành, dùng tên đã thấy từ snap list.

Đầu ra **giả định**, chỉ giữ phần cần học:

```text
name:       lab-server
publisher:  Lab Team
tracking:   6.0/stable
channels:
  latest/stable:    7.0.1      2026-12-10 (420) 45MB -
  latest/candidate: 7.0.2      2026-12-14 (425) 45MB -
  latest/beta:      ↑
  latest/edge:      8.0.0-dev  2026-12-15 (440) 46MB -
  6.0/stable:       6.0.3      2026-12-01 (412) 43MB -
  6.0/candidate:    6.0.4      2026-12-12 (418) 43MB -
  6.0/beta:         ↑
  6.0/edge:         6.0.5-dev  2026-12-15 (430) 44MB -
  7.0/stable:       7.0.1      2026-12-10 (420) 45MB -
installed:         6.0.3                 (412) 43MB -
```

Ngày, kích thước, publisher và nội dung bảng đều là dữ kiện học tập tự đặt. Không dùng chúng làm kết luận về một sản phẩm thật.

### Đọc bảng theo thứ tự

1. Xác nhận đúng snap và publisher cần xét.
2. Đọc tracking để biết đường máy theo dõi.
3. Đọc installed để biết bản máy đang có.
4. Tìm dòng channel trùng tracking để biết bản đang được công bố ở mốc truy vấn.
5. Nếu cân nhắc chuyển, đọc dòng đích và tách track/risk trước.
6. Ghi version cùng revision; không bỏ một trong hai khi báo lỗi.

Từ bảng ví dụ có thể kết luận:

- Máy theo 6.0/stable và đang có revision 412, version 6.0.3.
- 6.0/candidate hiện công bố revision 418, version 6.0.4.
- Dòng 6.0/beta không hiện một bản riêng mà dùng lựa chọn từ risk phía trên theo bảng.
- latest/stable và 7.0/stable cùng công bố revision 420 trong ca này.
- Chuyển 6.0/stable sang latest/stable là đổi track và có khả năng đổi dòng major.
- Revision 440 ở latest/edge không phải mục tiêu cập nhật tự động của máy theo 6.0/stable chỉ vì nó có số lớn nhất trong bảng.

Chưa thể kết luận:

- Plugin của ứng dụng tương thích với 7.0.1.
- Revision 418 đã sửa lỗi mà bạn đang gặp.
- Mọi máy khác đều nhìn thấy đúng bảng này.
- Chạy refresh chắc chắn thành công và không tác động dữ liệu/dịch vụ.

### Store không truy cập được thì giữ đúng giới hạn

`snap info` có thể cần truy cập Store để lấy thông tin hiện tại. Nếu lỗi mạng, xác thực hoặc truy cập Store, không diễn giải sự thiếu thông tin là publisher đã xóa channel.

`snap list` vẫn là nguồn quan sát trạng thái cục bộ trong phạm vi công cụ đọc được, nhưng nó không thay thế bảng phát hành hiện tại.

Luôn ghi thời điểm và môi trường. Nội dung Store có thể thay đổi giữa hai lần truy vấn.

### Xem các revision đang được giữ trên máy

```bash
snap list --all lab-server
```

Ví dụ giả định:

```text
Name        Version  Rev  Tracking    Publisher  Notes
lab-server  6.0.2    405  6.0/stable  lab-team   disabled
lab-server  6.0.3    412  6.0/stable  lab-team   -
```

Dòng disabled cho biết revision ấy không hoạt động trong trạng thái đang hiển thị. Nó không có nghĩa risk của revision là “disabled”; cũng không có nghĩa stable đã bị Store đóng.

`--all` ở đây không liệt kê toàn bộ revision lịch sử từng có trên Store. Nó mở rộng việc xem các bản được lưu cục bộ, gồm các revision không hoạt động. Ví dụ về cách đọc revision disabled được nêu trong [Snap — Manage updates](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

Không xóa các bản disabled trong bài học này. Việc giữ/dọn revision và khả năng revert là một chủ đề vận hành cần xét riêng.

## 10. Các lệnh thay đổi đang tác động vào đâu?

Các lệnh dưới đây **thay đổi hệ thống hoặc chính sách theo dõi**. Chúng dùng tên snap giả định để giải thích ý nghĩa, không phải chuỗi thực hành cần chạy.

Trước một thao tác thật, cần có tên snap thật, channel đích tồn tại, quyền quản trị và đánh giá tác động thích hợp.

### Cài mới với channel rõ ràng

```bash
sudo snap install lab-server --channel=6.0/stable
```

Ý định: cài bản được chọn từ 6.0/stable và theo dõi đường đó cho cập nhật.

Đây không phải yêu cầu “cài vĩnh viễn revision 412”. Channel có thể trỏ revision khác ở thời điểm thao tác.

Không cài một snap đang phục vụ từ đầu chỉ để đổi channel; chọn thao tác phù hợp trạng thái đã cài.

### Switch: đổi đường theo dõi, không yêu cầu refresh ngay

```bash
sudo snap switch lab-server --channel=6.0/candidate
```

Ý định: đổi đường theo dõi sang 6.0/candidate, không đồng thời bắt đầu một refresh bằng chính thao tác switch.

Nếu trước lệnh máy có revision 412 và đích đang công bố 418, bạn không được suy máy đã chạy 418 chỉ từ việc switch thành công. Phải đọc lại trạng thái.

Switch vẫn là **thay đổi thật**, vì lần cập nhật về sau có thể dùng đường mới. Nó không phải dry-run và không bảo đảm bản máy giữ nguyên mãi sau lệnh; một tác vụ refresh tự động khác có thể diễn ra.

Mô tả thao tác switch được ghi trong [snap(8)](https://manpages.debian.org/unstable/snapd/snap.8.en.html).

### Refresh với channel: đổi đường và yêu cầu cập nhật

```bash
sudo snap refresh lab-server --channel=6.0/candidate
```

Ý định: chuyển sang channel ấy và yêu cầu refresh theo bản được cung cấp phù hợp.

Nếu hai channel cùng revision, có thể chỉ thay đường theo dõi mà không có bản chương trình khác để kích hoạt. Nếu đích là revision khác, phải tính tác động thay bản, hook, dịch vụ và dữ liệu liên quan.

Đừng đồng nhất chữ refresh với “chỉ tăng số version”. Publisher và channel có thể cung cấp revision có số thấp hơn, hoặc nhãn version không tăng như bạn dự đoán.

### Refresh không chỉ channel: dùng đường đang theo

```bash
sudo snap refresh lab-server
```

Trong trường hợp thông thường, yêu cầu này làm mới snap theo channel nó đang theo dõi và các điều kiện quản lý liên quan. Nó không mặc định là “tìm latest/edge”.

Không bỏ tên snap khi ý định chỉ xử lý một snap. Lệnh refresh không có tên có phạm vi nhiều snap của hệ thống; điều đó khác mục tiêu bài đang giải thích.

Chi tiết cập nhật thủ công và tự động được mô tả trong [Snap — Manage updates](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

### Revert: thay bản đang hoạt động, không tự chọn đường tương lai

Ví dụ ý nghĩa lệnh:

```bash
sudo snap revert lab-server
```

Revert cố quay về trạng thái trước refresh gần nhất theo những gì còn khả dụng. Việc chọn lại một revision trước không có nghĩa Tracking tự trở về channel lịch sử của revision đó.

Nếu revision cũ từng đến từ stable còn máy hiện theo candidate, sau revert máy có thể vẫn theo candidate. Phải đọc cả Tracking và Rev lại.

Dữ liệu dùng chung giữa các revision không được coi là tự động quay về toàn bộ chỉ vì revert. Một database ứng dụng có thể đã thay schema. Vì vậy, chọn trở lại revision và phục hồi đầy đủ dữ liệu ứng dụng là hai việc cần đánh giá riêng. [Snap — Revert to an earlier revision](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/#revert-to-an-earlier-revision)

Không dùng revert như phép quan sát hoặc cách thử xem lệnh có chạy không trên dữ liệu đang phục vụ.

### Bảng phân biệt tác dụng

| Thao tác | Thay Tracking? | Yêu cầu thay bản cài ngay trong thao tác? | Điều cần kiểm chứng |
|---|---|---|---|
| snap list / snap info | Không | Không | Đúng snap, mốc dữ liệu và nguồn thông tin |
| snap switch --channel=… | Có, theo yêu cầu | Không thực hiện refresh bằng chính switch | Tracking mới; Rev hiện tại vẫn cần đọc |
| snap refresh --channel=… | Có, theo yêu cầu | Có yêu cầu refresh; bản có thể đã trùng | Kết quả giao dịch, Tracking, Version, Rev |
| snap refresh với tên snap | Thông thường giữ đường đang theo | Có yêu cầu refresh | Bản thực tế và điều kiện cập nhật |
| snap revert | Không tự đổi đường theo dõi | Có yêu cầu kích hoạt lại trạng thái trước | Rev, Tracking, cấu hình và dữ liệu ứng dụng |

Bảng mô tả mục tiêu thao tác thông thường, không cam kết mọi lệnh sẽ thành công. Lỗi quyền, Store, khả năng có bản, chính sách quản trị hoặc công việc đang chạy có thể làm giao dịch bị chặn.

## 11. Chuyển risk khác chuyển track như thế nào?

Xét ba yêu cầu độc lập:

| Trước | Sau | Trục thay đổi |
|---|---|---|
| 6.0/stable | 6.0/candidate | Risk |
| 6.0/stable | 7.0/stable | Track |
| 6.0/stable | 7.0/beta | Cả track và risk |

### Đổi risk trong cùng track

Mục tiêu có thể là thử bản sửa trước khi vào stable. Vẫn cần biết revision đích và cách kiểm tra lỗi; “cùng track” không có nghĩa chắc chắn không có thay đổi đáng kể.

Nếu phép thử chỉ nhằm xác minh một lỗi, ghi tiêu chí đạt, thời gian thử và đường trở lại chính sách thông thường.

Không để một máy vô tình theo candidate lâu dài chỉ vì lần thử trước đã thành công.

### Đổi track với cùng risk

Đây có thể là chuyển dòng major và cần xem:

- Cấu hình có còn hợp lệ không.
- Plugin/extension có hỗ trợ dòng đích không.
- Định dạng dữ liệu/schema có migration không.
- Các thành phần kết nối có tương thích không.
- Publisher hỗ trợ đường nâng/chuyển nào.
- Có thể quay lại theo cách nào nếu cần.

Risk stable của đích không thay thế các câu hỏi này. Một bản “ổn định” theo tiêu chí phát hành vẫn có thể cố ý bỏ tính năng cũ mà hệ thống của bạn đang dùng.

### Đổi cả hai cùng lúc

Chuyển từ 6.0/stable sang 7.0/beta vừa đổi dòng vừa đi vào mức thử nghiệm khác. Nếu lỗi xuất hiện, phải tách tác động từng thay đổi thay vì chỉ ghi “Snap beta bị lỗi”.

Trong thử nghiệm có kiểm soát, giảm số thay đổi đồng thời khi điều đó giúp xác định nguyên nhân. Không dùng máy chủ đang phục vụ để khám phá khác biệt mà chưa có kế hoạch dữ liệu và vận hành.

## 12. Thực hành quan sát: tách đường theo dõi và bản đang cài

Mục tiêu là đọc đúng dữ kiện trên một máy Ubuntu có Snap sẵn. Bài không yêu cầu cài, switch, refresh, revert, giữ cập nhật hoặc gỡ revision.

Nếu máy không có Snap hoặc không có snap cài sẵn, dùng bảng giả định của bài để luyện đọc. Không cần thay đổi máy chỉ để tạo dữ liệu.

### Bước 1: Xem công cụ và danh sách cục bộ

```bash
snap version
snap list
```

Chọn một tên snap thật đã được liệt kê. Ghi phiên bản công cụ và thời điểm quan sát:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Không dùng tên lab-server trong tài liệu như thể đó là một ứng dụng bắt buộc cài.

### Bước 2: Chọn đúng tên cho truy vấn

Trong shell, gán biến bằng tên thật bạn đã nhìn thấy. Ví dụ khung lệnh:

```bash
snap_name='ten-snap-da-thay-trong-snap-list'
snap list "$snap_name"
snap info "$snap_name"
snap list --all "$snap_name"
```

Thay chuỗi `ten-snap-da-thay-trong-snap-list` trước khi chạy. Việc gán biến chỉ giúp dùng cùng tên nhất quán; nó không cài thêm snap.

Nếu snap info báo lỗi Store, giữ lỗi đó làm giới hạn của phần dữ liệu từ xa. Không tự chuyển channel để kiểm tra Store có phản hồi không.

### Bước 3: Điền hai nhóm dữ kiện riêng

| Trạng thái đang có trên máy | Giá trị quan sát |
|---|---|
| Tên snap/instance | … |
| Publisher theo công cụ | … |
| Version đang cài | … |
| Rev đang hoạt động theo đầu ra | … |
| Tracking đầy đủ | … |
| Revision cục bộ khác nếu có | … |
| Thời điểm quan sát | … |

| Thông tin phát hành hiện xem được | Giá trị quan sát |
|---|---|
| Track có trong bảng | … |
| Risk trong track đang theo | … |
| Version/Rev của channel trùng Tracking | … |
| Có dấu ↑ hoặc dòng không sẵn có không | … |
| Có cùng revision ở nhiều channel không | … |
| Có đủ dữ liệu Store hiện tại không | … |

Không đưa một revision disabled vào dòng “đang hoạt động” chỉ vì nó có số lớn hơn.

### Bước 4: Phân tích channel đang theo dõi

Với giá trị Tracking đã đọc:

1. Track là gì?
2. Risk là gì?
3. Có branch không?
4. Giá trị có được trình bày theo dạng rút gọn hay đầy đủ?
5. Những điểm chưa rõ có thể xác nhận bằng snap info/help hoặc tài liệu publisher nào?

Nếu công cụ dùng cách viết ngắn, không tự thêm một track theo phỏng đoán khi môi trường có chính sách mặc định riêng. Cố gắng ghi lại cách công cụ báo cùng dữ kiện xác minh được.

### Bước 5: Trả lời điều được và chưa được kết luận

Ví dụ kết luận đạt yêu cầu:

```text
Snap đang theo 6.0/stable.
Version được cài là 6.0.3, revision 412.
Ở thời điểm xem, bảng Store cho 6.0/stable một revision khác là 418.
Dữ kiện này cho thấy bản cục bộ và bản công bố chưa trùng nhau.
Chưa xác định vì sao chưa refresh; chưa thực hiện thay đổi nào.
```

Không kết luận “cập nhật bị hỏng” chỉ từ sự chênh lệch. Cũng không sửa bằng switch sang edge để làm số Rev tăng.

### Bước 6: Đọc trợ giúp để phân loại thao tác

```bash
snap help info
snap help list
snap help switch
snap help refresh
snap help revert
```

Các lệnh help chỉ đọc trợ giúp. Xác định thao tác nào đổi Tracking, thao tác nào yêu cầu thay revision và thao tác nào quan sát.

Không chạy lệnh mutation để chứng minh mình hiểu nó. Mục tiêu phần này hoàn thành khi bạn có thể giải thích tác dụng và cách kiểm chứng sau một thao tác được phép ở tình huống khác.

## 13. Tình huống tổng hợp theo thời gian

Toàn bộ dữ liệu sau giả định và độc lập với những ví dụ trước.

### Bối cảnh

Hai máy A và B:

- Cùng kiến trúc amd64.
- Cùng cài snap lab-server từ cùng publisher.
- Không có branch, hold, revert hoặc chính sách đặc biệt trong ca này.
- Mỗi thao tác nêu dưới đây đã hoàn tất; giữa các mốc không có giao dịch khác ngoài điều được mô tả.
- Nhóm vận hành muốn giữ dòng 6.0 trên cả hai máy.

Tại thời điểm T1, Store có:

| Channel | Version | Revision |
|---|---|---:|
| 6.0/stable | 6.0.3 | 412 |
| 6.0/candidate | 6.0.4 | 418 |
| 6.0/beta | 6.0.4 | 418 |
| 7.0/stable | 7.0.1 | 420 |

Trạng thái máy:

| Máy | Tracking | Version đã cài | Rev đang hoạt động |
|---|---|---|---:|
| A | 6.0/stable | 6.0.3 | 412 |
| B | 6.0/candidate | 6.0.4 | 418 |

Tại T2, publisher phát hành **chính revision 418 đã có** vào 6.0/stable. Không build/upload bản khác cho sự kiện này.

Ngay sau đó, trước khi A refresh:

| Máy | Tracking | Version đã cài | Rev đang hoạt động |
|---|---|---|---:|
| A | 6.0/stable | 6.0.3 | 412 |
| B | 6.0/candidate | 6.0.4 | 418 |

Tại T3, A refresh thành công theo channel đang theo dõi và có revision 418. B chưa đổi gì.

Tại T4, nhóm đổi Tracking của B về 6.0/stable bằng switch. Không có giao dịch refresh đồng thời.

Tại T5, publisher phát hành revision 426, version 6.0.5, vào 6.0/candidate; 6.0/stable vẫn cung cấp revision 418.

### Câu hỏi cần giải trước khi xem đáp án

1. Tại T1, A và B khác track hay khác risk?
2. Tại T1, việc candidate và beta cùng có revision 418 chứng minh điều gì?
3. Sự kiện T2 có bắt buộc tạo revision mới không?
4. Ngay sau T2, A còn revision 412 có mâu thuẫn với Tracking 6.0/stable không?
5. Tại T3, hai máy cùng revision 418 đã có nghĩa chúng theo cùng channel chưa?
6. Tại T4, switch có cần thay binary của B để đạt cùng revision với A không?
7. Tại T5, bản candidate mới có tự trở thành mục tiêu của B sau khi B đã chuyển về stable không?
8. Nếu ai đề xuất chuyển A sang 7.0/stable vì “vẫn là stable”, họ đã bỏ qua trục nào?
9. Cần ghi những trường nào để báo một lỗi chỉ xuất hiện trên A sau T3?

## 14. Tự đối chiếu tình huống tổng hợp

### T1: Cùng track, khác risk và khác bản cài

Cả A và B thuộc track 6.0. A theo stable, B theo candidate. Trạng thái bản cài cũng khác: A là 412, B là 418.

Không gộp thành nhận xét “B có track mới hơn”. Track của B chưa đổi; risk và revision mới là các dữ kiện khác.

Candidate và beta cùng chỉ revision 418 cho thấy một bản đóng gói có thể được phát hành trên nhiều channel. Điều đó không tạo hai revision mới và không làm hai tên channel trở thành một tên.

### T2: Publisher thay ánh xạ channel

Publisher đã mở rộng nơi phát hành revision 418 vào stable. Vì artifact không được build/upload lại, không cần revision mới chỉ cho thao tác phát hành này.

A chưa refresh nên còn 412 là trạng thái có thể hiểu được. Tracking thể hiện đường theo dõi, không phải xác nhận máy đã áp dụng mọi thay đổi mới nhất của đường đó.

### T3: Cùng bản hiện tại, khác đường tương lai

A và B cùng revision 418, version 6.0.4. A vẫn theo stable; B vẫn theo candidate.

Nếu candidate nhận bản kế tiếp mà stable chưa nhận, hai đường có thể lại đưa hai máy tới những revision khác nhau. Chỉ so Rev ở T3 sẽ bỏ mất khác biệt chính sách ấy.

### T4: Đổi Tracking không cần tạo khác biệt artifact

B đã có 418; 6.0/stable cũng cung cấp 418 ở thời điểm này. Switch làm thay đổi đường theo dõi, không thực hiện refresh.

Không cần giả định có một bản “418-stable” khác với “418-candidate”. Revision là 418 của cùng snap trong ca đã cho.

Sau thao tác vẫn đọc lại Tracking và Rev để ghi nhận kết quả, thay vì suy từ thông báo lệnh.

### T5: Candidate không còn là đường B đang theo

B đã chuyển về 6.0/stable, nên chỉ việc publisher đặt 426 ở candidate không làm bản ấy thành mục tiêu theo dõi của B.

Cần đọc lại Store và trạng thái tại thời điểm cập nhật thực tế; không ngoại suy các mốc giả định sang tình huống ngoài ca.

### Chuyển 7.0/stable là đổi track

Giữ chữ stable không giữ nguyên dòng phát hành. Đề xuất này đổi từ 6.0 sang 7.0, cần đánh giá tương thích, migration và hỗ trợ.

Để báo lỗi sau T3, ghi ít nhất tên/snap-id, publisher, kiến trúc, version 6.0.4, revision 418, Tracking 6.0/stable, thời điểm và bước tái hiện. Nếu lỗi liên quan dữ liệu đã thay đổi, thêm bối cảnh cập nhật/cấu hình phù hợp.

## 15. Những lỗi hiểu thường gặp và cách sửa cách đọc

| Nhận định | Vấn đề | Cách đọc phù hợp hơn |
|---|---|---|
| “Stable là một version cố định” | Nhầm đường phát hành với artifact | Đọc Version/Rev hiện tại và channel đang theo |
| “Latest luôn là revision lớn nhất” | Hiểu tên track thành phép chọn số | Xem publisher đang phát hành gì trong latest/risk |
| “Hai máy cùng Rev nên đã cùng chính sách” | Bỏ Tracking | So cả bản hiện tại và đường theo dõi |
| “Hai máy cùng channel phải có cùng Rev ngay” | Bỏ thời điểm và điều kiện refresh | Xem kiến trúc, lịch cập nhật và trạng thái từng máy |
| “Đổi stable sang candidate chỉ đổi tên” | Bỏ tác động cập nhật tương lai | Xác định risk mới và bản sẽ nhận |
| “6.0/stable sang 7.0/stable không đáng kể” | Bỏ thay đổi track | Đánh giá đường chuyển dòng và tương thích |
| “Version giống nhau là cùng bản snap” | Bỏ revision/build | Ghi đủ Version và Rev |
| “Rev lớn hơn là phiên bản upstream mới hơn” | Nhầm thứ tự upload với version sản phẩm | Đọc nhãn version, release notes và channel |
| “Disabled là một risk” | Nhầm trạng thái cục bộ với risk | Đọc Notes riêng, không đưa vào tên channel |
| “Revert đã đưa máy về channel cũ” | Nhầm bản được kích hoạt với Tracking | Đọc lại hai trường độc lập |

### Ca ngắn A: Cùng Version, khác Rev

Hai máy đều hiển thị version 6.0.3. Máy A có revision 412, B có revision 416.

**Câu hỏi:** Có thể báo “hai máy chạy chính xác cùng bản đóng gói” không?

**Tự đối chiếu:** Không. Publisher có thể giữ nhãn version khi build lại. Cần so bản snap bằng revision gắn với đúng snap/kiến trúc; nếu cần xác nhận nội dung chính xác hơn, dùng metadata/artifact thích hợp, không chỉ chuỗi Version.

### Ca ngắn B: Rev cao nhưng Version thấp hơn

Store có revision 500 mang version 6.0.2 và revision 418 mang version 6.0.4. Đây là những upload hợp lệ của publisher trong ví dụ; channel của máy đang trỏ 418.

**Câu hỏi:** Có nên yêu cầu 500 chỉ vì số cao hơn không?

**Tự đối chiếu:** Không. Số revision phân biệt upload, không áp đặt thứ tự version ứng dụng hoặc chính sách channel. Cần biết vì sao bản được phát hành và có phù hợp mục tiêu không.

### Ca ngắn C: Branch có tên hấp dẫn

Publisher gửi branch 6.0/stable/fix-login cho nhóm thử lỗi. Người học muốn giữ branch này làm dòng cập nhật dài hạn.

**Câu hỏi:** Tên branch có bảo đảm hỗ trợ lâu dài không?

**Tự đối chiếu:** Không. Đây là nhánh ngắn hạn theo cơ chế branch. Ghi revision đã thử, kết quả và kế hoạch trở lại đường được hỗ trợ; không coi nó là một track LTS mới.

### Ca ngắn D: Switch thành công, Rev chưa đổi

Máy từ 6.0/stable chuyển Tracking sang 6.0/candidate bằng switch. Đọc ngay sau thấy Rev vẫn 412.

**Câu hỏi:** Có đủ bằng chứng switch thất bại không?

**Tự đối chiếu:** Chưa. Switch không yêu cầu refresh bằng chính thao tác đó. Xác minh Tracking mới; nếu cần thực sự thay bản, đó là quyết định refresh riêng có tác động thật.

### Ca ngắn E: Revert xong, Tracking còn candidate

Máy revert về revision từng dùng ở stable nhưng Tracking vẫn là 6.0/candidate.

**Câu hỏi:** Hai trường có mâu thuẫn không?

**Tự đối chiếu:** Không. Revert không tự đổi đường theo dõi. Cần quyết định riêng liệu có giữ candidate cho tương lai và đánh giá dữ liệu sau revert.

### Ca ngắn F: Cùng stable, khác track

A theo 6.0/stable, B theo 7.0/stable. Nhóm chỉ ghi trong biên bản “cả hai đều stable”.

**Câu hỏi:** Biên bản thiếu gì?

**Tự đối chiếu:** Thiếu track và các bản thực tế. Cần ghi đầy đủ channel, Version/Rev và lý do vận hành từng dòng; chỉ risk không mô tả đủ chính sách.

## 16. Ghi nhận trước và sau một thay đổi được phép

Khi một công việc khác thật sự yêu cầu chuyển channel, biên bản nên phân biệt ý định với kết quả.

```text
Snap/instance và publisher:
Kiến trúc và phiên bản snapd:
Thời điểm trước thay đổi:
Tracking trước:
Version/Rev trước:
Channel đích: track / risk / branch nếu có
Version/Rev Store đang cung cấp cho đích:
Mục tiêu và giới hạn tương thích/dữ liệu:
Thao tác đã được thực hiện:
Kết quả giao dịch:
Tracking sau:
Version/Rev sau:
Kiểm tra chức năng và phần cần theo dõi:
```

Không chép token đăng nhập Store hoặc dữ liệu người dùng vào bản ghi. Không dùng biên bản để suy một revision cũ chắc chắn còn tải được về sau.

Bản ghi “đã chuyển sang stable” chỉ đủ nếu không có nhập nhằng về track. Khi nhiều track tồn tại, ghi channel đầy đủ để người khác hiểu được đường cập nhật.

## 17. Câu hỏi tự kiểm tra

1. Trong 6.0/stable/fix-login, đâu là channel, track, risk và branch?
2. Vì sao revision 412 không phải phần thứ tư của channel?
3. Vì sao cùng version có thể có hai revision khác nhau?
4. Vì sao cùng revision có thể xuất hiện ở candidate và stable?
5. Chuyển từ 6.0/stable sang 7.0/stable thay đổi trục nào?
6. Chuyển từ 6.0/stable sang 6.0/beta thay đổi trục nào?
7. Vì sao snap switch không phải phép mô phỏng?
8. Vì sao không thể suy Tracking chỉ từ revision đang chạy?
9. Vì sao một dòng disabled trong snap list --all không cho biết risk lịch sử của bản đó?
10. Những dữ kiện nào cần có để tái hiện lỗi sau khi channel đã được publisher cập nhật?

Khi đọc Snap, giữ hai câu riêng trong đầu: **“máy theo đường nào?”** và **“máy đang có bản nào?”**. Track và risk giúp mô tả đường phát hành; revision cùng version giúp mô tả bản cụ thể. Một quyết định chuyển đường hoặc thay bản chỉ rõ ràng khi ghi đủ cả hai.
