# Cấu trúc /etc/passwd, /etc/shadow, /etc/group và /etc/gshadow

Một tài khoản Linux cần được nhận diện bằng tên và UID, có nhóm chính, thư mục home cùng chương trình khởi chạy khi đăng nhập. Thông tin mật khẩu và thời hạn của tài khoản lại cần mức bảo vệ khác với thông tin định danh. Bốn tệp `/etc/passwd`, `/etc/shadow`, `/etc/group`, `/etc/gshadow` tách những vai trò đó cho cơ sở dữ liệu tài khoản và nhóm cục bộ.

Bài thuộc chương Người dùng và nhóm, lấy **Ubuntu** làm môi trường quan sát. Mục tiêu là đọc đúng từng trường, nối thông tin giữa các tệp và biết giới hạn của một kết luận như “đã khóa tài khoản” hoặc “nhóm này không có thành viên”. Phần thực hành dùng tệp giả trong thư mục tạm; không sửa cơ sở dữ liệu hệ thống, tạo tài khoản thật hay sao chép hash mật khẩu thật vào bài.

## 1. Bốn tệp trả lời bốn nhóm câu hỏi

| Tệp | Vai trò chính | Số trường mỗi dòng | Nối với thông tin khác bằng |
| --- | --- | ---: | --- |
| `/etc/passwd` | Tên, UID, nhóm chính, home, shell | 7 | Tên với shadow; GID với group |
| `/etc/shadow` | Thông tin xác minh mật khẩu và aging của tài khoản | 9 | Tên đăng nhập |
| `/etc/group` | Tên nhóm, GID và danh sách thành viên được liệt kê | 4 | GID với nhóm chính; tên với gshadow |
| `/etc/gshadow` | Thông tin mật khẩu nhóm, quản trị viên và thành viên | 4 | Tên nhóm |

Các bản ghi được chia trường bằng dấu hai chấm `:`. Danh sách tên trong một trường thành viên dùng dấu phẩy. Một trường rỗng vẫn có vị trí; không bỏ các dấu hai chấm cuối dòng khi phân tích.

```text
passwd: tên ───────────────> shadow: tên
        UID
        GID ──────────────> group: GID
                              tên ─────> gshadow: tên nhóm
```

`/etc/passwd` và `/etc/group` thường cần được đọc rộng để các chương trình tra tên/ID. Hai tệp shadow có dữ liệu nhạy cảm và phải được hạn chế quyền đọc. Việc tách tệp giúp giảm nơi hash mật khẩu xuất hiện, không có nghĩa dữ liệu định danh còn lại không cần được quản lý quyền và tính toàn vẹn.

Đây là các tệp **cục bộ**. Máy tích hợp LDAP, Active Directory qua SSSD hoặc nguồn định danh khác có thể nhận diện tài khoản không có dòng tương ứng trong `/etc/passwd` tại chỗ. Phần NSS ở dưới sẽ phân biệt truy vấn tài khoản hệ thống với đọc một tệp cụ thể.

## 2. /etc/passwd: bảy trường định danh

Dạng bản ghi:

```text
login:password:UID:GID:GECOS:home:shell
```

Ví dụ hoàn toàn giả:

```text
labalice:x:1101:2100:Lab Alice:/home/labalice:/bin/bash
```

| Vị trí | Giá trị ví dụ | Cách đọc |
| ---: | --- | --- |
| 1 | `labalice` | Tên đăng nhập |
| 2 | `x` | Placeholder cho thông tin mật khẩu shadow trong cách tổ chức đang học |
| 3 | `1101` | UID số của tài khoản |
| 4 | `2100` | GID nhóm chính |
| 5 | `Lab Alice` | GECOS/comment, thường chứa thông tin mô tả |
| 6 | `/home/labalice` | Đường dẫn home được cấu hình |
| 7 | `/bin/bash` | Chương trình shell khi đăng nhập theo cơ chế sử dụng trường này |

`x` không phải mật khẩu của Alice, không phải một hash và không phải bằng chứng rằng mật khẩu đang sử dụng được. Muốn hiểu trạng thái mật khẩu cục bộ cần xem trạng thái từ công cụ có quyền hoặc thông tin tương ứng của shadow.

