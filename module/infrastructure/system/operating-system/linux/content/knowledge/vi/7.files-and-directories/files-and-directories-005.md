# Hard link, symbolic link và hành vi khi di chuyển hoặc xóa đích

Một tệp trên Linux có thể được truy cập qua nhiều tên mà không có nhiều bản dữ liệu độc lập. Nhưng không phải mọi loại liên kết đều giữ quan hệ theo cùng một cách: hard link gắn một tên với cùng đối tượng trong hệ thống tệp, còn symbolic link chứa đường dẫn để tìm một tên khác. Khác biệt này quyết định chuyện gì xảy ra khi bạn đổi tên, thay nội dung hoặc xóa một đường dẫn.

Trong quản trị Ubuntu, symlink thường xuất hiện ở đường dẫn chương trình, cấu hình và thư mục phiên bản. Hard link có thể xuất hiện trong cơ chế lưu trữ tiết kiệm không gian hoặc các tác vụ cần thêm tên cho cùng tệp. Biết loại liên kết giúp bạn dự đoán phạm vi tác động trước khi thực hiện thao tác.

Bài học dùng Bash trên Ubuntu và một thư mục tạm do người học tạo. Các ví dụ không cần `sudo`, không thay đổi liên kết hệ thống và không xóa đệ quy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tên đường dẫn, inode, hard link và symlink.
- Tạo liên kết bằng `ln` và `ln -s` theo đúng thứ tự đối số.
- Kiểm tra inode, số liên kết và đường dẫn được lưu trong symlink.
- Dự đoán hành vi khi đổi tên hoặc xóa một tên của tệp.
- Giải thích vì sao di chuyển symlink tương đối có thể làm nó hỏng.
- Phân biệt ghi vào cùng inode với thay thế một tên bằng tệp mới.

## 1. Tên tệp và đối tượng tệp là hai khái niệm khác nhau

Một mục tên trong thư mục giúp hệ thống tìm tới đối tượng được quản lý bởi hệ thống tệp. Inode giữ metadata và thông tin liên quan tới dữ liệu của đối tượng. Tên mà bạn gõ trong đường dẫn không phải toàn bộ bản chất của tệp.

Với hai hard link tới một tệp thường, có thể hình dung:

```text
data/original.txt ──┐
                   ├── inode I ── dữ liệu và metadata của tệp
data/hard.txt ──────┘
```

Cả hai tên ngang hàng. Không có một tên “chính” mà hệ thống cần giữ để tên còn lại hoạt động. Ta có thể gọi `original.txt` là nguồn tạo liên kết trong câu chuyện thực hành, nhưng sau khi hard link được tạo, điều đó không làm nó có vai trò ưu tiên.

Với symlink, mô hình khác:

```text
data/soft.txt ── inode S ── chuỗi "original.txt"
                                  ↓ phân giải từ thư mục data
                           data/original.txt ── inode I
```

