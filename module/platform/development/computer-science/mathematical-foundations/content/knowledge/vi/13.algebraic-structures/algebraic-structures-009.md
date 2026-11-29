# Đồng cấu, đẳng cấu và bảo toàn cấu trúc

Một tập hợp có thể được biểu diễn theo nhiều cách. Các tập con của một tập hữu hạn có thể lưu bằng danh sách phần tử hoặc bằng chuỗi bit. Một số nguyên có thể được thay bằng lớp số dư. Khi thay biểu diễn, câu hỏi quan trọng không chỉ là “đã ánh xạ được các phần tử chưa”, mà còn là “các phép toán có còn hoạt động tương ứng không”.

**Đồng cấu** mô tả một ánh xạ tương thích với các phép toán. **Đẳng cấu** là đồng cấu song ánh, cho phép đi qua lại giữa hai cấu trúc mà giữ nguyên quan hệ tính toán được quy định. Đây là công cụ để nhận diện hai cách biểu diễn của cùng một cấu trúc, cũng như mô tả chính xác thông tin bị mất khi ánh xạ gộp nhiều phần tử.

## 1. Từ ánh xạ tập hợp đến ánh xạ bảo toàn phép toán

Giả sử \(A\) có phép toán \(*\), còn \(B\) có phép toán \(\circ\). Một hàm:

\[
f:A\to B
\]

**bảo toàn phép toán** nếu:

\[
\boxed{f(a*b)=f(a)\circ f(b)}
\quad\text{với mọi }a,b\in A.
\]

Điều này cho hai cách tính cùng kết quả:

1. Thực hiện phép toán trong \(A\), rồi chuyển kết quả bằng \(f\).
2. Chuyển từng đầu vào bằng \(f\), rồi thực hiện phép toán trong \(B\).

Sơ đồ ý tưởng:

```text
       (a, b)  ─── phép toán * ───>  a * b
          │                            │
      áp dụng f                    áp dụng f
          │                            │
          ▼                            ▼
     (f(a), f(b)) ── phép toán ∘ ─> f(a) ∘ f(b)
```

Hai đường đi từ đầu vào đến đầu ra phải trùng nhau. Tính chất này thường được diễn đạt là sơ đồ giao hoán.

Đồng cấu luôn là khái niệm gắn với **loại cấu trúc cụ thể**. Nếu cấu trúc có hai phép toán, hằng đặc biệt hoặc các yêu cầu bổ sung, phải nói rõ những gì cần được bảo toàn.

## 2. Đồng cấu nhóm

Cho hai nhóm \((G,*)\) và \((H,\circ)\). Hàm \(f:G\to H\) là **đồng cấu nhóm** nếu:

\[
f(a*b)=f(a)\circ f(b)
\quad\text{với mọi }a,b\in G.
\]

Trong ngữ cảnh nhóm, điều kiện này tự kéo theo việc bảo toàn đơn vị và nghịch đảo.

### 2.1. Bảo toàn phần tử đơn vị

Gọi \(e_G,e_H\) là hai đơn vị. Ta có:

\[
f(e_G)=f(e_G*e_G)=f(e_G)\circ f(e_G).
\]

Nhân nghịch đảo của \(f(e_G)\) bên trái trong \(H\), suy ra:

\[
f(e_G)=e_H.
\]

Bước khử dùng việc \(H\) là một nhóm. Không được áp dụng lập luận này cho một cấu trúc không có nghịch đảo mà không kiểm tra thêm.

### 2.2. Bảo toàn nghịch đảo

Vì \(a*a^{-1}=a^{-1}*a=e_G\), ta có:

\[
f(a)\circ f(a^{-1})=e_H,
\qquad
f(a^{-1})\circ f(a)=e_H.
\]

Do nghịch đảo duy nhất:

\[
\boxed{f(a^{-1})=f(a)^{-1}.}
\]

Hệ quả là \(f(a^n)=f(a)^n\) với mọi số nguyên \(n\), dùng cách viết nhân. Với nhóm cộng, tính chất tương ứng là \(f(na)=nf(a)\).

