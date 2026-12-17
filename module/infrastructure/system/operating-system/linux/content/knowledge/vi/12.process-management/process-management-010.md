# Duy trì phiên làm việc từ xa bằng tmux hoặc screen

Khi quản trị một máy Ubuntu qua SSH, đường truyền có thể gián đoạn trong lúc bạn đang đọc log, biên dịch hoặc chạy một tác vụ dài. Nếu chương trình gắn trực tiếp với terminal của kết nối đó, việc mất kết nối có thể làm gián đoạn công việc hoặc khiến bạn mất khả năng tương tác với nó.

`tmux` và GNU Screen tạo những terminal do một chương trình trên máy từ xa quản lý. Bạn có thể rời phần hiển thị rồi kết nối lại vào các terminal đó. Điều cần hiểu là chương trình chạy ở máy nào, phiên nào còn tồn tại và cách xác nhận kết quả công việc sau khi quay lại.

Bài học dùng Ubuntu và Bash. Tên máy, tài khoản và tên phiên trong ví dụ là minh họa. Phần thực hành chỉ chạy một bộ đếm hữu hạn, không dùng nâng cấp hệ thống hoặc thay đổi dịch vụ làm phép thử mất kết nối.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kết nối SSH, client của multiplexer và các chương trình trong phiên.
- Tạo phiên có tên bằng `tmux` hoặc `screen`.
- Detach đúng cách và attach lại sau khi kết nối SSH mới được thiết lập.
- Sử dụng những thao tác cơ bản với window và pane hoặc region.
- Tránh nhầm detach với ngắt tác vụ hoặc thoát shell.
- Xác minh mình quay lại đúng máy, tài khoản và phiên.
- Kiểm tra tiến trình, tiến độ và kết quả thay vì chỉ dựa vào việc còn một cửa sổ.
- Nhận ra giới hạn liên quan reboot, chính sách logout và tài nguyên phụ thuộc SSH.

## 1. Terminal multiplexer nằm ở đâu?

**Terminal multiplexer** là chương trình quản lý nhiều terminal ảo trong một môi trường làm việc. Bạn có thể truy cập những terminal đó từ một terminal hiển thị.

Mô hình điển hình:

```text
Máy cá nhân
  terminal
     |
     | kết nối SSH
     v
Máy Ubuntu từ xa
  client hiển thị của tmux hoặc screen
     |
     v
  phần quản lý phiên vẫn chạy trên máy từ xa
     |
     +--- shell A --- tác vụ dài
     |
     +--- shell B --- xem trạng thái
```

Khi đường truyền SSH bị mất, phần hiển thị có thể biến mất nhưng các terminal và chương trình được multiplexer quản lý vẫn có thể tiếp tục trên máy từ xa.

Điều này chỉ có ý nghĩa nếu multiplexer và tác vụ được khởi chạy đúng nơi.

### Chạy tmux trên máy cá nhân khác chạy tmux trên máy chủ

Giả sử bạn làm:

```text
Máy cá nhân: mở tmux
      |
      +--- một pane chạy ssh đến máy chủ
                             |
                             +--- tác vụ không nằm trong tmux của máy chủ
```

Phiên tmux ở máy cá nhân có thể giúp bạn tổ chức các kết nối. Nó không tự biến terminal phía máy chủ thành một phiên tmux sống độc lập với kết nối SSH.

Với mục tiêu duy trì tác vụ trên máy chủ:

1. Kết nối SSH đến đúng máy.
2. Khởi chạy hoặc attach multiplexer **trên máy đó**.
3. Chạy tác vụ bên trong terminal do multiplexer trên máy đó quản lý.

Đây cũng là lý do phải kiểm tra hostname khi có nhiều tầng SSH.

### Những thành phần không phải cùng một thứ

| Thành phần | Vai trò |
|---|---|
| SSH connection | Kênh truy cập có xác thực giữa hai máy |
| Client tmux hoặc phần hiển thị screen | Nối terminal đang nhìn thấy với phiên được quản lý |
| Phiên multiplexer | Nhóm môi trường terminal còn tồn tại trên máy đích |
| Shell trong pane hoặc window | Nơi chạy lệnh và giữ trạng thái shell tương ứng |
| Tác vụ | Chương trình thực hiện công việc cần theo dõi |

Giữ được phiên terminal không đồng nghĩa giữ được mọi kết nối mà tác vụ sử dụng, và cũng không đồng nghĩa tác vụ đã thành công.

## 2. Chuẩn bị trước khi có công việc dài

### Xác nhận máy và tài khoản

Sau khi SSH vào máy đích:

```bash
hostname
id -un
pwd
```

Đối chiếu kết quả với máy, tài khoản và thư mục công việc dự kiến. Nếu bạn vào qua bastion hoặc tiếp tục SSH sang máy khác, thực hiện kiểm tra ở đúng tầng cuối cần chạy tác vụ.

Ví dụ lệnh kết nối từ máy cá nhân:

```bash
ssh learner@server.example
```

Thay tài khoản và hostname bằng đích bạn thực sự được phép truy cập. `server.example` chỉ là tên minh họa, không phải một máy để thực hành thật.

### Kiểm tra công cụ có sẵn

```bash
command -v tmux
command -v screen
```

Với công cụ đã có, xem phiên bản và tài liệu tại máy:

```bash
tmux -V
screen -v
```

Chỉ cần chọn một công cụ để thực hiện quy trình duy trì phiên. Nếu máy Ubuntu thực hành của bạn chưa có và bạn có quyền cài gói, có thể cài lựa chọn mong muốn, chẳng hạn:

```bash
sudo apt update
sudo apt install tmux
```

Hoặc chọn gói `screen` thay cho `tmux`. Những bước cài gói không phải điều kiện bắt buộc trên một máy dùng chung đã có công cụ và quy trình vận hành riêng.

Bài dùng các phím mặc định. Cấu hình của người dùng hoặc hệ thống có thể đổi prefix và key binding; hãy xem trợ giúp của phiên đang chạy khi phím không có tác dụng như mô tả.

### Tạo phiên trước, chạy tác vụ sau

