# Định danh người dùng, nhóm và thông tin xác thực của tiến trình

Hệ điều hành cần biết một tiến trình đang hành động dưới danh tính nào để quyết định tiến trình có được đọc file, ghi thư mục, gửi tín hiệu tới process khác hay sử dụng tài nguyên được bảo vệ hay không. Trên Linux và các hệ Unix-like, danh tính này được biểu diễn bằng user ID (UID), group ID (GID), danh sách nhóm bổ sung và những thông tin xác thực gắn với tiến trình. Trên Windows, cơ chế tương ứng dựa trên access token chứa SID, group SID và privilege.

Các giá trị này thường được thiết lập khi người dùng đăng nhập hoặc khi một service được khởi chạy. Chúng được kế thừa khi tạo tiến trình con và có thể thay đổi trong một số điều kiện khi chương trình gọi execve(), setuid() hoặc các API liên quan. Vì vậy, hai tiến trình chạy cùng một file thực thi vẫn có thể có quyền khác nhau.

Một điểm cần phân biệt ngay từ đầu: **xác thực người dùng (authentication) xác minh người đang đăng nhập; credentials của tiến trình là dữ liệu hệ điều hành dùng để kiểm tra quyền khi tiến trình thực hiện thao tác**. Một chương trình không thể chứng minh người dùng đã nhập đúng mật khẩu chỉ bằng cách gọi getuid(). UID cho biết danh tính mà kernel gắn với tiến trình tại thời điểm đó.

## 1. Danh tính và credentials của tiến trình

Trong hệ điều hành, một tiến trình cần trả lời ba câu hỏi:

1. Tiến trình đại diện cho user nào?
2. Tiến trình thuộc những group nào?
3. Tiến trình có những quyền đặc biệt nào ngoài quyền sở hữu file thông thường?

Trên Linux, kernel lưu các thông tin credentials trong cấu trúc nội bộ gắn với task. Những trường quan trọng gồm:

- Real UID/GID.
- Effective UID/GID.
- Saved set-user-ID và saved set-group-ID.
- Filesystem UID/GID.
- Supplementary groups.
- Linux capabilities và một số cờ bảo mật liên quan.

Các thông tin này tham gia vào quyết định truy cập tài nguyên cùng với mode bits, ACL, capabilities, user namespace và các cơ chế kiểm soát truy cập khác.

### Credentials không phải thông tin đăng nhập

Tên user như alice, UID như 1001, mật khẩu, token phiên đăng nhập và credentials của tiến trình là các khái niệm khác nhau.

| Khái niệm | Vai trò |
|---|---|
| Username | Tên dễ đọc để tra cứu tài khoản qua cơ sở dữ liệu user/NSS. |
| UID | Định danh số của user trong một user namespace. |
| GID | Định danh số của group trong một user namespace. |
| Password/hash hoặc thông tin xác thực | Dùng trong quy trình authentication; không phải dữ liệu mà mỗi lần mở file đều kiểm tra. |
| Process credentials | Danh tính và quyền mà kernel dùng khi tiến trình thao tác với tài nguyên. |
| Capability | Quyền đặc biệt tách nhỏ một số quyền vốn thường gắn với root. |

Kernel thường kiểm tra ID số và quyền của object. Nó không hỏi lại mật khẩu mỗi khi tiến trình mở file.

## 2. User ID và group ID

UID định danh user; GID định danh group. File trên filesystem thường lưu UID/GID dạng số làm owner và group owner.

Ví dụ:

~~~bash
ls -ln report.txt
~~~

Kết quả có thể hiển thị:

~~~text
-rw-r----- 1 1001 2000 8192 Nov 29 10:00 report.txt
~~~

Trong ví dụ này, file có owner UID 1001, group GID 2000, owner có quyền đọc/ghi, group có quyền đọc và những user khác không có quyền nào trong mode bits.

Lệnh ls -l thường tra các ID số thành tên để hiển thị. Nếu tên tài khoản thay đổi hoặc cơ sở dữ liệu user không có entry tương ứng, UID/GID số của file vẫn tồn tại.

### User và group chính

Một user thường có:

- Một UID duy nhất trong phạm vi quản lý.
- Một primary group được khai báo trong thông tin tài khoản.
- Có thể thuộc nhiều supplementary groups.

Primary GID thường được ghi trong thông tin tài khoản. Khi tạo phiên đăng nhập, chương trình như login, PAM stack hoặc service manager thiết lập group credentials phù hợp.

### Supplementary groups

Một tiến trình có thể thuộc nhiều group ngoài effective GID. Danh sách này được gọi là supplementary groups.

Ví dụ user alice có thể có:

~~~text
uid=1001(alice) gid=1001(alice) groups=1001(alice),27(sudo),44(video),120(dev)
~~~

Nếu file thuộc group video, user có thể truy cập file nhờ supplementary group dù primary GID của user là alice.