Symlink là một đối tượng riêng. Nó dẫn việc tra cứu qua một đường dẫn khác, thay vì trở thành tên ngang hàng của inode đích. Phân biệt cơ bản này được mô tả trong [Linux symlink(7)](https://www.man7.org/linux/man-pages/man7/symlink.7.html).

## 2. Hard link: thêm một tên cho cùng inode

Cú pháp hai toán hạng thường dùng:

```text
ln -- duong_dan_tep_hien_co ten_lien_ket_moi
```

Ví dụ khái niệm trong cùng thư mục:

```bash
ln -- original.txt hard.txt
```

Nếu thành công, hai tên cùng tham chiếu inode của tệp. Dữ liệu không được sao chép thành hai bản độc lập chỉ vì có thêm tên.

### 2.1. Những thuộc tính được chia sẻ

Khi dùng hai hard link của cùng một tệp thường:

- Ghi trực tiếp vào inode qua tên này làm dữ liệu đọc qua tên kia thay đổi theo.
- Quyền, chủ sở hữu và các metadata thuộc inode được chia sẻ.
- Số liên kết cứng tăng khi thêm một tên bằng hard link và giảm khi bỏ một tên.
- Xóa một tên không làm tên khác mất khả năng tham chiếu inode vẫn còn đó.

Không nên gọi hard link là bản sao lưu độc lập. Nếu dữ liệu trong inode bị ghi sai hoặc bị rút ngắn, mọi hard link đang tham chiếu inode đó đều thấy thay đổi. Chỉ việc xóa nhầm một trong các tên là tình huống khác: tên còn lại vẫn giữ tham chiếu.

### 2.2. Giới hạn cần biết

Hard link không vượt qua ranh giới hệ thống tệp được gắn. Hai đường dẫn đều nằm dưới `/` không có nghĩa chúng cùng một hệ thống tệp: một trong các thư mục có thể là điểm mount khác. Linux còn từ chối thao tác `link()` qua hai mount khác nhau ngay cả trong một số cấu hình gắn cùng hệ thống tệp nhiều nơi.

Trong thao tác Linux thông thường, không tạo hard link tới thư mục. Các giới hạn này tránh nhiều vấn đề về cấu trúc cây và được kernel kiểm soát; không khắc phục bằng cách tự động thêm `sudo`. Ngoài ra, chính sách bảo vệ hard link, quyền trên thư mục và trạng thái chỉ đọc cũng có thể làm việc tạo liên kết bị từ chối. Xem [Linux link(2)](https://www.man7.org/linux/man-pages/man2/link.2.html).

Nếu hệ thống báo `Invalid cross-device link`, hãy kiểm tra ranh giới mount. Chọn symlink hoặc sao chép là hai quyết định khác nhau về quan hệ dữ liệu, không phải hai cách tương đương để ép hard link hoạt động.

## 3. Symbolic link: lưu một đường dẫn khác

Cú pháp:

```text
ln -s -- duong_dan_duoc_luu ten_symlink_moi
```

Ví dụ:

```bash
ln -s -- original.txt soft.txt
```

Đối số thứ nhất là chuỗi đường dẫn được lưu trong symlink. Đối số thứ hai là tên của symlink mới. Đảo hai đối số sẽ thay đổi hoàn toàn ý nghĩa.

Khác với hard link:

- Symlink có inode riêng và được nhận diện là loại liên kết tượng trưng.
- Nó có thể trỏ tới tệp hoặc thư mục, kể cả qua hệ thống tệp khác.
- Đường dẫn đích không bắt buộc tồn tại khi tạo symlink.
- Tạo symlink không làm số hard link của tệp đích tăng.

Nếu đường dẫn không phân giải tới đối tượng có thật, đó là liên kết hỏng, còn gọi là dangling hoặc broken symlink. Symlink ấy vẫn tồn tại; điều bị thiếu là đích có thể đi tới qua đường dẫn được lưu.

### 3.1. Đường dẫn tương đối được tính từ đâu?

Giả sử có:

```text
/home/linh/lab/data/soft.txt -> original.txt
```

Chuỗi `original.txt` được tính từ thư mục chứa `soft.txt`, tức `data`, không phải từ thư mục hiện tại của người đang chạy `cat`.

Vì thế, khi tạo từ một thư mục khác:

```text
ln -s -- original.txt /home/linh/lab/data/soft.txt
```

thì symlink vẫn lưu đúng chuỗi `original.txt` và sẽ tìm nó bên trong `data`. Lệnh không tự chuyển chuỗi ấy thành đường dẫn tới tệp ở thư mục làm việc của bạn.

Đường dẫn tuyệt đối thì bắt đầu từ `/` của môi trường phân giải đường dẫn. Nó không phụ thuộc thư mục chứa symlink, nhưng có thể phụ thuộc cấu trúc mount, namespace hoặc môi trường triển khai. Một symlink tuyệt đối dùng được trên máy này chưa chắc dùng được khi chuyển cây thư mục sang máy khác.

Cách diễn giải đường dẫn tương đối được nêu trong [trang hướng dẫn ln](https://man.archlinux.org/man/core/coreutils/ln.1).

### 3.2. Tạo mới khác với thay thế liên kết có sẵn

Các ví dụ trong bài luôn dùng tên mới. `ln` thông thường không tự thay mọi tệp đang có cùng tên đích. Nếu nhận lỗi `File exists`, hãy kiểm tra đối tượng hiện có và thứ tự đối số.

Không thêm `-f` theo phản xạ: yêu cầu thay thế có thể loại bỏ một tên đang tồn tại. Nếu toán hạng cuối là thư mục hoặc symlink tới thư mục, `ln` cũng có thể hiểu đó là nơi đặt liên kết, thay vì chính tên liên kết muốn tạo. Khi làm các thao tác thay thế nâng cao, đọc kỹ các tùy chọn như `-T` và `-n` của bản đang cài. Bài thực hành tránh tình huống mơ hồ này.

Cú pháp và cách xử lý toán hạng được mô tả trong [GNU Coreutils, phần ln](https://www.gnu.org/s/coreutils/manual/coreutils.pdf#page=144). Trên các Ubuntu dùng uutils cho `ln`, kiểm tra `ln --help` và `man ln` cục bộ nếu dùng tùy chọn ngoài phạm vi bài.

## 4. Kiểm tra một liên kết mà không đoán từ tên

Các lệnh quan sát thường dùng:

```bash
ls -li -- original.txt hard.txt soft.txt
stat -c 'name=%n device=%d inode=%i links=%h type=%F' -- original.txt hard.txt soft.txt
readlink -- soft.txt
```

Với cấu trúc vừa tạo:

- `original.txt` và `hard.txt` có cùng cặp số thiết bị/inode.
- Số hard link của inode đích là 2 nếu chưa có tên nào khác được tạo.
- `soft.txt` có inode riêng, thường được `ls -l` hiển thị với ký tự `l` và mũi tên tới `original.txt`.
- `readlink` in chuỗi được lưu trong symlink; với ví dụ này là `original.txt`.

Inode chỉ có ý nghĩa trong phạm vi hệ thống tệp. Không kết luận hai đối tượng giống nhau chỉ vì số inode trùng khi số thiết bị khác. Số inode cũng không phải mã nhận diện vĩnh viễn sau khi đối tượng bị xóa và số đó được tái sử dụng.

### 4.1. Metadata của liên kết và metadata của đích

```bash
stat -- soft.txt
stat -L -- soft.txt
```

Lệnh đầu quan sát chính symlink theo cách dùng `stat` trên Ubuntu trong bài. `-L` yêu cầu theo liên kết và trả metadata của đích.

`readlink soft.txt` và `realpath -e soft.txt` cũng trả lời hai câu hỏi khác nhau:

| Lệnh | Câu hỏi |
|---|---|
| `readlink -- soft.txt` | Symlink đang lưu chuỗi đường dẫn nào? |
| `realpath -e -- soft.txt` | Sau phân giải, đích tuyệt đối đang tồn tại là đâu? |

Một symlink hỏng vẫn có thể đọc bằng `readlink`, nhưng `realpath -e` thất bại vì yêu cầu đích tồn tại. Không coi hai kết quả này là mâu thuẫn.

### 4.2. Kiểm tra symlink hỏng bằng Bash

```bash
if [ -L soft.txt ]; then
    printf '%s\n' 'Ban than symlink ton tai'
fi

if [ -e soft.txt ]; then
    printf '%s\n' 'Duong dan theo lien ket co dich ton tai'
else
    printf '%s\n' 'Khong xac nhan duoc dich ton tai qua duong dan nay'
fi
```

`-L` kiểm tra đối tượng là symlink; `-e` theo liên kết để kiểm tra tồn tại. Vì vậy, symlink hỏng có thể làm `-L` đúng nhưng `-e` sai. Thiếu quyền đi qua các thư mục cũng có thể làm phép thử tồn tại không đạt; đọc thêm lỗi từ công cụ chẩn đoán trước khi kết luận nguyên nhân. Các phép thử được mô tả trong [test(1)](https://man7.org/linux/man-pages/man1/test.1.html).

## 5. Điều gì xảy ra khi thay đổi nội dung?

### 5.1. Ghi trực tiếp vào cùng inode

Với hai hard link tới một tệp:

```bash
printf 'version=2\n' > hard.txt
```

Chuyển hướng `>` mở và rút ngắn tệp được tham chiếu rồi ghi nội dung mới. Nếu `hard.txt` và `original.txt` vẫn trỏ cùng inode, đọc qua `original.txt` cũng thấy `version=2`.

Nếu `soft.txt` vẫn trỏ tới đường dẫn `original.txt`, đọc qua symlink cũng thấy nội dung mới vì việc tra cứu vẫn tới inode đó. Ghi vào một symlink tới tệp thường bằng thao tác mở tệp thông thường cũng thường đi tới đích; xóa symlink lại là thao tác khác.

### 5.2. Thay tên bằng một tệp có inode mới

Nhiều chương trình lưu dữ liệu bằng cách tạo tệp tạm rồi đổi tên nó đè lên tên cũ. Khi đó không phải nội dung trong inode cũ được sửa; một tên được chuyển sang inode mới.

```text
Trước:
main.txt ──┐
           ├── inode I, dữ liệu cũ
peer.txt ──┘

Sau khi tệp mới được đổi tên thành main.txt:
main.txt ───── inode J, dữ liệu mới
peer.txt ───── inode I, dữ liệu cũ
```

Vì vậy, câu “sửa một hard link thì mọi tên đều đổi theo” chỉ đúng khi thao tác thực sự ghi vào đối tượng được chia sẻ. Nếu ứng dụng thay thế tên bằng tệp mới, quan hệ hard link tại tên đó có thể bị tách.

Một symlink lưu đường dẫn `main.txt` sẽ phân giải tới đối tượng mới được đặt tại tên ấy. Hard link `peer.txt` vẫn giữ inode cũ. Cơ chế đổi tên và thay thế tên đã tồn tại được giải thích trong [rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html).

Khi quan sát một trình soạn thảo hoặc công cụ triển khai, hãy kiểm tra inode trước và sau thay vì suy ra cách lưu từ giao diện “Save”. Hành vi còn phụ thuộc chương trình và cấu hình cụ thể.

## 6. Đổi tên hoặc di chuyển đích trong cùng hệ thống tệp

Giả sử các tên ở trạng thái ban đầu:

```text
original.txt ──┐
              ├── inode I
hard.txt ─────┘
soft.txt ──────── chuỗi "original.txt"
```

Chạy một thao tác đổi tên thành công trong cùng hệ thống tệp:

```bash
mv -- original.txt renamed.txt
```

Khi `mv` thực hiện đổi tên mà không sao chép qua hệ thống tệp khác:

- `renamed.txt` vẫn tham chiếu inode I.
- `hard.txt` vẫn tham chiếu inode I; số hard link không đổi chỉ vì đổi tên.
- `soft.txt` vẫn lưu chuỗi `original.txt`. Nếu tên cũ không còn được đối tượng khác chiếm, symlink trở thành hỏng.

Symlink không tự tìm inode cũ rồi cập nhật chuỗi tên giúp bạn. Nó cũng không tự chuyển sang `hard.txt`, dù tệp dữ liệu vẫn truy cập được qua tên ấy.

Nếu sau đó tạo một tệp mới tại `original.txt`, symlink có thể hoạt động trở lại nhưng dẫn tới tệp mới. Hard link `hard.txt` vẫn trỏ inode cũ. “Symlink hết hỏng” vì thế không tự chứng minh nó dẫn tới đúng dữ liệu bạn muốn.

## 7. Di chuyển chính symlink

Với symlink được chỉ định trực tiếp làm nguồn, `mv` thông thường di chuyển tên của symlink, không di chuyển tệp đích của nó. Nhưng việc liên kết còn hoạt động hay không phụ thuộc chuỗi được lưu.

| Tình huống | Kết quả cần dự đoán |
|---|---|
| Đổi tên symlink trong cùng thư mục, đích không đổi | Symlink tương đối thường vẫn phân giải như cũ |
| Chuyển symlink tương đối sang thư mục khác | Chuỗi tương đối được tính từ thư mục mới; có thể hỏng hoặc trỏ nhầm đối tượng khác |
| Chuyển riêng symlink tuyệt đối | Nó vẫn lưu đường dẫn tuyệt đối cũ, trong cùng ngữ cảnh hệ thống tệp |
| Chuyển cả một cây chứa symlink tương đối và đích, giữ cấu trúc tương đối | Quan hệ bên trong có thể tiếp tục hoạt động |
| Chuyển cả cây có symlink tuyệt đối trỏ vào vị trí cũ | Chuỗi tuyệt đối không tự được viết lại theo vị trí mới |

Không thêm dấu `/` cuối đường dẫn symlink một cách tùy tiện khi bạn muốn thao tác chính liên kết. Dấu gạch chéo cuối có thể khiến đường dẫn được yêu cầu phân giải như thư mục, làm hành vi khác đi. Các ngoại lệ của `mv`, `rm` và ảnh hưởng của việc di chuyển liên kết tương đối được nêu trong [symlink(7), phần thao tác trên liên kết](https://man7.org/linux/man-pages/man7/symlink.7.html).

### Di chuyển qua hệ thống tệp khác là trường hợp riêng

Một lệnh `mv` thành công không luôn là đổi tên trong cùng hệ thống tệp. Khi phải chuyển sang hệ thống tệp khác, nó có thể sao chép đối tượng rồi bỏ tên nguồn sau khi sao chép thành công.

Nếu chỉ chuyển một tên trong nhóm hard link sang hệ thống tệp khác, tệp ở đích không thể giữ cùng inode với các tên còn ở nguồn. Nó trở thành đối tượng ở hệ thống tệp mới. Chuyển cả cây còn liên quan cách công cụ bảo toàn các quan hệ bên trong, nên cần kiểm tra cụ thể thay vì suy ra từ trường hợp một tên.

Symlink có thể được sao chép như symlink, nhưng chuỗi đường dẫn vẫn cần phù hợp tại vị trí mới. Cơ chế sao chép rồi bỏ nguồn của GNU `mv` được mô tả trong [GNU Coreutils, phần mv](https://www.gnu.org/software/coreutils/manual/coreutils.pdf#page=136).

## 8. Xóa một tên không luôn xóa ngay dữ liệu

### 8.1. Xóa một hard link

```bash
rm -- original.txt
```

Với tệp thường có nhiều hard link, thao tác này bỏ mục tên `original.txt` và giảm số liên kết. Nếu `hard.txt` vẫn tham chiếu inode, dữ liệu vẫn đọc được qua `hard.txt`.

Không cần “khôi phục nguồn” để giữ hard link còn lại hoạt động. Tên còn lại không bị biến thành symlink hỏng, vì nó không lưu đường dẫn tới tên đã xóa.

### 8.2. Xóa symlink

```bash
rm -- soft.txt
```

Khi toán hạng là chính symlink, `rm` thông thường bỏ liên kết ấy; nó không theo đích rồi xóa nội dung đích. Điều này đúng cả khi symlink đang hỏng. Tuy nhiên, một đường dẫn đi **qua** symlink thư mục tới một tệp con lại có thể dẫn thao tác tới tệp con thật; luôn xác định đầy đủ toán hạng.

### 8.3. Xóa tên cuối nhưng tiến trình vẫn mở tệp

Khi không còn hard link và không còn tham chiếu mở cần giữ đối tượng, hệ thống có thể thu hồi không gian dữ liệu. Nếu một tiến trình vẫn đang mở tệp, việc xóa tên cuối không nhất thiết giải phóng không gian ngay; tiến trình có thể tiếp tục dùng mô tả tệp đã mở.

Symlink không giữ dữ liệu đích sống theo cơ chế hard link. Một symlink trỏ tới tên cuối đã xóa sẽ hỏng, dù tiến trình khác còn đang mở inode không còn tên đó. Nguyên tắc bỏ tên và giữ tệp còn mở được mô tả trong [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html).

Quyền xóa một tên chủ yếu liên quan quyền trên thư mục chứa tên và các ràng buộc như sticky bit, không chỉ bit ghi của tệp đích. Do đó, đừng coi việc tệp “chỉ đọc” là bằng chứng không thể xóa tên của nó. Trong bài, mọi tên thuộc thư mục thực hành do bạn quản lý.

## 9. Thực hành theo từng giai đoạn

Các giai đoạn dưới đây dùng cùng một thư mục tạm, thực hiện theo đúng thứ tự. Mỗi lần có thao tác ghi hoặc xóa, đối tượng đều là dữ liệu do bài tạo. Không thay đường dẫn bằng tệp cấu hình hoặc dữ liệu ứng dụng đang sử dụng.

### 9.1. Chuẩn bị ba tên

```bash
if thu_muc_lab=$(mktemp -d); then
    mkdir -- "$thu_muc_lab/data" "$thu_muc_lab/moved" "$thu_muc_lab/replace"
    printf 'version=1\n' > "$thu_muc_lab/data/original.txt"
    ln -- "$thu_muc_lab/data/original.txt" "$thu_muc_lab/data/hard.txt"
    ln -s -- original.txt "$thu_muc_lab/data/soft.txt"
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc tam' >&2
fi
```

Chỉ tiếp tục nếu chuẩn bị không báo lỗi. Tệp và các hard link đều được tạo dưới cùng thư mục tạm để tránh việc vô tình chọn hai hệ thống tệp khác nhau.

Quan sát:

```bash
stat -c 'name=%n dev=%d inode=%i links=%h type=%F' -- "$thu_muc_lab/data/original.txt" "$thu_muc_lab/data/hard.txt" "$thu_muc_lab/data/soft.txt"
readlink -- "$thu_muc_lab/data/soft.txt"
```

**Yêu cầu:** xác định hai tên có cùng cặp thiết bị/inode, số hard link của tệp thường và chuỗi symlink đang lưu. Không cần ghi nhớ số inode cụ thể.

### 9.2. Ghi trực tiếp qua hard link

```bash
printf 'version=2\n' > "$thu_muc_lab/data/hard.txt"
cat -- "$thu_muc_lab/data/original.txt"
cat -- "$thu_muc_lab/data/soft.txt"
```

**Yêu cầu:** dự đoán hai kết quả `cat` trước khi chạy. Giải thích theo inode thay vì nói “hai bản sao tự đồng bộ”.

### 9.3. Đổi tên nguồn trong cùng thư mục

```bash
mv -- "$thu_muc_lab/data/original.txt" "$thu_muc_lab/data/renamed.txt"
cat -- "$thu_muc_lab/data/hard.txt"
readlink -- "$thu_muc_lab/data/soft.txt"
realpath -e -- "$thu_muc_lab/data/soft.txt"
ma_thoat=$?
printf 'Ma phan giai symlink: %d\n' "$ma_thoat"
```

**Yêu cầu:** vì sao đọc `hard.txt` vẫn được trong khi phân giải `soft.txt` thất bại? Đối chiếu số hard link qua hai tên còn tham chiếu inode:

```bash
stat -c 'name=%n inode=%i links=%h' -- "$thu_muc_lab/data/renamed.txt" "$thu_muc_lab/data/hard.txt"
```

### 9.4. Xóa một tên của inode rồi xóa symlink hỏng

```bash
rm -- "$thu_muc_lab/data/renamed.txt"
stat -c 'name=%n inode=%i links=%h' -- "$thu_muc_lab/data/hard.txt"
cat -- "$thu_muc_lab/data/hard.txt"
rm -- "$thu_muc_lab/data/soft.txt"
cat -- "$thu_muc_lab/data/hard.txt"
```

**Yêu cầu:** số hard link còn lại là bao nhiêu? Việc xóa `soft.txt` có làm con số ấy giảm thêm không?

### 9.5. Di chuyển một symlink tương đối

Tạo symlink mới trỏ tới tên còn tồn tại:

```bash
ln -s -- hard.txt "$thu_muc_lab/data/relative-link"
cat -- "$thu_muc_lab/data/relative-link"
mv -- "$thu_muc_lab/data/relative-link" "$thu_muc_lab/moved/relative-link"
readlink -- "$thu_muc_lab/moved/relative-link"
realpath -e -- "$thu_muc_lab/moved/relative-link"
ma_thoat=$?
printf 'Ma sau khi chuyen symlink: %d\n' "$ma_thoat"
```

**Yêu cầu:** đích dữ liệu có bị di chuyển không? Sau khi chuyển liên kết, chuỗi `hard.txt` được tính từ thư mục nào? Giải thích vì sao việc chuỗi lưu không đổi vẫn có thể làm ý nghĩa đường dẫn thay đổi.

### 9.6. Thay thế tên bằng inode mới

Phần này là một ví dụ độc lập trong thư mục `replace`, không dùng inode của các phần trước:

```bash
printf 'old\n' > "$thu_muc_lab/replace/main.txt"
ln -- "$thu_muc_lab/replace/main.txt" "$thu_muc_lab/replace/peer.txt"
printf 'new\n' > "$thu_muc_lab/replace/next.txt"
mv -- "$thu_muc_lab/replace/next.txt" "$thu_muc_lab/replace/main.txt"

cat -- "$thu_muc_lab/replace/main.txt"
cat -- "$thu_muc_lab/replace/peer.txt"
stat -c 'name=%n inode=%i links=%h' -- "$thu_muc_lab/replace/main.txt" "$thu_muc_lab/replace/peer.txt"
```

Trong phạm vi thư mục tạm đã xác định, `mv` cố ý thay tên `main.txt` bằng tệp mới `next.txt`. **Yêu cầu:** dự đoán nội dung của hai tên sau thao tác và xem chúng còn cùng inode hay không.

## 10. Phần tự đối chiếu

| Giai đoạn | Kết quả và cách giải thích |
|---|---|
| 9.1 | `original.txt` và `hard.txt` cùng cặp thiết bị/inode, inode tệp thường có 2 hard link. `soft.txt` có inode riêng, lưu `original.txt` |
| 9.2 | Cả hai lệnh `cat` in `version=2`; chúng tới cùng inode đã được ghi qua `hard.txt` |
| 9.3 | `hard.txt` vẫn đọc được. `soft.txt` vẫn lưu tên cũ nên `realpath -e` thất bại. `renamed.txt` và `hard.txt` vẫn có số liên kết 2 |
| 9.4 | Sau khi bỏ `renamed.txt`, `hard.txt` giữ inode với số liên kết 1. Xóa symlink hỏng không giảm số liên kết của inode tệp thường |
| 9.5 | `data/hard.txt` không bị di chuyển. Symlink chuyển sang `moved` và tìm `moved/hard.txt`, vốn chưa có, nên hỏng |
| 9.6 | `main.txt` in `new`, `peer.txt` in `old`. Hai tên đã tham chiếu hai inode khác nhau, mỗi inode có một hard link trong ví dụ |

Các số inode, tên tài khoản, quyền mặc định và đường dẫn ngẫu nhiên phụ thuộc máy thực hành. Các con số 2 rồi 1 trong bài là số tên hard link do đúng các lệnh đã cho tạo ra, không cộng symlink vào đó.

Nếu một lệnh chuẩn bị hoặc thao tác trước đó thất bại, không áp dụng máy móc bảng dự đoán cho các bước sau. Đọc lỗi, kiểm tra các tên hiện có rồi xác định lại trạng thái trước khi tiếp tục.

### Dọn dữ liệu thực hành

Với đúng tiến trình thực hành trên, các tên còn lại là `data/hard.txt`, symlink `moved/relative-link`, cùng hai tệp `replace/main.txt` và `replace/peer.txt`. Khi biến vẫn trỏ đúng thư mục tạm, dọn từng tên:

```bash
rm -- "$thu_muc_lab/data/hard.txt" "$thu_muc_lab/moved/relative-link" "$thu_muc_lab/replace/main.txt" "$thu_muc_lab/replace/peer.txt"
rmdir -- "$thu_muc_lab/data" "$thu_muc_lab/moved" "$thu_muc_lab/replace"
rmdir -- "$thu_muc_lab"
```

`rm` bỏ chính symlink hỏng trong danh sách. Không cần xóa đệ quy. Nếu một tên vẫn còn do bạn chưa thực hiện đủ các giai đoạn, kiểm tra nó rồi xử lý đúng đối tượng; `rmdir` sẽ không bỏ thư mục chứa thêm dữ liệu.

## 11. Chọn liên kết theo quan hệ cần giữ

| Nhu cầu | Lựa chọn hoặc điều cần cân nhắc |
|---|---|
| Thêm một tên cho cùng tệp thường trong phạm vi hệ thống tệp phù hợp | Hard link |
| Dẫn tới thư mục hoặc đi qua hệ thống tệp khác | Symlink |
| Giữ quan hệ nội bộ khi di chuyển một cây thư mục | Symlink tương đối có thể phù hợp nếu cấu trúc tương đối được giữ |
| Một tên ổn định dẫn tới đường dẫn phiên bản đang chọn | Symlink, với cách cập nhật liên kết và kiểm tra đích rõ ràng |
| Một bản dữ liệu độc lập để phục hồi khi nội dung bị ghi sai | Cần cơ chế sao lưu hoặc sao chép phù hợp; hard link không tạo độc lập dữ liệu |
| Theo dõi đối tượng bất chấp đổi tên một tên khác | Hard link giữ inode trong phạm vi được phép; phải xét thêm cách ứng dụng thay thế tệp |

Khi một liên kết dường như hỏng, trước hết xác định loại liên kết. Với hard link, kiểm tra cặp thiết bị/inode và xem ứng dụng đã ghi trực tiếp hay thay thế tên. Với symlink, đọc chuỗi được lưu, xác định thư mục làm cơ sở cho đường dẫn tương đối và phân giải tới đích thực tế. Những quan sát đó giúp giải thích hành vi mà không cần thử đổi quyền, ép ghi đè hay tạo lại liên kết một cách ngẫu nhiên.