Multiplexer không tự nhận một tác vụ đã được chạy bên ngoài vào trong chỉ vì bạn mở nó sau đó.

Nếu công việc đang chạy ở terminal SSH thông thường, trước hết xác định trạng thái và cách quản lý của công việc ấy. Không ngắt rồi chạy lại máy móc, đặc biệt với thao tác ghi dữ liệu hoặc cài gói.

Đối với lần chạy mới, tạo hoặc attach đúng phiên trước khi nhập lệnh thực hiện công việc.

## 3. Mô hình tmux: server, session, window và pane

`tmux` dùng một server trên máy đang chạy nó để quản lý các terminal. Client kết nối đến server để hiển thị và nhận bàn phím.

Những khái niệm cần nhớ:

| Khái niệm | Cách hiểu |
|---|---|
| Server | Tiến trình quản lý trạng thái tmux và các terminal |
| Client | Kết nối hiển thị từ terminal của bạn vào server |
| Session | Một tập window có tên |
| Window | Một không gian hiển thị có thể chứa nhiều pane |
| Pane | Một terminal riêng chạy shell hoặc chương trình |

Mô hình thông dụng:

```text
tmux server
   |
   +--- session: maintenance
   |       |
   |       +--- window: task
   |       |       +--- pane: shell chạy tác vụ
   |       |
   |       +--- window: observe
   |               +--- pane: đọc trạng thái
   |
   +--- session: notes
           +--- window: shell
```

Ở cách dùng cơ bản, mỗi window thường được sử dụng trong một session. tmux còn hỗ trợ liên kết window giữa các session; khi dùng các tính năng đó cần hiểu phạm vi trước khi đóng một session.