Kernel xét group owner của file với effective/filesystem group identity và danh sách supplementary groups theo quy tắc truy cập tương ứng. ACL có thể bổ sung các entry cho user hoặc group cụ thể.

## 3. Real, effective và saved IDs

Một tiến trình Linux có nhiều UID/GID vì chương trình có thể cần tạm thời nâng hoặc hạ quyền trong lúc chạy.

### Real UID/GID

Real UID/GID thường phản ánh user/group đã khởi chạy tiến trình hoặc danh tính gốc mà tiến trình đại diện. Chúng được dùng trong một số kiểm tra quan hệ giữa process, tín hiệu và tài nguyên; không phải mọi thao tác file đều dùng real ID.

### Effective UID/GID

Effective UID/GID là danh tính thường được dùng trong các phép kiểm tra quyền. Ví dụ, một chương trình có effective UID bằng 0 thường có quyền truy cập rộng hơn chương trình chạy với UID thông thường, tùy capabilities, namespace và chính sách bảo mật.

### Saved set-user-ID và saved set-group-ID

Saved IDs lưu một danh tính hiệu lực có thể được khôi phục trong một số tình huống. Chúng hữu ích cho chương trình cần tạm hạ quyền rồi quay lại quyền đã được cấp hợp lệ.

Ví dụ một chương trình set-user-ID có thể có:

~~~text
real UID = 1001
effective UID = 0
saved set-user-ID = 0
~~~

Chương trình có thể tạm chuyển effective UID về 1001 rồi khôi phục về 0 nếu quy tắc đặc quyền cho phép và saved ID vẫn là 0.

### Filesystem UID/GID

Linux còn có filesystem UID/GID (fsuid/fsgid) được dùng trong một số phép kiểm tra quyền filesystem. Chúng thường đồng bộ với effective UID/GID và chỉ có ý nghĩa trong các trường hợp đặc biệt, chẳng hạn một số dịch vụ cần giữ effective identity cho mục đích khác nhưng thay đổi danh tính dùng cho filesystem access.

Ứng dụng thông thường không nên tự ý thao tác setfsuid() hoặc setfsgid() nếu không có nhu cầu rất cụ thể. Những API này có lịch sử và semantics đặc thù của Linux.

### Bảng tổng hợp

| ID | Mục đích chính |
|---|---|
| Real UID/GID | Danh tính thực của tiến trình; tham gia một số phép kiểm tra process và quyền. |
| Effective UID/GID | Danh tính hiệu lực thường được dùng khi kiểm tra quyền. |
| Saved set-user-ID/set-group-ID | Lưu ID hiệu lực để có thể chuyển đổi quyền trong giới hạn được phép. |
| Filesystem UID/GID | Danh tính dùng cho một số phép kiểm tra quyền filesystem trên Linux. |
| Supplementary groups | Các group bổ sung được tính khi kiểm tra quyền group. |

## 4. Cách hệ thống dùng credentials khi truy cập file

Khi một tiến trình mở file, kernel thực hiện nhiều bước:

1. Phân giải đường dẫn qua các thư mục.
2. Kiểm tra quyền search/execute trên từng directory cần đi qua.
3. Xác định object cuối cùng.
4. Kiểm tra loại object, quyền truy cập và các chính sách liên quan.
5. Trả file descriptor nếu thao tác được phép.

Với mode bits truyền thống, quyền file có ba nhóm:

- Owner: quyền của user sở hữu file.
- Group: quyền của group sở hữu file.
- Other: quyền dành cho các user còn lại.

Các bit quyền phổ biến:

| Bit | File | Directory |
|---|---|---|
| r | Đọc nội dung | Liệt kê tên entry trong thư mục. |
| w | Sửa nội dung | Tạo, xóa hoặc đổi tên entry, nếu các điều kiện khác cho phép. |
| x | Thực thi file | Search/traverse thư mục. |

Quyền trên directory có ý nghĩa quan trọng. Có quyền đọc file chưa đủ nếu tiến trình không có quyền traverse một thư mục cha. Ngược lại, quyền ghi directory có thể cho phép xóa hoặc thay thế directory entry ngay cả khi tiến trình không có quyền ghi nội dung file.

### Ví dụ kiểm tra quyền

Giả sử:

~~~text
-rw-r----- 1 alice dev 4096 report.txt
~~~

Nếu tiến trình có filesystem UID của alice, nó thuộc nhóm owner và có thể đọc/ghi file theo mode bits. Nếu tiến trình có UID khác nhưng effective GID hoặc supplementary groups chứa GID của dev, nó có quyền đọc. User không thuộc hai nhóm trên không có quyền đọc theo mode bits.

Nếu ACL được bật, quyết định cuối cùng còn phụ thuộc ACL entry và ACL mask. Không nên chỉ đọc ba nhóm bit rồi kết luận khi filesystem dùng ACL.

### Root và capabilities

Trên hệ thống truyền thống, UID 0 có quyền đặc biệt. Trong Linux hiện đại, một phần quyền của root được biểu diễn qua capabilities. Ví dụ:

- CAP_DAC_OVERRIDE: bỏ qua nhiều kiểm tra quyền truy cập file truyền thống.
- CAP_DAC_READ_SEARCH: bỏ qua một số kiểm tra đọc file và search directory.
- CAP_CHOWN: thay đổi owner/group của file trong phạm vi được phép.
- CAP_SETUID: thay đổi UID của tiến trình.
- CAP_SETGID: thay đổi GID và supplementary groups theo quy tắc.

UID 0 trong một user namespace không đồng nghĩa root có toàn bộ quyền trên host. Quyền thực tế phụ thuộc capability sets và namespace mà tiến trình đang hoạt động.

## 5. Supplementary groups và khởi tạo phiên làm việc

Khi user đăng nhập, hệ thống thường lấy danh sách group từ cơ sở dữ liệu group thông qua NSS/PAM hoặc cơ chế tương đương.

Trên Linux, initgroups(username, basegid) tra cứu các group mà user thuộc về rồi thiết lập supplementary groups cho tiến trình gọi hàm. Hàm này cần quyền phù hợp để thay đổi group list.

### Vì sao thay đổi group không tự cập nhật tiến trình đang chạy?

Danh sách group được gắn vào credentials của tiến trình. Nếu quản trị viên thêm user vào group docker, tiến trình đã chạy từ trước thường vẫn giữ danh sách supplementary groups cũ. User cần tạo phiên đăng nhập mới hoặc khởi chạy tiến trình mới với credentials được thiết lập lại.

Đây là lý do một lệnh id trong terminal mới có thể hiển thị group mới trong khi service hoặc shell cũ chưa thấy thay đổi.

### Xem danh sách group

~~~bash
id
groups
getent group dev
~~~

id hiển thị UID, GID và supplementary groups của tiến trình gọi lệnh. getent group truy vấn cơ sở dữ liệu group qua NSS, không nhất thiết chỉ đọc một file cục bộ.

## 6. Credentials được kế thừa qua fork()

Khi tiến trình gọi fork(), child nhận bản sao trạng thái credentials của parent:

- Real UID/GID.
- Effective UID/GID.
- Saved IDs.
- Filesystem UID/GID.
- Supplementary groups.
- Capability state theo quy tắc kernel.

Vì vậy, child thường bắt đầu với cùng danh tính và quyền như parent tại thời điểm fork.

~~~mermaid
flowchart TD
    P["Parent process<br/>UID/GID và capabilities"] -->|fork()| C["Child process<br/>kế thừa credentials"]
    C --> E["execve()"]
    E -->|set-user-ID / set-group-ID / file capabilities nếu được phép| N["Chương trình mới<br/>credentials có thể thay đổi"]
    E -->|không có chuyển đổi đặc quyền| S["Chương trình mới<br/>credentials được giữ theo quy tắc exec"]
~~~

Kế thừa credentials không có nghĩa child phải giữ quyền mãi mãi. Child có thể hạ quyền trước khi chạy công việc không cần đặc quyền.

### Process con không tự nhận group mới từ hệ thống

Nếu group membership của user thay đổi trong cơ sở dữ liệu sau khi parent đã chạy, fork() vẫn kế thừa danh sách supplementary groups hiện tại của parent. Muốn áp dụng danh sách mới, một tiến trình đặc quyền cần chủ động thiết lập lại credentials hoặc khởi chạy từ một phiên đã được cập nhật.

## 7. Credentials khi gọi execve()

execve() thay thế image chương trình hiện tại bằng một chương trình mới trong cùng process. PID thường giữ nguyên, nhưng một số credentials có thể thay đổi theo metadata của file thực thi và chính sách kernel.

### File set-user-ID

Nếu file thực thi có bit set-user-ID, effective UID của tiến trình sau exec có thể được đặt thành owner UID của file.

Ví dụ:

~~~bash
ls -l /usr/bin/passwd
~~~

Trên nhiều hệ Linux, chương trình passwd được cấu hình để có thể cập nhật dữ liệu mật khẩu được bảo vệ. Cơ chế triển khai cụ thể phụ thuộc bản phân phối và cấu hình; không nên giả định mọi hệ thống đều dùng cùng owner, mode hoặc helper.

### File set-group-ID

Bit set-group-ID trên file thực thi có thể làm effective GID của tiến trình sau exec được đặt thành group owner của file, nếu các điều kiện cho phép.

### Saved IDs sau exec

Sau các chuyển đổi set-user-ID/set-group-ID được phép, saved set-user-ID và saved set-group-ID được cập nhật theo effective IDs mới. Điều này cho phép chương trình có cơ chế tạm hạ quyền và khôi phục quyền đã được cấp.

Real UID/GID thường không bị thay đổi chỉ vì exec một file set-ID. Supplementary group list cũng được giữ qua exec; bit set-group-ID trên file thực thi chỉ tác động effective GID theo quy tắc, không tự thay danh sách supplementary groups.