## 3. Các ví dụ đồng cấu nhóm

### 3.1. Chuyển số nguyên thành lớp số dư

Với \(m\geq2\), xét:

\[
\pi:\mathbb Z\to\mathbb Z/m\mathbb Z,
\qquad\pi(n)=[n]_m.
\]

Hai nhóm đều dùng phép cộng. Ta có:

\[
\pi(a+b)=[a+b]_m=[a]_m+[b]_m.
\]

Vậy \(\pi\) là đồng cấu. Nó toàn ánh vì mỗi lớp có một đại diện nguyên. Nó không đơn ánh vì:

\[
\pi(0)=\pi(m)=[0]_m.
\]

Ánh xạ này giữ thông tin cần cho phép cộng mô-đun, nhưng bỏ thông tin phân biệt các số cách nhau một bội của \(m\).

### 3.2. Nhân đôi trên nhóm cộng số nguyên

Đặt:

\[
f:\mathbb Z\to\mathbb Z,
\qquad f(n)=2n.
\]

Ta có \(f(a+b)=2a+2b=f(a)+f(b)\), nên đây là đồng cấu nhóm cộng.

Nó đơn ánh nhưng không toàn ánh vào \(\mathbb Z\), vì các số lẻ không có tiền ảnh. Nếu đổi tập đích thành tập số nguyên chẵn \(2\mathbb Z\), ánh xạ trở thành song ánh và vẫn bảo toàn cộng.

Tập đích là một phần của mô tả ánh xạ: cùng công thức có thể thay đổi tính toàn ánh khi tập đích thay đổi.

### 3.3. Độ dài chuỗi: bảo toàn phép toán trong monoid

Gọi \(\Sigma^*\) là tập các chuỗi trên một bảng chữ cái, với phép nối. Hàm độ dài thỏa:

\[
\operatorname{len}(uv)
=\operatorname{len}(u)+\operatorname{len}(v).
\]

Nó cũng gửi chuỗi rỗng thành \(0\). Vì thế đây là đồng cấu monoid từ nối chuỗi sang cộng số nguyên không âm.

Tập chuỗi không tạo nhóm với phép nối, nên không gọi đây là đồng cấu nhóm. Các kết quả riêng về hạt nhân đồng cấu nhóm ở phần sau không tự áp dụng nguyên xi cho ví dụ này.

## 4. Cấu trúc có nhiều phép toán và các hằng đặc biệt

### 4.1. Đồng cấu vành

Với hai vành có đơn vị \(R,S\), bài học dùng quy ước **đồng cấu vành bảo toàn đơn vị**. Hàm \(f:R\to S\) phải thỏa:

\[
f(a+b)=f(a)+f(b),
\]

\[
f(ab)=f(a)f(b),
\]

và:

\[
f(1_R)=1_S.
\]

Điều kiện cộng khiến \(f\) là đồng cấu giữa hai nhóm cộng, nên tự suy ra:

\[
f(0_R)=0_S,
\qquad f(-a)=-f(a).
\]

Một số tài liệu dùng khái niệm đồng cấu vành không bắt buộc bảo toàn \(1\). Khi đọc một định lý, cần giữ đúng quy ước đang dùng.

### 4.2. Giữ một phép toán chưa đủ

Hàm \(f(n)=2n\) là đồng cấu nhóm cộng trên \(\mathbb Z\), nhưng không là đồng cấu vành:

\[
f(1\cdot1)=2,
\qquad f(1)f(1)=4.
\]

Nó cũng không gửi \(1\) thành \(1\).

Ngược lại, ánh xạ giảm mô-đun \(\pi:\mathbb Z\to\mathbb Z/m\mathbb Z\) bảo toàn cả cộng, nhân và \(1\), nên là đồng cấu vành theo quy ước trên.

### 4.3. Với monoid cần giữ đơn vị rõ ràng