Tài liệu dự án giải thích kiến trúc và cách tổ chức các terminal trong [tmux Getting Started](https://github.com/tmux/tmux/wiki/Getting-Started).

### Tạo session có tên

Trên máy Ubuntu từ xa:

```bash
tmux new-session -s maintenance
```

Tên rõ nghĩa giúp bạn tìm đúng công việc sau khi kết nối lại. Có thể dùng tên như `maintenance`, `build-check` hoặc `incident-notes`; chọn tên chưa tồn tại trong server đang dùng.

Sau khi tạo, terminal thường chuyển vào giao diện tmux, có status line ở phía dưới. Shell bạn đang thấy nằm trong một pane của phiên vừa tạo.

Nếu tên đã tồn tại, xem danh sách và xác định đó là phiên nào. Không xóa phiên cũ để giải quyết lỗi trùng tên khi chưa biết bên trong đang chạy gì.

### Prefix: nhấn một tổ hợp, thả ra, rồi nhấn phím lệnh

Prefix mặc định của tmux là `Ctrl+b`. Ký hiệu:

```text
Ctrl+b, d
```

có nghĩa:

1. Giữ Ctrl và nhấn b.
2. Thả cả hai phím.
3. Nhấn d.

Đó không phải yêu cầu giữ Ctrl trong suốt lúc nhấn d.

Những phím được nhập bình thường vẫn đi vào chương trình trong pane đang hoạt động. Prefix giúp tmux nhận ra bạn đang gửi lệnh điều khiển giao diện.

### Detach: rời phần hiển thị

Nhấn:

```text
Ctrl+b, d
```

Bạn trở lại shell nằm ngoài client tmux hiện tại. Phiên và các chương trình bên trong vẫn còn nếu không có sự kiện khác làm chúng kết thúc.

Có thể quan sát từ shell ngoài:

```bash
tmux list-sessions
```

Danh sách hỗ trợ xác nhận session tồn tại. Số client đang attach là thông tin về kết nối hiển thị, không phải số tác vụ còn chạy.

### Attach vào một session đã biết

```bash
tmux attach-session -t '=maintenance'
```

Cú pháp đích bắt đầu bằng `=` ở đây yêu cầu tên session khớp chính xác. Nó giúp tránh vô tình chọn theo một phần tên khi có nhiều phiên gần giống nhau.

Nếu không thấy session, kiểm tra lại máy, tài khoản và server/socket được dùng trước khi tạo một phiên khác.

Chu trình cơ bản:

```text
Tạo session
    |
Chạy tác vụ trong pane
    |
Detach hoặc mất phần hiển thị SSH
    |
Đăng nhập lại đúng máy, đúng tài khoản
    |
Liệt kê session
    |
Attach đúng tên
    |
Kiểm tra tiến độ và kết quả
```

Cơ chế detach/attach cùng cú pháp lệnh được trình bày trong [tmux(1)](https://man7.org/linux/man-pages/man1/tmux.1.html).

## 4. Phân biệt detach, ngắt chương trình và thoát shell

Những thao tác trông gần nhau có tác động khác nhau:

| Thao tác trong terminal | Ý nghĩa thường gặp |
|---|---|
| `Ctrl+b, d` trong tmux | Detach client |
| `Ctrl+a, d` trong screen | Detach phần hiển thị screen |
| `Ctrl+c` | Gửi yêu cầu ngắt đến foreground job theo cơ chế terminal |
| `Ctrl+z` | Dừng tạm foreground job bằng cơ chế job control khi được hỗ trợ |
| `exit` tại prompt shell | Thoát shell hiện tại |
| `Ctrl+d` tại một prompt rỗng | Báo EOF; có thể khiến shell thoát |
| Đóng pane/window | Có thể kết thúc terminal và chương trình liên quan |

Để giữ một tác vụ dài, dùng thao tác detach của công cụ đang chạy. `Ctrl+c` không phải “detach nhanh”: nó có thể hủy công việc bạn đang muốn giữ.

### Tác vụ xong nhưng session còn

Bạn chạy một chương trình ở shell trong tmux. Chương trình kết thúc, prompt quay lại, nhưng shell vẫn sống. Session vẫn có thể tồn tại bình thường.

Vì vậy:

```text
Session tồn tại
    không đủ để kết luận
Tác vụ đang chạy hoặc đã thành công
```

### Session biến mất không chỉ có một nguyên nhân

Nếu chương trình cuối cùng của pane cuối cùng kết thúc, cấu hình mặc định thường làm các thành phần trống tương ứng biến mất và server có thể kết thúc khi không còn session.

Nhưng phiên cũng có thể mất do reboot, server bị kết thúc hoặc chính sách quản lý tiến trình. Phải dựa trên bằng chứng để phân biệt, không suy ngay rằng đường truyền đã làm mất dữ liệu.

### Dừng phiên có chủ đích

Khi đã hoàn tất công việc:

1. Kiểm tra tác vụ đã kết thúc hoặc được dừng theo cách ứng dụng hỗ trợ.
2. Ghi nhận kết quả cần giữ.
3. Thoát những shell không còn dùng.
4. Kiểm tra danh sách session nếu cần.

Các lệnh có phạm vi lớn hơn cần được nhận diện:

| Lệnh hoặc thao tác | Phạm vi cần hiểu |
|---|---|
| `exit` tại shell rảnh | Shell/pane hiện tại theo vòng đời của nó |
| `kill-pane` | Pane được chọn |
| `kill-window` | Window được chọn |
| `kill-session` | Session được chọn và các thành phần liên quan theo liên kết của chúng |
| `kill-server` | Toàn bộ server tmux, có thể chứa nhiều session |

Không dùng thao tác kết thúc toàn server như một cách rời phần hiển thị.

## 5. Tổ chức công việc bằng window và pane trong tmux

Một session có thể chứa window chạy tác vụ, window xem log và window dành cho ghi chú hoặc kiểm tra. Chuyển window không dừng chương trình ở window khác.

Bảng phím mặc định:

| Phím | Tác dụng |
|---|---|
| `Ctrl+b, c` | Tạo window mới |
| `Ctrl+b, n` | Sang window tiếp theo |
| `Ctrl+b, p` | Sang window trước |
| `Ctrl+b, w` | Mở danh sách window để chọn |
| `Ctrl+b, ,` | Đổi tên window hiện tại |
| `Ctrl+b, %` | Chia pane thành hai phần trái và phải |
| `Ctrl+b, "` | Chia pane thành hai phần trên và dưới |
| `Ctrl+b, o` | Chuyển pane đang nhận thao tác |
| `Ctrl+b, z` | Bật hoặc tắt phóng lớn pane hiện tại |
| `Ctrl+b, ?` | Xem trợ giúp key binding |

Dấu phẩy trong dòng đổi tên là phím lệnh thật; dấu phẩy trong ký hiệu “Ctrl+b, c” chỉ ngăn hai bước gõ. Hãy đọc theo cột tác dụng để tránh nhầm.

### Active pane quyết định nơi bàn phím được gửi

Trước khi chạy một lệnh có tác động:

- Xem pane nào đang active.
- Kiểm tra prompt, hostname và thư mục ở pane đó.
- Đọc lệnh trước khi Enter.
- Xác nhận đó không phải một terminal đang hiển thị prompt của chương trình khác.

Một bố cục nhiều pane không tự cấp thêm sự an toàn. Nó chỉ giúp tổ chức thông tin; gửi lệnh vào sai pane vẫn có thể tác động sai công việc.

### Xem lại đầu ra

Nhấn:

```text
Ctrl+b, [
```

để vào copy mode. Trong cấu hình mặc định, dùng các phím điều hướng phù hợp với chế độ đang chọn; nhấn `q` để rời copy mode.

Các phím copy có thể theo kiểu emacs hoặc vi tùy cấu hình. Trợ giúp và manual tại máy là nguồn đối chiếu khi phím cuộn không như bạn dự kiến.

Việc đang xem lịch sử đầu ra không có nghĩa tác vụ đã dừng. Bạn có thể đang nhìn một vị trí cũ trong buffer, trong khi chương trình tiếp tục chạy.

### Scrollback không phải nhật ký bền vững

Bộ đệm đầu ra có giới hạn. Nó có thể không chứa toàn bộ công việc dài và mất cùng trạng thái tmux khi server hoặc máy kết thúc.

Với công việc cần đối chiếu sau này, ghi log theo cơ chế ứng dụng hoặc một phương án lưu phù hợp. Không dựa vào khả năng cuộn lên như một bảo đảm giữ mọi bằng chứng.

## 6. Quay lại sau khi mất kết nối SSH

Khi mạng trở lại, kết nối SSH mới không tự tìm và hiển thị đúng phiên cũ cho bạn.

Trình tự nên thực hiện:

1. Đăng nhập lại đúng máy.
2. Xác nhận tài khoản.
3. Liệt kê các phiên.
4. Chọn đúng tên.
5. Kiểm tra tác vụ trước khi nhập thêm lệnh.

Ví dụ trên máy từ xa:

```bash
hostname
id -un
tmux list-sessions
tmux attach-session -t '=maintenance'
```

Nếu session xuất hiện, đó là bằng chứng phần quản lý phiên còn thấy đối tượng ấy. Khi attach, tiếp tục xem tiến trình, đầu ra và kết quả cần thiết.

### Đừng chạy lại tác vụ chỉ vì terminal mới đang trống

Một shell SSH mới thường có prompt mới, không phải prompt bên trong pane cũ. Nếu nhập lại lệnh ở đó, bạn có thể tạo thêm một lần chạy trong khi công việc cũ vẫn đang làm.

Điều này đặc biệt đáng chú ý với:

- Import hoặc xử lý dữ liệu.
- Sao chép có tác động lên cùng đích.
- Công cụ quản lý gói.
- Tác vụ có khóa hoặc cập nhật trạng thái hệ thống ngoài.
- Công việc có thể gửi yêu cầu trùng lặp.

Trước khi chạy lại, phải biết lần cũ đã kết thúc, thất bại hay còn chạy. Session và log là nguồn thông tin để xác định điều đó.

### “Attached” không nhất thiết ngăn attach trong tmux

Một session tmux có thể có nhiều client cùng attach. Nếu client cũ chưa được phát hiện mất kết nối, việc bạn thấy trạng thái attached chưa chứng minh có người khác đang nhập lệnh.

Tuy vậy, cũng không nên mặc định đó luôn là một client chết. Hãy xác định các kết nối đang dùng khi phiên có thể được chia sẻ.

Có thể liệt kê client của session đã biết:

```bash
tmux list-clients -t '=maintenance'
```

Attach thông thường không nhất thiết lấy quyền hiển thị khỏi client khác. Lựa chọn `-d` của `attach-session` có thể detach những client khác liên quan; chỉ dùng khi đó là điều bạn thực sự định làm.

Ví dụ khi đã xác nhận cần chuyển một phiên của chính mình khỏi terminal cũ:

```bash
tmux attach-session -d -t '=maintenance'
```

Đây là thay đổi đối với client đang attach, không phải yêu cầu dừng tác vụ. Nó vẫn có thể làm gián đoạn màn hình làm việc của một người khác nếu chọn sai phạm vi.

### Nhiều server/socket khác nhau

Các ví dụ cơ bản dùng server tmux mặc định của người dùng. tmux còn hỗ trợ server được chọn bằng tên socket hoặc đường dẫn socket.

Nếu ban đầu dùng một socket có tên riêng, các lệnh tìm và attach sau đó phải trỏ đến cùng nơi. Ví dụ, chỉ trong trường hợp server đã được tạo với tên socket `project`:

```bash
tmux -L project list-sessions
tmux -L project attach-session -t '=maintenance'
```

Phiên trong server có socket riêng sẽ không tự xuất hiện trong danh sách của server mặc định.

Không giải quyết lỗi “không tìm thấy phiên” bằng cách xóa socket hoặc nới quyền truy cập cho mọi người. Trước tiên xác nhận host, user, tên server và trạng thái tiến trình.

## 7. Dùng GNU Screen cho cùng mục tiêu

GNU Screen cũng duy trì những terminal có thể detach rồi attach lại. Bạn có thể chọn nó khi môi trường đã dùng screen hoặc khi đây là công cụ sẵn có.

Quy trình tối thiểu trên máy từ xa:

```bash
screen -S maintenance
```

Lệnh tạo một phiên có tên dễ nhận biết. Bạn sẽ vào shell bên trong screen; một số cài đặt có thể hiển thị màn hình giới thiệu trước.

### Prefix của screen khác tmux

Prefix mặc định là `Ctrl+a`. Nhấn và thả `Ctrl+a`, sau đó nhấn phím lệnh.

Các thao tác cơ bản:

| Phím | Tác dụng mặc định |
|---|---|
| `Ctrl+a, d` | Detach |
| `Ctrl+a, c` | Tạo window mới |
| `Ctrl+a, n` | Sang window tiếp theo |
| `Ctrl+a, p` | Sang window trước |
| `Ctrl+a, w` | Hiển thị danh sách window |
| `Ctrl+a, "` | Mở danh sách window để chọn |
| `Ctrl+a, A` | Đổi tên window; A viết hoa |
| `Ctrl+a, [` | Vào chế độ xem lịch sử/copy |
| `Ctrl+a, ?` | Xem trợ giúp |

Khi đang dùng screen, `Ctrl+b, d` không phải thao tác detach mặc định. Phải biết công cụ nào đang nhận prefix.

### Liệt kê và quay lại

Từ shell bên ngoài screen:

```bash
screen -ls
```

Ví dụ giả định:

```text
There is a screen on:
    24680.maintenance    (Detached)
```

Chuỗi định danh đầy đủ giúp phân biệt các phiên. Trong trường hợp tên `maintenance` chỉ khớp một phiên, có thể quay lại bằng:

```bash
screen -r maintenance
```

Nếu có nhiều kết quả phù hợp, chọn chuỗi định danh cụ thể do `screen -ls` cung cấp, không chọn ngẫu nhiên phiên đầu tiên.

Đừng chép số 24680 từ ví dụ vào máy thật; đó chỉ là dữ liệu minh họa.

### Phiên screen vẫn được đánh dấu Attached

`screen -r` thường dùng để nối lại một phiên đã detached. Nếu phiên còn attached, cần xác định terminal đang giữ nó.

Khi đã xác minh đó là phiên của mình cần chuyển khỏi terminal cũ, có thể dùng:

```bash
screen -d -r maintenance
```

Lệnh này detach phía đang giữ rồi reattach ở terminal hiện tại. Nó khác việc chỉ xem danh sách; phải chọn đúng phiên và hiểu ảnh hưởng đến người đang sử dụng.

Các lựa chọn có chữ hoa như `-D` còn có hành vi khác. Không thay đổi chữ hoa/chữ thường theo phỏng đoán.

### Window và region trong screen

Screen có thể chia phần hiển thị thành những **region**. Region và window là hai khái niệm khác nhau.

Ví dụ các phím mặc định:

1. `Ctrl+a, S` chia vùng hiển thị thành phần trên và dưới.
2. `Ctrl+a, Tab` chuyển vùng nhận thao tác.
3. `Ctrl+a, c` tạo window mới để hiển thị ở vùng đang chọn, hoặc dùng thao tác chọn một window đã có.

Một region trống sau khi chia không tự có nghĩa một shell mới đã được tạo. Việc gỡ một region hiển thị cũng không đồng nghĩa đã kết thúc window mà trước đó nó hiển thị.

Bố cục region sau detach/attach còn liên quan tính năng layout và cấu hình. Mục tiêu đầu tiên của bài là duy trì chương trình và quay lại đúng window; không coi mọi bố cục sẽ tự được khôi phục giống hệt.

### Thoát screen khi xong

Ở một shell rảnh bên trong screen, `exit` kết thúc shell đó. Khi chương trình cuối cùng trong window cuối cùng kết thúc, phiên screen thông thường cũng kết thúc.

Các phím kết thúc window hoặc toàn screen có tác động rộng hơn detach. Kiểm tra công việc trước khi dùng chúng.

Cú pháp tùy chọn, trạng thái attached/detached và các phím mặc định có trong [screen(1)](https://man7.org/linux/man-pages/man1/screen.1.html).

### Bảng đối chiếu nhanh

| Việc cần làm | tmux | screen |
|---|---|---|
| Tạo phiên có tên | `tmux new-session -s maintenance` | `screen -S maintenance` |
| Liệt kê | `tmux list-sessions` | `screen -ls` |
| Attach phiên đã biết | `tmux attach-session -t '=maintenance'` | `screen -r maintenance` nếu khớp rõ |
| Detach mặc định | `Ctrl+b, d` | `Ctrl+a, d` |
| Window mới | `Ctrl+b, c` | `Ctrl+a, c` |
| Trợ giúp phím | `Ctrl+b, ?` | `Ctrl+a, ?` |

Bảng đối chiếu mục đích, không khẳng định mọi mô hình pane/region, tùy chọn hoặc hành vi đều giống nhau.

## 8. Phiên tồn tại có những giới hạn nào?

### Không giữ được trạng thái bộ nhớ qua reboot theo cách thông thường

Nếu máy chủ reboot, các tiến trình multiplexer, shell và tác vụ của lần chạy cũ kết thúc theo vòng đời hệ thống. Một session ở RAM không tự sống lại nguyên vẹn sau boot.

Một số công cụ bổ sung có thể giúp dựng lại bố cục hoặc mở lại chương trình. Điều đó không tự khôi phục bộ nhớ đang xử lý của tác vụ, giao dịch chưa hoàn tất hoặc các kết nối trước reboot.

Vì vậy, công việc cần phục hồi sau sự cố phải có cơ chế lưu trạng thái hoặc chạy lại phù hợp của chính ứng dụng.

### Chính sách logout có thể kết thúc tiến trình

Trên hệ thống dùng systemd-logind, cấu hình như `KillUserProcesses=` và phạm vi session có thể ảnh hưởng tiến trình khi người dùng logout. Nếu các tiến trình còn nằm trong session scope bị kết thúc, multiplexer không tự miễn trừ khỏi chính sách đó.

Tài liệu systemd nêu rõ tác động của chính sách này đối với tmux và screen. Giá trị thực tế còn phụ thuộc cấu hình hệ thống; không suy trực tiếp từ mặc định của tài liệu upstream thành cấu hình mọi máy Ubuntu. [logind.conf](https://www.freedesktop.org/software/systemd/man/latest/logind.conf.html)

Nếu một phiên biến mất ngay khi logout:

1. Xác nhận đúng máy, tài khoản và server/socket.
2. Kiểm tra thời điểm phiên mất so với logout hoặc reboot.
3. Xem cấu hình và log liên quan trong phạm vi được phép.
4. Thống nhất cách chạy phù hợp với chính sách máy.

Không tự tắt một chính sách toàn máy chỉ để sửa một bài thực hành. Với công việc cần vòng đời độc lập đăng nhập, cần cơ chế quản lý tiến trình được môi trường đó hỗ trợ.

### Phụ thuộc của tác vụ vẫn có thể mất

Dù terminal trong tmux còn, tác vụ có thể phụ thuộc:

- SSH tunnel của kết nối cũ.
- Agent forwarding.
- Một mount hoặc tài nguyên mạng.
- Kết nối cơ sở dữ liệu.
- Phiên xác thực hoặc token có thời hạn.
- Dịch vụ bên ngoài đang bảo trì.

Ví dụ, một chương trình trong tmux dùng cổng do SSH tunnel cũ cung cấp. Mất SSH có thể làm tunnel mất; chương trình có thể báo lỗi kết nối dù tmux vẫn hoạt động.

Multiplexer giữ môi trường terminal, không bảo đảm mọi tài nguyên bên ngoài còn sẵn sàng.

### Biến môi trường của shell cũ không tự được làm mới toàn bộ

Khi attach từ một SSH connection mới, shell đang tồn tại trong pane vẫn là tiến trình cũ với trạng thái của nó. Không coi mọi biến môi trường hoặc thông tin agent của kết nối mới đã tự thay đúng trong shell cũ.

Nếu có lỗi xác thực sau reconnect, xem phụ thuộc cụ thể. Không chép khóa hoặc token vào đầu ra terminal để thử sửa một cách thiếu căn cứ.

### Công việc có thể đang chờ nhập liệu

Một terminal còn sống có thể đang hiện:

- Prompt xác nhận.
- Lời nhắc mật khẩu.
- Lỗi yêu cầu người vận hành chọn cách xử lý.
- Một shell đã trở về prompt sau thất bại.

Detached không có nghĩa công việc sẽ tự vượt qua các bước cần tương tác. Cần có kế hoạch theo dõi hoặc cách chạy không tương tác phù hợp trước một đợt công việc thật.

## 9. Theo dõi tiến độ, kết quả và bằng chứng

### Ba mức xác nhận khác nhau

| Điều đã xác nhận | Chưa được suy rộng thành |
|---|---|
| Có session trong danh sách | Tác vụ vẫn đang chạy |
| Thấy tiến trình trong pane | Tác vụ có tiến độ hoặc đang khỏe |
| Có dòng “đã bắt đầu” | Công việc đã hoàn tất |
| Có prompt trở lại | Công việc thành công |
| Có log kết thúc và mã trả về phù hợp | Mọi hậu quả dữ liệu bên ngoài đã đúng, nếu chưa kiểm tra chúng |

Với một công việc dài, trước khi detach nên biết:

- Tác vụ nằm trong session/window nào.
- Cách xem nó còn chạy hay đã kết thúc.
- Log nằm ở đâu.
- Cách xác nhận kết quả thành công.
- Nó có thể chờ nhập liệu không.
- Chạy lại có an toàn không.

### Lưu mã kết thúc ngay sau tác vụ khi cần

Trong Bash, `$?` phản ánh trạng thái của lệnh vừa thực hiện. Sau khi bạn chạy một lệnh khác, giá trị cũ có thể đã bị thay.

Ví dụ minh họa với một chương trình đã tồn tại và được phép chạy:

```bash
if ./task.sh; then
    task_status=0
else
    task_status=$?
fi

printf 'Trang thai task: %s\n' "$task_status"
```

`./task.sh` là vị trí minh họa cho tác vụ của bạn, không phải một tệp được bài học cung cấp. Ví dụ thể hiện cách giữ kết quả, không phải yêu cầu chạy một script chưa xác minh.

Với một pipeline như “tác vụ rồi tee”, mã cuối có thể phản ánh phần khác với tác vụ bạn quan tâm nếu không xử lý pipeline đúng. Không thêm pipeline chỉ để nhìn đầu ra đẹp hơn rồi coi mã 0 là bằng chứng chương trình chính thành công.

### Log cần phù hợp dữ liệu và thời gian lưu

Có thể dùng log ứng dụng, journal của dịch vụ hoặc một tệp đầu ra được tạo có chủ đích. Chọn đường dẫn và quyền phù hợp, tránh ghi đè kết quả cũ hoặc giữ bí mật không cần thiết.

Screen và tmux có các tính năng lưu/capture đầu ra, nhưng đầu ra terminal không thay thế mọi log ứng dụng. Chương trình giao diện toàn màn hình cũng có thể tạo dữ liệu điều khiển terminal khó đọc như log thông thường.

Khi công việc có ảnh hưởng dữ liệu, kết quả cuối cần được đối chiếu bằng điều kiện nghiệp vụ hoặc trạng thái hệ thống liên quan, không chỉ màu status line.

## 10. Thực hành tmux với một bộ đếm hữu hạn

Mục tiêu: thấy cùng một shell và cùng công việc tiếp tục sau detach rồi attach lại.

Bài này chỉ in thời gian và số bước. Không ghi tệp, không mở cổng và không cần quyền root.

Nếu thực hành qua SSH, chạy các lệnh tmux ở máy Ubuntu từ xa. Nếu thực hành trực tiếp trên Ubuntu, quy trình detach/attach vẫn có ý nghĩa; phần đăng nhập SSH lại là bước tùy điều kiện.

### Bước A: chọn đúng nơi và tên phiên chưa dùng

Ở shell ngoài multiplexer:

```bash
hostname
id -un
tmux list-sessions
```

Nếu chưa có server hoặc session, `list-sessions` có thể báo không kết nối được server. Điều đó có thể bình thường trước lần tạo đầu tiên.

Chọn tên `remote-lab` nếu chưa có. Nếu đã có tên này, xem đó là phiên gì và chọn một tên riêng chưa dùng cho bài; dùng tên mới nhất quán ở mọi bước, không xóa phiên sẵn có.

Tạo:

```bash
tmux new-session -s remote-lab
```

### Bước B: chạy bộ đếm ở foreground của pane

Trong shell vừa mở bên trong tmux:

```bash
printf 'shell_pid=%s\n' "$$"
date '+bat_dau=%Y-%m-%d %H:%M:%S'

for step in {1..30}; do
    printf '%s buoc=%s/30\n' "$(date +%T)" "$step"
    sleep 5
done

printf 'Da hoan tat bo dem\n'
```

Bash lần lượt in 30 bước, nghỉ khoảng 5 giây sau mỗi bước. Thời gian thực tế có thể dài hơn một chút do lập lịch và chi phí thực hiện lệnh.

Ghi lại PID shell đã in và một bước bạn vừa thấy. Khi vòng lặp đang chạy, shell chưa nhận các lệnh nhập như ở một prompt rảnh.

### Bước C: detach

Nhấn:

```text
Ctrl+b, d
```

Bạn trở lại shell ngoài tmux. Không dùng `Ctrl+c` cho thao tác này.

Từ shell ngoài:

```bash
tmux list-sessions
```

Có thể đọc thêm danh sách pane:

```bash
tmux list-panes -t '=remote-lab' \
  -F '#{session_name}:#{window_index}.#{pane_index} shell_pid=#{pane_pid} current=#{pane_current_command}'
```

`pane_pid` là PID chương trình đầu của pane, ở bài này là shell đã tạo. `pane_current_command` có thể thay đổi trong lúc foreground job thực hiện các lệnh; riêng trường đó không đủ chứng minh toàn bộ vòng lặp khỏe hay hoàn tất.

### Bước D: thử đường quay lại

Cách ngắn nhất là chờ một lúc rồi attach:

```bash
tmux attach-session -t '=remote-lab'
```

Nếu bạn thực hành SSH và muốn kiểm chứng quy trình đầy đủ, sau khi đã detach có thể thoát kết nối SSH hiện tại, đăng nhập lại cùng máy/tài khoản, liệt kê rồi attach đúng phiên.

Không cần ngắt mạng hoặc đóng mọi kênh quản trị để làm bài. Dùng một tác vụ nhỏ như bộ đếm này trước khi đặt công việc quan trọng vào quy trình.

Khi quay lại, quan sát một trong hai kết quả hợp lệ:

- Bộ đếm đã tiến thêm so với lúc rời đi và vẫn tiếp tục.
- Bộ đếm đã hoàn tất, có dòng kết thúc và prompt đã trở lại.

Không chạy lại vòng lặp để “khôi phục” chỉ vì nó đã hoàn tất trước khi bạn attach.

### Bước E: kiểm chứng cùng shell

Sau khi vòng lặp hoàn tất và prompt rảnh:

```bash
printf 'shell_pid_hien_tai=%s\n' "$$"
```

Đối chiếu với PID ban đầu. Trong quy trình bình thường của bài, bạn quay lại cùng shell trong pane chứ không khởi chạy shell mới để thay công việc cũ.

Kết luận cần dựa trên cả chuỗi bằng chứng: đúng host, user, session, shell và tiến độ hoặc kết quả bộ đếm.

### Bước F: kết thúc bài

Khi không còn tác vụ của bài đang chạy, nhập trong shell của phiên thực hành:

```bash
exit
```

Nếu chỉ có một shell/pane/window của bài và dùng vòng đời mặc định, phiên có thể kết thúc khi shell đó thoát. Sau khi trở về shell ngoài, xem danh sách nếu cần.

Nếu bạn đã tạo thêm các pane hoặc window cho bài, kiểm tra từng nơi trước khi đóng chúng. Không dùng một lệnh kết thúc toàn server để dọn vì server có thể chứa các session khác.

### Tự đối chiếu

Bạn hoàn thành thực hành khi giải thích được:

1. Bộ đếm chạy ở máy nào?
2. Thao tác nào chỉ rời phần hiển thị?
3. Vì sao bộ đếm có thể đã hoàn tất khi attach lại?
4. Vì sao danh sách session không đủ chứng minh bộ đếm đang chạy?
5. Vì sao PID shell giúp đối chiếu nhưng vẫn cần hostname và thời điểm?
6. Lúc nào `exit` kết thúc shell bên trong và lúc nào nó kết thúc shell SSH bên ngoài?

## 11. Nhánh thực hành tương đương bằng screen

Nếu chọn screen thay vì tmux, dùng phiên mới tên `screen-lab` chưa tồn tại:

```bash
screen -ls
screen -S screen-lab
```

Chạy cùng bộ đếm hữu hạn của phần trên trong shell screen. Ghi nhận PID shell và bước đã thấy.

Detach bằng:

```text
Ctrl+a, d
```

Từ shell ngoài:

```bash
screen -ls
screen -r screen-lab
```

Tên trên phải chọn rõ đúng phiên. Nếu chưa thể reattach do trạng thái Attached, xác định terminal đang giữ nó trước khi cân nhắc `-d -r`.

Sau khi trở lại, kiểm chứng tiến độ hoặc dấu hoàn tất, đối chiếu PID shell rồi thoát shell khi xong.

Screen thường tự detach khi mất terminal với cấu hình autodetach thông thường. Cấu hình có thể thay đổi hành vi này, nên phép thử nhỏ giúp kiểm tra môi trường thật trước công việc dài.

Không cần chạy cả hai bộ đếm cùng lúc. Mỗi nhánh là một cách độc lập để luyện cùng chu trình tạo, chạy, detach, attach và kiểm chứng.

## 12. Những tình huống dễ gây nhầm

### Không tìm thấy session sau khi đăng nhập lại

Kiểm tra theo thứ tự:

| Câu hỏi | Ý nghĩa |
|---|---|
| Có đúng máy không? | Session tồn tại ở host nơi đã tạo |
| Có đúng tài khoản không? | Tài khoản khác thường nhìn server/socket khác |
| Ban đầu dùng tmux hay screen? | Hai công cụ không liệt kê phiên cho nhau |
| Có dùng socket tmux riêng không? | Cần chọn lại cùng server |
| Máy có reboot không? | Phiên trong bộ nhớ không tự tồn tại qua reboot |
| Chương trình cuối đã thoát chưa? | Phiên có thể kết thúc bình thường |
| Có chính sách logout kết thúc tiến trình không? | Cần kiểm tra cấu hình và log liên quan |

Chạy `sudo tmux list-sessions` không phải cách chung để tìm phiên của tài khoản thường. Nó có thể làm bạn chuyển sang góc nhìn của tài khoản root và càng khó đối chiếu.

### tmux báo đang ở trong một phiên khác

Có thể bạn đang tạo lồng tmux trong tmux, hoặc đi qua một terminal đã có multiplexer.

Không xóa biến môi trường hoặc thay cấu hình ngay chỉ để bỏ thông báo. Xác định mình muốn:

- Chuyển đến một session khác của cùng server.
- Tạo window/pane mới.
- Hay thực sự chạy một multiplexer khác ở một máy khác.

Ở tmux lồng nhau, prefix có thể được lớp ngoài xử lý. Với prefix mặc định của tmux, thao tác gửi một prefix literal vào trong có thể cần `Ctrl+b, Ctrl+b` trước phím lệnh của lớp trong. Cách gõ thực tế còn tùy cấu hình từng lớp.

Với người mới, giữ cấu trúc một multiplexer trên máy đích và tên phiên rõ ràng giúp tránh nhập nhầm tầng.

### Terminal có vẻ đứng yên

Có thể bạn đang:

- Ở copy mode và nhìn lịch sử.
- Chờ một chương trình cần nhập liệu.
- Nhìn vào pane không phải pane active.
- Gặp vấn đề hiển thị hoặc kích thước terminal.
- Gặp tác vụ không có đầu ra nhưng vẫn chạy.
- Gặp tác vụ thật sự không có tiến độ.

Xác định trường hợp bằng trợ giúp, trạng thái tiến trình và log. Không gửi ngắt liên tục trước khi biết bàn phím đang đến chương trình nào.

### Bàn phím của hai client cùng tác động vào phiên

Nhiều client attach có thể cùng gửi đầu vào. Khi phối hợp, thống nhất ai nhập lệnh và ai quan sát.

tmux có lựa chọn attach dạng read-only, chẳng hạn:

```bash
tmux attach-session -r -t '=maintenance'
```

Lựa chọn này hạn chế nhập liệu của client đó theo hành vi công cụ. Nó không tạo một ranh giới phân quyền độc lập cho những người cùng có quyền với tài khoản sở hữu phiên.

Không mở rộng quyền socket cho người khác chỉ để chia sẻ nhanh một shell có quyền quản trị.

### Công việc vẫn lỗi dù phiên còn

Nếu task phụ thuộc tài nguyên mạng hoặc dịch vụ ngoài đã mất, nó có thể thất bại bình thường bên trong terminal còn sống.

Phải phân biệt:

```text
Đã giữ được terminal
        |
        +--- tác vụ tiếp tục thành công
        |
        +--- tác vụ chờ tương tác
        |
        +--- tác vụ thất bại vì nguyên nhân khác
```

Các nhánh này cần cách xử lý khác nhau. Đừng quy mọi lỗi sau reconnect cho tmux hoặc screen.

## 13. Tình huống tự giải

Những tình huống sau là dữ liệu học tập độc lập.

### A. Trở lại và thấy prompt

Một tác vụ được chạy trong session tmux `export-check` trên máy Ubuntu `node-a` bằng tài khoản `learner`.

- 09:00: tạo session và chạy tác vụ.
- 09:05: SSH mất kết nối.
- 09:07: tác vụ kết thúc.
- 09:10: đăng nhập lại đúng máy, đúng tài khoản và attach đúng session.
- Màn hình hiện prompt shell.

**Đề bài**

1. Có thể kết luận multiplexer không giữ được tác vụ chỉ vì thấy prompt không?
2. Có thể kết luận tác vụ thành công không?
3. Cần xem những bằng chứng nào trước khi chạy lại?
4. Nếu đã chạy `hostname` trong cùng shell sau khi tác vụ xong, `$?` có còn chắc là mã của tác vụ không?

**Tự đối chiếu**

1. Không. Theo dữ kiện, tác vụ đã kết thúc trước lúc quay lại. Shell tiếp tục tồn tại nên hiện prompt là phù hợp.
2. Không. “Kết thúc” có thể là thành công hoặc thất bại.
3. Xem log, trạng thái đã lưu, sản phẩm đầu ra và điều kiện thành công của công việc. Cần biết chạy lại có tạo tác động trùng lặp không.
4. Không. `$?` phản ánh lệnh gần nhất; nếu không lưu kết quả ngay, giá trị của tác vụ có thể đã bị thay.

### B. tmux đặt sai tầng

Bạn tạo tmux trên laptop. Trong một pane, bạn SSH vào `node-b` và chạy một chương trình dài trực tiếp tại prompt SSH. Trên `node-b` chưa tạo session tmux hoặc screen cho chương trình đó.

**Đề bài**

1. Phiên tmux ở laptop có tự bảo đảm terminal chương trình trên `node-b` độc lập với SSH không?
2. Với lần chạy mới, cần đặt multiplexer ở đâu?
3. Nếu chương trình cũ đang hoạt động, có nên ngắt ngay rồi chạy lại trong tmux không?

**Tự đối chiếu**

1. Không. tmux trên laptop đang giữ một môi trường cục bộ có SSH client; nó không tự tạo lớp quản lý terminal độc lập ở máy chủ.
2. Trên `node-b`, sau khi đăng nhập và trước khi chạy chương trình cần duy trì ở đó.
3. Chưa. Phải xác định trạng thái công việc, khả năng phục hồi và hậu quả chạy lại. Việc đổi cách tổ chức terminal không tự cho biết ngắt tác vụ là an toàn.

### C. Phiên biến mất khi logout

Trong một máy thực hành:

- Bạn đã xác nhận tạo tmux trên đúng host và user.
- Bộ đếm vẫn chạy sau detach khi SSH còn mở.
- Khi logout khỏi phiên đăng nhập cuối, tmux bị kết thúc.
- Máy không reboot trong khoảng đó.

**Đề bài**

1. Có đủ bằng chứng khẳng định tmux không hỗ trợ detach không?
2. Cần kiểm tra nhóm nguyên nhân nào?
3. Có nên lập tức thay một chính sách logout toàn máy không?

**Tự đối chiếu**

1. Không. Detach đã hoạt động khi kết nối đăng nhập còn mở.
2. Cần xem việc quản lý tiến trình theo phiên đăng nhập, cấu hình logind hoặc cơ chế giám sát khác và log tại thời điểm logout.
3. Không. Phải hiểu mục đích chính sách và chọn cơ chế chạy phù hợp trong phạm vi được phép. Một bài thử không tự cho phép thay vòng đời tiến trình của mọi người dùng.

### D. Quay lại một phiên đang được người khác quan sát

Một session tmux dùng chung theo quy trình của nhóm đang có một client attached của đồng nghiệp. Bạn chỉ cần xem tiến độ.

**Đề bài**

1. Có nên dùng `attach-session -d` ngay để “mở khóa” không?
2. Cần thống nhất điều gì trước khi cả hai cùng nhập lệnh?
3. Read-only client có thay việc phân quyền tài khoản không?

**Tự đối chiếu**

1. Không. Lựa chọn đó có thể detach client đang sử dụng; một session tmux có thể cho nhiều client cùng attach.
2. Thống nhất người điều khiển, người quan sát và phạm vi thao tác. Nếu chỉ quan sát, cân nhắc cách attach phù hợp.
3. Không. Đây là hành vi của client, không phải một hệ thống phân quyền tài khoản tách biệt.

## 14. Chọn đúng công cụ cho vòng đời công việc

| Nhu cầu | Hướng phù hợp |
|---|---|
| Quay lại một shell tương tác và xem cùng giao diện | tmux hoặc screen |
| Có nhiều terminal cho một phiên chẩn đoán | Window/pane hoặc window/region |
| Một lệnh không cần giao diện tương tác, có log riêng | Cơ chế chạy nền thích hợp với môi trường và yêu cầu vòng đời |
| Dịch vụ cần khởi động cùng máy, giám sát và restart | Service manager như systemd theo cấu hình phù hợp |
| Tác vụ cần chạy theo lịch và lưu lịch sử | Cơ chế lập lịch/điều phối có quản lý kết quả |
| Công việc cần tiếp tục sau reboot từ điểm đã lưu | Cơ chế checkpoint hoặc phục hồi của ứng dụng |

`nohup`, background job và multiplexer giải quyết những phần khác nhau của vòng đời terminal. Đừng suy rằng một cơ chế tránh tác động hangup sẽ tự cung cấp khả năng attach giao diện, restart sau crash hoặc sống qua reboot.

Với công việc tương tác, tmux và screen giúp bạn giữ môi trường làm việc. Với công việc cần độ bền vận hành dài hạn, các yêu cầu về log, giám sát, khởi động lại và phục hồi vẫn phải được thiết kế riêng.

## 15. Tự kiểm tra trước và sau khi detach

Trước khi rời phiên:

- Đã biết đúng host, tài khoản và tên session.
- Tác vụ thật sự chạy bên trong multiplexer trên máy đích.
- Có cách xem tiến độ và kết quả.
- Đã hiểu những bước cần nhập liệu.
- Có thông tin cần thiết để attach lại.
- Biết session không bảo vệ trước reboot hoặc mọi chính sách logout.

Khi quay lại:

- Xác nhận đúng host và tài khoản.
- Liệt kê rồi attach đúng phiên.
- Kiểm tra công việc trước khi chạy lệnh mới.
- Đối chiếu kết quả cuối thay vì chỉ thấy prompt.
- Kết thúc các shell hoặc phiên không còn dùng theo đúng phạm vi.

Bạn nắm được bài khi có thể chỉ rõ **công việc chạy ở đâu, terminal nào giữ nó, cách quay lại terminal đó và bằng chứng nào cho biết công việc đã hoàn tất**.