GECOS là dữ liệu mô tả, không quyết định quyền. Home và shell là các giá trị được cấu hình, không chứng minh thư mục/executable đang tồn tại hoặc có quyền truy cập đúng. Định dạng cơ bản được mô tả trong [passwd(5)](https://man7.org/linux/man-pages/man5/passwd.5.html).

### Tên và UID không phải cùng một thứ

Kernel và metadata quyền sở hữu thường làm việc với ID số. Công cụ có thể tra ID ra tên để hiển thị cho con người. Đổi tên đăng nhập không tự có nghĩa mọi tệp đã đổi sang một UID khác.

Ngược lại, tái sử dụng một UID cũ cho một tài khoản mới có thể khiến quyền sở hữu các tệp còn UID đó được hiểu dưới tên mới. Không dùng thứ tự dòng hay tên mô tả làm căn cứ xác định ai sở hữu dữ liệu.

UID 0 mang ý nghĩa đặc quyền của root trong ngữ cảnh định danh tương ứng; không chỉ riêng chuỗi tên `root` mới có vấn đề đặc quyền nếu một tên khác được gán UID 0. Với container/user namespace, phải xác định đang đọc ID trong không gian nào thay vì mặc định ánh xạ của host và container giống nhau.

Các dải UID thường được dùng cho tài khoản hệ thống hoặc người dùng theo chính sách phân phối/cấu hình. Không coi ngưỡng 1000 là một định luật chung của mọi Linux hay mọi hệ thống đã được tùy chỉnh.

## 3. Nhóm chính, home và shell cần được diễn giải đúng phạm vi

### GID ở passwd là nhóm chính

Trường 4 chứa một GID, không phải danh sách mọi nhóm của tài khoản. Ví dụ GID 2100 cần được nối sang cơ sở dữ liệu nhóm để biết tên nhóm.

Một người dùng có thể đồng thời thuộc nhóm bổ sung như labops. Những quan hệ đó không được nhét thêm vào trường 4 của passwd bằng dấu phẩy.

### Home là đường dẫn, không phải một thao tác tạo thư mục

Giá trị `/home/labalice` không tự tạo cây home. Nó cũng có thể là đường dẫn ở nơi khác theo chính sách máy. Tài khoản dịch vụ có thể có home như `/nonexistent` có chủ đích, không phải mọi đường dẫn không có thư mục đều là dữ liệu hỏng cần tự tạo.

Khi truy cập home thất bại, xem sự tồn tại, quyền đi qua thư mục cha, ownership và cơ chế mount. Đừng sửa UID/GID chỉ vì `cd` báo lỗi khi nguyên nhân là một filesystem chưa được gắn.

### Shell không phải công tắc vô hiệu hóa mọi hoạt động

Tài khoản dịch vụ có thể dùng `/usr/sbin/nologin` để từ chối một phiên shell tương tác theo cơ chế gọi nó. Điều đó không tự dừng tiến trình đang chạy, xóa quyền filesystem hoặc chặn mọi dịch vụ có cách xác thực riêng.

Không kết luận “tài khoản không thể dùng ở đâu cả” chỉ từ trường shell. Khả năng SSH, tác vụ nền, ứng dụng hoặc các cơ chế truy cập khác còn phụ thuộc cấu hình và chính sách của chúng.

## 4. /etc/shadow: chín trường, gồm nhiều loại mốc thời gian

Dạng bản ghi:

```text
login:password:last_change:min:max:warn:inactive:expire:reserved
```

Ví dụ giả, trường mật khẩu cố ý không phải một hash có thể dùng:

```text
labalice:!DEMO_NOT_A_HASH:20000:1:90:7:14:20500:
```

Không chép dòng này vào `/etc/shadow`. Các tên và số chỉ phục vụ đọc cấu trúc.

| Vị trí | Tên | Giá trị ví dụ | Ý nghĩa |
| ---: | --- | ---: | --- |
| 1 | login | labalice | Tên nối với tài khoản |
| 2 | password | !DEMO_NOT_A_HASH | Thông tin mật khẩu hoặc dấu trạng thái |
| 3 | last_change | 20000 | Ngày đổi mật khẩu tính từ mốc epoch |
| 4 | min | 1 | Số ngày tối thiểu giữa các lần người dùng đổi mật khẩu |
| 5 | max | 90 | Tuổi tối đa của mật khẩu theo ngày |
| 6 | warn | 7 | Khoảng cảnh báo trước thời hạn mật khẩu |
| 7 | inactive | 14 | Khoảng sau khi mật khẩu hết hạn trước khi cơ chế inactivity có hiệu lực |
| 8 | expire | 20500 | Mốc hết hạn tài khoản, không phải số ngày tính từ hôm nay |
| 9 | reserved | rỗng | Trường dành riêng |

Last_change dùng số ngày từ `1970-01-01 00:00:00 UTC`. Expire cũng là một mốc ngày epoch theo định dạng shadow; min/max/warn/inactive lại là **khoảng thời gian**. Không cộng expire với last_change như thể cả hai đều là thời lượng.

Dấu `:` cuối giữ trường reserved rỗng, không phải lỗi thiếu giá trị. `::` ở giữa cũng giữ một vị trí rỗng riêng, không được tự bỏ khi đọc.

Thông tin định dạng và dấu trạng thái được trình bày trong [shadow(5)](https://man7.org/linux/man-pages/man5/shadow.5.html). Các thuật ngữ cũ có thể gọi trường 2 là “encrypted password”; trong cách xác minh mật khẩu hiện đại, dữ liệu đó thường là chuỗi kết quả băm mật khẩu kèm metadata, không phải mật khẩu plaintext có thể giải mã ngược theo một khóa chung.

## 5. Hash, dấu khóa và trường rỗng

Trường 2 cần được đọc theo dạng thực có:

| Dạng | Kết luận có thể rút ra |
| --- | --- |
| Một chuỗi hash hợp lệ | Có dữ liệu xác minh mật khẩu; chưa chứng minh login được chấp nhận |
| Bắt đầu bằng `!` | Đường xác thực bằng mật khẩu Unix bị khóa theo cơ chế này |
| `!` hoặc `*` không phải hash hợp lệ | Không có giá trị khớp cho mật khẩu Unix thông thường; không loại mọi phương thức khác |
| Rỗng | Trạng thái không có mật khẩu; cách cho/chặn truy cập phụ thuộc ứng dụng và PAM, không phải một mặc định an toàn |

Dạng `!` đặt trước một hash có thể giữ lại phần thông tin trước khi khóa. Chuỗi giả `!DEMO_NOT_A_HASH` của bài chỉ minh họa dấu đầu, không cho biết một mật khẩu trước đó đã từng hợp lệ.

Dấu `x` ở passwd khác các dấu ở shadow. Cũng không hoán đổi `*`, `!`, trường rỗng hay một placeholder khi sửa sự cố: chúng có ý nghĩa khác và có thể làm thay đổi cách xác thực.

### Khóa mật khẩu không đồng nghĩa khóa mọi đường truy cập

Công cụ passwd mô tả khóa bằng việc làm trường mật khẩu không khớp được giá trị hợp lệ. Một tài khoản vẫn có thể có khóa SSH hoặc cơ chế khác, tùy kiểm tra account của dịch vụ và PAM. Xem [passwd(1)](https://man7.org/linux/man-pages/man1/passwd.1.html) để phân biệt thao tác khóa password với vô hiệu hóa account.

Không sử dụng một dấu `!` như bằng chứng duy nhất rằng tài khoản đã bị thu hồi toàn bộ khả năng truy cập. Tác vụ nền hoặc phiên đang chạy cũng không tự bị kết thúc chỉ vì file database thay đổi.

### Vì sao hash vẫn là dữ liệu nhạy cảm?

Hash không phải plaintext nhưng có thể được dùng cho việc thử đoán ngoại tuyến. Không cần in, gửi qua chat, commit vào Git hoặc chép vào báo cáo để giải thích trạng thái tài khoản.

Trong bài, các bản shadow/gshadow là dữ liệu tự tạo với marker giả. Khi chẩn đoán máy thật, ưu tiên công cụ trạng thái/aging chỉ hiển thị thông tin cần thiết và quản lý log đầu ra theo phạm vi công việc.

## 6. Đọc aging bằng một trục thời gian giả lập

Lấy số liệu của labalice, bỏ riêng vấn đề password đang khóa để xét ý nghĩa các trường ngày:

```text
last_change = 20000
min         = 1
max         = 90
warn        = 7
inactive    = 14
expire      = 20500
```

Các ngưỡng danh nghĩa để đối chiếu:

| Phép tính | Ngưỡng ngày epoch | Ý nghĩa dữ liệu |
| --- | ---: | --- |
| last_change + min | 20001 | Mốc tối thiểu cho lần đổi tiếp theo theo chính sách này |
| last_change + max - warn | 20083 | Bắt đầu vùng cảnh báo theo khoảng quy định |
| last_change + max | 20090 | Ngưỡng tuổi mật khẩu tối đa |
| last_change + max + inactive | 20104 | Ngưỡng sau thời gian không hoạt động tính từ mật khẩu hết hạn |
| expire | 20500 | Ngưỡng hết hạn account được đặt độc lập |

Đây là bài đọc mốc và khoảng, không phải xác nhận một dịch vụ cụ thể chấp nhận đăng nhập đúng từng giây ở ranh giới. Công cụ và PAM thực hiện các kiểm tra theo định dạng/chính sách mà chúng dùng.

Nếu ngày kiểm tra giả định là 20085, mật khẩu đã có tuổi 85 ngày và còn khoảng 5 ngày tới ngưỡng 20090. Nó nằm trong vùng cảnh báo 7 ngày. Tuy nhiên, dữ liệu ví dụ còn có trường password khóa, nên không được chỉ nhìn tuổi rồi báo “Alice đăng nhập bằng mật khẩu bình thường”.

**Inactive không phải số ngày kể từ lần login gần nhất.** Nó liên quan khoảng sau khi mật khẩu hết hạn. Dùng trường này để tìm “tài khoản không đăng nhập 14 ngày” là sai loại thông tin.

Expire bằng 20500 là mốc lịch độc lập, không có nghĩa account còn 20500 ngày từ hiện tại. Khi cần hiển thị ngày cho con người, công cụ chage phù hợp hơn tự chuyển đổi thủ công từng số và đoán múi giờ.

## 7. Giá trị đặc biệt và ô trống trong aging

Một số ý nghĩa cần nhận diện:

- Last_change bằng 0 có thể yêu cầu đổi mật khẩu ở lần đăng nhập tiếp theo mà cơ chế liên quan xử lý; không phải ngày đổi thực đã diễn ra năm 1970.
- Last_change rỗng tắt cơ chế password aging theo cách định dạng shadow quy định.
- Min rỗng hoặc 0 không áp một khoảng tối thiểu phải chờ giữa các lần đổi.
- Max rỗng không đặt giới hạn tuổi tối đa; các khoảng warn/inactive phụ thuộc max cũng không có cùng tác dụng như khi max được đặt.
- Warn rỗng hoặc 0 không đặt trước một khoảng cảnh báo theo định dạng đó.
- Inactive rỗng không áp khoảng inactivity này.
- Expire rỗng không đặt mốc hết hạn account trong trường này; không có nghĩa mọi chính sách khác đều cho phép truy cập.

Không coi 0 và rỗng có cùng nghĩa ở mọi cột. Đặc biệt expire bằng 0 không nên dùng để biểu thị “không bao giờ hết hạn”, vì các hệ thống/công cụ có cách diễn giải khác nhau.

Giá trị 99999 ở max là một số ngày rất lớn, không phải một ký hiệu vô cực của định dạng. Không cần học nó như giá trị đúng cho mọi Ubuntu; chính sách thực cần được đọc từ account và cơ chế quản lý tương ứng.

Một tùy chọn lệnh nhận `-1` để xóa hạn chế không có nghĩa nên tự ghi `-1` vào bất kỳ ô rỗng nào trong file. Giao diện công cụ và cách lưu trạng thái trên đĩa là hai tầng khác nhau. [chage(1)](https://man7.org/linux/man-pages/man1/chage.1.html) mô tả các lựa chọn và ý nghĩa hiển thị aging.

## 8. /etc/group: nhóm chính không cần có tên trong danh sách cuối

Dạng bản ghi:

```text
group_name:password:GID:user_list
```

Ví dụ giả:

```text
labteam:x:2100:
labops:x:2101:labalice
labsvc:x:2102:
```

| Trường | Vai trò |
| --- | --- |
| group_name | Tên nhóm |
| password | Placeholder/thông tin mật khẩu nhóm theo cách tổ chức sử dụng |
| GID | ID số của nhóm |
| user_list | Danh sách tên người dùng được liệt kê, phân cách dấu phẩy |

Danh sách thành viên chứa **tên đăng nhập**, không phải UID, không phải tên đầy đủ từ GECOS. GID là trường số riêng. Định dạng được mô tả trong [group(5)](https://www.man7.org/linux/man-pages/man5/group.5.html).

Nếu passwd của labalice có GID chính 2100, Alice thuộc labteam theo quan hệ nhóm chính dù dòng `labteam:x:2100:` không liệt kê tên cô ấy ở cuối.

`labops:x:2101:labalice` bổ sung quan hệ thành viên được liệt kê. Không đổi GID chính của Alice thành 2101 chỉ vì cô ấy có mặt ở đó.

Vì vậy một dòng group có danh sách cuối rỗng chưa chứng minh nhóm không có ai dùng làm nhóm chính. Muốn tổng hợp thành viên cục bộ cần xét cả passwd.GID và group.user_list; muốn biết thành viên theo hệ thống đang cấu hình cần thêm NSS.

Quyền của một tiến trình dựa trên nhóm hiện có của nó. Việc thay cơ sở dữ liệu nhóm không tự cập nhật mọi tiến trình đã chạy; một phiên mới hoặc cơ chế thích hợp cần được xem xét trong bài quản trị nhóm, không suy từ một file đã sửa rằng phiên cũ đổi ngay.

## 9. /etc/gshadow: bốn trường nhưng khác /etc/group

Dạng:

```text
group_name:password:administrators:members
```

Ví dụ giả:

```text
labteam:!:labalice:
labops:!::labalice
labsvc:!::
```

| Vị trí | Ý nghĩa |
| ---: | --- |
| 1 | Tên nhóm để nối với group |
| 2 | Thông tin mật khẩu nhóm hoặc dấu trạng thái |
| 3 | Danh sách quản trị viên nhóm, phân cách dấu phẩy |
| 4 | Danh sách thành viên nhóm, phân cách dấu phẩy |

Gshadow **không có trường GID**. Không đọc cột 3 của nó như GID chỉ vì group cũng có bốn cột. Tên nhóm là điểm nối giữa hai tệp.

Mật khẩu nhóm là cơ chế khác mật khẩu đăng nhập của từng người, liên quan công cụ như newgrp cho các trường hợp được hỗ trợ. Nó không phải “mật khẩu chung để mọi thành viên đăng nhập vào máy”. Thành viên có quan hệ nhóm không cần biết một mật khẩu nhóm để quyền nhóm của họ tồn tại theo cách hệ thống thiết lập.

Dấu `!` ở password nhóm khóa cơ chế mật khẩu nhóm tương ứng; không xóa quan hệ membership khỏi passwd hoặc group. Do đó labops có password `!` nhưng Alice vẫn được liệt kê là thành viên.

Administrators quản lý mật khẩu/thành viên nhóm theo cơ chế của bộ công cụ tương ứng. Quản trị viên một nhóm không tự thành root, không tự có quyền sửa mọi tệp hay chạy sudo. Trường members cần được giữ nhất quán với danh sách tương ứng của group theo mô hình này.

Các quy tắc về quản trị viên, thành viên và password nhóm được trình bày trong [gshadow(5)](https://www.man7.org/linux/man-pages/man5/gshadow.5.html). Trong thực hành hiện đại, quản lý thành viên theo từng tài khoản thường rõ trách nhiệm hơn chia sẻ một password nhóm; bài này chỉ đọc cấu trúc, không đặt mật khẩu nhóm hay thử newgrp trên máy thật.

## 10. Quyền đọc, tính toàn vẹn và nơi lưu bản sao

Trên Ubuntu, `/etc/passwd` và `/etc/group` thường có owner root và được cho phép đọc bởi tài khoản thông thường. `/etc/shadow` và `/etc/gshadow` hạn chế đọc hơn; một số bản cài dùng nhóm hệ thống shadow để hỗ trợ truy cập cần thiết. Không học một bộ số mode/owner/group cố định như đáp án cho mọi image, container hay bản Ubuntu đã được harden.

Quan sát metadata, không đọc nội dung bí mật:

```bash
ls -l -- /etc/passwd /etc/shadow /etc/group /etc/gshadow
```

Đây là lệnh chỉ xem tên, quyền và metadata được ls hiển thị. Nếu có tệp không tồn tại hoặc cấu hình khác ví dụ, ghi nhận môi trường trước khi kết luận. Không chạy chmod để làm shadow đọc được cho mọi người chỉ nhằm hoàn thành bài.

Cần bảo vệ cả quyền ghi: sửa UID, GID, shell hay membership có thể tác động quyền dù không thay hash mật khẩu. Một thay đổi vô tình ở dấu hai chấm hoặc tên đăng nhập có thể làm dữ liệu không nhất quán và gây lỗi truy cập.

Những bản sao như `/etc/shadow-` hoặc bản backup do công cụ khác tạo cũng có thể chứa dữ liệu mật khẩu cũ. Chúng không phải nơi trao đổi dữ liệu để gửi vào báo cáo. Giữ phạm vi người được đọc và vòng đời backup tương ứng với dữ liệu bên trong.

Không source các tệp này vào Bash. Chúng là cơ sở dữ liệu văn bản có định dạng, không phải script. Cũng không chọn cả dòng shadow để đưa vào một bảng tính chỉ vì muốn xem cột ngày; công cụ trạng thái hoặc phép chọn trường đúng có thể cung cấp thông tin cần mà không xuất hash.

## 11. NSS: tài khoản hệ thống nhìn thấy có thể không chỉ ở bốn tệp

Các thư viện và chương trình có thể dùng **Name Service Switch**, được cấu hình qua `/etc/nsswitch.conf`, để tra cơ sở dữ liệu passwd/group từ nhiều nguồn. `files` thường chỉ tệp cục bộ; những module khác có thể cung cấp dữ liệu từ dịch vụ định danh hoặc cơ chế hệ thống.

Các câu hỏi cần tách:

| Câu hỏi | Cách quan sát |
| --- | --- |
| Dòng nào nằm trong `/etc/passwd` cục bộ? | Đọc đúng tệp hoặc truy vấn dịch vụ files |
| Hệ thống đang phân giải tài khoản tên này thế nào? | `getent passwd NAME` |
| Tên nào tương ứng một GID theo nguồn đang dùng? | `getent group GID` |
| Phiên hiện tại đang mang những ID nào? | `id` không đối số |
| Cơ sở dữ liệu hiện tại trả thông tin gì cho tài khoản chỉ định? | `id NAME`, truy vấn initgroups phù hợp |

Ví dụ read-only trên Ubuntu, chỉ hỏi về tài khoản hiện tại:

```bash
lab_current_user=$(id -un) && getent passwd "$lab_current_user"
lab_primary_gid=$(id -g) && getent group "$lab_primary_gid"
id
```

`getent passwd` có đầu ra theo cấu trúc bảy trường quen thuộc, nhưng nguồn trả về có thể không phải một dòng của file local. Đối với tài khoản qua dịch vụ ngoài, kết quả và thời gian đáp ứng còn phụ thuộc backend/cache đang hoạt động.

Trên getent của glibc hỗ trợ lựa chọn dịch vụ, có thể so với nguồn files:

```bash
getent -s files passwd "$lab_current_user"
```

Nếu truy vấn bình thường có kết quả nhưng files không có, đó là bằng chứng cần kiểm tra nguồn NSS, chưa phải lý do thêm một tài khoản local trùng tên. Ngược lại, backend không sẵn có có thể làm việc tra cứu khác lúc bình thường; một kết quả không tìm thấy cần được đặt trong ngữ cảnh cấu hình và lỗi vận hành.

Getent không mặc định là công cụ chỉ đọc file; [getent(1)](https://man7.org/linux/man-pages/man1/getent.1.html) mô tả các cơ sở dữ liệu và cách dùng khóa. Thứ tự nguồn và hành động khi lookup có kết quả/lỗi được đặt trong [nsswitch.conf(5)](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html).

### Thành viên nhóm và phiên hiện tại

`id` không đối số phản ánh danh tính và nhóm của tiến trình hiện tại. `id NAME` tra thông tin cho một tài khoản được chỉ định theo cơ sở dữ liệu/cơ chế tương ứng; nó không bảo đảm mọi phiên đang chạy của người đó đã nhận cùng danh sách nhóm.

Danh sách cuối của `getent group GROUP` cũng không phải lúc nào là phép liệt kê đầy đủ mọi quan hệ nhóm, đặc biệt với nhóm chính hoặc một số backend không hỗ trợ enumeration đầy đủ. Dùng truy vấn theo người dùng, như `getent initgroups NAME` khi được hỗ trợ, để trả lời câu hỏi về tập nhóm theo tài khoản.

NSS chủ yếu trả lời việc **phân giải định danh**. Quyết định xác thực và kiểm tra account còn có thể đi qua PAM hoặc cơ chế riêng của ứng dụng. Không coi một dòng getent hợp lệ là bằng chứng một mật khẩu đúng hay một phiên SSH được cho phép.

## 12. Quan sát trạng thái máy thật mà không in hash

Nếu đang dùng tài khoản của chính mình:

```bash
lab_current_user=$(id -un) || exit
passwd -S "$lab_current_user"
chage -l "$lab_current_user"
```

Đây là các chế độ liệt kê trạng thái, không thay mật khẩu hoặc aging. Quyền cho tài khoản đang hỏi và hỗ trợ backend có thể khác môi trường cục bộ; nếu công cụ từ chối thì không đổi quyền tệp để vượt qua.

`passwd -S` thường hiển thị tên, trạng thái password như L, NP hoặc P cùng các thông tin ngày/aging. Trạng thái P nói về một password usable theo công cụ, không xác nhận mọi đường đăng nhập đều được chấp nhận. L nói password locked, không được viết lại thành “mọi quyền account đã bị thu hồi”.

`chage -l` hiển thị thông tin aging dưới dạng dễ đọc. Nó tập trung dữ liệu shadow và không báo mọi cấu hình từ LDAP, mọi sự không nhất quán giữa passwd/shadow hoặc toàn bộ chính sách login. Không bỏ tùy chọn `-l` theo suy đoán: chạy chage không có lựa chọn phù hợp có thể vào chế độ hỏi để thay đổi thông tin.

Không cần chạy `sudo cat /etc/shadow`, `getent shadow` hoặc sao chép `/etc/gshadow` để hoàn thành bài. Khi công việc quản trị thật buộc phải phân tích các trường được bảo vệ, dùng quyền tối thiểu, chọn trường cần thiết và kiểm soát nơi đầu ra được lưu theo phạm vi công việc.

Các tài khoản labalice/labbob bên dưới chỉ là dữ liệu giả; các lệnh trạng thái hệ thống không được kỳ vọng nhận ra họ vì bài không tạo các account đó trên máy.

## 13. Thực hành đọc bốn tệp giả

Tạo một thư mục riêng:

```bash
lab_accounts_dir=$(mktemp -d) &&
  printf 'Thu muc du lieu gia: %s\n' "$lab_accounts_dir"
```

Chỉ tiếp tục khi tạo thành công. Dùng umask hạn chế trong subshell khi ghi các mẫu:

```bash
(
    umask 077

    cat > "$lab_accounts_dir/passwd.sample" <<'LAB_PASSWD'
labalice:x:1101:2100:Lab Alice:/home/labalice:/bin/bash
labbob:x:1102:2100:Lab Bob:/home/labbob:/bin/bash
labsvc:x:901:2102:Lab Service:/nonexistent:/usr/sbin/nologin
LAB_PASSWD

    cat > "$lab_accounts_dir/shadow.sample" <<'LAB_SHADOW'
labalice:!DEMO_NOT_A_HASH:20000:1:90:7:14:20500:
labbob:*:20010:0:30:5:::
labsvc:!:20000:0:99999:7:::
LAB_SHADOW

    cat > "$lab_accounts_dir/group.sample" <<'LAB_GROUP'
labteam:x:2100:
labops:x:2101:labalice
labsvc:x:2102:
LAB_GROUP

    cat > "$lab_accounts_dir/gshadow.sample" <<'LAB_GSHADOW'
labteam:!:labalice:
labops:!::labalice
labsvc:!::
LAB_GSHADOW
)
```

Chỉ dùng các mẫu khi các bước tạo thành công và các nội dung khớp dữ kiện. Chúng là những tệp có tên `.sample` trong thư mục tạm, không phải bản sao hệ thống hay tệp được công cụ quản lý tài khoản sử dụng.

Các tên home không được tạo, không có login thật và marker password không phải hash hợp lệ. Vì vậy không chạy useradd để “làm cho bài tập khớp máy” hoặc copy mẫu vào `/etc`. Lab yêu cầu đọc mô hình, không thay cấu hình.

### Kiểm tra số trường mà không in cột password

```bash
awk -F ':' '{ print "passwd", $1, "fields=" NF }' \
  "$lab_accounts_dir/passwd.sample"

awk -F ':' '{ print "shadow", $1, "fields=" NF }' \
  "$lab_accounts_dir/shadow.sample"

awk -F ':' '{ print "group", $1, "fields=" NF }' \
  "$lab_accounts_dir/group.sample"

awk -F ':' '{ print "gshadow", $1, "fields=" NF }' \
  "$lab_accounts_dir/gshadow.sample"
```

Mỗi dòng tương ứng phải có 7, 9, 4 và 4 trường. Awk tách theo `:` giữ các vị trí rỗng của định dạng này, gồm trường cuối rỗng. Không dùng cách tách theo whitespace vì GECOS chứa `Lab Alice` là một trường có dấu cách.

Đúng số trường chỉ là kiểm tra cú pháp hẹp. Một dòng có UID không hợp lệ, tên trùng hoặc GID tham chiếu không tồn tại vẫn có thể có đủ bảy trường.

### Xem thông tin định danh đã chọn

```bash
awk -F ':' '{
    printf "%s uid=%s primary_gid=%s home=%s shell=%s\n", \
        $1, $3, $4, $6, $7
}' "$lab_accounts_dir/passwd.sample"
```

Không in trường 2 vì câu hỏi đang nói về định danh, không cần mật khẩu. Thói quen chọn đúng cột cần thiết có ích khi chuyển từ mẫu giả sang báo cáo được quản trị cho phép.

### Xem aging, giữ cột password ngoài báo cáo

```bash
awk -F ':' '$1 == "labalice" {
    printf "user=%s last=%s min=%s max=%s warn=%s inactive=%s expire=%s\n", \
        $1, $3, $4, $5, $6, $7, $8
}' "$lab_accounts_dir/shadow.sample"
```

Kết quả chứa các số mốc/khoảng của Alice, không chứa marker password. Không dùng lệnh này như lý do để thu thập shadow thật nếu không cần; lab đã cung cấp đầy đủ dữ liệu.

## 14. Nối GID chính và danh sách nhóm bổ sung

### Ánh xạ nhóm chính từ hai tệp mẫu

```bash
awk -F ':' '
    FILENAME == ARGV[1] {
        group_name[$3] = $1
        next
    }
    {
        name = group_name[$4]
        if (name == "")
            name = "<missing-group>"
        printf "%s uid=%s primary=%s(%s)\n", $1, $3, name, $4
    }
' "$lab_accounts_dir/group.sample" "$lab_accounts_dir/passwd.sample"
```

Chương trình đọc group trước để tạo ánh xạ GID → tên; sau đó lấy cột 4 của từng passwd. Với dữ liệu không trùng GID trong bộ mẫu, kết quả:

```text
labalice uid=1101 primary=labteam(2100)
labbob uid=1102 primary=labteam(2100)
labsvc uid=901 primary=labsvc(2102)
```

Chương trình nhỏ này không phải bộ phân giải NSS hay bộ kiểm tra mọi trường hợp cơ sở dữ liệu lỗi. Nếu nhiều nhóm dùng cùng GID, mảng một tên cho một khóa có thể che mất một dòng; trước khi dùng với đầu vào khác phải xác định chính sách và kiểm tra trùng.

### Tìm quan hệ được liệt kê trong group

```bash
awk -F ':' -v user='labalice' '
    {
        n = split($4, members, ",")
        for (i = 1; i <= n; i++) {
            if (members[i] == user)
                printf "%s listed-in=%s(%s)\n", user, $1, $3
        }
    }
' "$lab_accounts_dir/group.sample"
```

Kết quả Alice được liệt kê trong labops(2101). Bảng này không tự liệt kê labteam, vì nhóm chính được ghi ở passwd. Ghép hai quan hệ mới cho tập cục bộ theo mô hình bài:

| Tài khoản | Nhóm chính | Nhóm bổ sung được liệt kê |
| --- | --- | --- |
| labalice | labteam(2100) | labops(2101) |
| labbob | labteam(2100) | Không có trong mẫu |
| labsvc | labsvc(2102) | Không có trong mẫu |

So sánh tên thành viên đầy đủ sau khi split giúp tránh nhầm một tên là substring của tên khác. Không dùng grep một tên bất kỳ trong cả dòng group rồi coi mọi kết quả là membership: tên đó có thể nằm ở tên nhóm hoặc là một phần của tên người khác.

### Quản trị viên không phải một GID riêng

Trong gshadow mẫu, Alice là administrator của labteam. Đó là quan hệ theo cột administrators, không thay UID của cô ấy thành 0 và không thêm một cột số vào passwd. Với labops, Alice ở cột members, còn cột administrators rỗng.

Khi báo cáo, giữ rõ vai trò “nhóm chính”, “thành viên được liệt kê” và “quản trị viên nhóm”. Cộng chúng thành một danh sách không nhãn có thể làm người đọc suy sai về quyền.

## 15. Tính nhất quán giữa các tệp và công cụ kiểm tra

Những quan hệ thường cần xem trong cơ sở dữ liệu local dùng shadow:

- Tên tài khoản và bản ghi shadow tương ứng không bị mất hoặc trùng trái ý định.
- GID chính tham chiếu một nhóm hợp lệ trong phạm vi nguồn đang xét.
- Tên nhóm có bản ghi gshadow tương ứng khi dùng shadow group.
- Danh sách thành viên group/gshadow nhất quán theo mô hình công cụ quản lý.
- Các ID, số trường và giá trị ngày có dạng hợp lệ.
- UID 0, tên trùng hoặc GID trùng không bị thêm ngoài chủ đích và chính sách máy.

Trên hệ thống có nguồn định danh ngoài, không dùng một phép đối chiếu local thiếu NSS để kết luận mọi tham chiếu không thấy trong file đều sai. Cũng cần hiểu một số cơ chế đặc biệt như split groups có thể tạo bản ghi nhìn giống trùng; công cụ và cấu hình thực quyết định tính hợp lệ.

### Kiểm tra read-only trên máy lab được phép quản trị

Khi mục tiêu là kiểm tra cơ sở dữ liệu local thật, công cụ có chế độ chỉ đọc:

```bash
sudo pwck -r
sudo grpck -r
```

Đây là ví dụ thao tác dành cho máy lab được phép quản trị, không phải lệnh cần chạy để hoàn thành bài dữ liệu giả. `-r` quan trọng: các chế độ khác có thể hỏi hoặc thực hiện thay đổi, còn tùy chọn `-s` của các công cụ này liên quan sắp xếp và không phải “silent read-only”.

[Pwck(8)](https://www.man7.org/linux/man-pages/man8/pwck.8.html) kiểm tra thông tin tài khoản/shadow cùng các tham chiếu liên quan. [Grpck(8)](https://man7.org/linux/man-pages/man8/grpck.8.html) kiểm tra group/gshadow. Đọc chẩn đoán và mã kết thúc; không tự chấp nhận xóa một account hay thành viên vì có cảnh báo chưa hiểu.

Bộ mẫu của bài cố ý không tạo home, shell hay tài khoản trên hệ thống. Đưa chúng cho một bộ kiểm tra vận hành đầy đủ có thể cho cảnh báo về các tài nguyên không tồn tại; điều đó không mâu thuẫn với bài tập đọc cấu trúc. Các phép awk ở trên chỉ trả lời những câu hỏi hẹp đã mô tả, không tuyên bố toàn bộ mẫu là một cơ sở dữ liệu sẵn triển khai.

Một kết quả checker không có lỗi cũng không chứng minh tất cả chính sách bảo mật, xác thực từ xa và quyền filesystem của máy đều đúng. Mỗi công cụ có phạm vi kiểm tra riêng.

## 16. Hiểu cấu trúc không có nghĩa chỉnh trực tiếp bằng editor thường

Các công cụ như adduser/usermod, passwd, chage và gpasswd quản lý những phần dữ liệu liên quan theo giao diện riêng. Chúng có thể thực hiện kiểm tra, phối hợp các tệp và dùng cơ chế khóa để giảm ghi đè cạnh tranh.

Khi một công việc phục hồi cụ thể cần chỉnh trực tiếp, bộ công cụ có vipw/vigr và lựa chọn shadow tương ứng. [Vipw(8)](https://man7.org/linux/man-pages/man8/vipw.8.html) mô tả việc khóa và chọn file. Đây là kiến thức về công cụ, không phải yêu cầu mở editor hoặc sửa tệp hệ thống trong bài này.

Không dùng sed -i thay hàng loạt dấu `x`, thêm UID 0, xóa dấu `!` hoặc nối tên thành viên vào file thật chỉ để thử cách đọc trường. Một chỉnh sửa đơn lẻ có thể khiến các tệp khác không còn khớp hoặc làm thay quyền ngoài dự kiến.

Cũng không copy nguyên bốn file từ một máy khác sang server đang chạy rồi coi đó là tạo tài khoản. UID/GID liên quan ownership của dữ liệu, tài khoản dịch vụ và cơ chế xác thực hiện có; cần một quy trình di chuyển/khôi phục có chủ đích.

Nếu nghi dữ liệu bị hỏng, giữ bằng chứng cần thiết trong nơi được bảo vệ, xác định nguồn định danh, kiểm tra ở chế độ read-only và dùng quy trình phục hồi phù hợp. Trước một thay đổi có thể ảnh hưởng đăng nhập, cần biết đường truy cập quản trị và cách quay lại của môi trường đang vận hành; không ứng biến từ một bản ghi mẫu.

## 17. Các nhầm lẫn thường dẫn tới kết luận sai

| Kết luận vội | Cách đọc chính xác hơn |
| --- | --- |
| `x` trong passwd nghĩa mật khẩu là x | Nó là placeholder trong mô hình shadow; trạng thái nằm ở lớp tương ứng |
| Shadow chứa mật khẩu có thể giải mã để xem lại | Thường là dữ liệu băm xác minh hoặc dấu trạng thái, không phải plaintext |
| `!` khóa mọi khả năng của account | Nó khóa đường password tương ứng; cần xét cơ chế khác và account policy |
| Password hết hạn là account đã đến expire | Hai trường/chính sách khác nhau |
| Inactive là số ngày kể từ lần login cuối | Nó tính khoảng sau password expiry theo định dạng shadow |
| Group có user_list rỗng là không có thành viên | Một tài khoản có thể dùng GID đó làm nhóm chính |
| Cột 3 của gshadow là GID | Nó là danh sách administrators; gshadow không có cột GID |
| Administrator của nhóm tự có sudo | Quyền quản lý nhóm không đồng nghĩa quyền quản trị toàn máy |
| Không có trong /etc/passwd là không tồn tại | NSS có thể phân giải từ nguồn khác |
| Sửa group xong mọi phiên cũ đổi ngay | Tiến trình có tập ID/nhóm đã được thiết lập; cần xem ngữ cảnh phiên |
| Home không tồn tại luôn là lỗi phải tạo | Tài khoản dịch vụ có thể dùng đường dẫn không tồn tại có chủ đích |
| Đủ số trường là đã hợp lệ toàn bộ | Còn tên/ID, tham chiếu, ngày, quyền và chính sách cần xem |

Các trường xác thực là một nguồn dữ liệu, còn quyết định cho phép một dịch vụ có thể đi qua nhiều bước. PAM tách việc kiểm tra credentials, account và session theo module; chẳng hạn [pam_unix(8)](https://man7.org/linux/man-pages/man8/pam_unix.8.html) mô tả việc dùng shadow và chính sách với password rỗng. Không suy một chính sách đăng nhập chung cho mọi ứng dụng chỉ từ một ký hiệu trong file.

## 18. Bài thực hành và hướng đối chiếu

### Đề bài

Dùng bốn tệp `.sample` đã tạo, không mở hash tài khoản thật.

1. Đếm và ghi tên bảy trường của bản ghi labalice trong passwd.sample. UID và GID chính khác nhau ra sao?
2. Giải thích tất cả chín vị trí trong dòng shadow mẫu của Alice, gồm cả ô cuối rỗng. Trường nào là mốc ngày và trường nào là khoảng ngày?
3. Vì sao labteam có hai người dùng làm nhóm chính dù danh sách cuối trong group rỗng?
4. Trong dữ liệu mẫu, ai là thành viên bổ sung được liệt kê của labops? Dấu `!` ở gshadow của labops có làm mất quan hệ đó không?
5. Trong gshadow, Alice quản trị nhóm nào? Có được từ đó kết luận cô ấy được chạy sudo không?
6. Với ngày giả định 20085, tính tuổi mật khẩu và số ngày tới ngưỡng tuổi tối đa của Alice. Vì sao số ngày còn lại chưa chứng minh login password dùng được?
7. Một tên được getent passwd tìm thấy nhưng không có ở nguồn files. Nêu bước diễn giải trước khi định thêm dòng local.
8. Nêu hai công cụ kiểm tra tính nhất quán và tùy chọn chỉ đọc của chúng. Có được chạy checker rồi tự xóa những mục bị cảnh báo chưa hiểu không?

### Hướng đối chiếu

**Câu 1:** Login, password placeholder, UID, primary GID, GECOS, home và shell. Alice có UID 1101 nhận diện tài khoản, còn GID 2100 trỏ tới nhóm chính labteam.

**Câu 2:** Tên, trường password giả, last 20000, min 1, max 90, warn 7, inactive 14, expire 20500, reserved rỗng. Last và expire là mốc; bốn trường min/max/warn/inactive là khoảng ngày theo vai trò riêng.

**Câu 3:** Cả labalice và labbob có passwd.GID bằng 2100. User_list của group không bắt buộc lặp lại các thành viên có nhóm chính đó; chỉ đọc cột cuối làm thiếu quan hệ này.

**Câu 4:** Alice được liệt kê ở labops. Dấu `!` nói về password nhóm, không xóa danh sách thành viên và không thay GID chính của cô ấy.

**Câu 5:** Alice ở cột administrators của labteam. Không có dữ liệu nào trong trường đó tự cấp UID 0 hoặc quyền sudo; cần chính sách sudo và các quyền liên quan riêng.

**Câu 6:** Tuổi là 20085 − 20000 = 85 ngày; tới ngưỡng 20090 còn khoảng 5 ngày và đang nằm trong vùng cảnh báo. Password mẫu bắt đầu bằng `!` và không phải hash hợp lệ; ngoài ra quyết định truy cập còn phụ thuộc account/service policy.

**Câu 7:** Xem nguồn NSS và trạng thái backend/cache; tên có thể do dịch vụ định danh cung cấp. Không tạo bản local trùng như cách sửa mặc định khi chưa biết nguồn và chính sách định danh.

**Câu 8:** Pwck và grpck có `-r` cho read-only. Chẩn đoán cần được giải thích theo môi trường, không tự xóa account, nhóm hoặc tham chiếu chỉ vì công cụ báo vấn đề.

### Tiêu chí hoàn thành

Người học đọc đúng 7–9–4–4 trường, giữ vị trí rỗng, nối tên/GID đúng và phân biệt nhóm chính với nhóm được liệt kê. Các kết luận về khóa password, aging và account có giới hạn rõ; thao tác quan sát không sao chép hash thật hoặc sửa cơ sở dữ liệu hệ thống.

Hiểu bốn tệp giúp chẩn đoán tài khoản Ubuntu có căn cứ: biết thông tin nào thuộc định danh, thông tin nào thuộc xác thực và truy vấn nào cần xem qua NSS. Khi cần thay đổi, dùng công cụ quản lý phù hợp với một mục tiêu cụ thể, giữ tính nhất quán thay vì sửa một dòng mà bỏ qua các quan hệ còn lại.