Đồng cấu monoid yêu cầu bảo toàn phép toán và đơn vị. Chỉ bảo toàn phép toán chưa luôn bảo đảm đơn vị.

Ví dụ hàm hằng \(f(n)=0\) từ \((\mathbb N_0,+)\) sang monoid \((\{0,1\},\cdot)\) thỏa:

\[
f(a+b)=0=f(a)f(b),
\]

nhưng gửi đơn vị \(0\) của cộng thành \(0\), khác đơn vị \(1\) của nhân. Vì vậy nó không là đồng cấu monoid theo định nghĩa bảo toàn đơn vị.

## 5. Ảnh và hạt nhân của đồng cấu nhóm

Cho đồng cấu nhóm \(f:G\to H\).

### 5.1. Ảnh

**Ảnh** của \(f\) là:

\[
\operatorname{im}f=\{f(g)\mid g\in G\}\subseteq H.
\]

Ảnh chứa đơn vị và đóng với phép toán, nghịch đảo, vì:

\[
f(a)\circ f(b)=f(a*b),
\qquad f(a)^{-1}=f(a^{-1}).
\]

Do đó ảnh là một nhóm con của \(H\): một tập con tự tạo nhóm với phép toán được hạn chế từ \(H\).

Đồng cấu toàn ánh khi và chỉ khi \(\operatorname{im}f=H\).

### 5.2. Hạt nhân

**Hạt nhân** của \(f\) là:

\[
\ker f=\{g\in G\mid f(g)=e_H\}.
\]

Đó là toàn bộ các phần tử bị ánh xạ về đơn vị. Với nhóm cộng, thay đơn vị bằng \(0\).

Ví dụ với phép giảm mô-đun:

\[
\ker\pi=m\mathbb Z
=\{mk\mid k\in\mathbb Z\}.
\]

Với hàm nhân đôi trên \((\mathbb Z,+)\):

\[
\ker f=\{0\}.
\]

### 5.3. Hạt nhân đo thông tin bị gộp

Với mọi \(a,b\in G\):

\[
f(a)=f(b)
\iff f(a*b^{-1})=e_H
\iff a*b^{-1}\in\ker f.
\]

Trong nhóm cộng, công thức trở thành:

\[
f(a)=f(b)\iff a-b\in\ker f.
\]

Vì vậy, biết hạt nhân cho biết điều kiện hai phần tử có cùng ảnh. Với phép giảm mô-đun, điều kiện đó là \(a-b\in m\mathbb Z\), chính là đồng dư.

### 5.4. Tiêu chuẩn đơn ánh

Đồng cấu nhóm đơn ánh khi và chỉ khi:

\[
\boxed{\ker f=\{e_G\}.}
\]

Nếu đơn ánh, chỉ \(e_G\) có thể được gửi về \(e_H=f(e_G)\).

Ngược lại, nếu hạt nhân chỉ có đơn vị và \(f(a)=f(b)\), thì \(a*b^{-1}\in\ker f\), nên \(a*b^{-1}=e_G\), suy ra \(a=b\).

Điều kiện này mạnh nhờ các tiên đề nhóm. Không được lấy nó làm tiêu chuẩn đơn ánh cho mọi ánh xạ bảo toàn một phép toán bất kỳ.

## 6. Đẳng cấu là đồng cấu có thể đi ngược

Một đồng cấu \(f:A\to B\) là **đẳng cấu** nếu nó song ánh. Ký hiệu:

\[
A\cong B.
\]

Đẳng cấu phải bảo toàn toàn bộ cấu trúc đang xét: đẳng cấu nhóm, đẳng cấu vành hoặc đẳng cấu của một cấu trúc có các phép toán được nêu rõ.

### 6.1. Vì sao hàm ngược cũng bảo toàn phép toán?

Giả sử \(f\) song ánh và bảo toàn phép toán. Với \(x,y\in B\), có duy nhất \(a,b\in A\) sao cho \(x=f(a)\), \(y=f(b)\). Khi đó:

\[
f^{-1}(x\circ y)
=f^{-1}(f(a)\circ f(b))
=f^{-1}(f(a*b))
=a*b.
\]

Mà \(a=f^{-1}(x)\), \(b=f^{-1}(y)\), nên:

\[
f^{-1}(x\circ y)
=f^{-1}(x)*f^{-1}(y).
\]

Các điều kiện về đơn vị và các phép toán khác cũng được chuyển tương tự. Vì vậy đẳng cấu cho phép chuyển phép tính theo cả hai chiều.

### 6.2. Cùng cấu trúc không có nghĩa cùng tập

Hàm:

\[
\mathbb Z\to2\mathbb Z,\qquad n\mapsto2n
\]

là đẳng cấu giữa hai nhóm cộng. Hàm ngược trên tập số nguyên chẵn là \(2n\mapsto n\).

Hai tập không bằng nhau, nhưng quy luật cộng được chuyển chính xác qua lại. Chẳng hạn tổng \(3+5=8\) tương ứng với \(6+10=16\).

### 6.3. Đồng cấu đơn ánh tạo đẳng cấu lên ảnh

Nếu \(f:G\to H\) là đồng cấu đơn ánh, thì:

\[
f:G\to\operatorname{im}f
\]

là đẳng cấu. Nó toàn ánh lên ảnh theo định nghĩa và vẫn đơn ánh.

Điều này giải thích hàm nhân đôi: không là đẳng cấu từ \(\mathbb Z\) lên toàn bộ \(\mathbb Z\), nhưng là đẳng cấu từ \(\mathbb Z\) lên nhóm con \(2\mathbb Z\).

## 7. Song ánh đơn thuần chưa đủ

Trên nhóm cộng \(\mathbb Z/3\mathbb Z\), xét phép đổi nhãn:

\[
f([0])=[1],\qquad f([1])=[0],\qquad f([2])=[2].
\]

Hàm này là song ánh giữa các tập ba phần tử. Tuy nhiên:

\[
f([0]+[0])=[1],
\]

còn:

\[
f([0])+f([0])=[1]+[1]=[2].
\]

Nó không bảo toàn phép cộng nên không là đồng cấu, cũng không là đẳng cấu nhóm.

Để chứng minh đẳng cấu, cần làm đủ ba việc:

1. Chứng minh ánh xạ được xác định đúng trên miền đang xét.
2. Chứng minh bảo toàn các phép toán và hằng theo định nghĩa.
3. Chứng minh đơn ánh và toàn ánh.

Với một ánh xạ được định nghĩa trên lớp tương đương, việc “được xác định đúng” còn đòi hỏi đổi đại diện không làm đổi kết quả.

## 8. Cùng số phần tử cũng chưa đủ để đẳng cấu

Xét hai nhóm có bốn phần tử:

- Nhóm cộng \(\mathbb Z/4\mathbb Z\).
- Các chuỗi bit dài \(2\), với XOR.

Trong nhóm XOR, mọi phần tử \(v\) thỏa:

\[
v\oplus v=00.
\]

Nhưng trong nhóm cộng mô-đun \(4\):

\[
[1]+[1]=[2]\ne[0].
\]

Nếu có đẳng cấu \(f\) giữa hai nhóm, ta sẽ có:

\[
f([2])=f([1]+[1])
=f([1])\oplus f([1])=00=f([0]).
\]

Tính đơn ánh buộc \([2]=[0]\), mâu thuẫn. Vì vậy hai nhóm không đẳng cấu dù số phần tử bằng nhau.

Phản ví dụ này cho thấy đẳng cấu giữ các quan hệ tạo bởi phép toán, không chỉ kích thước tập hợp.

## 9. Ví dụ biểu diễn trong lập trình: tập con và bitmask

Cho tập hữu hạn:

\[
S=\{s_0,s_1,\ldots,s_{n-1}\}.
\]