### Khi nào chuyển đổi đặc quyền bị vô hiệu?

Trên Linux, các chuyển đổi set-user-ID/set-group-ID và file capabilities qua exec có thể bị vô hiệu trong một số trường hợp, gồm:

- Process có no_new_privs được bật.
- File nằm trên filesystem mount với tùy chọn nosuid.
- Process đang bị ptrace trong những trường hợp kernel áp dụng quy tắc hạn chế.
- Các điều kiện namespace hoặc filesystem khiến chuyển đổi không được phép.

Do đó, chỉ nhìn bit setuid trên file không đủ để kết luận tiến trình chắc chắn nhận effective UID mới.

## 8. setuid(), seteuid() và setresuid()

Các system call thay đổi UID có semantics khác nhau. Chọn nhầm API có thể làm chương trình không thể khôi phục quyền hoặc vô tình giữ đặc quyền.

### setuid(uid)

Trên Linux, tiến trình có CAP_SETUID phù hợp có thể dùng setuid() để đặt real UID, effective UID và saved set-user-ID thành giá trị được yêu cầu. Tiến trình không có quyền đặc biệt chỉ có thể đặt effective UID về real UID hoặc saved set-user-ID hợp lệ theo quy tắc.

Vì vậy, với một chương trình đặc quyền, gọi setuid() để chuyển hẳn sang user không đặc quyền thường là thao tác drop privilege không thể đảo ngược bằng chính tiến trình đó nếu không còn capability phù hợp.

### seteuid(uid)

seteuid() thay đổi effective UID trong giới hạn quyền được phép. Nó thường được dùng khi chương trình cần tạm hạ quyền rồi khôi phục lại một effective UID đã được lưu hợp lệ.

Không nên giả định seteuid() thay đổi real UID. Cũng không nên dùng nó như một cách thay đổi toàn bộ identity mà không kiểm tra real/saved IDs.

### setresuid(ruid, euid, suid)

setresuid() cho phép đặt riêng real, effective và saved set-user-ID. Trên Linux, truyền (uid_t)-1 cho một trường có nghĩa là giữ nguyên trường đó.

Các API GID tương ứng gồm setgid(), setegid() và setresgid().

### Ví dụ đọc các ID

~~~c
#define _GNU_SOURCE
#include <stdio.h>
#include <sys/types.h>
#include <unistd.h>

int main(void) {
    uid_t ruid, euid, suid;
    gid_t rgid, egid, sgid;

    if (getresuid(&ruid, &euid, &suid) == -1) {
        perror("getresuid");
        return 1;
    }
    if (getresgid(&rgid, &egid, &sgid) == -1) {
        perror("getresgid");
        return 1;
    }

    printf("UID real=%u effective=%u saved=%u\n",
           (unsigned)ruid, (unsigned)euid, (unsigned)suid);
    printf("GID real=%u effective=%u saved=%u\n",
           (unsigned)rgid, (unsigned)egid, (unsigned)sgid);
    return 0;
}
~~~

Các hàm getresuid() và getresgid() là API Linux; chương trình cần khai báo feature macro phù hợp và xử lý lỗi.

## 9. Thứ tự hạ quyền an toàn

Một service có thể cần quyền cao trong giai đoạn khởi tạo, sau đó chỉ cần đọc/ghi dữ liệu của một user riêng. Nếu giữ quyền cao suốt vòng đời, lỗi trong parser hoặc network handler có thể gây tác động lớn hơn cần thiết.

Một quy trình drop privilege thường gồm:

1. Xác định user/group đích từ cấu hình tin cậy.
2. Thiết lập supplementary groups cần thiết khi tiến trình vẫn có quyền CAP_SETGID.
3. Đặt real/effective/saved GID về group đích.
4. Đặt real/effective/saved UID về user đích.
5. Bỏ các capabilities không còn cần.
6. Bật no_new_privs nếu phù hợp với mô hình chạy.
7. Kiểm tra lại UID/GID, supplementary groups và capability state.
8. Chỉ sau đó mới xử lý input không tin cậy.

Thứ tự quan trọng vì sau khi hạ UID, tiến trình có thể mất quyền thay đổi supplementary groups hoặc GID. Không nên gọi setgroups() sau khi đã bỏ CAP_SETGID rồi mong thao tác thành công.

### Ví dụ minh họa drop privilege

Đoạn sau chỉ minh họa thứ tự cho service Linux chạy ban đầu với quyền phù hợp. Mã production cần xử lý cấu hình, lỗi, capability sets, signal, file descriptor và chính sách của service manager:

~~~c
#define _GNU_SOURCE
#include <grp.h>
#include <sys/prctl.h>
#include <sys/types.h>
#include <unistd.h>
#include <stdio.h>