Mỗi tập con \(A\subseteq S\) được mã hóa bằng chuỗi \(n\) bit, trong đó bit \(i\) bằng \(1\) khi và chỉ khi \(s_i\in A\). Gọi ánh xạ này là \(\varphi\).

Đây là song ánh: mỗi tập con có đúng một chuỗi bit và mỗi chuỗi bit mô tả đúng một tập con.

Ta có:

\[
\varphi(A\cup B)=\varphi(A)\operatorname{OR}\varphi(B),
\]

\[
\varphi(A\cap B)=\varphi(A)\operatorname{AND}\varphi(B).
\]

Nếu xét phép hiệu đối xứng:

\[
A\mathbin{\triangle}B
=(A\setminus B)\cup(B\setminus A),
\]

thì:

\[
\varphi(A\mathbin{\triangle}B)
=\varphi(A)\operatorname{XOR}\varphi(B).
\]

Vì tập con với hiệu đối xứng tạo nhóm có đơn vị \(\varnothing\) và mỗi phần tử tự nghịch đảo, ánh xạ cuối là một đẳng cấu nhóm sang các chuỗi bit với XOR.

### 9.1. Chọn đúng phép toán ở biểu diễn đích

Bitmask thường được lưu dưới dạng số nguyên, nhưng phép toán tương ứng với hợp tập hợp là OR theo bit, không phải cộng số nguyên.

Ví dụ, nếu \(A=B=\{s_0\}\), cả hai mask đều là `1`. Hợp vẫn là \(\{s_0\}\), có mask `1`, trong khi phép cộng số nguyên cho `2`.

Đẳng cấu giúp viết đặc tả cho lớp biểu diễn: hàm mã hóa phải tương thích với đúng phép toán, chứ không chỉ cho ra một giá trị có thể lưu được.

## 10. Hợp thành và tự đẳng cấu

Nếu \(f:A\to B\), \(g:B\to C\) đều là đồng cấu, hợp thành \(g\circ f\) cũng là đồng cấu. Với một phép toán:

\[
(g\circ f)(a*b)
=g(f(a)\circ f(b))
=g(f(a))\diamond g(f(b)).
\]

Các hằng đặc biệt và phép toán bổ sung cũng được bảo toàn qua hai bước. Hàm đồng nhất là đồng cấu và là đẳng cấu.

Đẳng cấu của một cấu trúc lên chính nó gọi là **tự đẳng cấu**. Ví dụ:

\[
f:\mathbb Z\to\mathbb Z,\qquad f(n)=-n
\]

là tự đẳng cấu nhóm cộng: nó bảo toàn cộng, song ánh và là nghịch đảo của chính nó.

Tuy nhiên, đây không là tự đẳng cấu vành có đơn vị của \(\mathbb Z\), vì không bảo toàn nhân hay \(1\). Loại cấu trúc phải được giữ rõ trong mọi kết luận.

## 11. Kiểm tra bảo toàn phép toán trên một tập hữu hạn

Nếu hai phép toán được cho bằng bảng, có thể duyệt mọi cặp để kiểm tra:

\[
f(a*b)=f(a)\circ f(b).
\]

Đoạn Java dưới đây tạo các bảng cộng mô-đun và so sánh một số ánh xạ.

```java
public class FiniteHomomorphism {
    static int[][] additionTable(int n) {
        if (n <= 0) {
            throw new IllegalArgumentException("Positive size required");
        }
        int[][] table = new int[n][n];
        for (int a = 0; a < n; a++) {
            for (int b = 0; b < n; b++) {
                table[a][b] = (int) (((long) a + b) % n);
            }
        }
        return table;
    }

    // Giả định source và target là các bảng nhóm hợp lệ.
    static boolean preservesOperation(
            int[][] source, int[][] target, int[] map) {
        if (map.length != source.length) {
            throw new IllegalArgumentException("Wrong map size");
        }
        for (int image : map) {
            if (image < 0 || image >= target.length) {
                throw new IllegalArgumentException("Image outside target");
            }
        }
        for (int a = 0; a < source.length; a++) {
            for (int b = 0; b < source.length; b++) {
                int left = map[source[a][b]];
                int right = target[map[a]][map[b]];
                if (left != right) {
                    return false;
                }
            }
        }
        return true;
    }

    static boolean isBijection(int[] map, int targetSize) {
        if (map.length != targetSize) {
            return false;
        }
        boolean[] seen = new boolean[targetSize];
        for (int image : map) {
            if (image < 0 || image >= targetSize || seen[image]) {
                return false;
            }
            seen[image] = true;
        }
        return true;
    }

    public static void main(String[] args) {
        int[][] c4 = additionTable(4);
        int[][] c2 = additionTable(2);

        int[] parity = {0, 1, 0, 1};
        System.out.println(preservesOperation(c4, c2, parity));
        // true: đồng cấu từ cộng mod 4 sang cộng mod 2
        System.out.println(isBijection(parity, 2));
        // false

        int[] negate = {0, 3, 2, 1};
        System.out.println(preservesOperation(c4, c4, negate)
            && isBijection(negate, 4));
        // true: tự đẳng cấu nhóm cộng mod 4

        int[] rename = {1, 0, 2, 3};
        System.out.println(isBijection(rename, 4));
        // true
        System.out.println(preservesOperation(c4, c4, rename));
        // false: song ánh chưa đủ
    }
}
```

Mã giả định các mảng khác `null` và các bảng thực sự biểu diễn nhóm với chỉ số hợp lệ. Nó kiểm tra ánh xạ bảo toàn phép toán, không tự chứng minh tính kết hợp hoặc các tiên đề nhóm của một bảng tùy ý.

Với nguồn có \(n\) phần tử, kiểm tra bảo toàn một phép toán nhị phân cần \(O(n^2)\) lần tra bảng. Với cấu trúc lớn hoặc vô hạn, chứng minh từ công thức thường phù hợp hơn duyệt các ví dụ.

## 12. Một hệ quả cho đồng cấu trường

Theo quy ước bảo toàn \(1\), đồng cấu vành từ một trường \(F\) sang một vành có \(1\ne0\) luôn đơn ánh.

Thật vậy, giả sử một phần tử \(a\ne0\) bị gửi về \(0\). Vì \(a\) có nghịch đảo:

\[
f(1)=f(aa^{-1})=f(a)f(a^{-1})=0.
\]

Nhưng \(f(1)=1\ne0\), mâu thuẫn. Hạt nhân cộng chỉ còn \(0\), nên đồng cấu đơn ánh.

Điều kiện bảo toàn đơn vị quan trọng ở đây: nếu cho phép ánh xạ mọi phần tử về \(0\), kết luận không còn đúng. Ví dụ này minh họa vì sao một chi tiết trong định nghĩa có thể quyết định toàn bộ định lý.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Đồng cấu là một ánh xạ bất kỳ | Phải tương thích với các phép toán và yêu cầu của loại cấu trúc |
| Song ánh luôn là đẳng cấu | Còn cần bảo toàn cấu trúc |
| Đồng cấu luôn đơn ánh | Phép giảm mô-đun gộp nhiều số nguyên |
| Đồng cấu luôn toàn ánh | Nhân đôi từ \(\mathbb Z\) vào \(\mathbb Z\) bỏ các số lẻ |
| Giữ phép cộng là đủ để đồng cấu vành | Phải giữ nhân và, theo quy ước bài này, giữ \(1\) |
| Cùng số phần tử thì các nhóm đẳng cấu | Nhóm cộng mod \(4\) khác nhóm XOR hai bit |
| Hạt nhân chỉ có đơn vị là tiêu chuẩn cho mọi cấu trúc | Tiêu chuẩn đã chứng minh ở đây dành cho đồng cấu nhóm |
| Biểu diễn bằng số nguyên thì dùng cộng số nguyên cho mọi phép toán | Phải chọn đúng phép tương ứng, như OR cho hợp tập hợp |
| Đẳng cấu lên ảnh nghĩa là toàn ánh lên tập đích ban đầu | Ảnh có thể là một tập con thực sự của tập đích |