int drop_to_user(const char *name, uid_t uid, gid_t gid) {
    if (initgroups(name, gid) == -1) {
        perror("initgroups");
        return -1;
    }

    if (setresgid(gid, gid, gid) == -1) {
        perror("setresgid");
        return -1;
    }

    if (setresuid(uid, uid, uid) == -1) {
        perror("setresuid");
        return -1;
    }

    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == -1) {
        perror("PR_SET_NO_NEW_PRIVS");
        return -1;
    }

    return 0;
}
~~~

initgroups() tra cứu group membership rồi đặt supplementary groups. setresgid() và setresuid() đặt cả ba ID để không giữ saved ID đặc quyền ngoài ý muốn. PR_SET_NO_NEW_PRIVS ngăn tiến trình có thêm đặc quyền mới qua exec; nó không tự xóa quyền hoặc capabilities mà tiến trình đang có.

Đoạn code chưa cấu hình capability sets. Với chương trình có dùng PR_SET_KEEPCAPS, securebits, inheritable hoặc ambient capabilities, cần chủ động làm sạch các tập không còn cần bằng API capability/prctl phù hợp, rồi đọc lại CapInh, CapPrm, CapEff, CapBnd và CapAmb để xác minh. Không suy luận rằng chỉ đặt UID khác 0 là mọi capability đã được loại bỏ trong mọi cấu hình.

Ví dụ giả định tiến trình có quyền cần thiết và không có thread khác đang chạy với credentials cũ. Với ứng dụng đa luồng, việc đổi credentials phải tuân thủ semantics POSIX và wrapper của thư viện thread; nên thực hiện trước khi tạo worker threads.

### Không phải mọi service đều cần tự gọi setuid()

Service manager như systemd có thể khởi chạy process trực tiếp dưới user/group được cấu hình và áp dụng thêm giới hạn. Chạy service với user riêng từ đầu thường giảm nhu cầu tự chuyển đổi credentials trong code. Nếu cần bind port đặc quyền hoặc thao tác quản trị cụ thể, hãy cân nhắc cấp capability tối thiểu hoặc dùng helper tách biệt.

## 10. setgid(), setgroups() và quyền theo group

GID cũng có real/effective/saved/filesystem variants. Các API thay đổi GID tương tự API UID.

- setgid() có thể thay đổi các GID theo quy tắc đặc quyền.
- setegid() thay effective GID.
- setresgid() đặt riêng real, effective và saved GID.
- setgroups() thay danh sách supplementary groups trên Linux.
- initgroups() tính danh sách group từ cơ sở dữ liệu tài khoản.

Thay đổi supplementary groups thường cần quyền CAP_SETGID trong user namespace thích hợp. Một số cấu hình user namespace có thể khóa thao tác này qua chính sách setgroups.

### Vì sao cần kiểm tra cả GID và supplementary groups?

Một service có thể có effective GID là app, nhưng supplementary groups còn chứa docker, disk hoặc adm. Những group này có thể mở rộng quyền đáng kể, ví dụ truy cập socket quản lý container, thiết bị hoặc log hệ thống.

Khi rà soát đặc quyền, chỉ nhìn UID/GID chính là chưa đủ. Cần kiểm tra toàn bộ group list.

## 11. Linux capabilities

Capabilities chia một số quyền đặc biệt của root thành các quyền nhỏ hơn. Một tiến trình có thể chạy với UID khác 0 nhưng vẫn có một capability nhất định; ngược lại, UID 0 trong namespace hoặc cấu hình capability hạn chế không đồng nghĩa có mọi quyền trên host.

Một số capability thường gặp:

| Capability | Quyền tiêu biểu |
|---|---|
| CAP_CHOWN | Thay đổi owner/group của file theo phạm vi cho phép. |
| CAP_DAC_OVERRIDE | Bỏ qua nhiều kiểm tra DAC đối với file. |
| CAP_DAC_READ_SEARCH | Bỏ qua một số kiểm tra đọc file và search directory. |
| CAP_SETUID | Thay đổi UID. |
| CAP_SETGID | Thay đổi GID và supplementary groups. |
| CAP_NET_BIND_SERVICE | Bind cổng mạng đặc quyền theo cấu hình kernel. |
| CAP_SYS_ADMIN | Tập hợp nhiều thao tác quản trị rộng; cần hạn chế cẩn thận. |

### Capability sets

Linux quản lý capability theo các tập:

- **Permitted (P):** những capability tiến trình được phép đưa vào effective set.
- **Effective (E):** những capability hiện được kernel dùng khi kiểm tra thao tác cần quyền.
- **Inheritable (I):** capability có thể tham gia tính toán quyền qua exec theo quy tắc.
- **Bounding (B):** giới hạn capability có thể được cấp qua một số đường kế thừa/exec.
- **Ambient (A):** một tập capability có thể được giữ qua exec của chương trình không privileged nếu các điều kiện được đáp ứng.

Việc tính capability sau execve() có công thức và điều kiện riêng, phụ thuộc file capabilities, UID transitions, securebits, no_new_privs và các tập hiện tại. Không nên suy luận capability chỉ từ UID.