## 14. Bài tập tự kiểm tra

### Bài 1. Một đồng cấu cộng

Hàm \(f:\mathbb Z\to\mathbb Z\), \(f(n)=3n\), có là đồng cấu nhóm cộng không? Có là đẳng cấu lên toàn bộ \(\mathbb Z\) không?

**Đáp án:** Là đồng cấu vì \(3(a+b)=3a+3b\). Nó đơn ánh nhưng không toàn ánh lên \(\mathbb Z\), nên không là đẳng cấu với tập đích đó. Đổi tập đích thành \(3\mathbb Z\) thì có đẳng cấu.

### Bài 2. Hạt nhân giảm mô-đun

Tìm hạt nhân của \(\pi:\mathbb Z\to\mathbb Z/7\mathbb Z\), \(\pi(n)=[n]_7\).

**Đáp án:** \(\ker\pi=7\mathbb Z\), vì lớp ảnh bằng \([0]_7\) đúng khi \(7\mid n\).

### Bài 3. Không bảo toàn đơn vị

Một ánh xạ giữa hai nhóm gửi đơn vị nguồn thành một phần tử khác đơn vị đích. Nó có thể là đồng cấu nhóm không?

**Đáp án:** Không. Bảo toàn phép toán nhóm tự kéo theo bảo toàn đơn vị.

### Bài 4. Đồng cấu khác loại cấu trúc

Hàm \(n\mapsto3n\) có là đồng cấu vành có đơn vị từ \(\mathbb Z\) vào \(\mathbb Z\) không?

**Đáp án:** Không. Nó gửi \(1\) thành \(3\), và \(f(1\cdot1)=3\ne9=f(1)f(1)\).

### Bài 5. Đẳng cấu hai nhóm hai phần tử

Xét nhóm cộng \(\mathbb Z/2\mathbb Z\) và nhóm nhân \(\{1,-1\}\). Ánh xạ \([0]\mapsto1\), \([1]\mapsto-1\) có là đẳng cấu không?

**Đáp án:** Có. Nó song ánh và gửi cộng mô-đun \(2\) thành nhân, theo quy tắc \((-1)^{a+b}=(-1)^a(-1)^b\). Giá trị không đổi khi thay đại diện bởi một số cùng tính chẵn lẻ.

### Bài 6. Đọc thông tin từ hạt nhân

Cho đồng cấu nhóm cộng \(f:G\to H\) và biết \(a-b\in\ker f\). Có thể kết luận gì?

**Đáp án:** \(f(a)=f(b)\), vì \(f(a-b)=f(a)-f(b)=0\).

### Bài 7. Bảo toàn qua mã hóa

Hai tập con đều có mask `1`. Dùng phép cộng số nguyên cho hai mask có biểu diễn đúng hợp hai tập không?

**Đáp án:** Không. Hợp của một tập với chính nó vẫn là tập đó, nên mask vẫn là `1`. Phép toán tương ứng là OR: `1 | 1 == 1`; phép cộng cho `2`.

## 15. Các mốc cần nắm

Đồng cấu cho phép tính trước rồi ánh xạ hoặc ánh xạ trước rồi tính, với cùng kết quả. Các phép toán và hằng cần bảo toàn phải được xác định từ loại cấu trúc đang xét. Đẳng cấu bổ sung tính song ánh, nên cho phép chuyển phép tính chính xác theo cả hai chiều.

Với đồng cấu nhóm, hạt nhân cho biết phần bị gộp về đơn vị và quyết định tính đơn ánh; ảnh cho biết tập đích thực sự được sử dụng. Những khái niệm này kết nối lập luận đại số với thiết kế biểu diễn trong chương trình: một phép mã hóa đúng không chỉ đặt tên cho dữ liệu mà còn phải giữ các quy luật tính toán đã được lựa chọn.