### Quan sát capability

~~~bash
grep -E '^(Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs):' /proc/self/status
capsh --print
~~~

CapEff là effective capability mask ở dạng số hex; capsh giúp diễn giải trạng thái theo tên capability nếu công cụ được cài đặt.

## 12. Set-user-ID executable và file capabilities

File thực thi có thể mang metadata làm thay đổi credentials hoặc capabilities của tiến trình sau execve().

### Set-user-ID và set-group-ID bits

Bit set-user-ID thường hiển thị như s ở vị trí execute của owner; set-group-ID hiển thị ở vị trí group:

~~~bash
ls -l /usr/bin/passwd
~~~

Ví dụ mode có thể chứa:

~~~text
-rwsr-xr-x
~~~

Khi được phép, exec file set-user-ID làm effective UID của process chuyển thành UID owner của file. Tương tự, set-group-ID có thể thay effective GID thành group owner.

Các bit này có thể bị vô hiệu bởi mount nosuid, no_new_privs, ptrace và các điều kiện bảo mật khác. Vì vậy, không thể chỉ dựa vào mode string để kết luận quyền lúc chạy.

### File capabilities

Linux hỗ trợ gắn capability trực tiếp vào file executable. Khi exec, kernel tính toán capability sets mới dựa trên file capability metadata và credentials hiện tại.

Ví dụ quản trị viên có thể gán capability bind cổng đặc quyền:

~~~bash
sudo setcap cap_net_bind_service=+ep ./server
getcap ./server
~~~

Đây là ví dụ cấu hình trên file thực thi. Cần đánh giá kỹ binary và mọi đường thực thi của nó vì capability được gán cho file có thể áp dụng mỗi lần binary đó được exec trong điều kiện phù hợp.

## 13. User namespace và ý nghĩa của UID bên trong container

Linux user namespace cho phép một tiến trình nhìn thấy UID/GID trong một phạm vi riêng. Một process có thể thấy UID 0 bên trong namespace nhưng được ánh xạ tới UID không đặc quyền trên host.

Ví dụ mapping:

~~~text
         User namespace          Host
         UID 0  ----------------> UID 100000
         UID 1  ----------------> UID 100001
         UID 2  ----------------> UID 100002
~~~

Một tiến trình là root trong user namespace có thể có capabilities trong namespace đó, nhưng không tự có quyền root toàn host. Quyền truy cập tài nguyên host còn phụ thuộc mapping, mount, filesystem, capabilities trong namespace sở hữu tài nguyên và các chính sách khác.

### Xem UID mapping

~~~bash
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Mỗi dòng mapping mô tả dải ID bên trong namespace, ID bắt đầu tương ứng ở namespace cha và độ dài dải. Đầu ra phải được diễn giải theo namespace mà tiến trình đang quan sát.

### Rootless container

Rootless runtime chạy container với user namespace và mapping phù hợp để tiến trình trong container có thể nhìn thấy UID 0 nhưng không cần daemon hoặc workload có quyền root toàn host. Rootless mode giảm phạm vi ảnh hưởng, nhưng vẫn cần giới hạn mount, device, network và quyền truy cập file được chia sẻ.

## 14. no_new_privs và các giới hạn khi exec

no_new_privs là thuộc tính có thể bật bằng prctl(PR_SET_NO_NEW_PRIVS, 1, ...). Sau khi bật, tiến trình không thể tắt thuộc tính này; nó được kế thừa qua fork/clone và exec.

Tác dụng chính là ngăn execve() làm tiến trình có thêm đặc quyền nhờ set-user-ID, set-group-ID hoặc file capabilities trong các trường hợp kernel quy định.

no_new_privs không:

- Xóa effective UID hoặc capabilities đang có.
- Tự thu hồi file descriptor đã mở.
- Thay thế việc drop UID/GID và capability sets.
- Ngăn mọi lỗi logic hoặc mọi thao tác truy cập tài nguyên.

Nó là một lớp bảo vệ bổ sung sau khi ứng dụng đã thiết lập credentials phù hợp.

## 15. Credentials và quyền trong Windows

Windows dùng access token để đại diện security context của process hoặc thread. Token chứa các thông tin như:

- User SID: định danh user.
- Group SIDs: các nhóm mà token thuộc về.
- Privileges: các quyền đặc biệt như debug hoặc backup theo cấu hình.
- Restricted SIDs: giới hạn bổ sung cho access check.
- Integrity level: mức toàn vẹn dùng trong một số quyết định bảo mật.
- Các thuộc tính token khác như session ID và token type.

### Primary token và impersonation token

Mỗi process có primary token. Một thread có thể impersonate client bằng impersonation token trong một số mô hình server. Khi thread đang impersonate, các access check có thể dùng security context của client theo quy tắc Windows.

Điều này cho phép server truy cập tài nguyên dưới danh tính client, nhưng cần revert impersonation đúng lúc để tránh một thao tác tiếp theo vô tình dùng nhầm token.

### Access check

Khi process mở object, Windows so sánh token với security descriptor của object, bao gồm DACL và các ACE. SID user/group và trạng thái privilege ảnh hưởng quyết định truy cập.

Token không phải password. Việc một process có user SID nhất định không chứng minh người dùng vừa nhập mật khẩu; token là security context đã được hệ thống tạo và cấp.

### So sánh khái quát

| Linux/Unix | Windows | Vai trò gần tương ứng |
|---|---|---|
| UID | User SID | Định danh user. |
| GID và supplementary groups | Group SIDs | Thành viên nhóm. |
| Capabilities | Token privileges | Quyền đặc biệt ngoài quyền file cơ bản. |
| Effective credentials | Primary/impersonation token context | Security context được dùng khi access check. |
| File mode/ACL | Security descriptor/DACL | Quy tắc truy cập object. |

Đây là phép so sánh khái niệm; semantics và API của hai hệ điều hành không hoàn toàn tương đương.

## 16. Kiểm tra credentials trong thực tế

### Các lệnh Linux

~~~bash
id
id -u
id -ru
id -g
id -rg
id -G
ps -o pid,uid,euid,gid,egid,comm -p <pid>
~~~

id -u in effective UID theo mặc định; id -ru in real UID. Tương tự, id -g in effective GID và id -rg in real GID. id -G in danh sách group của user. ps có thể hiển thị một số trường credentials của process.

### Đọc /proc

~~~bash
grep -E '^(Uid|Gid|Groups|CapEff|CapBnd|NoNewPrivs):' /proc/<pid>/status
~~~

Trường Uid và Gid trên Linux lần lượt hiển thị real, effective, saved và filesystem IDs. Groups hiển thị supplementary groups. CapEff và CapBnd thể hiện capability masks.

Với process đa luồng, credentials kernel gắn với thread. Có thể xem trạng thái từng thread qua /proc/<pid>/task/<tid>/status. Các thư viện thread POSIX trên Linux thường phối hợp các thay đổi UID/GID để đáp ứng semantics process-wide mà ứng dụng POSIX mong đợi; không nên tự thay thế wrapper thư viện bằng syscall trực tiếp trong ứng dụng đa luồng.

### Ví dụ quan sát qua C

~~~c
#define _GNU_SOURCE
#include <grp.h>
#include <stdio.h>
#include <sys/types.h>
#include <unistd.h>

int main(void) {
    int count = getgroups(0, NULL);
    if (count < 0) {
        perror("getgroups");
        return 1;
    }

    gid_t groups[count > 0 ? count : 1];
    if (count > 0 && getgroups(count, groups) == -1) {
        perror("getgroups");
        return 1;
    }

    printf("real uid=%u, effective uid=%u\n",
           (unsigned)getuid(), (unsigned)geteuid());
    printf("real gid=%u, effective gid=%u\n",
           (unsigned)getgid(), (unsigned)getegid());

    /* getgroups() trả supplementary groups; effective GID được in riêng. */
    for (int i = 0; i < count; ++i) {
        printf("supplementary gid[%d]=%u\n",
               i, (unsigned)groups[i]);
    }
    return 0;
}
~~~

Trong code production, nếu dùng VLA như ví dụ cần cân nhắc giới hạn số group và kích thước stack; có thể cấp phát động sau khi lấy count.

## 17. Những sai lầm thường gặp

- **Coi username là định danh ổn định:** tên có thể đổi; filesystem lưu ID số.
- **Coi real UID là identity dùng cho mọi phép kiểm tra:** nhiều thao tác dùng effective hoặc filesystem IDs.
- **Chỉ kiểm tra UID/GID chính:** supplementary groups và capabilities có thể mở rộng quyền.
- **Cho rằng fork tạo credentials mới:** child thường kế thừa credentials của parent.
- **Cho rằng exec luôn giữ nguyên quyền:** set-ID bits và file capabilities có thể thay đổi effective credentials nếu được phép.
- **Cho rằng UID 0 luôn là root host:** user namespace làm thay đổi phạm vi của ID và capabilities.
- **Hạ UID trước khi đặt supplementary groups:** tiến trình có thể mất quyền CAP_SETGID cần thiết.
- **Dùng setuid() mà không hiểu saved IDs:** có thể mất khả năng khôi phục quyền hoặc giữ quyền ngoài ý muốn.
- **Coi no_new_privs là cơ chế drop privilege:** thuộc tính này ngăn tăng quyền qua exec, không tự xóa quyền hiện có.
- **Coi group membership thay đổi sẽ cập nhật process đang chạy:** credentials hiện tại thường không tự được làm mới.
- **Coi Windows token là mật khẩu:** token là security context đã được hệ thống cấp.

## 18. Tình huống thực tế: service nhận kết nối mạng

Giả sử một service cần bind cổng đặc quyền, đọc file cấu hình và sau đó xử lý request từ mạng.

Một thiết kế có thể:

1. Khởi động bằng cấu hình user/group đã xác định.
2. Đọc cấu hình và mở các file cần thiết.
3. Nếu cần bind cổng đặc quyền, dùng capability tối thiểu hoặc bind trước rồi chuyển quyền theo thiết kế.
4. Thiết lập supplementary groups cần thiết cho thư mục dữ liệu.
5. Hạ UID/GID và capability sets trước khi parse request.
6. Bật no_new_privs nếu phù hợp.
7. Kiểm tra credentials sau khi drop.
8. Chạy worker dưới security context tối thiểu.

Nếu service có thể khởi chạy trực tiếp dưới user không đặc quyền và dùng capability riêng cho bind port, thiết kế đó thường dễ giới hạn quyền hơn việc chạy toàn bộ service với UID 0.

### Cần quan sát gì?

- UID/GID thực, hiệu lực, saved và filesystem.
- Supplementary groups.
- Effective/permitted/bounding capabilities.
- NoNewPrivs.
- User namespace và UID mapping nếu chạy container.
- File descriptor và socket đã mở trước khi hạ quyền.

## 19. Checklist rà soát credentials

- [ ] Phân biệt authentication với process credentials.
- [ ] Xác định real, effective, saved và filesystem UID/GID.
- [ ] Kiểm tra supplementary groups, không chỉ primary GID.
- [ ] Hiểu quyền trên file, directory và ACL.
- [ ] Kiểm tra credentials được kế thừa qua fork().
- [ ] Kiểm tra chuyển đổi set-ID và file capabilities qua execve().
- [ ] Đặt supplementary groups trước khi bỏ quyền cần thiết.
- [ ] Hạ cả real/effective/saved IDs khi cần drop vĩnh viễn.
- [ ] Loại bỏ capabilities không cần thiết.
- [ ] Dùng no_new_privs như lớp bảo vệ bổ sung, không thay thế drop privilege.
- [ ] Hiểu user namespace và UID/GID mapping của container.
- [ ] Kiểm tra toàn bộ group list và capability masks.
- [ ] Với Windows, kiểm tra primary token, impersonation token và privilege.
- [ ] Xác minh credentials sau khi chuyển đổi và trong từng worker/thread.

## 20. Câu hỏi tự kiểm tra

1. UID và GID khác nhau như thế nào?
2. Phân biệt real UID, effective UID và saved set-user-ID.
3. Filesystem UID/GID có vai trò gì trên Linux?
4. Vì sao supplementary groups ảnh hưởng quyền truy cập file?
5. Kernel sử dụng credentials như thế nào khi kiểm tra mode bits và ACL?
6. Credentials của child thay đổi thế nào sau fork()?
7. Set-user-ID executable có thể thay đổi effective UID khi execve() ra sao?
8. Vì sao real UID thường không đổi khi exec file set-user-ID?
9. setuid(), seteuid() và setresuid() khác nhau ở điểm nào?
10. Vì sao cần đặt supplementary groups trước khi drop UID?
11. Linux capabilities chia nhỏ quyền root như thế nào?
12. Phân biệt permitted, effective, inheritable, bounding và ambient capability sets.
13. UID 0 trong user namespace có đồng nghĩa root trên host không?
14. no_new_privs ngăn điều gì và không ngăn điều gì?
15. Vì sao thay đổi group membership trong hệ thống không tự cập nhật process đang chạy?
16. Windows access token chứa những loại thông tin nào?
17. Primary token và impersonation token khác nhau như thế nào?
18. Những lệnh hoặc file nào giúp kiểm tra credentials của một process Linux?

Nếu có thể xác định đầy đủ UID/GID, supplementary groups, capabilities và namespace của một tiến trình, đồng thời giải thích chúng thay đổi thế nào qua fork, exec và các system call đổi danh tính, bạn đã hiểu cơ chế hệ điều hành dùng để gắn quyền với tiến trình.

## Kết luận

Credentials xác định security context mà hệ điều hành dùng khi một tiến trình truy cập tài nguyên. Trên Linux, real/effective/saved/filesystem IDs, supplementary groups và capabilities cùng tham gia vào quyết định quyền; trên Windows, access token chứa user SID, group SID và privilege. Những thông tin này được kế thừa qua tạo process và có thể thay đổi khi exec hoặc gọi API chuyển đổi danh tính.

Quản lý credentials an toàn đòi hỏi hiểu rõ API và thứ tự chuyển đổi. Service nên chạy với user/group riêng, chỉ giữ capabilities cần thiết, đặt supplementary groups trước khi hạ quyền và xác minh trạng thái sau chuyển đổi. Khi chạy trong container, cần xét user namespace và mapping thay vì suy luận quyền host chỉ từ UID hiển thị bên trong. Phân biệt authentication với credentials cũng giúp tránh nhầm danh tính đăng nhập với quyền thực tế của process.
